"""Gap detector — identifies missing rows in truth table (unhandled condition combos).

Traces to: R-3.5.1, R-3.5.3 (missing path detection)

GoT Trace:
  BRANCH — filter uncovered rows vs graph edge scan vs LLM-only
  SCORE  — filter uncovered 0.95 (deterministic, zero LLM spend for detection step)
  MERGE  — filter rows with has_matching_path=False; severity assigned separately
"""

from __future__ import annotations

from flowlens.core.model.enums import GapType, Severity
from flowlens.core.model.flow_graph import FlowGraph
from flowlens.gap_analysis import GapRow, TruthTable


class GapDetector:
    """Finds truth-table rows with no matching execution path.

    Traces to: R-3.5.1 (missing path = gap), R-3.5.3 (report gap conditions).
    """

    def detect(
        self, table: TruthTable, graph: FlowGraph
    ) -> list[GapRow]:
        """Return one GapRow per unmatched truth-table row.

        Unmatched = has_matching_path is False.
        Default severity is MEDIUM / DEVELOPER_OMISSION.
        Traces to: R-3.5.1, R-3.5.3
        """
        gaps: list[GapRow] = []
        for row in table.rows:
            if row.has_matching_path:
                continue
            cond_items = ", ".join(
                f"{k}={'T' if v else 'F'}" for k, v in row.conditions.items()
            )
            gaps.append(
                GapRow(
                    conditions=dict(row.conditions),
                    severity=Severity.MEDIUM,
                    gap_type=GapType.DEVELOPER_OMISSION,
                    description=f"No handler for condition combo: {cond_items}",
                )
            )
        return gaps

    def summarise(
        self, gaps: list[GapRow]
    ) -> dict[str, int]:
        """Return gap counts grouped by severity."""
        counts: dict[str, int] = {
            Severity.CRITICAL.value: 0,
            Severity.HIGH.value: 0,
            Severity.MEDIUM.value: 0,
            Severity.LOW.value: 0,
        }
        for gap in gaps:
            counts[gap.severity.value] = counts.get(gap.severity.value, 0) + 1
        counts["total"] = len(gaps)
        return counts

