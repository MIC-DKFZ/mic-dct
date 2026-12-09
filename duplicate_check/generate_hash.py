#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright 2026 German Cancer Research Center (DKFZ) and contributors.
# SPDX-License-Identifier: Apache-2.0
"""
Hash generator of the MIC-DCT Duplicate Check (https://mic-dct.dkfz.de): turns 3D medical images into 4096-bit
hashes. Upload the hash file on the website; the images stay on your computer.

    uv run duplicate_check/generate_hash.py image.nii.gz       one image      -> image_hash_4096.txt
    uv run duplicate_check/generate_hash.py dicom_folder/      one DICOM series (or any .dcm file of it)
    uv run duplicate_check/generate_hash.py --batch folder/    every image in the folder and its subfolders -> CSV

Supported: NIfTI (.nii, .nii.gz), NRRD (.nrrd), and DICOM, 3D volumes only. The hash depends on the package
versions pinned in pyproject.toml. DICOM is read with MITK (mitk-python) where it is available, otherwise with
SimpleITK.
"""
import argparse
import csv
import os
import sys
from pathlib import Path

try:
    import numpy as np
    import SimpleITK as sitk
    from skimage.transform import resize
except ImportError as error:
    sys.exit(f"Package missing ({error.name or error}). Run it with uv from the mic-dct folder, which installs the "
             "pinned versions: uv run duplicate_check/generate_hash.py <image>")

HASH_SIZE = 16
HASH_BIT_LENGTH = HASH_SIZE ** 3
# Increase whenever the hash or the image loading changes, so old and new hashes are never compared.
HASH_VERSION = 2
IMAGE_SUFFIXES = (".nii", ".nii.gz", ".nrrd")
USE_MITK = True  # False with --no-mitk
_mitk = None  # the module once loaded, False if it is not installed
TAG_POSITION = "0020|0032"  # Image Position (Patient)
EMPTY_REASON = "empty hash (all bits 0, e.g., a blank image), which would match every other empty hash"


class HashError(Exception):
    """An image that cannot be hashed, with a message for the user."""


def crop_to_content(image):
    """The box around the voxels that differ from the most frequent value (counted on all voxels). Without it,
    an image whose background fills half of it or more would only hash its outline."""
    values, counts = np.unique(image, return_counts=True)
    inside = image != values[np.argmax(counts)]
    if not inside.any():
        return image
    box = []
    for axis in range(3):
        hits = np.flatnonzero(inside.any(axis=tuple(a for a in range(3) if a != axis)))
        box.append(slice(hits[0], hits[-1] + 1))
    return image[tuple(box)]


def calculate_hash(image, hash_size=HASH_SIZE):
    """The hash of a 3D array in (z, y, x) order, oriented to LPS: crop, resize to 16^3, 1 where above the median."""
    image = crop_to_content(image)
    image_resized = resize(image, (hash_size,) * 3, 3, mode="edge", anti_aliasing=False)
    hash_values = np.zeros_like(image_resized, dtype=np.uint8)
    hash_values[image_resized > np.median(image_resized)] = 1
    return hash_values.flatten()


def hash_image(image, hash_size=HASH_SIZE):
    """Hash a 3D SimpleITK image (a 4D image with one time point counts as 3D)."""
    if image.GetDimension() == 4 and image.GetSize()[3] == 1:
        image = sitk.Extract(image, list(image.GetSize()[:3]) + [0], [0, 0, 0, 0])
    size = "x".join(map(str, image.GetSize()))
    if image.GetDimension() == 4:
        raise HashError(f"this is a 4D image (size {size}). Only 3D volumes are supported.")
    if image.GetDimension() != 3 or min(image.GetSize()) < 2:
        raise HashError(f"this is a 2D image (size {size}). Only 3D volumes are supported.")
    try:
        return calculate_hash(sitk.GetArrayFromImage(sitk.DICOMOrient(image, "LPS")), hash_size)
    except RuntimeError as error:
        raise HashError(f"could not process the image ({first_line(error)})") from error


def read_image(path):
    try:
        return sitk.ReadImage(str(path))
    except RuntimeError as error:
        raise HashError(f"could not read {Path(path).name} ({first_line(error)})") from error


