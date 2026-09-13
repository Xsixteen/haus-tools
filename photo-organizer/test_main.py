#!/usr/bin/env python3
"""
Unit tests for Photo Organizer
"""

import pytest
import os
import tempfile
import shutil
from datetime import datetime
from pathlib import Path
from unittest.mock import patch, MagicMock

# Import functions from main
from main import (
    calculate_checksum,
    find_duplicates,
    get_year_bin,
    scan_and_bin_files,
    scan_output_directory,
    move_files_to_bins,
    write_dryrun_markdown_report,
    write_move_report,
    write_duplicates_report
)


@pytest.fixture
def temp_dir():
    """Create a temporary directory for testing"""
    temp_path = tempfile.mkdtemp()
    yield temp_path
    # Cleanup
    if os.path.exists(temp_path):
        shutil.rmtree(temp_path)


@pytest.fixture
def input_dir(temp_dir):
    """Create an input directory with test files"""
    input_path = os.path.join(temp_dir, "input")
    os.makedirs(input_path)
    return input_path


@pytest.fixture
def output_dir(temp_dir):
    """Create an output directory"""
    output_path = os.path.join(temp_dir, "output")
    os.makedirs(output_path)
    return output_path


def create_test_file(directory, filename, content):
    """Helper to create a test file with specific content"""
    filepath = os.path.join(directory, filename)
    with open(filepath, 'w') as f:
        f.write(content)
    return filepath


def create_test_file_with_date(directory, filename, content, timestamp):
    """Helper to create a test file with specific content and timestamp"""
    filepath = create_test_file(directory, filename, content)
    # Set file modification time
    os.utime(filepath, (timestamp, timestamp))
    return filepath


class TestCalculateChecksum:
    """Tests for checksum calculation"""

    def test_calculate_checksum_valid_file(self, input_dir):
        """Test checksum calculation for a valid file"""
        filepath = create_test_file(input_dir, "test.txt", "test content")
        checksum = calculate_checksum(filepath)

        assert checksum is not None
        assert len(checksum) == 32  # MD5 produces 32 hex characters
        assert isinstance(checksum, str)

    def test_calculate_checksum_same_content(self, input_dir):
        """Test that identical content produces identical checksums"""
        file1 = create_test_file(input_dir, "file1.txt", "identical content")
        file2 = create_test_file(input_dir, "file2.txt", "identical content")

        checksum1 = calculate_checksum(file1)
        checksum2 = calculate_checksum(file2)

        assert checksum1 == checksum2

    def test_calculate_checksum_different_content(self, input_dir):
        """Test that different content produces different checksums"""
        file1 = create_test_file(input_dir, "file1.txt", "content A")
        file2 = create_test_file(input_dir, "file2.txt", "content B")

        checksum1 = calculate_checksum(file1)
        checksum2 = calculate_checksum(file2)

        assert checksum1 != checksum2

    def test_calculate_checksum_nonexistent_file(self):
        """Test checksum calculation for nonexistent file"""
        checksum = calculate_checksum("/nonexistent/file.txt")
        assert checksum is None


class TestGetYearBin:
    """Tests for year bin calculation"""

    def test_year_bin_before_2005(self):
        """Test bin for years before 2005"""
        assert get_year_bin(2000) == (None, 2004)
        assert get_year_bin(1990) == (None, 2004)

    def test_year_bin_2005_2009(self):
        """Test bin for 2005-2009"""
        assert get_year_bin(2005) == (2005, 2009)
        assert get_year_bin(2007) == (2005, 2009)
        assert get_year_bin(2009) == (2005, 2009)

    def test_year_bin_2010_2014(self):
        """Test bin for 2010-2014"""
        assert get_year_bin(2010) == (2010, 2014)
        assert get_year_bin(2012) == (2010, 2014)
        assert get_year_bin(2014) == (2010, 2014)

    def test_year_bin_2015_2019(self):
        """Test bin for 2015-2019"""
        assert get_year_bin(2015) == (2015, 2019)
        assert get_year_bin(2019) == (2015, 2019)

    def test_year_bin_2020_2024(self):
        """Test bin for 2020-2024"""
        assert get_year_bin(2020) == (2020, 2024)
        assert get_year_bin(2024) == (2020, 2024)


