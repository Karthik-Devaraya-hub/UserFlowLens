"""Coverage loader — optional coverage.py data integration.

Traces to: R-2.5.1–R-2.5.3 (optional coverage data)

GoT Trace:
  BRANCH — coverage.py API vs JSON report parsing
  SCORE  — JSON report 0.93 (portable, no coverage.py install required)
  MERGE  — JSON report approach: load `coverage.json` or `.coverage.json`
"""

from __future__ import annotations

import json
from pathlib import Path

from flowlens.extraction import CoverageOverlay


class CoverageLoader:
    """Loads coverage.py JSON reports and produces a CoverageOverlay.

    Optional input: if no coverage data is available, overlay is None.
    Traces to: R-2.5.1 (supported coverage format), R-2.5.2 (optional).
    """

    def load(self, coverage_path: Path) -> CoverageOverlay:
        """Parse a coverage.py JSON report into a CoverageOverlay.

        Expects the standard ``coverage json`` output format:
        {"files": {"path": {"executed_lines": [...], "summary": {...}}}}
        Traces to: R-2.5.1
        """
        data = json.loads(coverage_path.read_text(encoding="utf-8"))
        covered_lines: dict[str, set[int]] = {}
        total = 0
        covered_count = 0

        for file_path, file_data in data.get("files", {}).items():
            executed: list[int] = file_data.get("executed_lines", [])
            missing: list[int] = file_data.get("missing_lines", [])
            covered_lines[file_path] = set(executed)
            covered_count += len(executed)
            total += len(executed) + len(missing)

        # Also accept top-level summary from `coverage report --json`
        if "totals" in data:
            totals = data["totals"]
            total = totals.get("num_statements", total)
            covered_count = totals.get("covered_lines", covered_count)

        return CoverageOverlay(
            covered_lines=covered_lines,
            total_lines=total,
            covered_count=covered_count,
        )

    def is_available(self, coverage_path: Path) -> bool:
        """Check whether a valid coverage report exists at the given path."""
        return coverage_path.exists() and coverage_path.stat().st_size > 0

    def overlay_on_nodes(
        self,
        overlay: CoverageOverlay,
        file_path: str,
        line_start: int,
        line_end: int | None,
    ) -> bool:
        """Return True if the source range is covered.

        A range is considered covered if ALL lines in [line_start, line_end]
        appear in the executed set for the file.  If line_end is None, only
        line_start is checked.  Unknown files return False.
        Traces to: R-2.5.3
        """
        executed = overlay.covered_lines.get(file_path)
        if not executed:
            return False
        end = line_end if line_end is not None else line_start
        return all(line in executed for line in range(line_start, end + 1))

