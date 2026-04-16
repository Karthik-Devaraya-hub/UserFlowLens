"""Gap closer — recommends handling strategies for CRITICAL/HIGH severity gaps.

Traces to: R-6.2 (recommended handling strategy)

GoT Trace:
  BRANCH — template-based fix vs LLM-generated vs manual escalation
  SCORE  — LLM 0.91 (context-aware, handles edge-specific nuance)
  MERGE  — LLM for CRITICAL/HIGH + template fallback; CRITICAL → escalate
"""

from __future__ import annotations

from flowlens.core.model.enums import NodeType, PathType, Severity
from flowlens.core.model.flow_edge import FlowEdge
from flowlens.core.model.flow_graph import FlowGraph
from flowlens.core.model.flow_node import FlowNode
from flowlens.core.ports.llm_gateway import ILLMGateway, LLMRequest
from flowlens.gap_analysis import GapRow


class GapCloser:
    """Proposes handler code / patterns for each detected gap.

    Uses LLM reasoning to recommend fix strategies.
    Traces to: R-6.2 (recommended strategy), R-6.5 (escalation for irreducible gaps).
    """

    def __init__(self, llm: ILLMGateway) -> None:
        self._llm = llm

    def recommend(
        self, gap: GapRow, graph: FlowGraph
    ) -> str:
        """Generate a recommended handler description for the gap.

        Uses LLM for CRITICAL/HIGH gaps; returns template for MEDIUM/LOW.
        Traces to: R-6.2
        """
        if gap.severity in (Severity.CRITICAL, Severity.HIGH):
            prompt = (
                f"Endpoint: {graph.endpoint}\n"
                f"Unhandled gap: {gap.description}\n"
                "Recommend a concise handler strategy (1-2 sentences)."
            )
            request = LLMRequest(
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=128,
            )
            response = self._llm.complete(request)
            return response.content.strip()
        # Template for lower severity
        cond_str = ", ".join(
            f"{k}={'T' if v else 'F'}" for k, v in gap.conditions.items()
        )
        return (
            f"Add an explicit handler for the condition: {cond_str}. "
            f"Return an appropriate HTTP status code and error message."
        )

    def inject_placeholder_node(
        self, gap: GapRow, graph: FlowGraph
    ) -> str:
        """Add a placeholder node for the gap into the FlowGraph. Returns node ID.

        Injects a RAISE-typed placeholder node and MISSING edge to the first
        terminal node to mark the gap visually.
        Traces to: R-6.2
        """
        cond_str = ", ".join(
            f"{k}={'T' if v else 'F'}" for k, v in gap.conditions.items()
        )
        # Generate a unique ID
        idx = len([nid for nid in graph.nodes if nid.startswith("gap-")])
        node_id = f"gap-{idx:04d}"

        placeholder = FlowNode(
            id=node_id,
            label=f"[GAP] {cond_str}",
            node_type=NodeType.RAISE,
            confidence=0.0,
            annotations={"gap_type": gap.gap_type.value, "severity": gap.severity.value},
        )
        graph.add_node(placeholder)

        # Connect the placeholder with a MISSING edge from the first BRANCH node
        branch_ids = [
            n.id for n in graph.nodes.values() if n.node_type == NodeType.BRANCH
        ]
        if branch_ids:
            gap_edge = FlowEdge(
                source=branch_ids[0],
                target=node_id,
                label=f"GAP: {cond_str}",
                path_type=PathType.MISSING,
                condition_vars=tuple(gap.conditions.keys()),
            )
            graph.add_edge(gap_edge)

        return node_id

    def should_escalate(self, gap: GapRow) -> bool:
        """Return True if the gap should be escalated to human review.

        Escalates CRITICAL severity gaps and analysis limitations.
        Traces to: R-6.5
        """
        from flowlens.core.model.enums import GapType
        return (
            gap.severity == Severity.CRITICAL
            or gap.gap_type == GapType.ANALYSIS_LIMITATION
        )

