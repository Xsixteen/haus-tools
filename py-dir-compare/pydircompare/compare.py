"""
pydircompare.compare - Compare two directories and report missing files.

Migrated from the original pydircompare.py script to use argparse for
proper CLI usage as an installable tool.
"""

import argparse
import os
import time


def get_all_file_names(directory):
    """Collect all filenames (basenames only) from a directory tree."""
    file_names = set()
    for root, _, files in os.walk(directory):
        for file in files:
            file_names.add(file)
    return file_names


def compare_directories(dir1, dir2, direction="both"):
    """Compare two directories and print files missing from one or both."""
    start_time = time.time()  # Start timer

    files1 = get_all_file_names(dir1)
    files2 = get_all_file_names(dir2)

    if direction in ("both", "1"):
        missing_in_dir2 = files1 - files2
        print(f"\nFile names in {dir1} but not in {dir2}:")
        for file in sorted(missing_in_dir2):
            print(f"  {file}")
        if not missing_in_dir2:
            print("  None")
        print(f"\n# of missing files: {len(missing_in_dir2)}.")

    if direction in ("both", "2"):
        missing_in_dir1 = files2 - files1
        print(f"\nFile names in {dir2} but not in {dir1}:")
        for file in sorted(missing_in_dir1):
            print(f"  {file}")
        if not missing_in_dir1:
            print("  None")
        print(f"\n# of missing files: {len(missing_in_dir1)}.")

    end_time = time.time()  # End timer
    duration_ms = (end_time - start_time) * 1000
    print(f"\nComparison completed in {duration_ms:.2f} ms.")


def main():
    parser = argparse.ArgumentParser(
        prog="pydircompare",
        description="Compare two directories and report files missing from one or both.",
    )
    parser.add_argument("dir1", help="Path to the first directory")
    parser.add_argument("dir2", help="Path to the second directory")
    parser.add_argument(
        "--direction",
        choices=["1", "2", "both"],
        default="both",
        help=(
            "Comparison direction: "
            "'1' = files in dir1 missing from dir2, "
            "'2' = files in dir2 missing from dir1, "
            "'both' = both directions (default: both)"
        ),
    )

    args = parser.parse_args()

    if not os.path.isdir(args.dir1):
        parser.error(f"Directory does not exist: {args.dir1}")
    if not os.path.isdir(args.dir2):
        parser.error(f"Directory does not exist: {args.dir2}")

    compare_directories(args.dir1, args.dir2, args.direction)


if __name__ == "__main__":
    main()
