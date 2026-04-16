"""Sequence renderer — transforms FlowGraph into Mermaid Sequence Diagram text.

Layer 1 output: WHO communicates with WHOM, and WHEN.
Traces to: R-4.4.1(a) (temporal/actor view)
"""

from __future__ import annotations

from flowlens.core.model.enums import ActorType, NodeType, PathType, RenderFormat
from flowlens.core.model.flow_graph import FlowGraph
from flowlens.core.model.flow_node import FlowNode

# Mermaid actor labels per ActorType
_ACTOR_LABELS: dict[str, str] = {
    ActorType.CLIENT: "Client",
    ActorType.FRAMEWORK: "Framework",
    ActorType.HANDLER: "Handler",
    ActorType.SERVICE: "Service",
    ActorType.DATABASE: "Database",
    ActorType.EXTERNAL_API: "ExternalAPI",
    ActorType.MIDDLEWARE: "Middleware",
}

# Arrow style per PathType
_ARROW: dict[str, str] = {
    PathType.DESIRED: "->>",
    PathType.UNDESIRABLE: "-x",
    PathType.MISSING: "..>>",
    PathType.UNKNOWN: "->>",
}


class SequenceRenderer:
    """Renders FlowGraph as a Mermaid Sequence Diagram.

    Implements IRenderer protocol.
    Traces to: R-4.1.1 (actors), R-4.1.2 (source traceability), R-4.1.3 (return values).
    """

    @property
    def layer_name(self) -> str:
        return "sequence"

    def render(self, graph: FlowGraph) -> str:
        """Generate Mermaid sequenceDiagram text from the FlowGraph."""
        lines: list[str] = ["sequenceDiagram"]
        lines.append(f"    title Flow: {graph.endpoint}")
        lines.append("")
        # Participants section
        for line in self._build_participants(graph):
            lines.append(f"    participant {line}")
        lines.append("")
        # Messages
        for line in self._build_messages(graph):
            lines.append(f"    {line}")
        return "\n".join(lines)

    def supports_format(self) -> RenderFormat:
        return RenderFormat.MERMAID_SEQUENCE

    def _build_participants(self, graph: FlowGraph) -> list[str]:
        """Generate participant declarations from actor assignments."""
        seen: set[str] = set()
        participants: list[str] = []
        for node in graph.nodes.values():
            label = _ACTOR_LABELS.get(node.actor, node.actor.value)
            if label not in seen:
                participants.append(label)
                seen.add(label)
        return participants

    @staticmethod
    def _sanitize(label: str) -> str:
        """Remove characters that cause Mermaid lexical errors in message labels."""
        label = label.replace('"', "")
        label = label.replace("'", "")
        label = label.replace("{", "(").replace("}", ")")
        label = label.replace("\\", "")
        return label

    def _build_messages(self, graph: FlowGraph) -> list[str]:
        """Generate message arrows from edges in topological/label order."""
        messages: list[str] = []
        for edge in graph.edges:
            if edge.source not in graph.nodes or edge.target not in graph.nodes:
                continue
            src_node = graph.nodes[edge.source]
            tgt_node = graph.nodes[edge.target]
            src_actor = _ACTOR_LABELS.get(src_node.actor, src_node.actor.value)
            tgt_actor = _ACTOR_LABELS.get(tgt_node.actor, tgt_node.actor.value)
            arrow = _ARROW.get(edge.path_type, "->>")  # type: ignore[arg-type]
            raw_label = edge.label or tgt_node.label
            label = self._sanitize(raw_label)
            # Source traceability annotation (R-4.1.2)
            note = ""
            if tgt_node.http_status:
                note = f" [{tgt_node.http_status}]"
            messages.append(f"{src_actor}{arrow}{tgt_actor}: {label}{note}")
        return messages


