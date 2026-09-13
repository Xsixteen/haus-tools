# py-dir-compare

Directory comparison and sync tools for the command line.

## Installation

```bash
cd py-dir-compare
pip install -e .
```

This installs two CLI commands: `pydircompare` and `pydirsync`.

---

## Tools

### `pydircompare` — Directory Comparison

Compare two directories and report which files are missing from one or both.

```bash
pydircompare <dir1> <dir2> [--direction 1|2|both]
```

| Flag | Description |
|------|-------------|
| `--direction 1` | Files in dir1 missing from dir2 |
| `--direction 2` | Files in dir2 missing from dir1 |
| `--direction both` | Both directions (default) |

**Example:**
```bash
pydircompare ~/projects/v1 ~/projects/v2 --direction 1
```

---

### `pydirsync` — Directory Sync

Sync updated files from a source directory into a destination. Only files that
exist in **both** directories (matched by relative path) are considered — files
unique to the destination are never touched.

By default, a file is replaced only when the source copy is **newer** (by
modification time).

```bash
pydirsync <source> <destination> [--force] [--dry-run] [--no-diff] [--no-color]
```

| Flag | Description |
|------|-------------|
| `--force` | Replace all matching files regardless of modification time |
| `--dry-run` | Preview what would be replaced without copying anything |
| `--no-diff` | Suppress diff output; show only the file list and summary |
| `--no-color` | Disable coloured terminal output |

**Output includes:**
- Per-file unified diffs (text files) or size changes (binary files)
- A summary with total files scanned, replaced, and skipped

**Examples:**
```bash
# Preview changes (no files modified)
pydirsync ~/source ~/dest --dry-run

# Replace all matching files, skip diffs
pydirsync ~/source ~/dest --force --no-diff

# Normal sync — only newer files, with full diffs
pydirsync ~/source ~/dest
```
