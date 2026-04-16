"""Test suggester — generates TestCaseDescription per identified flow path.

Traces to: R-8.1 (test case per path), R-8.3 (test case structure)

GoT Trace:
  BRANCH — LLM-per-path vs template per PathType vs hybrid
  SCORE  — template-based 0.90 (deterministic, no LLM spend for suggestions)
  MERGE  — template approach: one stub per path with derived input conditions
"""

from __future__ import annotations

from flowlens.core.model.enums import PathType
from flowlens.core.model.flow_graph import FlowGraph
from flowlens.core.model.value_objects import FlowPath
from flowlens.synthesis import TestCaseDescription


class TestSuggester:
    """Generates one TestCaseDescription per execution path.

    Traces to: R-8.1 (test suggestion per path), R-8.3 (structured test description).
    """

    def suggest_all(
        self, graph: FlowGraph, paths: list[FlowPath]
    ) -> list[TestCaseDescription]:
        """Generate a TestCaseDescription for every identified path.

        Each TestCaseDescription includes:
        - input_conditions derived from path edge condition_vars
        - expected_outcome from the terminal node's http_status or label
        - flow_path ordered node ID list
        Traces to: R-8.1, R-8.3
        """
        suggestions: list[TestCaseDescription] = []
        for i, path in enumerate(paths):
            input_conditions = self._derive_input_conditions(path, graph)
            expected = _infer_expected_outcome(path, graph)
            suggestions.append(
                TestCaseDescription(
                    path_id=f"test-path-{i:04d}",
                    input_conditions=input_conditions,
                    expected_outcome=expected,
                    flow_path=list(path.node_ids),
                    path_type=path.path_type,
                )
            )
        return suggestions

    def suggest_for_gaps(
        self, graph: FlowGraph
    ) -> list[TestCaseDescription]:
        """Generate test stubs specifically targeting gap paths.

        One stub per MISSING-typed edge in the graph.
        Traces to: R-8.1 (gap test coverage)
        """
        suggestions: list[TestCaseDescription] = []
        for i, edge in enumerate(graph.gap_edges()):
            cond_str = ", ".join(
                f"{v}=True" for v in edge.condition_vars
            ) or edge.label
            suggestions.append(
                TestCaseDescription(
                    path_id=f"test-gap-{i:04d}",
                    input_conditions={v: True for v in edge.condition_vars},
                    expected_outcome=f"Handler for gap: {edge.label or 'unhandled path'}",
                    flow_path=[edge.source, edge.target],
                    path_type=PathType.MISSING,
                )
            )
        return suggestions

    def _derive_input_conditions(
        self, path: FlowPath, graph: FlowGraph
    ) -> dict[str, object]:
        """Extract required input conditions from a flow path.

        Collects condition_vars from all edges along the path and sets
        each to True (they must hold for this path to be traversed).
        Traces to: R-8.3
        """
        conditions: dict[str, object] = {}
        node_ids = list(path.node_ids)
        for i in range(len(node_ids) - 1):
            src, tgt = node_ids[i], node_ids[i + 1]
            for edge in graph.edges:
                if edge.source == src and edge.target == tgt:
                    for var in edge.condition_vars:
                        conditions[var] = True
        return conditions


def _infer_expected_outcome(path: FlowPath, graph: FlowGraph) -> str:
    """Derive expected outcome string from the last node in the path."""
    if not path.node_ids:
        return "unknown"
    terminal_id = path.node_ids[-1]
    node = graph.nodes.get(terminal_id)
    if node is None:
        return "unknown"
    if node.http_status:
        return f"HTTP {node.http_status}"
    return node.label

