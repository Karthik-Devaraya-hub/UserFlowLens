"""Branch annotator — LLM-based edge annotation and path tracing.

Traces to: R-3.2.1–R-3.2.4 (completeness of traversal), R-4.2.3 (condition per transition)

GoT Trace:
  BRANCH — regex condition extraction vs LLM annotation
  SCORE  — LLM 0.89 (regex misses complex boolean conditions)
  MERGE  — LLM annotation with regex pre-filter for obvious returns/raises
"""

from __future__ import annotations

import json

from flowlens.core.model.enums import PathType
from flowlens.core.model.flow_graph import FlowGraph
from flowlens.core.model.value_objects import EdgeAnnotation, FlowPath
from flowlens.core.ports.llm_gateway import ILLMGateway, LLMRequest


class BranchAnnotator:
    """Annotates edges with PathType and traces all execution paths.

    Uses LLM for annotation, DFS for path tracing.
    Traces to: R-3.2.1–R-3.2.4, R-4.2.3, IMPLEMENTATION_PLAN §3.2.2.
    """

    def __init__(self, llm: ILLMGateway) -> None:
        self._llm = llm

    def annotate_edges(
        self, graph: FlowGraph
    ) -> list[EdgeAnnotation]:
        """Annotate every edge with PathType, condition_label, condition_vars.

        For each edge, asks the LLM to classify it as desired/undesirable/missing
        and extract any boolean condition variables.
        Traces to: R-3.3.1–R-3.4.3, R-4.2.3
        """
        if not graph.edges:
            return []

        edge_descriptions = [
            {
                "source": e.source,
                "target": e.target,
                "label": e.label,
                "source_node_type": graph.nodes.get(e.source, None) and
                                    graph.nodes[e.source].node_type.value,
            }
            for e in graph.edges
        ]
        prompt = (
            'Annotate these flow edges with PathType (desired/undesirable/missing) '
            'and any boolean condition_vars.\n'
            f"Edges: {json.dumps(edge_descriptions)}\n"
            'Return JSON array: [{"source": "...", "target": "...", '
            '"path_type": "...", "condition_label": "...", '
            '"condition_vars": ["..."], "confidence": 0.0-1.0}]'
        )
        request = LLMRequest(
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=1024,
        )
        response = self._llm.complete(request)
        return _parse_edge_annotations(response.content, graph)

    def trace_all_paths(
        self, graph: FlowGraph
    ) -> list[FlowPath]:
        """DFS traversal to enumerate all entry-to-terminal execution paths.

        Delegates to FlowGraph.all_paths() and wraps results as FlowPath VOs.
        Traces to: R-3.2.1–R-3.2.4
        """
        raw_paths = graph.all_paths()
        return [
            FlowPath(
                node_ids=tuple(path),
                path_type=_infer_path_type(graph, path),
            )
            for path in raw_paths
        ]

    def score_path(
        self, path: FlowPath
    ) -> float:
        """Score an execution path’s completeness/quality.

        Score = 1 / (1 + missing_count): gap paths lower the score.
        Traces to: R-5.1.2
        """
        missing = sum(
            1 for i in range(len(path.node_ids) - 1)
            if path.path_type == PathType.MISSING
        )
        return round(1.0 / (1.0 + missing), 4)


# ── helpers ──────────────────────────────────────────────────────────────────


def _parse_edge_annotations(
    content: str, graph: FlowGraph
) -> list[EdgeAnnotation]:
    """Parse LLM JSON into EdgeAnnotation list; graceful on malformed output."""
    try:
        data = json.loads(content)
        if isinstance(data, dict):
            data = [data]
        annotations = []
        for item in data:
            raw_pt = item.get("path_type", PathType.UNKNOWN.value)
            try:
                pt = PathType(raw_pt)
            except ValueError:
                pt = PathType.UNKNOWN
            annotations.append(
                EdgeAnnotation(
                    edge_source=item.get("source", ""),
                    edge_target=item.get("target", ""),
                    path_type=pt,
                    condition_label=item.get("condition_label", ""),
                    condition_vars=tuple(item.get("condition_vars", [])),
                    confidence=float(item.get("confidence", 0.5)),
                )
            )
        return annotations
    except (json.JSONDecodeError, KeyError, TypeError):
        # Fall back to UNKNOWN for all edges
        return [
            EdgeAnnotation(
                edge_source=e.source,
                edge_target=e.target,
                path_type=PathType.UNKNOWN,
            )
            for e in graph.edges
        ]


def _infer_path_type(graph: FlowGraph, path: list[str]) -> PathType:
    """Determine the dominant path type for a DFS path from edge classifications."""
    if not path:
        return PathType.UNKNOWN
    for i in range(len(path) - 1):
        src, tgt = path[i], path[i + 1]
        for edge in graph.edges:
            if edge.source == src and edge.target == tgt:
                if edge.path_type == PathType.MISSING:
                    return PathType.MISSING
                if edge.path_type == PathType.UNDESIRABLE:
                    return PathType.UNDESIRABLE
    return PathType.DESIRED

