"""Anti-Corruption Layer — maps ExtractionResult to core FlowGraph model.

All nodes enter as NodeType.UNKNOWN for classification by Phase 1.
Traces to: IMPLEMENTATION_PLAN §2.2.4 (ACL), R-3.1.4 (identifiable code unit)
"""

from flowlens.core.model.enums import NodeType
from flowlens.core.model.flow_edge import FlowEdge
from flowlens.core.model.flow_graph import FlowGraph
from flowlens.core.model.flow_node import FlowNode, SourceRef
from flowlens.extraction import ExtractionResult


def to_flow_graph(result: ExtractionResult) -> FlowGraph:
    """Convert extraction output into a core FlowGraph.

    All node_types are set to UNKNOWN — classification happens in Phase 1.
    """
    endpoint = ""
    if result.endpoint_metadata:
        endpoint = f"{result.endpoint_metadata.http_method} {result.endpoint_metadata.route}"
    graph = FlowGraph(endpoint=endpoint)
    for raw in result.raw_nodes:
        node = FlowNode(
            id=raw.id,
            label=raw.label,
            node_type=NodeType.UNKNOWN,
            source_ref=SourceRef(
                file_path=raw.source_file,
                line_start=raw.line_start,
                line_end=raw.line_end,
            ),
        )
        graph.add_node(node)
    for raw_edge in result.raw_edges:
        edge = FlowEdge(
            source=raw_edge.source_id,
            target=raw_edge.target_id,
            label=raw_edge.label,
        )
        graph.add_edge(edge)
    return graph
