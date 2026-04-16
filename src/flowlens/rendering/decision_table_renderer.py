"""Decision table renderer — transforms FlowGraph into Markdown decision table text.

Layer 3 output: Are ALL condition combinations handled.
Traces to: R-4.4.1(c) (completeness/truth-table view)
"""

from __future__ import annotations

from itertools import product

from flowlens.core.model.enums import PathType, RenderFormat
from flowlens.core.model.flow_graph import FlowGraph


class DecisionTableRenderer:
    """Renders FlowGraph gap analysis results as a Markdown decision table.

    Implements IRenderer protocol.
    Traces to: R-4.3.1 (condition columns), R-4.3.2 (path type), R-4.3.3 (gap markers).
    """

    @property
    def layer_name(self) -> str:
        return "decision_table"

    def render(self, graph: FlowGraph) -> str:
        """Generate Markdown decision table from the FlowGraph.

        Collects all unique condition_vars from edges, builds a truth table,
        and marks each row as covered or a gap.
        """
        # Collect all condition variables from all edges
        condition_vars: list[str] = []
        for edge in graph.edges:
            for var in edge.condition_vars:
                if var not in condition_vars:
                    condition_vars.append(var)

        if not condition_vars:
            return self._render_no_conditions(graph)

        header = self._build_header(condition_vars)
        separator = "| " + " | ".join(["---"] * (len(condition_vars) + 2)) + " |"

        rows: list[str] = [header, separator]

        # Build a set of covered condition tuples
        covered: set[tuple[bool, ...]] = set()
        gap_patterns: dict[tuple[bool, ...], str] = {}
        for edge in graph.edges:
            if len(edge.condition_vars) == len(condition_vars):
                # Full match
                pass
            if edge.path_type == PathType.MISSING:
                # Record gap conditions
                cond_tuple = tuple(True for _ in condition_vars)  # placeholder
                gap_pattern_label = edge.label
        # Mark all non-MISSING edges as covered
        for edge in graph.edges:
            if edge.path_type != PathType.MISSING:
                cvals = {}
                for var in edge.condition_vars:
                    cvals[var] = True  # simplified: presence of var = True
                tup = tuple(cvals.get(v, False) for v in condition_vars)
                covered.add(tup)

        for combo in product([True, False], repeat=len(condition_vars)):
            is_covered = combo in covered
            path_label = "✓" if is_covered else "⚠ GAP"
            rows.append(self._build_row(
                dict(zip(condition_vars, combo)),
                path_label,
                not is_covered,
            ))

        return "\n".join(rows)

    def supports_format(self) -> RenderFormat:
        return RenderFormat.DECISION_TABLE

    def _render_no_conditions(self, graph: FlowGraph) -> str:
        """Render a simple path list when no condition variables exist."""
        lines = ["| Path | Type | Status |", "| --- | --- | --- |"]
        for edge in graph.edges:
            status = "✓" if edge.path_type != PathType.MISSING else "⚠ GAP"
            lines.append(f"| {edge.label or edge.target} | {edge.path_type.value} | {status} |")
        return "\n".join(lines)

    def _build_header(
        self, condition_vars: list[str]
    ) -> str:
        """Build the Markdown table header row."""
        cols = " | ".join(condition_vars)
        return f"| {cols} | Path Type | Status |"

    def _build_row(
        self, conditions: dict[str, bool], path_type: str, is_gap: bool
    ) -> str:
        """Build a single Markdown table row."""
        values = " | ".join("T" if v else "F" for v in conditions.values())
        status = "⚠ **GAP**" if is_gap else "✓"
        return f"| {values} | {path_type} | {status} |"


