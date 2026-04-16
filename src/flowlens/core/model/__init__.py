"""Core model — FlowGraph aggregate root, FlowNode entity, FlowEdge value object, enums.

The FlowGraph is the single aggregate root for the entire system.
All mutations to flow data go through FlowGraph methods that enforce invariants.

Traces to: R-3.1 (flow definition), R-5.1 (confidence/completeness)
"""

from flowlens.core.model.enums import (
    ActorType,
    CoverageStatus,
    GapType,
    NodeType,
    PathType,
    RenderFormat,
    Severity,
)
from flowlens.core.model.flow_edge import FlowEdge
from flowlens.core.model.flow_graph import FlowGraph, FlowGraphError, TerminalNodeIndex
from flowlens.core.model.flow_node import FlowNode, SourceRef
from flowlens.core.model.got_thought import GoTThought
from flowlens.core.model.value_objects import (
    EdgeAnnotation,
    EndpointId,
    FlowPath,
    InputValidationResult,
)

__all__ = [
    "ActorType",
    "CoverageStatus",
    "EdgeAnnotation",
    "EndpointId",
    "FlowEdge",
    "FlowGraph",
    "FlowGraphError",
    "FlowNode",
    "FlowPath",
    "GapType",
    "GoTThought",
    "InputValidationResult",
    "NodeType",
    "PathType",
    "RenderFormat",
    "Severity",
    "SourceRef",
    "TerminalNodeIndex",
]
