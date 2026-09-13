"""
pydircompare.sync - Sync files from a source directory into a destination.

Walks the source directory, finds files that also exist in the destination
(matched by relative path), and replaces destination copies when the source
is newer.  Reports changes with unified diffs for text files and size deltas
for binary files.
"""

import argparse
import difflib
import mimetypes
import os
import shutil
import time


# ── Colours ──────────────────────────────────────────────────────────────────

class _Colors:
    """ANSI colour codes, disabled when stdout is not a TTY."""

    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    CYAN = "\033[36m"
    MAGENTA = "\033[35m"

    @classmethod
    def disable(cls):
        for attr in ("RESET", "BOLD", "DIM", "RED", "GREEN", "YELLOW", "CYAN", "MAGENTA"):
            setattr(cls, attr, "")


C = _Colors()


# ── Helpers ──────────────────────────────────────────────────────────────────

def _is_text_file(filepath):
    """Heuristic check: use mimetypes then fall back to reading a chunk."""
    mime, _ = mimetypes.guess_type(filepath)
    if mime is not None:
        return mime.startswith("text") or mime in (
            "application/json",
            "application/xml",
            "application/javascript",
            "application/x-yaml",
            "application/toml",
        )
    # Fallback: try to read a small chunk as UTF-8
    try:
        with open(filepath, "rb") as f:
            chunk = f.read(8192)
        chunk.decode("utf-8")
        return True
    except (UnicodeDecodeError, OSError):
        return False


def _human_size(nbytes):
    """Format byte count into a human-readable string."""
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(nbytes) < 1024:
            return f"{nbytes:.1f} {unit}" if unit != "B" else f"{nbytes} {unit}"
        nbytes /= 1024
    return f"{nbytes:.1f} PB"


def _collect_source_files(source_dir):
    """Return a sorted list of relative file paths under *source_dir*."""
    rel_paths = []
    for root, _, files in os.walk(source_dir):
        for fname in files:
            abs_path = os.path.join(root, fname)
            rel_path = os.path.relpath(abs_path, source_dir)
            rel_paths.append(rel_path)
    return sorted(rel_paths)


def _generate_text_diff(src_path, dst_path, rel_path):
    """Return a unified-diff string between *dst_path* (old) and *src_path* (new)."""
    try:
        with open(dst_path, "r", encoding="utf-8", errors="replace") as f:
            dst_lines = f.readlines()
        with open(src_path, "r", encoding="utf-8", errors="replace") as f:
            src_lines = f.readlines()
    except OSError:
        return None

    diff = list(
        difflib.unified_diff(
            dst_lines,
            src_lines,
            fromfile=f"dest/{rel_path}",
            tofile=f"source/{rel_path}",
            lineterm="",
        )
    )
    return diff if diff else None


def _print_diff(diff_lines):
    """Pretty-print unified diff lines with ANSI colours."""
    for line in diff_lines:
        line = line.rstrip("\n")
        if line.startswith("+++") or line.startswith("---"):
            print(f"  {C.BOLD}{line}{C.RESET}")
        elif line.startswith("@@"):
            print(f"  {C.CYAN}{line}{C.RESET}")
        elif line.startswith("+"):
            print(f"  {C.GREEN}{line}{C.RESET}")
        elif line.startswith("-"):
            print(f"  {C.RED}{line}{C.RESET}")
        else:
            print(f"  {line}")


# ── Core sync ────────────────────────────────────────────────────────────────

