#!/usr/bin/env python3
"""
Photo Organizer - A tool to manage and organize photos
"""

import os
import hashlib
import shutil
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
    print("  1. Find duplicates (output to duplicates.md)")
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
        Tuple of (checksum_map, file_count) where checksum_map is a dictionary
        mapping checksums to lists of file paths, and file_count is total files scanned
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
    return checksum_map, file_count


def write_duplicates_report(checksum_map, total_files_scanned, output_file="duplicates.md"):
    """
    Write duplicate files report in markdown format.

    Args:
        checksum_map: Dictionary mapping checksums to file paths
        total_files_scanned: Total number of files scanned
        output_file: Output filename (default: duplicates.md)

    Returns:
        Tuple of (duplicates_found, duplicate_count, unique_files_count)
    """
    duplicates_found = False
    duplicate_count = 0
    duplicate_groups = 0

    with open(output_file, 'w') as f:
        f.write("# Photo Organizer - Duplicate Files Report\n\n")
        f.write(f"*Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*\n\n")
        f.write("---\n\n")

        # Calculate summary statistics
        for checksum, filepaths in checksum_map.items():
            if len(filepaths) > 1:
                duplicates_found = True
                duplicate_count += len(filepaths) - 1
                duplicate_groups += 1

        unique_files_count = len(checksum_map)
        total_duplicate_files = sum(len(paths) for paths in checksum_map.values() if len(paths) > 1)

        # Write summary section
        f.write("## Summary\n\n")
        f.write(f"**Total files scanned:** {total_files_scanned}  \n")
        f.write(f"**Unique files:** {unique_files_count}  \n")
        f.write(f"**Duplicate groups:** {duplicate_groups}  \n")
        f.write(f"**Total duplicate files:** {duplicate_count}  \n")
        f.write(f"**Space wasted by duplicates:** ~{duplicate_count} file(s)  \n\n")

        if not duplicates_found:
            f.write("✓ **No duplicates found!**\n\n")
        else:
            f.write(f"⚠️ **Found {duplicate_count} duplicate file(s) across {duplicate_groups} group(s)**\n\n")

        f.write("---\n\n")

        # Write detailed duplicate information
        if duplicates_found:
            f.write("## Duplicate Details\n\n")

            # Sort by number of duplicates (most duplicates first)
            sorted_checksums = sorted(
                [(checksum, paths) for checksum, paths in checksum_map.items() if len(paths) > 1],
                key=lambda x: len(x[1]),
                reverse=True
            )

            for checksum, filepaths in sorted_checksums:
                f.write(f"### Duplicate Group ({len(filepaths)} files)\n\n")
                f.write(f"**Checksum:** `{checksum}`  \n")
                f.write(f"**Files sharing this checksum:** {len(filepaths)}  \n")
                f.write(f"**Duplicate count:** {len(filepaths) - 1}  \n\n")

                f.write("**Files:**\n\n")
                for filepath in filepaths:
                    f.write(f"- `{filepath}`\n")

                f.write("\n---\n\n")

    return duplicates_found, duplicate_count, unique_files_count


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
        Tuple of (bins, file_count) where bins is a dictionary mapping bin tuples
        to lists of (filepath, checksum, date) tuples, and file_count is total files scanned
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
    return bins, file_count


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