def read_nifti_with_nibabel(path):
    """A NIfTI file SimpleITK refuses (e.g., a direction matrix that is not orthonormal) as a (z, y, x) array in LPS."""
    try:
        import nibabel as nib
    except ImportError:
        raise HashError("SimpleITK cannot read this NIfTI file, and nibabel is not installed")
    try:
        image = nib.load(str(path))
        transform = nib.orientations.ornt_transform(
            nib.orientations.io_orientation(image.affine), nib.orientations.axcodes2ornt(("L", "P", "S"))
        )
        data = nib.orientations.apply_orientation(np.asanyarray(image.dataobj), transform)
    except Exception as error:  # nibabel raises several exception types
        raise HashError(f"could not read {Path(path).name} with SimpleITK or nibabel ({error})") from error
    if data.ndim == 4 and data.shape[3] == 1:
        data = data[..., 0]
    size = "x".join(map(str, data.shape))
    if data.ndim == 4:
        raise HashError(f"this is a 4D image (size {size}). Only 3D volumes are supported.")
    if data.ndim != 3 or min(data.shape) < 2:
        raise HashError(f"this is a 2D image (size {size}). Only 3D volumes are supported.")
    return data.transpose(2, 1, 0)


def hash_image_file(path, hash_size=HASH_SIZE):
    """Hash a NIfTI or NRRD file."""
    try:
        image = read_image(path)
    except HashError:
        if not str(path).lower().endswith((".nii", ".nii.gz")):
            raise
        return calculate_hash(read_nifti_with_nibabel(path), hash_size)
    return hash_image(image, hash_size)


def first_line(error):
    """The useful line of an ITK error message."""
    lines = [line.strip() for line in str(error).splitlines() if line.strip()]
    for line in lines:
        if "ERROR:" in line:
            return line.split("ERROR:", 1)[1].strip()
    return lines[-1] if lines else type(error).__name__


def dicom_header(file_name):
    reader = sitk.ImageFileReader()
    reader.SetFileName(file_name)
    reader.LoadPrivateTagsOff()
    reader.ReadImageInformation()
    return reader


def load_mitk():
    """mitk-python if it is installed and not switched off, otherwise None."""
    global _mitk
    if not USE_MITK:
        return None
    if _mitk is None:
        try:
            import mitk

            _mitk = mitk
        except ImportError:
            _mitk = False
            print("Note: mitk-python is not installed, DICOM is read with SimpleITK (DICOM folders that hold "
                  "several images may give fewer hashes).", file=sys.stderr)
    return _mitk or None


def mitk_to_sitk(image):
    """An mitk.Image as a SimpleITK image, with its geometry."""
    array = np.array(np.asarray(image))
    if array.ndim == 4 and array.shape[0] == 1:  # (t, z, y, x) with one time point
        array = array[0]
    result = sitk.GetImageFromArray(array, isVector=False)  # a 4D array stays 4D (and is refused)
    if array.ndim == 3:
        result.SetSpacing([float(v) for v in image.spacing])
        result.SetOrigin([float(v) for v in image.origin])
        result.SetDirection([float(v) for v in np.asarray(image.direction, dtype=float).reshape(9)])
    return result


def mitk_images(path):
    """The images MITK reads from a DICOM folder or file: it splits a folder into its separate images."""
    mitk = load_mitk()
    try:
        loaded = mitk.IOUtil.load(str(path))
    except Exception as error:  # MITK raises its own exception types
        raise HashError(f"MITK could not read the DICOM data ({first_line(error)})") from error
    return [mitk_to_sitk(image) for image in loaded]


def hash_images(images, hash_size=HASH_SIZE):
    """[(label, hash)] for several images; 2D and 4D images among them are left out with a note."""
    results, notes = [], []
    for number, image in enumerate(images, start=1):
        label = f"image {number} of {len(images)}" if len(images) > 1 else ""
        try:
            results.append((label, hash_image(image, hash_size)))
        except HashError as error:
            notes.append(f"{label or 'the image'} left out: {error}")
    if not results:
        raise HashError("; ".join(notes) or "no image found")
    for note in notes:
        print(f"  Note: {note}", file=sys.stderr)
    return results


def is_empty(hash_values):
    """True for an empty hash: all bits 0, e.g., of a blank image (all bits 1 cannot occur, as no more than half
    of the values lie above the median)."""
    return hash_values.min() == hash_values.max()


def drop_empty(results):
    """[(label, hash)] without empty hashes, which are left out with a note; HashError if none is left."""
    kept = [(label, value) for label, value in results if not is_empty(value)]
    if not kept:
        if len(results) == 1:
            raise HashError(f"this image has an {EMPTY_REASON}.")
        raise HashError(f"all {len(results)} images have an empty hash (all bits 0, e.g., blank images).")
    for label, value in results:
        if is_empty(value):
            print(f"  Note: {label} left out: {EMPTY_REASON}", file=sys.stderr)
    return kept