class TestFindDuplicates:
    """Tests for duplicate detection"""

    def test_find_duplicates_no_duplicates(self, input_dir):
        """Test when there are no duplicate files"""
        create_test_file(input_dir, "file1.txt", "content 1")
        create_test_file(input_dir, "file2.txt", "content 2")
        create_test_file(input_dir, "file3.txt", "content 3")

        checksum_map, file_count = find_duplicates([input_dir])

        # All files should have unique checksums
        assert file_count == 3
        assert len(checksum_map) == 3
        for checksum, files in checksum_map.items():
            assert len(files) == 1

    def test_find_duplicates_with_duplicates(self, input_dir):
        """Test when there are duplicate files"""
        create_test_file(input_dir, "file1.txt", "duplicate content")
        create_test_file(input_dir, "file2.txt", "duplicate content")
        create_test_file(input_dir, "file3.txt", "unique content")

        checksum_map, file_count = find_duplicates([input_dir])

        # Should have 2 unique checksums, 3 total files
        assert file_count == 3
        assert len(checksum_map) == 2

        # Find the duplicate checksum
        duplicate_found = False
        for checksum, files in checksum_map.items():
            if len(files) == 2:
                duplicate_found = True
                assert "file1.txt" in files[0] or "file1.txt" in files[1]
                assert "file2.txt" in files[0] or "file2.txt" in files[1]

        assert duplicate_found

    def test_find_duplicates_multiple_directories(self, temp_dir):
        """Test duplicate detection across multiple directories"""
        dir1 = os.path.join(temp_dir, "dir1")
        dir2 = os.path.join(temp_dir, "dir2")
        os.makedirs(dir1)
        os.makedirs(dir2)

        create_test_file(dir1, "file1.txt", "shared content")
        create_test_file(dir2, "file2.txt", "shared content")

        checksum_map, file_count = find_duplicates([dir1, dir2])

        # Should find the duplicate across directories
        assert file_count == 2
        assert len(checksum_map) == 1
        for checksum, files in checksum_map.items():
            assert len(files) == 2


class TestWriteDuplicatesReport:
    """Tests for duplicate report writing"""

    def test_write_duplicates_report_with_duplicates(self, temp_dir):
        """Test report generation with duplicates"""
        checksum_map = {
            "abc123": ["/path/file1.txt", "/path/file2.txt"],
            "def456": ["/path/file3.txt"]
        }

        output_file = os.path.join(temp_dir, "duplicates.md")
        total_files_scanned = 3
        duplicates_found, duplicate_count, unique_files = write_duplicates_report(
            checksum_map, total_files_scanned, output_file
        )

        assert duplicates_found is True
        assert duplicate_count == 1  # One duplicate (2 files - 1)
        assert unique_files == 2  # 2 unique checksums
        assert os.path.exists(output_file)

        # Verify markdown report content
        with open(output_file, 'r') as f:
            content = f.read()
            assert "# Photo Organizer - Duplicate Files Report" in content
            assert "## Summary" in content
            assert "Total files scanned" in content
            assert "abc123" in content
            assert "file1.txt" in content
            assert "file2.txt" in content

    def test_write_duplicates_report_no_duplicates(self, temp_dir):
        """Test report generation without duplicates"""
        checksum_map = {
            "abc123": ["/path/file1.txt"],
            "def456": ["/path/file2.txt"]
        }

        output_file = os.path.join(temp_dir, "duplicates.md")
        total_files_scanned = 2
        duplicates_found, duplicate_count, unique_files = write_duplicates_report(
            checksum_map, total_files_scanned, output_file
        )

        assert duplicates_found is False
        assert duplicate_count == 0
        assert unique_files == 2
        assert os.path.exists(output_file)

        # Verify markdown report content
        with open(output_file, 'r') as f:
            content = f.read()
            assert "No duplicates found" in content


class TestScanAndBinFiles:
    """Tests for file scanning and binning"""

    def test_scan_and_bin_files(self, input_dir):
        """Test scanning and binning files by date"""
        # Create files with different timestamps
        timestamp_2015 = datetime(2015, 6, 15).timestamp()
        timestamp_2020 = datetime(2020, 3, 10).timestamp()

        create_test_file_with_date(input_dir, "file2015.txt", "content 1", timestamp_2015)
        create_test_file_with_date(input_dir, "file2020.txt", "content 2", timestamp_2020)

        bins, file_count = scan_and_bin_files([input_dir])

        assert file_count == 2
        assert len(bins) == 2  # Two different bins
        assert (2015, 2019) in bins
        assert (2020, 2024) in bins

    def test_scan_and_bin_files_empty_directory(self, input_dir):
        """Test scanning an empty directory"""
        bins, file_count = scan_and_bin_files([input_dir])

        assert file_count == 0
        assert len(bins) == 0