def move_files_to_bins(bins, output_checksums, output_directory):
    """
    Move files to their appropriate bins in the output directory.
    Skips duplicate files (files already in output directory based on checksum).
    Uses copy-verify-delete approach for data integrity.

    Args:
        bins: Dictionary mapping bin tuples to lists of (filepath, checksum, date) tuples
        output_checksums: Dictionary mapping checksums to existing output files
        output_directory: Base output directory for organized files

    Returns:
        Dictionary with bin_tuple as keys and dict of moved/skipped/failed files as values
    """
    print("\nMoving files to output directory...")
    print("Using copy-verify-delete for integrity protection...")

    move_results = {}
    total_moved = 0
    total_skipped = 0
    total_failed = 0

    # Sort bins by start year
    sorted_bins = sorted(bins.items(), key=lambda x: x[0][0] if x[0][0] else 0)

    for bin_tuple, files in sorted_bins:
        # Format bin name for directory
        if bin_tuple[0] is None:
            bin_name = "Before-2005"
        else:
            bin_name = f"{bin_tuple[0]}-{bin_tuple[1]}"

        # Create bin directory if it doesn't exist
        bin_directory = os.path.join(output_directory, bin_name)
        os.makedirs(bin_directory, exist_ok=True)

        print(f"\nProcessing bin: {bin_name}")

        moved_files = []
        skipped_files = []
        failed_files = []

        for filepath, checksum, date in files:
            if checksum in output_checksums:
                # Skip duplicate
                skipped_files.append((filepath, checksum, date, output_checksums[checksum]))
                total_skipped += 1
            else:
                # Move file with verification
                filename = os.path.basename(filepath)
                destination = os.path.join(bin_directory, filename)

                # Handle filename conflicts
                counter = 1
                base_name, extension = os.path.splitext(filename)
                while os.path.exists(destination):
                    new_filename = f"{base_name}_{counter}{extension}"
                    destination = os.path.join(bin_directory, new_filename)
                    counter += 1

                try:
                    # Step 1: Copy file (preserving metadata)
                    shutil.copy2(filepath, destination)

                    # Step 2: Verify integrity by recalculating checksum
                    dest_checksum = calculate_checksum(destination)

                    if dest_checksum is None:
                        # Failed to calculate checksum of destination
                        print(f"  ✗ Failed to verify {filename}: could not calculate checksum")
                        os.remove(destination)  # Clean up partial copy
                        failed_files.append((filepath, checksum, date, "checksum_calculation_failed"))
                        total_failed += 1
                    elif dest_checksum != checksum:
                        # Checksum mismatch - corruption detected!
                        print(f"  ✗ Verification failed for {filename}: checksum mismatch")
                        os.remove(destination)  # Clean up corrupted copy
                        failed_files.append((filepath, checksum, date, "checksum_mismatch"))
                        total_failed += 1
                    else:
                        # Step 3: Verification passed - safe to delete source
                        os.remove(filepath)
                        moved_files.append((filepath, destination, checksum, date))
                        total_moved += 1

                        # Update output_checksums to track newly moved files
                        output_checksums[checksum] = destination

                        if total_moved % 10 == 0:
                            print(f"  Moved {total_moved} files...")

                except Exception as e:
                    print(f"  ✗ Error moving {filepath}: {e}")
                    # Clean up destination if it exists
                    if os.path.exists(destination):
                        try:
                            os.remove(destination)
                        except:
                            pass
                    failed_files.append((filepath, checksum, date, str(e)))
                    total_failed += 1

        move_results[bin_tuple] = {
            'moved': moved_files,
            'skipped': skipped_files,
            'failed': failed_files
        }

    print(f"\n✓ Total files moved: {total_moved}")
    print(f"✓ Total duplicates skipped: {total_skipped}")
    if total_failed > 0:
        print(f"✗ Total verification failures: {total_failed}")

    return move_results


def write_dryrun_markdown_report(bins, output_checksums, total_files_scanned, output_file="dryrun.md"):
    """
    Write dry run report in markdown format.

    Args:
        bins: Dictionary mapping bin tuples to lists of file info
        output_checksums: Dictionary mapping checksums to existing output files
        total_files_scanned: Total number of files scanned from input directories
        output_file: Output filename (default: dryrun.md)

    Returns:
        Tuple of (total_files_to_move, total_duplicates, is_verified)
    """
    # Create a copy to simulate tracking files as they would be moved
    simulated_checksums = output_checksums.copy()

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
                if checksum in simulated_checksums:
                    duplicates.append((filepath, checksum, date, simulated_checksums[checksum]))
                else:
                    files_to_move.append((filepath, checksum, date))
                    # Simulate tracking this file as "moved" for subsequent duplicates
                    simulated_checksums[checksum] = filepath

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

        # Verify counts
        files_in_bins = total_files_to_move + total_duplicates
        is_verified = (files_in_bins == total_files_scanned)
        verification_symbol = "✓" if is_verified else "✗"
        verification_status = "VERIFIED" if is_verified else "FAILED"

        # Write summary
        f.write("## Summary\n\n")
        f.write(f"**Total files scanned:** {total_files_scanned}  \n")
        f.write(f"**Files to move:** {total_files_to_move}  \n")
        f.write(f"**Duplicates (skipped):** {total_duplicates}  \n")
        f.write(f"**Total bins:** {len(sorted_bins)}  \n\n")

        # Write verification section
        f.write("### Verification\n\n")
        f.write(f"**Files to move + Duplicates = Files scanned**  \n")
        f.write(f"{total_files_to_move} + {total_duplicates} = {files_in_bins}  \n\n")
        f.write(f"**Status:** {verification_symbol} {verification_status}  \n\n")

        if not is_verified:
            f.write(f"*Warning: Count mismatch detected. Expected {total_files_scanned} but got {files_in_bins}.*  \n")

    return total_files_to_move, total_duplicates, is_verified


