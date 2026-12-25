"""Privacy-safe structural anomaly tracker for pysrfread.

Records only structural category names and anonymous numeric tags/counts —
never filenames, paths, coordinates, table contents, or user strings.
"""

from __future__ import annotations

from collections import Counter


class UnseenTracker:
    """Accumulates anonymous format counts and unexpected structural tags."""

    def __init__(self) -> None:
        self.format_counts: Counter[str] = Counter()
        self.events: Counter[tuple[str, str]] = Counter()
        self.grid_count: int = 0
        self.post_table_count: int = 0

    def count_file(self, kind: str, *, grids: int = 0, post_tables: int = 0) -> None:
        self.format_counts[kind] += 1
        self.grid_count += grids
        self.post_table_count += post_tables

    def record(self, category: str, detail: str) -> None:
        self.events[(category, detail)] += 1

    @property
    def files_scanned(self) -> int:
        return sum(self.format_counts.values())

    @property
    def total_events(self) -> int:
        return sum(self.events.values())

    def format_report(self) -> str:
        lines = [
            "=== pysrfread Privacy-Safe Structural Scan Report ===",
            f"Files scanned : {self.files_scanned}",
            f"By generation : {dict(sorted(self.format_counts.items()))}",
            f"Embedded data : {self.grid_count} grids, {self.post_table_count} post tables",
        ]
        if self.total_events == 0:
            lines.append("Status        : CLEAN (0 unseen events)")
        else:
            lines.append(f"Status        : {self.total_events} unseen event(s)")
            for (cat, det), cnt in sorted(self.events.items()):
                lines.append(f"  - {cat}: {det} (x{cnt})")
        return "\n".join(lines)
