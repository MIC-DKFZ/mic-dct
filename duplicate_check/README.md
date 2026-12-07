# Duplicate Check

Find duplicate images across 3D medical imaging datasets, without sharing your data.

Hash your images on your own computer and check them against the public datasets on the
[MIC-DCT website](https://mic-dct.dkfz.de/duplicate-check), or find the duplicates within your own collection of
datasets.

**Your images never leave your computer.** Only their hashes are compared.

## What you can do

- **Check your data before training or evaluating:** are your test images part of public datasets?
- **Check a dataset before you publish it:** are your images already out there?
- **Combine datasets safely:** find the overlaps within your own collection, before they bias your results.

## Installation

We recommend [uv](https://docs.astral.sh/uv/), which sets up Python and all packages by itself:

```bash
git clone https://github.com/MIC-DKFZ/mic-dct.git
cd mic-dct
uv sync
```

Then run the scripts with `uv run` from the repository root, as in the examples below. Alternatively, with pip in a
virtual environment (Python 3.12):

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install .
```

and run the scripts with `python` instead of `uv run`.

## Check your images against public datasets

```bash
uv run duplicate_check/generate_hash.py image.nii.gz            # one image      -> image_hash_4096.txt
uv run duplicate_check/generate_hash.py --batch my_dataset/     # a whole folder -> my_dataset_hashes_4096.csv
```

Upload the file in the [Duplicate Check](https://mic-dct.dkfz.de/duplicate-check).

## Find duplicates within your own collection

Two scripts: the first hashes every image of your collection, the second compares all hashes and lists the
duplicates.

**1. Put each dataset in its own folder.** Every NIfTI or NRRD file and every DICOM series anywhere below a dataset
folder is one image, and the folder name is the dataset's name in the results.

```
collection/
    dataset_a/      any subfolders with NIfTI or NRRD files and DICOM series
    dataset_b/
    ...
```

**2. Hash all images.**

```bash
uv run duplicate_check/hash_collection.py collection/ --workers 8     # -> hashes.csv
```

The images are hashed in parallel, one per worker. Each worker holds one image and needs about 40 bytes per voxel
(about 5 GB for a 512 x 512 x 500 CT), so choose `--workers` to fit your memory. If the system stops a worker
because the memory runs out, the images in progress are hashed again at the end, one at a time. As a rough guide,
one image takes 1 to 2 seconds per worker. Images that cannot be hashed are listed with the reason in
`hashes_failures.csv`: 2D or 4D images, unreadable files, and images with an empty hash (all bits 0, e.g., a blank
image, which would match every other empty hash).

**3. Find the pairs.**

```bash
uv run duplicate_check/find_pairs.py hashes.csv     # -> pairs.csv and dataset_pairs.csv
```

Every hash is compared with every other hash of another dataset, and all pairs up to a distance of 100 are kept
(`--max-distance` to change it, `--within-datasets` to also compare images within one dataset).

Already hashed your datasets with `generate_hash.py --batch`? Then pass these files instead, one file per dataset
(the dataset is named after the file): `find_pairs.py a_hashes_4096.csv b_hashes_4096.csv`. Note that one
`--batch` file is always one dataset, also when its folder has subfolders: to split subfolders into datasets, use
`hash_collection.py`. With a single dataset, the duplicates within it are searched. The search is
exact, so no pair within the distance is missed. It uses all CPU cores (`--threads`), and the hashes need only 512
bytes per image in memory. As a rough guide, close to a million images take well under an hour on 20 cores.

**4. Read the results.** Start with `dataset_pairs.csv`, which shows which datasets share images:

| dataset_a | dataset_b | image_pairs | images_a | images_b | identical_pairs | min_distance |
|---|---|---:|---:|---:|---:|---:|
| liver_ct | abdomen_ct | 14 | 14 | 14 | 11 | 0 |

Here, 14 images of `liver_ct` have a duplicate in `abdomen_ct`, and 11 of these 14 image pairs have identical hashes.
`images_a` and `images_b` count the images of each dataset that are in at least one pair; one image can be in several
pairs. `pairs.csv` lists every single pair:

| dataset_a | image_a | dataset_b | image_b | distance |
|---|---|---|---|---:|
| liver_ct | case_017.nii.gz | abdomen_ct | train/img_042.nii.gz | 0 |

How to read a distance:

| Distance | Meaning |
|---|---|
| 0 | Identical hashes: almost always the same image, also after conversion to another file format. |
| 1 to 100 | Likely a duplicate, e.g., a re-saved or lightly processed copy. The smaller the distance, the more likely. |
| above 100 | Usually different images. Some duplicates still lie here, mostly just above 100: other reconstructions or contrast phases of the same scan, or more strongly processed copies. |

The distance of a copy depends on the image and on how it was processed. Inspect the images of a pair to confirm a
duplicate.

## How it works

Every 3D image is turned into a 4096-bit hash:

1. Crop the image to the box around all voxels that differ from its most frequent value (the background).
2. Resize the box to 16 x 16 x 16 voxels.
3. Each voxel gives one bit: 1 if it is brighter than the median, otherwise 0.

The distance of two hashes is the number of bits in which they differ. 0 means identical hashes, which usually
means the same image. Small distances also catch copies that were re-saved, converted, or padded. The website
reports pairs up to 100.

Each hash file records the hash version it was made with, and only hashes of the same version can be compared. If
you have hashes of an older version, generate them again with the current scripts.

**Supported:** 3D NIfTI (`.nii`, `.nii.gz`), NRRD (`.nrrd`), and DICOM series. 2D and 4D images, and images
with an empty hash (all bits 0, e.g., a blank image, which would match every other empty hash), are skipped with a
note. DICOM is read with [MITK](https://www.mitk.org) (mitk-python), which splits a folder into its separate images.
It is installed for Windows (x86-64), macOS, and Linux (x86-64, glibc 2.35 or newer). On other systems, DICOM is
read with SimpleITK, which gives the same hash for most series.

**Limits:**

- The hash finds copies, not the same scan after strong processing: registration, skull stripping, intensity
  normalization, or strong resampling change the hash beyond the limit.
- Images that are blank except for a few voxels are cropped to a tiny box, and such images can match each other.

## Citation, license, and contact

See the [main README](../README.md#paper). The Duplicate Check is licensed under [Apache-2.0](../LICENSE).
