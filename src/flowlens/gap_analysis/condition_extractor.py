"""Condition extractor — collects boolean condition variables from flow edges.

Traces to: R-3.5.2 (enumerate condition variables)

GoT Trace:
  BRANCH — manual annotation vs AST extraction vs existing edge metadata
  SCORE  — existing edge metadata 0.95 (already populated by branch_annotator)
  MERGE  — read condition_vars from FlowEdge; deduplicate by order of appearance
"""

from __future__ import annotations

from flowlens.core.model.flow_graph import FlowGraph


class ConditionExtractor:
    """Walks all edges in a FlowGraph and collects unique condition_vars.

    Traces to: R-3.5.2 (condition variable enumeration).
    """

    def extract(
        self, graph: FlowGraph
    ) -> list[str]:
        """Return deduplicated condition variable names from all edges.

        Preserves first-occurrence order (deterministic output).
        Traces to: R-3.5.2
        """
        seen: set[str] = set()
        result: list[str] = []
        for edge in graph.edges:
            for var in edge.condition_vars:
                if var not in seen:
                    seen.add(var)
                    result.append(var)
        return result

    def extract_per_edge(
        self, graph: FlowGraph
    ) -> dict[tuple[str, str], list[str]]:
        """Return condition_vars keyed by (source, target) edge tuple.

        If multiple edges share the same (source, target) pair, their
        condition_vars are merged.
        Traces to: R-3.5.2
        """
        result: dict[tuple[str, str], list[str]] = {}
        for edge in graph.edges:
            key = (edge.source, edge.target)
            if key not in result:
                result[key] = []
            for var in edge.condition_vars:
                if var not in result[key]:
                    result[key].append(var)
        return result

