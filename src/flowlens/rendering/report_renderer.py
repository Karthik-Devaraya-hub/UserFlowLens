"""Report renderer — transforms FlowGraph into completeness report markdown.

Traces to: R-5.1.2 (completeness score), R-5.3.3 (coherence check results)
"""

from __future__ import annotations

from flowlens.core.model.enums import PathType, RenderFormat
from flowlens.core.model.flow_graph import FlowGraph


class ReportRenderer:
    """Renders FlowGraph analysis metadata as a completeness report.

    Implements IRenderer protocol.
    Traces to: R-5.1.2 (completeness score summary), R-5.3.3 (coherence results).
    """

    @property
    def layer_name(self) -> str:
        return "report"

    def render(self, graph: FlowGraph) -> str:
        """Generate a Markdown completeness report."""
        lines: list[str] = [
            f"# FlowLens Analysis Report",
            f"",
            f"**Endpoint:** `{graph.endpoint}`",
            f"**Completeness Score:** {graph.completeness_score:.1%}",
            f"**GoT Iteration:** {graph.got_iteration}",
            f"",
        ]
        lines.append("## Flow Summary")
        lines.append(self._summarise_paths(graph))
        lines.append("")
        lines.append("## Gap Analysis")
        lines.append(self._summarise_gaps(graph))
        lines.append("")
        lines.append("## Coherence Results")
        lines.append(self._summarise_coherence(graph))
        return "\n".join(lines)

    def supports_format(self) -> RenderFormat:
        return RenderFormat.REPORT

    def _summarise_paths(self, graph: FlowGraph) -> str:
        """Summarise path counts by type."""
        desired = sum(
            1 for e in graph.edges if e.path_type == PathType.DESIRED
        )
        undesirable = sum(
            1 for e in graph.edges if e.path_type == PathType.UNDESIRABLE
        )
        missing = sum(
            1 for e in graph.edges if e.path_type == PathType.MISSING
        )
        total_nodes = graph.node_count()
        return (
            f"- **Nodes:** {total_nodes}\n"
            f"- **Edges:** {graph.edge_count()}\n"
            f"- **Desired paths:** {desired}\n"
            f"- **Undesirable paths:** {undesirable}\n"
            f"- **Missing (gap) paths:** {missing}"
        )

    def _summarise_gaps(self, graph: FlowGraph) -> str:
        """Summarise gap analysis results."""
        gap_count = len(graph.gap_edges())
        unhandled = len(graph.terminal_nodes.unhandled)
        if gap_count == 0 and unhandled == 0:
            return "✅ No gaps detected."
        lines = [f"⚠ **{gap_count} gap edge(s)** detected."]
        if unhandled > 0:
            lines.append(f"⚠ **{unhandled} unhandled terminal path(s)** require attention.")
        return "\n".join(lines)

    def _summarise_coherence(self, graph: FlowGraph) -> str:
        """Summarise coherence check outcomes."""
        if not graph.coherence_results:
            return "_Coherence validation not yet run._"
        passed = graph.coherence_results.get("checks_passed", 0)
        failed = graph.coherence_results.get("checks_failed", 0)
        score = graph.coherence_results.get("overall_score", 0.0)
        status = "✅" if failed == 0 else "❌"
        return (
            f"{status} **Score:** {score:.1%} | "
            f"Passed: {passed} | Failed: {failed}"
        )