class TestScanOutputDirectory:
    """Tests for output directory scanning"""

    def test_scan_output_directory_with_files(self, output_dir):
        """Test scanning output directory with existing files"""
        file1 = create_test_file(output_dir, "existing1.txt", "content 1")
        file2 = create_test_file(output_dir, "existing2.txt", "content 2")

        checksum_map = scan_output_directory(output_dir)

        assert len(checksum_map) == 2
        assert all(isinstance(k, str) for k in checksum_map.keys())

    def test_scan_output_directory_empty(self, output_dir):
        """Test scanning empty output directory"""
        checksum_map = scan_output_directory(output_dir)
        assert len(checksum_map) == 0

    def test_scan_output_directory_nonexistent(self):
        """Test scanning nonexistent output directory"""
        checksum_map = scan_output_directory("/nonexistent/directory")
        assert len(checksum_map) == 0


class TestMoveFilesToBins:
    """Tests for file moving with verification"""

    def test_move_files_successful(self, input_dir, output_dir):
        """Test successful file move with verification"""
        # Create test files
        timestamp_2015 = datetime(2015, 6, 15).timestamp()
        file1 = create_test_file_with_date(input_dir, "photo.jpg", "photo content", timestamp_2015)

        # Scan and bin files
        bins, _ = scan_and_bin_files([input_dir])
        output_checksums = {}

        # Move files
        move_results = move_files_to_bins(bins, output_checksums, output_dir)

        # Verify results
        assert (2015, 2019) in move_results
        results = move_results[(2015, 2019)]

        assert len(results['moved']) == 1
        assert len(results['skipped']) == 0
        assert len(results['failed']) == 0

        # Verify file was actually moved
        assert not os.path.exists(file1)
        moved_file = results['moved'][0][1]  # destination path
        assert os.path.exists(moved_file)
        assert "2015-2019" in moved_file

    def test_move_files_skip_duplicates(self, input_dir, output_dir):
        """Test that duplicate files are skipped"""
        timestamp_2015 = datetime(2015, 6, 15).timestamp()
        file1 = create_test_file_with_date(input_dir, "photo.jpg", "duplicate content", timestamp_2015)

        # Pre-populate output with duplicate
        bin_dir = os.path.join(output_dir, "2015-2019")
        os.makedirs(bin_dir)
        existing_file = create_test_file(bin_dir, "existing.jpg", "duplicate content")

        # Scan files
        bins, _ = scan_and_bin_files([input_dir])
        output_checksums = scan_output_directory(output_dir)

        # Move files
        move_results = move_files_to_bins(bins, output_checksums, output_dir)

        # Verify duplicate was skipped
        results = move_results[(2015, 2019)]
        assert len(results['moved']) == 0
        assert len(results['skipped']) == 1
        assert len(results['failed']) == 0

        # Original file should still exist (not moved)
        assert os.path.exists(file1)

    def test_move_files_verification_failure(self, input_dir, output_dir, mocker):
        """Test that verification failure prevents file deletion"""
        timestamp_2015 = datetime(2015, 6, 15).timestamp()
        file1 = create_test_file_with_date(input_dir, "photo.jpg", "content", timestamp_2015)

        # Scan and bin files
        bins, _ = scan_and_bin_files([input_dir])
        output_checksums = {}

        # Mock calculate_checksum to return different checksums (simulate corruption)
        original_checksum = calculate_checksum(file1)
        call_count = [0]

        def mock_checksum(filepath):
            call_count[0] += 1
            if call_count[0] == 1:
                # First call during scanning
                return original_checksum
            else:
                # Second call during verification - return different checksum
                return "different_checksum_indicating_corruption"

        mocker.patch('main.calculate_checksum', side_effect=mock_checksum)

        # Re-scan with mocked checksum
        bins, _ = scan_and_bin_files([input_dir])

        # Move files (should fail verification)
        move_results = move_files_to_bins(bins, output_checksums, output_dir)

        # Verify failure was recorded
        results = move_results[(2015, 2019)]
        assert len(results['moved']) == 0
        assert len(results['failed']) == 1

        # Original file should still exist (not deleted)
        assert os.path.exists(file1)

        # Verify failure reason
        failed_file = results['failed'][0]
        assert "checksum_mismatch" in failed_file[3]

    def test_move_files_checksum_calculation_failure(self, input_dir, output_dir, mocker):
        """Test handling of checksum calculation failure during verification"""
        timestamp_2015 = datetime(2015, 6, 15).timestamp()
        file1 = create_test_file_with_date(input_dir, "photo.jpg", "content", timestamp_2015)

        # Scan and bin files normally
        bins, _ = scan_and_bin_files([input_dir])
        output_checksums = {}

        # Mock calculate_checksum to return None on verification (simulating read error)
        original_checksum = calculate_checksum(file1)
        call_count = [0]

        def mock_checksum(filepath):
            call_count[0] += 1
            if call_count[0] == 1:
                return original_checksum
            else:
                return None  # Simulate failure to calculate checksum

        mocker.patch('main.calculate_checksum', side_effect=mock_checksum)

        # Re-scan with mocked checksum
        bins, _ = scan_and_bin_files([input_dir])

        # Move files (should fail)
        move_results = move_files_to_bins(bins, output_checksums, output_dir)

        # Verify failure
        results = move_results[(2015, 2019)]
        assert len(results['moved']) == 0
        assert len(results['failed']) == 1
        assert "checksum_calculation_failed" in results['failed'][0][3]

        # Original file should still exist
        assert os.path.exists(file1)

    def test_move_files_handles_filename_conflicts(self, input_dir, output_dir):
        """Test that filename conflicts are handled"""
        timestamp_2015 = datetime(2015, 6, 15).timestamp()
        file1 = create_test_file_with_date(input_dir, "photo.jpg", "content 1", timestamp_2015)

        # Pre-populate output with same filename but different content
        bin_dir = os.path.join(output_dir, "2015-2019")
        os.makedirs(bin_dir)
        existing_file = create_test_file(bin_dir, "photo.jpg", "different content")

        # Scan files
        bins, _ = scan_and_bin_files([input_dir])
        output_checksums = scan_output_directory(output_dir)

        # Move files
        move_results = move_files_to_bins(bins, output_checksums, output_dir)

        # Verify file was moved with new name
        results = move_results[(2015, 2019)]
        assert len(results['moved']) == 1

        moved_file = results['moved'][0][1]
        assert "photo_1.jpg" in moved_file  # Should have counter appended


