import os
import time

def get_all_file_names(directory):
    file_names = set()
    for root, _, files in os.walk(directory):
        for file in files:
            file_names.add(file)
    return file_names

def compare_directories(dir1, dir2, direction="both"):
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

if __name__ == "__main__":
    dir1 = input("Enter path to first directory: ").strip()
    dir2 = input("Enter path to second directory: ").strip()

    if not (os.path.isdir(dir1) and os.path.isdir(dir2)):
        print("One or both directories do not exist.")
        exit()

    print("\nCompare direction options:")
    print("  1 - Compare files in dir1 that are missing in dir2")
    print("  2 - Compare files in dir2 that are missing in dir1")
    print("  both - Compare both directions")
    direction = input("Choose comparison direction (1, 2, or both): ").strip().lower()

    if direction not in ("1", "2", "both"):
        print("Invalid choice. Please enter '1', '2', or 'both'.")
    else:
        compare_directories(dir1, dir2, direction)
