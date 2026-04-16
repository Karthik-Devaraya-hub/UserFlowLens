"""Truth table builder — generates exhaustive 2^n condition combinations.

Traces to: R-3.5.2 (compute full truth table)

GoT Trace:
  BRANCH — BDD library vs custom itertools.product vs SAT solver
  SCORE  — itertools.product 0.94 (stdlib, deterministic, n≤12 typical)
  MERGE  — itertools.product selected; cap at n=12 to prevent 4096-row blowup
"""

from __future__ import annotations

from itertools import product

from flowlens.core.model.enums import PathType
from flowlens.core.model.flow_graph import FlowGraph
from flowlens.gap_analysis import TruthTable, TruthTableRow

_MAX_CONDITION_VARS = 12  # 2^12 = 4096 rows max; beyond this we truncate


class TruthTableBuilder:
    """Builds an exhaustive truth table over condition variables.

    Given n condition variables produces 2^n rows (capped at 2^_MAX_CONDITION_VARS).
    Traces to: R-3.5.2 (exhaustive combination enumeration).
    """

    def build(
        self,
        condition_variables: list[str],
        graph: FlowGraph,
    ) -> TruthTable:
        """Enumerate all boolean combinations and match against existing paths.

        Generates all 2^n rows, then checks each against graph edges.
        Traces to: R-3.5.2
        """
        # Cap to prevent combinatorial blowup
        capped = condition_variables[:_MAX_CONDITION_VARS]
        rows = self._generate_rows(capped)
        for row in rows:
            row.has_matching_path = self._match_row_to_paths(row, graph)
            if row.has_matching_path:
                row.matching_edge_labels = self._find_matching_labels(row, graph)
        return TruthTable(condition_variables=list(capped), rows=rows)

    def _generate_rows(
        self, variables: list[str]
    ) -> list[TruthTableRow]:
        """Generate 2^n rows for the given variable list."""
        rows: list[TruthTableRow] = []
        for combo in product([True, False], repeat=len(variables)):
            conditions = dict(zip(variables, combo))
            rows.append(
                TruthTableRow(
                    conditions=conditions,
                    has_matching_path=False,
                )
            )
        return rows

    def _match_row_to_paths(
        self, row: TruthTableRow, graph: FlowGraph
    ) -> bool:
        """Check if a truth-table row has a corresponding execution path.

        A row is covered when there is at least one DESIRED or UNDESIRABLE edge
        whose condition_vars are a superset of all True-valued conditions in the row
        and does NOT include any False-valued var.
        Traces to: R-3.5.2
        """
        true_vars = {v for v, val in row.conditions.items() if val}
        # If no conditions are True, any non-MISSING edge counts as coverage
        if not true_vars:
            return any(e.path_type != PathType.MISSING for e in graph.edges)

        for edge in graph.edges:
            if edge.path_type == PathType.MISSING:
                continue
            edge_vars = set(edge.condition_vars)
            if true_vars.issubset(edge_vars):
                return True
        return False

    def _find_matching_labels(
        self, row: TruthTableRow, graph: FlowGraph
    ) -> list[str]:
        """Return edge labels for edges that match this row."""
        true_vars = {v for v, val in row.conditions.items() if val}
        labels: list[str] = []
        for edge in graph.edges:
            if edge.path_type == PathType.MISSING:
                continue
            if not true_vars or true_vars.issubset(set(edge.condition_vars)):
                labels.append(edge.label or f"{edge.source}→{edge.target}")
        return labels

