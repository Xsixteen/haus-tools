#!/usr/bin/env python3
"""
Photo Organizer - A tool to manage and organize photos
"""

import os
import hashlib
from pathlib import Path
from datetime import datetime
import time


def print_banner():
    """Display the application banner"""
    banner = """
╔═══════════════════════════════════════════════════════════╗
║                                                           ║
║              PHOTO ORGANIZER                              ║
║              ───────────────                              ║
║       Organize and manage your photo collection          ║
║                                                           ║
╚═══════════════════════════════════════════════════════════╝
    """
    print(banner)


def format_elapsed_time(elapsed_seconds):
    """
    Format elapsed time in hours, minutes, and seconds.

    Args:
        elapsed_seconds: Total elapsed time in seconds

    Returns:
        Formatted string (e.g., "2 hours, 3 minutes, 45 seconds")
    """
    hours = int(elapsed_seconds // 3600)
    minutes = int((elapsed_seconds % 3600) // 60)
    seconds = int(elapsed_seconds % 60)

    parts = []
    if hours > 0:
        parts.append(f"{hours} hour{'s' if hours != 1 else ''}")
    if minutes > 0:
        parts.append(f"{minutes} minute{'s' if minutes != 1 else ''}")
    if seconds > 0 or not parts:  # Always show seconds if no other parts
        parts.append(f"{seconds} second{'s' if seconds != 1 else ''}")

    return ", ".join(parts)


def get_input_directories():
    """
    Prompt user to specify input directories.
    Returns a list of valid directory paths.
    """
    directories = []
    print("\nSpecify input directories (one per line)")
    print("Press Enter on an empty line when done:")

    while True:
        dir_path = input("Directory path: ").strip()

        if not dir_path:
            if directories:
                break
            else:
                print("Please specify at least one directory.")
                continue

        if os.path.isdir(dir_path):
            directories.append(dir_path)
            print(f"  ✓ Added: {dir_path}")
        else:
            print(f"  ✗ Invalid directory: {dir_path}")

    return directories


def get_operation_mode():
    """
    Ask user to select operation mode.
    Returns 'duplicates', 'move', or 'dryrun'
    """
    print("\n" + "="*60)
    print("Select operation mode:")
    print("  1. Find duplicates (output to duplicates.txt)")
    print("  2. Move files to a new directory")
    print("  3. Dry run - Organize by date bins (report only)")
    print("="*60)

    while True:
        choice = input("Enter your choice (1, 2, or 3): ").strip()

        if choice == "1":
            return "duplicates"
        elif choice == "2":
            return "move"
        elif choice == "3":
            return "dryrun"
        else:
            print("Invalid choice. Please enter 1, 2, or 3.")


def calculate_checksum(filepath):
    """
    Calculate MD5 checksum for a file.

    Args:
        filepath: Path to the file

    Returns:
        MD5 checksum as hexadecimal string
    """
    md5_hash = hashlib.md5()

    try:
        with open(filepath, 'rb') as f:
            # Read file in chunks to handle large files
            for chunk in iter(lambda: f.read(4096), b''):
                md5_hash.update(chunk)
        return md5_hash.hexdigest()
    except Exception as e:
        print(f"Error reading {filepath}: {e}")
        return None


def find_duplicates(directories):
    """
    Find duplicate files by checksum across all directories.

    Args:
        directories: List of directory paths to scan

    Returns:
        Dictionary mapping checksums to lists of file paths
    """
    checksum_map = {}
    file_count = 0

    print("\nScanning files and calculating checksums...")

    for directory in directories:
        print(f"\nProcessing directory: {directory}")

        for root, dirs, files in os.walk(directory):
            for filename in files:
                filepath = os.path.join(root, filename)

                # Skip if not a file
                if not os.path.isfile(filepath):
                    continue

                file_count += 1
                if file_count % 100 == 0:
                    print(f"  Processed {file_count} files...")

                checksum = calculate_checksum(filepath)

                if checksum:
                    if checksum not in checksum_map:
                        checksum_map[checksum] = []
                    checksum_map[checksum].append(filepath)

    print(f"\nTotal files processed: {file_count}")
    return checksum_map


def write_duplicates_report(checksum_map, output_file="duplicates.txt"):
    """
    Write duplicate files to output file.

    Args:
        checksum_map: Dictionary mapping checksums to file paths
        output_file: Output filename (default: duplicates.txt)
    """
    duplicates_found = False
    duplicate_count = 0

    with open(output_file, 'w') as f:
        f.write("PHOTO ORGANIZER - DUPLICATE FILES REPORT\n")
        f.write("="*70 + "\n\n")

        for checksum, filepaths in checksum_map.items():
            if len(filepaths) > 1:
                duplicates_found = True
                duplicate_count += len(filepaths) - 1

                f.write(f"Checksum: {checksum}\n")
                f.write(f"Duplicate count: {len(filepaths)}\n")
                f.write("Files:\n")

                for filepath in filepaths:
                    f.write(f"  - {filepath}\n")

                f.write("\n" + "-"*70 + "\n\n")

        if not duplicates_found:
            f.write("No duplicates found.\n")

    return duplicates_found, duplicate_count


def get_output_directory():
    """
    Prompt user to specify output directory.
    Returns a valid directory path.
    """
    print("\nSpecify output directory:")

    while True:
        dir_path = input("Output directory path: ").strip()

        if not dir_path:
            print("Please specify an output directory.")
            continue

        if os.path.isdir(dir_path):
            print(f"  ✓ Output directory: {dir_path}")
            return dir_path
        else:
            print(f"  ✗ Invalid directory: {dir_path}")


def get_file_creation_date(filepath):
    """
    Get file creation date (or earliest metadata date).

    Args:
        filepath: Path to the file

    Returns:
        datetime object or None if unable to determine
    """
    try:
        # Try to get creation time (works on macOS and Windows)
        stat_info = os.stat(filepath)

        # On macOS, st_birthtime is creation time
        if hasattr(stat_info, 'st_birthtime'):
            creation_time = stat_info.st_birthtime
        else:
            # Fall back to modification time on other systems
            creation_time = stat_info.st_mtime

        return datetime.fromtimestamp(creation_time)
    except Exception as e:
        print(f"Error getting creation date for {filepath}: {e}")
        return None


def get_year_bin(year):
    """
    Determine which 5-year bin a year falls into.
    Bins start at 2005 and increment by 5.

    Args:
        year: Integer year

    Returns:
        Tuple of (start_year, end_year) for the bin
    """
    if year < 2005:
        return (None, 2004)  # Before 2005

    # Calculate which 5-year bin this falls into
    years_since_2005 = year - 2005
    bin_number = years_since_2005 // 5
    start_year = 2005 + (bin_number * 5)
    end_year = start_year + 4

    return (start_year, end_year)


def scan_and_bin_files(input_directories):
    """
    Scan input directories and organize files into year bins.

    Args:
        input_directories: List of directories to scan

    Returns:
        Dictionary mapping bin tuples to lists of (filepath, checksum, date) tuples
    """
    bins = {}
    file_count = 0

    print("\nScanning files and organizing by date...")

    for directory in input_directories:
        print(f"\nProcessing directory: {directory}")

        for root, dirs, files in os.walk(directory):
            for filename in files:
                filepath = os.path.join(root, filename)

                # Skip if not a file
                if not os.path.isfile(filepath):
                    continue

                file_count += 1
                if file_count % 100 == 0:
                    print(f"  Processed {file_count} files...")

                # Get creation date
                creation_date = get_file_creation_date(filepath)
                if not creation_date:
                    continue

                # Get checksum
                checksum = calculate_checksum(filepath)
                if not checksum:
                    continue

                # Determine bin
                year = creation_date.year
                bin_tuple = get_year_bin(year)

                # Add to bin
                if bin_tuple not in bins:
                    bins[bin_tuple] = []
                bins[bin_tuple].append((filepath, checksum, creation_date))

    print(f"\nTotal files processed: {file_count}")
    return bins


def scan_output_directory(output_directory):
    """
    Scan output directory and build checksum map of existing files.

    Args:
        output_directory: Directory to scan

    Returns:
        Dictionary mapping checksums to file paths
    """
    checksum_map = {}
    file_count = 0

    if not os.path.exists(output_directory):
        return checksum_map

    print(f"\nScanning output directory for existing files: {output_directory}")

    for root, dirs, files in os.walk(output_directory):
        for filename in files:
            filepath = os.path.join(root, filename)

            if not os.path.isfile(filepath):
                continue

            file_count += 1
            if file_count % 100 == 0:
                print(f"  Scanned {file_count} files...")

            checksum = calculate_checksum(filepath)
            if checksum:
                checksum_map[checksum] = filepath

    print(f"Found {file_count} existing files in output directory")
    return checksum_map


def write_dryrun_markdown_report(bins, output_checksums, output_file="dryrun.md"):
    """
    Write dry run report in markdown format.

    Args:
        bins: Dictionary mapping bin tuples to lists of file info
        output_checksums: Dictionary mapping checksums to existing output files
        output_file: Output filename (default: dryrun.md)
    """
    with open(output_file, 'w') as f:
        f.write("# Photo Organizer - Dry Run Report\n\n")
        f.write(f"*Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*\n\n")
        f.write("---\n\n")

        # Sort bins by start year
        sorted_bins = sorted(bins.items(), key=lambda x: x[0][0] if x[0][0] else 0)

        total_files_to_move = 0
        total_duplicates = 0

        for bin_tuple, files in sorted_bins:
            # Format bin name
            if bin_tuple[0] is None:
                bin_name = f"Before 2005"
            else:
                bin_name = f"{bin_tuple[0]}-{bin_tuple[1]}"

            f.write(f"## {bin_name}\n\n")

            # Separate duplicates from files to move
            duplicates = []
            files_to_move = []

            for filepath, checksum, date in files:
                if checksum in output_checksums:
                    duplicates.append((filepath, checksum, date, output_checksums[checksum]))
                else:
                    files_to_move.append((filepath, checksum, date))

            # Write summary
            f.write(f"**Total files:** {len(files)}  \n")
            f.write(f"**Files to move:** {len(files_to_move)}  \n")
            f.write(f"**Duplicates (skipped):** {len(duplicates)}  \n\n")

            total_files_to_move += len(files_to_move)
            total_duplicates += len(duplicates)

            # Write sample files (up to 10)
            if files_to_move:
                f.write("### Sample Files to Move\n\n")
                for filepath, checksum, date in files_to_move[:10]:
                    f.write(f"- `{filepath}`  \n")
                    f.write(f"  *Created: {date.strftime('%Y-%m-%d %H:%M:%S')}*\n\n")

                if len(files_to_move) > 10:
                    f.write(f"*... and {len(files_to_move) - 10} more files*\n\n")

            # Write duplicates
            if duplicates:
                f.write("### Duplicate Files (Already in Output)\n\n")
                for filepath, checksum, date, existing_path in duplicates:
                    f.write(f"- `{filepath}`  \n")
                    f.write(f"  *Duplicate of: `{existing_path}`*  \n")
                    f.write(f"  *Checksum: `{checksum}`*\n\n")

            f.write("---\n\n")

        # Write summary
        f.write("## Summary\n\n")
        f.write(f"**Total files to move:** {total_files_to_move}  \n")
        f.write(f"**Total duplicates (skipped):** {total_duplicates}  \n")
        f.write(f"**Total bins:** {len(sorted_bins)}  \n")

    return total_files_to_move, total_duplicates


def main():
    """Main application entry point"""
    print_banner()

    # Get input directories
    directories = get_input_directories()
    print(f"\nWill scan {len(directories)} director{'y' if len(directories) == 1 else 'ies'}")

    # Get operation mode
    mode = get_operation_mode()

    if mode == "duplicates":
        print("\n" + "="*60)
        print("DUPLICATE DETECTION MODE")
        print("="*60)

        # Start timing
        start_time = time.time()

        # Find duplicates
        checksum_map = find_duplicates(directories)

        # Write report
        output_file = "duplicates.txt"
        duplicates_found, duplicate_count = write_duplicates_report(checksum_map, output_file)

        # End timing
        end_time = time.time()
        elapsed_time = end_time - start_time

        print("\n" + "="*60)
        if duplicates_found:
            print(f"✓ Found {duplicate_count} duplicate file(s)")
            print(f"✓ Report written to: {output_file}")
        else:
            print("✓ No duplicates found")
            print(f"✓ Report written to: {output_file}")
        print(f"✓ Process completed in: {format_elapsed_time(elapsed_time)}")
        print("="*60)

    elif mode == "move":
        print("\n" + "="*60)
        print("MOVE MODE")
        print("="*60)
        print("Move functionality coming soon...")
        print("="*60)

    elif mode == "dryrun":
        print("\n" + "="*60)
        print("DRY RUN MODE - ORGANIZE BY DATE BINS")
        print("="*60)

        # Get output directory
        output_directory = get_output_directory()

        # Start timing
        start_time = time.time()

        # Scan and bin files from input directories
        bins = scan_and_bin_files(directories)

        # Scan output directory for existing files
        output_checksums = scan_output_directory(output_directory)

        # Generate markdown report
        output_file = "dryrun.md"
        total_files_to_move, total_duplicates = write_dryrun_markdown_report(bins, output_checksums, output_file)

        # End timing
        end_time = time.time()
        elapsed_time = end_time - start_time

        print("\n" + "="*60)
        print(f"✓ Dry run complete")
        print(f"✓ Total files to move: {total_files_to_move}")
        print(f"✓ Total duplicates (skipped): {total_duplicates}")
        print(f"✓ Report written to: {output_file}")
        print(f"✓ Process completed in: {format_elapsed_time(elapsed_time)}")
        print("="*60)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nOperation cancelled by user.")
    except Exception as e:
        print(f"\nError: {e}")
