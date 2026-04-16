"""IGapDetector — port for gap detection and severity classification.

Traces to: R-3.5 (missing paths), R-6.1–R-6.5 (gap handling)

GoT Trace:
  BRANCH — detect + classify in one port vs separate ports
  SCORE  — combined scored 0.88 (gap detection and severity are tightly coupled)
  MERGE  — combined IGapDetector selected
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from flowlens.core.model.enums import Severity
from flowlens.core.model.flow_graph import FlowGraph
from flowlens.gap_analysis import GapRow, TruthTable


@runtime_checkable
class IGapDetector(Protocol):
    """Port for detecting and classifying gaps in the flow graph."""

    def build_truth_table(self, graph: FlowGraph) -> TruthTable:
        """Build an exhaustive truth table of condition variable combinations."""
        ...

    def detect_gaps(
        self, table: TruthTable, graph: FlowGraph
    ) -> list[GapRow]:
        """Find truth-table rows with no matching path."""
        ...

    def classify_severity(
        self, gap: GapRow, graph: FlowGraph
    ) -> Severity:
        """Assign severity to a detected gap."""
        ...
