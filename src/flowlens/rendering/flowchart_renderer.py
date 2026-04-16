"""Flowchart renderer — transforms FlowGraph into Mermaid Flowchart text.

Layer 2 output: WHAT decisions does the handler make.
Traces to: R-4.4.1(b) (decision/branch view)
"""

from __future__ import annotations

from flowlens.core.model.enums import NodeType, PathType, RenderFormat
from flowlens.core.model.flow_graph import FlowGraph

# Mermaid node shapes per NodeType (R-4.2.2)
_SHAPES: dict[str, tuple[str, str]] = {
    NodeType.ENTRY: ("[", "]"),                  # rectangle
    NodeType.FUNCTION_CALL: ("[", "]"),          # rectangle
    NodeType.BRANCH: ("{{", "}}"),                # rhombus
    NodeType.EXCEPTION_HANDLER: ("[", "]"),      # rectangle (backslash shapes break quoted labels)
    NodeType.MIDDLEWARE: ("[", "]"),             # rectangle
    NodeType.RETURN: ("([" , "])"),              # stadium
    NodeType.RAISE: ("[", "]"),                  # rectangle (backslash shapes break quoted labels)
    NodeType.UNKNOWN: ("[", "]"),               # rectangle
}

# Edge style modifiers per PathType (R-4.2.3)
_EDGE_STYLES: dict[str, str] = {
    PathType.DESIRED: "-->",
    PathType.UNDESIRABLE: "-.->|FAIL|",
    PathType.MISSING: "-. GAP .->" ,
    PathType.UNKNOWN: "-->",
}


class FlowchartRenderer:
    """Renders FlowGraph as a Mermaid Flowchart.

    Implements IRenderer protocol.
    Traces to: R-4.2.1 (branch points), R-4.2.2 (node shapes), R-4.2.3 (conditions).
    """

    @property
    def layer_name(self) -> str:
        return "flowchart"

    def render(self, graph: FlowGraph) -> str:
        """Generate Mermaid flowchart TD text from the FlowGraph."""
        lines: list[str] = ["flowchart TD"]
        # Node declarations
        for node in graph.nodes.values():
            safe_id = node.id.replace("-", "_")
            open_s, close_s = _SHAPES.get(node.node_type, ("[", "]"))  # type: ignore[arg-type]
            label = self._sanitize(node.label)
            lines.append(f'    {safe_id}{open_s}"{label}"{close_s}')
        lines.append("")
        # Edge declarations
        for edge in graph.edges:
            src = edge.source.replace("-", "_")
            tgt = edge.target.replace("-", "_")
            arrow = _EDGE_STYLES.get(edge.path_type, "-->")  # type: ignore[arg-type]
            edge_label = self._edge_label(self._sanitize(edge.label), edge.path_type.value)
            if edge_label:
                lines.append(f"    {src} {arrow}|\"{edge_label}\"| {tgt}")
            else:
                lines.append(f"    {src} {arrow} {tgt}")
        return "\n".join(lines)

    def supports_format(self) -> RenderFormat:
        return RenderFormat.MERMAID_FLOWCHART

    def _node_shape(self, node_type: str) -> str:
        """Map NodeType to Mermaid node shape open/close pair string."""
        nt = NodeType(node_type) if isinstance(node_type, str) else node_type
        o, c = _SHAPES.get(nt, ("[", "]"))  # type: ignore[arg-type]
        return f"{o}label{c}"

    def _edge_label(self, label: str, path_type: str) -> str:
        """Format edge label; suppress generic labels."""
        if path_type == PathType.MISSING.value:
            return f"⚠ GAP: {label}" if label else "⚠ GAP"
        return label

    @staticmethod
    def _sanitize(label: str) -> str:
        """Remove characters that cause Mermaid lexical errors inside node labels.

        Mermaid cannot handle: single quotes, curly braces, backslashes, or
        raw f-string interpolation fragments inside quoted label strings.
        Replace them with safe equivalents.
        """
        # Replace double-quotes first (they delimit the label itself)
        label = label.replace('"', "")
        # Single quotes break Mermaid's lexer inside [" "] and [\ \] nodes
        label = label.replace("'", "")
        # Curly braces confuse the parser (f-string fragments like {available})
        label = label.replace("{", "(").replace("}", ")")
        # Backslashes are shape delimiters in Mermaid
        label = label.replace("\\", "")
        return label