def sync_directories(source, destination, *, force=False, dry_run=False, show_diff=True):
    """
    Sync files from *source* into *destination*.

    Only files whose relative path exists in both trees are considered.
    By default, a file is replaced only when the source copy is strictly newer
    (by mtime).  Use *force=True* to replace regardless of timestamp.

    Returns a dict with summary statistics.
    """
    start_time = time.time()

    source = os.path.abspath(source)
    destination = os.path.abspath(destination)

    source_files = _collect_source_files(source)

    replaced = []
    skipped_up_to_date = []
    skipped_not_in_dest = []

    for rel_path in source_files:
        src_path = os.path.join(source, rel_path)
        dst_path = os.path.join(destination, rel_path)

        # Only process files that exist in both source and destination
        if not os.path.isfile(dst_path):
            skipped_not_in_dest.append(rel_path)
            continue

        # Timestamp check (unless --force)
        if not force:
            src_mtime = os.path.getmtime(src_path)
            dst_mtime = os.path.getmtime(dst_path)
            if src_mtime <= dst_mtime:
                skipped_up_to_date.append(rel_path)
                continue

        # ── Determine file type and capture diff info before replacing ────
        is_text = _is_text_file(src_path) and _is_text_file(dst_path)
        diff_lines = None
        old_size = os.path.getsize(dst_path)
        new_size = os.path.getsize(src_path)

        if is_text and show_diff:
            diff_lines = _generate_text_diff(src_path, dst_path, rel_path)

        # ── Replace the file ─────────────────────────────────────────────
        if not dry_run:
            shutil.copy2(src_path, dst_path)

        # ── Report ───────────────────────────────────────────────────────
        action = "Would replace" if dry_run else "Replaced"
        print(f"\n{C.YELLOW}{'─' * 60}{C.RESET}")
        print(f"  {C.BOLD}{action}:{C.RESET} {C.CYAN}{rel_path}{C.RESET}")

        if is_text:
            if diff_lines and show_diff:
                _print_diff(diff_lines)
            elif not show_diff:
                print(f"  {C.DIM}(diff output suppressed){C.RESET}")
            else:
                print(f"  {C.DIM}(files are identical in content){C.RESET}")
        else:
            print(f"  {C.MAGENTA}[binary file]{C.RESET}  "
                  f"{_human_size(old_size)} → {_human_size(new_size)}")

        replaced.append(rel_path)

    # ── Summary ──────────────────────────────────────────────────────────
    elapsed_ms = (time.time() - start_time) * 1000

    print(f"\n{C.YELLOW}{'═' * 60}{C.RESET}")
    mode_label = " (DRY RUN)" if dry_run else ""
    print(f"  {C.BOLD}Summary{mode_label}{C.RESET}")
    print(f"  {C.YELLOW}{'═' * 60}{C.RESET}")
    print(f"  Source:      {source}")
    print(f"  Destination: {destination}")
    print()
    print(f"  Total source files scanned:  {len(source_files)}")
    print(f"  {C.GREEN}Files replaced:               {len(replaced)}{C.RESET}")
    print(f"  Skipped (up-to-date):        {len(skipped_up_to_date)}")
    print(f"  Skipped (not in destination): {len(skipped_not_in_dest)}")
    print(f"\n  Completed in {elapsed_ms:.2f} ms.")
    print(f"{C.YELLOW}{'═' * 60}{C.RESET}\n")

    return {
        "replaced": replaced,
        "skipped_up_to_date": skipped_up_to_date,
        "skipped_not_in_dest": skipped_not_in_dest,
        "elapsed_ms": elapsed_ms,
    }


# ── CLI ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        prog="pydirsync",
        description=(
            "Sync files from a source directory into a destination directory. "
            "Only files that exist in both directories (matched by relative path) "
            "are considered. By default, a file is replaced only when the source "
            "copy is newer."
        ),
    )
    parser.add_argument("source", help="Path to the source directory")
    parser.add_argument("destination", help="Path to the destination directory")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Replace all matching files regardless of modification time",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be replaced without actually copying files",
    )
    parser.add_argument(
        "--no-diff",
        action="store_true",
        help="Suppress diff output; show only the file list and summary",
    )
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="Disable coloured output",
    )

    args = parser.parse_args()

    if not os.path.isdir(args.source):
        parser.error(f"Source directory does not exist: {args.source}")
    if not os.path.isdir(args.destination):
        parser.error(f"Destination directory does not exist: {args.destination}")

    if args.no_color or not os.isatty(1):
        C.disable()

    sync_directories(
        args.source,
        args.destination,
        force=args.force,
        dry_run=args.dry_run,
        show_diff=not args.no_diff,
    )


if __name__ == "__main__":
    main()
