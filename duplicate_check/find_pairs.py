#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright 2026 German Cancer Research Center (DKFZ) and contributors.
# SPDX-License-Identifier: Apache-2.0
"""
Find duplicate images between datasets: every pair of hashes within a Hamming distance, by an exact search
with FAISS (no approximation, so no pair is missed).

    uv run duplicate_check/find_pairs.py hashes.csv                  -> pairs.csv, dataset_pairs.csv
    uv run duplicate_check/find_pairs.py a_hashes_4096.csv b_hashes_4096.csv
    uv run duplicate_check/find_pairs.py hashes.csv --max-distance 50 --within-datasets

Input: the CSV of hash_collection.py (with a dataset column), or one CSV per dataset from
generate_hash.py --batch (the dataset is named after the file). With only one dataset, the pairs within it are
searched.

The distance is the number of bits (of 4096) in which two hashes differ. 0 means identical hashes. The default
limit of 100 is the one the website uses; larger distances find more processed copies but also more unrelated
images.

Outputs:
    pairs.csv          dataset_a, image_a, dataset_b, image_b, distance (one row per image pair)
    dataset_pairs.csv  dataset_a, dataset_b, image_pairs, images_a, images_b, identical_pairs, min_distance
"""
import argparse
import csv
import os
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

from generate_hash import HASH_BIT_LENGTH as BIT_LENGTH, HASH_VERSION


def dataset_name(path: Path) -> str:
    """The dataset of a generate_hash.py --batch file: its file name without _hashes_<bits>.csv."""
    return path.name.removesuffix(".csv").removesuffix(f"_hashes_{BIT_LENGTH}")


def read_hashes(paths: list[Path]):
    """Datasets, image names and the packed hashes (one row of 512 bytes per image) of one or more CSV files."""
    datasets, images, bits = [], [], []
    for path in paths:
        with path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            columns = set(reader.fieldnames or [])
            if not {"image", "hash_version", "hash"} <= columns:
                sys.exit(f"Error: {path} is not a hash file (expected the columns image, hash_version and hash, from "
                         "hash_collection.py or generate_hash.py --batch).")
            for row in reader:
                dataset = row["dataset"] if "dataset" in columns else dataset_name(path)
                if row["hash_version"] != str(HASH_VERSION) or len(row["hash"]) != BIT_LENGTH:
                    sys.exit(f"Error: {dataset}/{row['image']} in {path} is not a {BIT_LENGTH}-bit hash of version "
                             f"{HASH_VERSION}.")
                datasets.append(dataset)
                images.append(row["image"])
                bits.append(np.frombuffer(row["hash"].encode("ascii"), dtype=np.uint8) - ord("0"))
    if not bits:
        sys.exit("Error: no hashes found.")
    return datasets, images, np.packbits(np.stack(bits), axis=1)


def find_pairs(hashes: np.ndarray, groups: np.ndarray, max_distance: int, within: bool, chunk: int = 10_000):
    """All pairs (a < b) within max_distance bits; of different groups unless within is set."""
    import faiss

    index = faiss.IndexBinaryFlat(BIT_LENGTH)
    index.add(hashes)
    found_a, found_b, found_d = [], [], []
    start_time = time.time()
    for start in range(0, len(hashes), chunk):
        end = min(start + chunk, len(hashes))
        limits, distances, neighbours = index.range_search(hashes[start:end], max_distance + 1)  # radius is exclusive
        query = np.repeat(np.arange(start, end), np.diff(limits).astype(np.int64))
        keep = neighbours > query
        if not within:
            keep &= groups[neighbours] != groups[query]
        found_a.append(query[keep])
        found_b.append(neighbours[keep])
        found_d.append(distances[keep])
        print(f"  {end:,}/{len(hashes):,} searched, {sum(map(len, found_a)):,} pairs, {time.time() - start_time:.0f} s",
              flush=True)
    return np.concatenate(found_a), np.concatenate(found_b), np.concatenate(found_d).astype(int)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("hashes", type=Path, nargs="+",
                        help="CSV file from hash_collection.py, or one CSV per dataset from generate_hash.py --batch")
    parser.add_argument("--max-distance", type=int, default=100, help="largest distance of a pair (default: 100)")
    parser.add_argument("--within-datasets", action="store_true", help="also pairs within one dataset")
    parser.add_argument("--output", type=Path, default=Path("pairs.csv"), help="pairs file (default: pairs.csv); "
                        "the summary per dataset pair goes next to it, named dataset_<output name>")
    parser.add_argument("--threads", type=int, default=os.cpu_count() or 1)
    args = parser.parse_args()

    import faiss

    faiss.omp_set_num_threads(args.threads)
    datasets, images, hashes = read_hashes(args.hashes)
    names, groups = np.unique(datasets, return_inverse=True)
    within = args.within_datasets or len(names) == 1
    if len(names) == 1 and not args.within_datasets:
        print(f"Only one dataset ({names[0]}): searching the duplicates within it.")
    print(f"{len(images):,} hashes from {len(names)} datasets, searching pairs within {args.max_distance} bits ...")
    a, b, distance = find_pairs(hashes, groups, args.max_distance, within)
    # Each pair in the order of (dataset, image), so dataset_a <= dataset_b whatever the order of the input.
    rank = np.empty(len(images), dtype=np.int64)
    rank[sorted(range(len(images)), key=lambda i: (datasets[i], images[i]))] = np.arange(len(images))
    swap = rank[a] > rank[b]
    a, b = np.where(swap, b, a), np.where(swap, a, b)
    order = np.lexsort((rank[b], rank[a], distance))

    with args.output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["dataset_a", "image_a", "dataset_b", "image_b", "distance"])
        for i in order:
            writer.writerow([datasets[a[i]], images[a[i]], datasets[b[i]], images[b[i]], distance[i]])

    summary = defaultdict(lambda: {"pairs": 0, "a": set(), "b": set(), "identical": 0, "min": BIT_LENGTH})
    for i, j, d in zip(a, b, distance):
        entry = summary[(datasets[i], datasets[j])]
        entry["pairs"] += 1
        entry["a"].add(i)
        entry["b"].add(j)
        entry["identical"] += int(d == 0)
        entry["min"] = min(entry["min"], int(d))
    summary_path = args.output.with_name(f"dataset_{args.output.name}")
    with summary_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["dataset_a", "dataset_b", "image_pairs", "images_a", "images_b", "identical_pairs", "min_distance"])
        for (da, db), e in sorted(summary.items(), key=lambda item: -item[1]["pairs"]):
            writer.writerow([da, db, e["pairs"], len(e["a"]), len(e["b"]), e["identical"], e["min"]])

    print(f"{len(a):,} image pairs written to {args.output}, {len(summary):,} dataset pairs to {summary_path}")


if __name__ == "__main__":
    main()
