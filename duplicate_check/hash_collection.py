#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright 2026 German Cancer Research Center (DKFZ) and contributors.
# SPDX-License-Identifier: Apache-2.0
"""
Hash every 3D image of a collection of datasets, with the hash of generate_hash.py.

The collection is a folder with one subfolder per dataset. Every NIfTI or NRRD file and every DICOM series
anywhere below a dataset folder is one image:

    collection/
        dataset_a/   (any subfolders) image.nii.gz, scan.nrrd, a DICOM series folder, ...
        dataset_b/   ...

    uv run duplicate_check/hash_collection.py collection/                  -> hashes.csv (+ hashes_failures.csv)
    uv run duplicate_check/hash_collection.py collection/ --workers 8 --output my_hashes.csv

Images that cannot be hashed (2D or 4D images, unreadable files) and images with an empty hash (all bits 0,
e.g., a blank image) are listed in the failures file with the reason. Each worker holds one image in memory,
about 40 bytes per voxel while hashing: lower --workers if large images run out of memory. If a worker is stopped
(e.g., by the system when memory runs out), the images it was working on are hashed again at the end, one at a time.
"""
import argparse
import csv
import os
import sys
import time
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path

import SimpleITK as sitk

import generate_hash as gen

STOPPED_REASON = "the worker hashing this image was stopped, also when hashing it alone (probably out of memory)"


def find_images(dataset_dir: Path, use_mitk: bool):
    """(kind, what, name) for every image file and DICOM series below a dataset folder; name is the path below it."""
    for directory, subdirectories, file_names in os.walk(dataset_dir):
        subdirectories.sort()
        directory = Path(directory)
        relative = directory.relative_to(dataset_dir).as_posix()
        for file_name in sorted(file_names):
            if file_name.lower().endswith(gen.IMAGE_SUFFIXES):
                path = directory / file_name
                yield "file", str(path), path.relative_to(dataset_dir).as_posix()
        sitk.ProcessObject.SetGlobalWarningDisplay(False)  # ITK warns for every folder without DICOM files
        try:
            series_ids = sitk.ImageSeriesReader.GetGDCMSeriesIDs(str(directory))
        finally:
            sitk.ProcessObject.SetGlobalWarningDisplay(True)
        name = relative if relative != "." else dataset_dir.name
        if series_ids and use_mitk:
            yield "mitk", str(directory), name
            continue
        for number, series_id in enumerate(series_ids, start=1):
            files = list(sitk.ImageSeriesReader.GetGDCMSeriesFileNames(str(directory), series_id))
            yield "dicom", files, f"{name} (series {number})" if len(series_ids) > 1 else name


def init_worker(use_mitk: bool):
    gen.USE_MITK = use_mitk


def hash_item(dataset: str, kind: str, what, name: str):
    """[(image name, hash string)] and an error message (or None) for one image file or DICOM series."""
    try:
        if kind == "file":
            results = [("", gen.hash_image_file(what))]
        elif kind == "dicom":
            results = [("", gen.hash_dicom_series(what))]
        else:
            results = gen.hash_images(gen.mitk_images(what))
    except gen.HashError as error:
        return dataset, [], [(name, str(error))]
    except Exception as error:  # an unexpected reader error should not stop the whole collection
        return dataset, [], [(name, f"{type(error).__name__}: {gen.first_line(error)}")]
    hashes, failures = [], []
    for label, value in results:
        image = f"{name} ({label})" if label else name
        if gen.is_empty(value):
            failures.append((image, gen.EMPTY_REASON))
        else:
            hashes.append((image, gen.hash_array_to_string(value)))
    return dataset, hashes, failures


def hash_all(items, workers: int, use_mitk: bool, report):
    """Hash the items with a pool of workers and pass each result to report(); returns the items whose worker was
    stopped. A stopped worker breaks the whole pool, so only as many items as there are workers are given out at a
    time: the ones in progress are returned, and the rest continue in a new pool."""
    todo, stopped = list(reversed(items)), []
    while todo:
        running = {}
        with ProcessPoolExecutor(workers, initializer=init_worker, initargs=(use_mitk,)) as pool:
            try:
                while todo or running:
                    while todo and len(running) < workers:
                        future = pool.submit(hash_item, *todo[-1])
                        running[future] = todo.pop()
                    done, _ = wait(running, return_when=FIRST_COMPLETED)
                    for future in done:
                        if not isinstance(future.exception(), BrokenProcessPool):
                            report(future.result())  # hash_item catches the errors of an image
                            del running[future]
                    if any(future in running for future in done):
                        raise BrokenProcessPool  # a worker was stopped: the futures of the pool all fail with it
            except BrokenProcessPool:
                stopped += running.values()
                images = f"{len(running)} images were" if len(running) > 1 else "1 image was"
                print(f"  A worker was stopped (probably out of memory) while {images} in progress.", flush=True)
    return stopped


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("collection", type=Path, help="folder with one subfolder per dataset")
    parser.add_argument("--output", type=Path, default=Path("hashes.csv"), help="CSV file to write (default: hashes.csv)")
    parser.add_argument("--workers", type=int, default=min(4, os.cpu_count() or 1), help="images hashed in parallel")
    parser.add_argument("--no-mitk", action="store_true", help="read DICOM with SimpleITK even if mitk-python is installed")
    args = parser.parse_args()

    datasets = sorted(path for path in args.collection.iterdir() if path.is_dir()) if args.collection.is_dir() else []
    if not datasets:
        sys.exit(f"Error: {args.collection} has no dataset subfolders.")
    gen.USE_MITK = not args.no_mitk
    use_mitk = bool(gen.load_mitk())
    items = [(dataset.name, *item) for dataset in datasets for item in find_images(dataset, use_mitk)]
    print(f"{len(items):,} images in {len(datasets)} datasets, hashing with {args.workers} workers ...")

    hashes, failures, done = [], [], 0
    start = time.time()

    def report(result):
        nonlocal done
        dataset, found, failed = result
        hashes.extend((dataset, image, value) for image, value in found)
        failures.extend((dataset, image, reason) for image, reason in failed)
        done += 1
        if done % 100 == 0 or done == len(items):
            print(f"  {done:,}/{len(items):,} done, {len(failures):,} failed, {time.time() - start:.0f} s", flush=True)

    stopped = hash_all(items, args.workers, use_mitk, report)
    if stopped and args.workers > 1:
        print(f"Hashing again, one at a time, the {len(stopped)} images that were in progress when a worker was "
              "stopped ...", flush=True)
        stopped = [item for item in stopped if hash_all([item], 1, use_mitk, report)]
    failures += [(dataset, name, STOPPED_REASON) for dataset, _, _, name in stopped]

    hashes.sort()
    with args.output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["dataset", "image", "hash_version", "hash"])
        writer.writerows((dataset, image, gen.HASH_VERSION, value) for dataset, image, value in hashes)
    print(f"{len(hashes):,} hashes written to {args.output}")
    if failures:
        failure_path = args.output.with_name(f"{args.output.stem}_failures.csv")
        with failure_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["dataset", "image", "reason"])
            writer.writerows(sorted(failures))
        print(f"{len(failures):,} images not hashed, listed in {failure_path}")
    print(f"Next: uv run {os.path.relpath(Path(__file__).with_name('find_pairs.py'))} {args.output}")


if __name__ == "__main__":
    main()