def write_move_report(move_results, total_files_scanned, output_directory, output_file="movereport.md"):
    """
    Write move operation report in markdown format.

    Args:
        move_results: Dictionary with bin_tuple keys and dict of moved/skipped/failed files
        total_files_scanned: Total number of files scanned from input directories
        output_directory: Base output directory where files were moved
        output_file: Output filename (default: movereport.md)

    Returns:
        Tuple of (total_moved, total_skipped, total_failed, is_verified)
    """
    with open(output_file, 'w') as f:
        f.write("# Photo Organizer - Move Report\n\n")
        f.write(f"*Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*\n\n")
        f.write(f"**Output Directory:** `{output_directory}`\n\n")
        f.write("---\n\n")

        # Sort bins by start year
        sorted_bins = sorted(move_results.items(), key=lambda x: x[0][0] if x[0][0] else 0)

        total_moved = 0
        total_skipped = 0
        total_failed = 0

        for bin_tuple, results in sorted_bins:
            moved_files = results['moved']
            skipped_files = results['skipped']
            failed_files = results.get('failed', [])

            # Format bin name
            if bin_tuple[0] is None:
                bin_name = f"Before 2005"
            else:
                bin_name = f"{bin_tuple[0]}-{bin_tuple[1]}"

            f.write(f"## {bin_name}\n\n")

            # Write summary
            f.write(f"**Total files:** {len(moved_files) + len(skipped_files) + len(failed_files)}  \n")
            f.write(f"**Files moved:** {len(moved_files)}  \n")
            f.write(f"**Duplicates (skipped):** {len(skipped_files)}  \n")
            if failed_files:
                f.write(f"**Verification failures:** {len(failed_files)}  \n")
            f.write("\n")

            total_moved += len(moved_files)
            total_skipped += len(skipped_files)
            total_failed += len(failed_files)

            # Write moved files (up to 20)
            if moved_files:
                f.write("### Moved Files\n\n")
                for source, destination, checksum, date in moved_files[:20]:
                    f.write(f"- `{os.path.basename(destination)}`  \n")
                    f.write(f"  *From: `{source}`*  \n")
                    f.write(f"  *To: `{destination}`*  \n")
                    f.write(f"  *Created: {date.strftime('%Y-%m-%d %H:%M:%S')}*\n\n")

                if len(moved_files) > 20:
                    f.write(f"*... and {len(moved_files) - 20} more files*\n\n")

            # Write skipped duplicates
            if skipped_files:
                f.write("### Duplicate Files (Skipped)\n\n")
                for source, checksum, date, existing_path in skipped_files:
                    f.write(f"- `{source}`  \n")
                    if existing_path:
                        f.write(f"  *Already exists at: `{existing_path}`*  \n")
                    f.write(f"  *Checksum: `{checksum}`*\n\n")

            # Write verification failures
            if failed_files:
                f.write("### Verification Failures\n\n")
                f.write("**WARNING:** These files could not be moved due to verification failures. ")
                f.write("The source files remain in their original location.\n\n")
                for source, checksum, date, reason in failed_files:
                    f.write(f"- `{source}`  \n")
                    f.write(f"  *Reason: {reason}*  \n")
                    f.write(f"  *Checksum: `{checksum}`*\n\n")

            f.write("---\n\n")

        # Verify counts
        total_processed = total_moved + total_skipped + total_failed
        is_verified = (total_processed == total_files_scanned)
        verification_symbol = "✓" if is_verified else "✗"
        verification_status = "VERIFIED" if is_verified else "FAILED"

        # Write summary
        f.write("## Summary\n\n")
        f.write(f"**Total files scanned:** {total_files_scanned}  \n")
        f.write(f"**Files moved:** {total_moved}  \n")
        f.write(f"**Duplicates (skipped):** {total_skipped}  \n")
        if total_failed > 0:
            f.write(f"**Verification failures:** {total_failed}  \n")
        f.write(f"**Total bins:** {len(sorted_bins)}  \n\n")

        # Write verification section
        f.write("### Verification\n\n")
        if total_failed > 0:
            f.write(f"**Files moved + Duplicates + Failures = Files scanned**  \n")
            f.write(f"{total_moved} + {total_skipped} + {total_failed} = {total_processed}  \n\n")
        else:
            f.write(f"**Files moved + Duplicates = Files scanned**  \n")
            f.write(f"{total_moved} + {total_skipped} = {total_processed}  \n\n")
        f.write(f"**Status:** {verification_symbol} {verification_status}  \n\n")

        if not is_verified:
            f.write(f"*Warning: Count mismatch detected. Expected {total_files_scanned} but got {total_processed}.*  \n")

        if total_failed > 0:
            f.write(f"\n**ATTENTION:** {total_failed} file(s) failed verification and were not moved. ")
            f.write(f"Please check the verification failures section above for details.\n")

    return total_moved, total_skipped, total_failed, is_verified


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
        checksum_map, total_files_scanned = find_duplicates(directories)

        # Write report
        output_file = "duplicates.md"
        duplicates_found, duplicate_count, unique_files = write_duplicates_report(
            checksum_map, total_files_scanned, output_file
        )

        # End timing
        end_time = time.time()
        elapsed_time = end_time - start_time

        print("\n" + "="*60)
        print(f"✓ Total files scanned: {total_files_scanned}")
        print(f"✓ Unique files: {unique_files}")
        if duplicates_found:
            print(f"✓ Found {duplicate_count} duplicate file(s)")
            print(f"✓ Report written to: {output_file}")
        else:
            print(f"✓ No duplicates found")
            print(f"✓ Report written to: {output_file}")
        print(f"✓ Process completed in: {format_elapsed_time(elapsed_time)}")
        print("="*60)

    elif mode == "move":
        print("\n" + "="*60)
        print("MOVE MODE - ORGANIZE BY DATE BINS")
        print("="*60)

        # Get output directory
        output_directory = get_output_directory()

        # Confirm operation
        print("\n" + "="*60)
        print("WARNING: This will move files from source to destination.")
        print("Duplicate files (already in output) will be skipped.")
        print("="*60)
        confirm = input("Do you want to proceed? (yes/no): ").strip().lower()

        if confirm != "yes":
            print("Operation cancelled.")
            return

        # Start timing
        start_time = time.time()

        # Scan and bin files from input directories
        bins, total_files_scanned = scan_and_bin_files(directories)

        # Scan output directory for existing files
        output_checksums = scan_output_directory(output_directory)

        # Move files
        move_results = move_files_to_bins(bins, output_checksums, output_directory)

        # Generate markdown report
        output_file = "movereport.md"
        total_moved, total_skipped, total_failed, is_verified = write_move_report(
            move_results, total_files_scanned, output_directory, output_file
        )

        # End timing
        end_time = time.time()
        elapsed_time = end_time - start_time

        # Display results
        print("\n" + "="*60)
        print(f"✓ Move operation complete")
        print(f"✓ Total files scanned: {total_files_scanned}")
        print(f"✓ Files moved: {total_moved}")
        print(f"✓ Duplicates (skipped): {total_skipped}")
        if total_failed > 0:
            print(f"✗ Verification failures: {total_failed}")

        # Verification status
        verification_symbol = "✓" if is_verified else "✗"
        verification_color = "32" if is_verified else "31"  # Green or Red
        print(f"{verification_symbol} Verification: \033[{verification_color}m{'PASSED' if is_verified else 'FAILED'}\033[0m")
        if total_failed > 0:
            print(f"  ({total_moved} + {total_skipped} + {total_failed} = {total_moved + total_skipped + total_failed})")
        else:
            print(f"  ({total_moved} + {total_skipped} = {total_moved + total_skipped})")

        print(f"✓ Report written to: {output_file}")
        print(f"✓ Process completed in: {format_elapsed_time(elapsed_time)}")

        if total_failed > 0:
            print(f"\n⚠  WARNING: {total_failed} file(s) failed verification and remain in original location.")
            print(f"⚠  Check {output_file} for details.")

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
        bins, total_files_scanned = scan_and_bin_files(directories)

        # Scan output directory for existing files
        output_checksums = scan_output_directory(output_directory)

        # Generate markdown report
        output_file = "dryrun.md"
        total_files_to_move, total_duplicates, is_verified = write_dryrun_markdown_report(
            bins, output_checksums, total_files_scanned, output_file
        )

        # End timing
        end_time = time.time()
        elapsed_time = end_time - start_time

        # Display results
        print("\n" + "="*60)
        print(f"✓ Dry run complete")
        print(f"✓ Total files scanned: {total_files_scanned}")
        print(f"✓ Files to move: {total_files_to_move}")
        print(f"✓ Duplicates (skipped): {total_duplicates}")

        # Verification status
        verification_symbol = "✓" if is_verified else "✗"
        verification_color = "32" if is_verified else "31"  # Green or Red
        print(f"{verification_symbol} Verification: \033[{verification_color}m{'PASSED' if is_verified else 'FAILED'}\033[0m")
        print(f"  ({total_files_to_move} + {total_duplicates} = {total_files_to_move + total_duplicates})")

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
