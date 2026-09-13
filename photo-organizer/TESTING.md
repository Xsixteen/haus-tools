# Photo Organizer - Testing Guide

## Overview

This project uses **pytest** as the testing framework with comprehensive unit tests covering all major functionality.

## Setup

Install testing dependencies:

```bash
pip3 install -r requirements-dev.txt
```

## Running Tests

### Run all tests:
```bash
pytest test_main.py -v
```

### Run tests with coverage report:
```bash
pytest test_main.py --cov=main --cov-report=term-missing
```

### Run specific test class:
```bash
pytest test_main.py::TestMoveFilesToBins -v
```

### Run specific test:
```bash
pytest test_main.py::TestMoveFilesToBins::test_move_files_verification_failure -v
```

## Test Coverage

Current coverage: **64%** of main.py

The test suite covers:
- ✅ Checksum calculation and validation
- ✅ Year bin calculations
- ✅ Duplicate file detection
- ✅ File scanning and binning by date
- ✅ Dry run report generation
- ✅ **Dry run handling of input directory duplicates**
- ✅ Move operations with verification
- ✅ **Verification failure scenarios**
- ✅ Duplicate file skipping (output directory)
- ✅ Duplicate file skipping (input directories)
- ✅ Filename conflict handling
- ✅ Full workflow integration tests

Uncovered areas (intentionally):
- User input/interaction functions
- Main CLI loop
- Banner display
- Interactive prompts

## Test Structure

### Test Classes

1. **TestCalculateChecksum**: MD5 checksum calculation
2. **TestGetYearBin**: Date binning logic (5-year bins)
3. **TestFindDuplicates**: Duplicate detection across directories
4. **TestWriteDuplicatesReport**: Duplicate report generation
5. **TestScanAndBinFiles**: File scanning and organization
6. **TestScanOutputDirectory**: Output directory scanning
7. **TestMoveFilesToBins**: File moving with verification
   - Successful moves
   - Duplicate detection and skipping
   - **Checksum verification failures**
   - **Checksum calculation failures**
   - Filename conflict resolution
8. **TestWriteDryrunReport**: Dry run report generation
   - Basic report generation
   - **Handling duplicates within input directories**
9. **TestWriteMoveReport**: Move report with failures
10. **TestIntegrationScenarios**: Complete workflow tests

## Key Test Cases

### Verification Failure Tests

#### 1. Checksum Mismatch (Corruption Detection)
```python
test_move_files_verification_failure()
```
- Simulates file corruption during copy
- Verifies destination checksum doesn't match source
- Ensures corrupted file is deleted from destination
- Confirms source file remains untouched
- Records failure in report

#### 2. Checksum Calculation Failure
```python
test_move_files_checksum_calculation_failure()
```
- Simulates inability to calculate destination checksum
- Ensures partial copy is cleaned up
- Confirms source file remains in place
- Records failure reason

### Move Operation Tests

#### 3. Successful Move with Verification
```python
test_move_files_successful()
```
- Copies file to destination
- Verifies checksum matches
- Deletes source only after verification
- Updates checksum tracking

#### 4. Duplicate Detection
```python
test_move_files_skip_duplicates()
```
- Detects files already in output directory
- Skips moving duplicates
- Leaves original files in place

#### 5. Dry Run Input Duplicate Handling
```python
test_write_dryrun_report_handles_input_duplicates()
```
- **Critical fix**: Ensures dry run simulates the same duplicate detection as actual move
- When input directories contain duplicate files (same checksum), only first instance is marked for move
- Subsequent duplicates are correctly marked as "skipped" in dry run report
- Prevents discrepancy where dry run says "will move N files" but actual move only moves M files (where M < N)

## Fixtures

- **temp_dir**: Creates temporary directory for test isolation
- **input_dir**: Creates input directory with test files
- **output_dir**: Creates output directory for move operations

## Helper Functions

- `create_test_file()`: Creates file with specific content
- `create_test_file_with_date()`: Creates file with specific timestamp

## Running Tests in CI/CD

For automated testing pipelines:

```bash
# Install dependencies
pip3 install -r requirements-dev.txt

# Run tests with XML output for CI
pytest test_main.py --junitxml=test-results.xml --cov=main --cov-report=xml

# Exit with proper code
exit $?
```

## Adding New Tests

1. Create test class in test_main.py
2. Use appropriate fixtures (temp_dir, input_dir, output_dir)
3. Test both success and failure cases
4. Include edge cases (empty dirs, missing files, etc.)
5. Mock external dependencies when needed
6. Verify cleanup happens correctly

## Mocking

Tests use `pytest-mock` for mocking:

```python
def test_example(mocker):
    mocker.patch('main.calculate_checksum', return_value='mock_checksum')
    # Test code here
```