def check_single_volume(file_names):
    """Refuse a DICOM series that repeats slice positions (several volumes, e.g., a dynamic series)."""
    positions = []
    for file_name in file_names:
        header = dicom_header(file_name)
        if not header.HasMetaDataKey(TAG_POSITION):
            return
        try:
            positions.append(tuple(round(float(value), 2) for value in header.GetMetaData(TAG_POSITION).split("\\")))
        except ValueError:
            return
    if len(positions) != len(set(positions)):
        raise HashError("this DICOM series repeats slice positions, so it holds several volumes (e.g., a dynamic "
                        "series). Only 3D volumes are supported.")


def hash_dicom_series(file_names, hash_size=HASH_SIZE):
    """Hash one DICOM series, which must be a single 3D volume."""
    check_single_volume(file_names)
    try:
        image = sitk.ReadImage(file_names)
    except RuntimeError as error:
        raise HashError(f"could not read the DICOM series ({first_line(error)})") from error
    return hash_image(image, hash_size)


def is_dicom_file(file_path: Path):
    """True if GDCM reads the file as DICOM (by its content, not its name)."""
    reader = sitk.ImageFileReader()
    reader.SetFileName(str(file_path))
    reader.SetImageIO("GDCMImageIO")
    try:
        reader.ReadImageInformation()
        return True
    except RuntimeError:
        return False


def series_of_file(file_path: Path):
    """All files of the DICOM series a .dcm file belongs to (in its folder)."""
    try:
        series_id = dicom_header(str(file_path)).GetMetaData("0020|000e").strip()
    except RuntimeError:
        return None
    files = sitk.ImageSeriesReader.GetGDCMSeriesFileNames(str(file_path.parent), series_id)
    return list(files) if len(files) > 1 else None


def dicom_series_ids(folder):
    sitk.ProcessObject.SetGlobalWarningDisplay(False)  # ITK warns for every folder without DICOM files
    try:
        return sitk.ImageSeriesReader.GetGDCMSeriesIDs(str(folder))
    finally:
        sitk.ProcessObject.SetGlobalWarningDisplay(True)


def hash_input(input_path: Path, hash_size=HASH_SIZE):
    """[(label, hash)] for an image file, a .dcm file or a DICOM folder (MITK can find several images in it)."""
    if input_path.is_dir():
        series_ids = dicom_series_ids(input_path)
        if not series_ids:
            raise HashError(f"{input_path} contains no DICOM series directly. To hash all images below it, add --batch.")
        if load_mitk():
            return hash_images(mitk_images(input_path), hash_size)
        if len(series_ids) > 1:
            print(f"Warning: {input_path} holds {len(series_ids)} DICOM series, only the first is hashed "
                  "(use --batch for all).", file=sys.stderr)
        files = sitk.ImageSeriesReader.GetGDCMSeriesFileNames(str(input_path), series_ids[0])
        return [("", hash_dicom_series(list(files), hash_size))]
    if input_path.name.lower().endswith(IMAGE_SUFFIXES):
        return [("", hash_image_file(input_path, hash_size))]
    if input_path.suffix.lower() in (".dcm", ""):
        if load_mitk() and is_dicom_file(input_path):
            return hash_images(mitk_images(input_path), hash_size)
        files = series_of_file(input_path)
        if files:
            print(f"Hashing the whole DICOM series of {input_path.name} ({len(files)} files).", file=sys.stderr)
            return [("", hash_dicom_series(files, hash_size))]
        if is_dicom_file(input_path):  # a single file, e.g., a multi-frame DICOM volume
            return [("", hash_image(read_image(input_path), hash_size))]
    raise HashError(f"{input_path.name} is not a supported format (NIfTI, NRRD, or DICOM).")


def hash_array_to_string(hash_array):
    return "".join(str(int(bit)) for bit in hash_array.tolist())


def default_output_path(input_path: Path, batch: bool = False) -> Path:
    if batch:
        return input_path.resolve().parent / f"{input_path.resolve().name}_hashes_{HASH_BIT_LENGTH}.csv"
    if input_path.is_dir():
        return input_path.resolve().parent / f"{input_path.name}_hash_{HASH_BIT_LENGTH}.txt"
    name = input_path.name
    for suffix in IMAGE_SUFFIXES + (".dcm",):
        if name.lower().endswith(suffix):
            name = name[: -len(suffix)]
            break
    return input_path.resolve().with_name(f"{name}_hash_{HASH_BIT_LENGTH}.txt")


def write_output(output_path: Path, write, explicit: bool) -> Path:
    """Write with write(handle); if the default place is not writable, use the current folder."""
    try:
        with output_path.open("w", newline="", encoding="utf-8") as handle:
            write(handle)
        return output_path
    except OSError as error:
        if explicit:
            raise HashError(f"cannot write {output_path} ({error.strerror})") from error
        fallback = Path.cwd() / output_path.name
        print(f"Cannot write next to the input ({error.strerror}), writing to {fallback}.", file=sys.stderr)
        try:
            with fallback.open("w", newline="", encoding="utf-8") as handle:
                write(handle)
        except OSError as second:
            raise HashError(f"cannot write {fallback} ({second.strerror}), choose a place with --output") from second
        return fallback