class TestWriteDryrunReport:
    """Tests for dry run report generation"""

    def test_write_dryrun_report(self, temp_dir):
        """Test dry run report generation"""
        bins = {
            (2015, 2019): [
                ("/path/file1.jpg", "checksum1", datetime(2015, 1, 1)),
                ("/path/file2.jpg", "checksum2", datetime(2016, 1, 1))
            ],
            (2020, 2024): [
                ("/path/file3.jpg", "checksum3", datetime(2020, 1, 1))
            ]
        }

        output_checksums = {"checksum2": "/output/existing.jpg"}
        total_files_scanned = 3
        output_file = os.path.join(temp_dir, "dryrun.md")

        total_to_move, total_duplicates, is_verified = write_dryrun_markdown_report(
            bins, output_checksums, total_files_scanned, output_file
        )

        assert total_to_move == 2
        assert total_duplicates == 1
        assert is_verified is True
        assert os.path.exists(output_file)

        # Verify report content
        with open(output_file, 'r') as f:
            content = f.read()
            assert "2015-2019" in content
            assert "2020-2024" in content
            assert "VERIFIED" in content

    def test_write_dryrun_report_handles_input_duplicates(self, temp_dir):
        """Test that dry run properly handles duplicates within input directories"""
        # Simulate 3 files with same checksum in input (duplicates within input)
        bins = {
            (2015, 2019): [
                ("/input/photo1.jpg", "duplicate_checksum", datetime(2015, 1, 1)),
                ("/input/photo2.jpg", "duplicate_checksum", datetime(2015, 2, 1)),
                ("/input/photo3.jpg", "duplicate_checksum", datetime(2015, 3, 1)),
                ("/input/unique.jpg", "unique_checksum", datetime(2015, 4, 1))
            ]
        }

        # Empty output directory (no existing files)
        output_checksums = {}
        total_files_scanned = 4
        output_file = os.path.join(temp_dir, "dryrun.md")

        total_to_move, total_duplicates, is_verified = write_dryrun_markdown_report(
            bins, output_checksums, total_files_scanned, output_file
        )

        # Should only report moving 2 files (first duplicate + unique)
        # The other 2 duplicates should be skipped
        assert total_to_move == 2  # First instance of duplicate + unique file
        assert total_duplicates == 2  # Second and third instance of duplicate
        assert is_verified is True
        assert os.path.exists(output_file)


