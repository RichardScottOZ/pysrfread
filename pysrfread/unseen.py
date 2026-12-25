"""Privacy-safe structural scanner CLI for Golden Software Surfer ``.srf`` files.

Usage:
    python -m pysrfread.unseen <file_or_directory>

Never prints filenames, paths, coordinates, cell values, or user strings.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ._tracker import UnseenTracker
from .reader import read_srf


def scan_path(target: str | Path, tracker: UnseenTracker | None = None) -> UnseenTracker:
    """Scan a single ``.srf`` file or recursively scan a directory of ``.srf`` files."""
    trk = tracker if tracker is not None else UnseenTracker()
    p = Path(target)
    files = [p] if p.is_file() else sorted(f for f in p.rglob("*") if f.is_file() and f.suffix.lower() == ".srf")
    for fp in files:
        try:
            read_srf(fp, tracker=trk)
        except Exception as exc:
            trk.record("parse_error", type(exc).__name__)
    return trk


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m pysrfread.unseen",
        description="Privacy-safe structural anomaly scanner for Surfer .srf files.",
    )
    parser.add_argument("target", type=Path, help="Surfer .srf file or directory to scan")
    args = parser.parse_args(argv)

    if not args.target.exists():
        print("Error: target path does not exist.", file=sys.stderr)
        return 2

    trk = scan_path(args.target)
    print(trk.format_report())
    return 0 if trk.total_events == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