def find_batch_items(root: Path):
    """(name, hasher) for every image file and DICOM series below root; hasher() returns [(label, hash)]."""
    for directory, subdirectories, file_names in os.walk(root):
        subdirectories.sort()
        directory_path = Path(directory)
        relative_directory = directory_path.relative_to(root).as_posix()
        for file_name in sorted(file_names):
            if file_name.lower().endswith(IMAGE_SUFFIXES):
                file_path = directory_path / file_name
                yield file_path.relative_to(root).as_posix(), lambda path=file_path: [("", hash_image_file(path))]
        series_ids = dicom_series_ids(directory)
        name = relative_directory if relative_directory != "." else root.name
        if series_ids and load_mitk():
            yield name, lambda folder=directory: hash_images(mitk_images(folder))
            continue
        for number, series_id in enumerate(series_ids, start=1):
            series_files = list(sitk.ImageSeriesReader.GetGDCMSeriesFileNames(directory, series_id))
            label = f"{name} (series {number})" if len(series_ids) > 1 else name
            yield label, lambda files=series_files: [("", hash_dicom_series(files))]


def run_batch(root: Path, output_path: Path, explicit_output: bool = True) -> int:
    """Hash every image below root into a CSV file (image, hash_version, hash). Returns the number of failures."""
    items = list(find_batch_items(root))
    if not items:
        raise HashError(f"no image files or DICOM series found in {root}")
    rows, failures = [], 0
    for number, (name, hasher) in enumerate(items, start=1):
        try:
            results = drop_empty(hasher())
        except HashError as error:
            failures += 1
            print(f"[{number}/{len(items)}] {name}: skipped, {error}", file=sys.stderr)
            continue
        for label, value in results:
            rows.append((f"{name} ({label})" if label else name, HASH_VERSION, hash_array_to_string(value)))
        print(f"[{number}/{len(items)}] {name}" + (f" ({len(results)} images)" if len(results) > 1 else ""))
    if not rows:
        raise HashError("no hash could be generated (see the messages above)")

    def write(handle):
        writer = csv.writer(handle)
        writer.writerow(["image", "hash_version", "hash"])
        writer.writerows(rows)

    written = write_output(output_path, write, explicit_output)
    print(f"\n{len(rows)} hashes from {len(items) - failures} of {len(items)} inputs, written to {written}")
    if failures:
        print(f"{failures} skipped (see the messages above).")
    print("Next: upload this file on the website (Duplicate Check).")
    return failures


def parse_args():
    parser = argparse.ArgumentParser(description="Turn 3D medical images into hashes for the MIC-DCT Duplicate "
                                     "Check. The images stay on your computer.")
    parser.add_argument("input_path", help="an image file (.nii, .nii.gz, .nrrd), a DICOM folder or .dcm file, "
                        "or with --batch a folder")
    parser.add_argument("--batch", action="store_true", help="hash every image in the folder and its subfolders")
    parser.add_argument("--no-mitk", action="store_true", help="read DICOM with SimpleITK even if MITK is installed")
    parser.add_argument("--output", help="where to write the result (default: next to the input)")
    return parser.parse_args()


def main():
    global USE_MITK
    args = parse_args()
    USE_MITK = not args.no_mitk
    input_path = Path(args.input_path)
    if not input_path.exists():
        sys.exit(f"Error: {input_path} does not exist.")
    output_path = Path(args.output) if args.output else default_output_path(input_path, args.batch)
    try:
        if args.batch:
            if not input_path.is_dir():
                sys.exit("Error: --batch needs a folder.")
            sys.exit(1 if run_batch(input_path, output_path, explicit_output=bool(args.output)) else 0)
        results = drop_empty(hash_input(input_path))
        lines = [f"# hash_version={HASH_VERSION}"]
        for label, value in results:
            if label:
                lines.append(f"# {label}")
            lines.append(hash_array_to_string(value))
        written = write_output(output_path, lambda handle: handle.write("\n".join(lines) + "\n"), bool(args.output))
    except HashError as error:
        sys.exit(f"Error: {error}")
    what = f"{len(results)} hashes (one per image)" if len(results) > 1 else "Hash"
    print(f"{what} of {input_path} written to {written}")
    print("Next: upload this file on the website (Duplicate Check).")


if __name__ == "__main__":
    main()