class TestWriteMoveReport:
    """Tests for move report generation"""

    def test_write_move_report_with_failures(self, temp_dir):
        """Test move report with verification failures"""
        move_results = {
            (2015, 2019): {
                'moved': [
                    ("/src/file1.jpg", "/dst/file1.jpg", "checksum1", datetime(2015, 1, 1))
                ],
                'skipped': [
                    ("/src/file2.jpg", "checksum2", datetime(2016, 1, 1), "/existing/file2.jpg")
                ],
                'failed': [
                    ("/src/file3.jpg", "checksum3", datetime(2017, 1, 1), "checksum_mismatch")
                ]
            }
        }

        output_file = os.path.join(temp_dir, "movereport.md")
        total_moved, total_skipped, total_failed, is_verified = write_move_report(
            move_results, 3, "/output", output_file
        )

        assert total_moved == 1
        assert total_skipped == 1
        assert total_failed == 1
        assert is_verified is True
        assert os.path.exists(output_file)

        # Verify report content
        with open(output_file, 'r') as f:
            content = f.read()
            assert "Verification Failures" in content
            assert "checksum_mismatch" in content
            assert "ATTENTION" in content

    def test_write_move_report_success_only(self, temp_dir):
        """Test move report with only successful moves"""
        move_results = {
            (2015, 2019): {
                'moved': [
                    ("/src/file1.jpg", "/dst/file1.jpg", "checksum1", datetime(2015, 1, 1))
                ],
                'skipped': [],
                'failed': []
            }
        }

        output_file = os.path.join(temp_dir, "movereport.md")
        total_moved, total_skipped, total_failed, is_verified = write_move_report(
            move_results, 1, "/output", output_file
        )

        assert total_moved == 1
        assert total_skipped == 0
        assert total_failed == 0
        assert is_verified is True

        # Verify no failure section in report
        with open(output_file, 'r') as f:
            content = f.read()
            assert "Verification Failures" not in content
            assert "ATTENTION" not in content


class TestIntegrationScenarios:
    """Integration tests for complete workflows"""

    def test_full_move_workflow(self, temp_dir):
        """Test complete move workflow from scan to report"""
        # Setup
        input_dir = os.path.join(temp_dir, "input")
        output_dir = os.path.join(temp_dir, "output")
        os.makedirs(input_dir)
        os.makedirs(output_dir)

        # Create test files
        timestamp_2015 = datetime(2015, 6, 15).timestamp()
        timestamp_2020 = datetime(2020, 3, 10).timestamp()

        file1 = create_test_file_with_date(input_dir, "photo1.jpg", "content 1", timestamp_2015)
        file2 = create_test_file_with_date(input_dir, "photo2.jpg", "content 2", timestamp_2020)
        file3 = create_test_file_with_date(input_dir, "photo3.jpg", "content 1", timestamp_2015)  # Duplicate

        # Execute workflow
        bins, total_scanned = scan_and_bin_files([input_dir])
        output_checksums = scan_output_directory(output_dir)
        move_results = move_files_to_bins(bins, output_checksums, output_dir)

        report_file = os.path.join(temp_dir, "movereport.md")
        total_moved, total_skipped, total_failed, is_verified = write_move_report(
            move_results, total_scanned, output_dir, report_file
        )

        # Verify results
        assert total_scanned == 3
        assert total_moved == 2  # Two unique files moved
        assert total_skipped == 1  # One duplicate skipped
        assert total_failed == 0
        assert is_verified is True

        # Verify files: file2 should always be moved (unique),
        # and ONE of file1/file3 moved (they're duplicates of each other)
        assert not os.path.exists(file2)  # file2 is unique, should be moved

        # For file1 and file3 (duplicates), one should be moved and one skipped
        file1_exists = os.path.exists(file1)
        file3_exists = os.path.exists(file3)
        # Exactly one of them should still exist (the one that was skipped)
        assert file1_exists != file3_exists, "One duplicate should be moved, one should remain"

        # Verify bin directories were created
        assert os.path.exists(os.path.join(output_dir, "2015-2019"))
        assert os.path.exists(os.path.join(output_dir, "2020-2024"))
