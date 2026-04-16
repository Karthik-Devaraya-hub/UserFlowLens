"""IRenderer — port for output rendering adapters.

Traces to: R-4.1–R-4.4 (output specification, multi-view)

GoT Trace:
  BRANCH — single render() vs per-layer render methods
  SCORE  — single render() scored 0.90 (uniform interface for DI)
  MERGE  — single method, layer_name discriminates output type
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from flowlens.core.model.enums import RenderFormat
from flowlens.core.model.flow_graph import FlowGraph


@runtime_checkable
class IRenderer(Protocol):
    """Port for rendering a FlowGraph into an output representation.

    Implementations: SequenceRenderer, FlowchartRenderer,
    DecisionTableRenderer, ReportRenderer.
    """

    @property
    def layer_name(self) -> str:
        """Identifier for this renderer's output layer (e.g. 'sequence')."""
        ...

    def render(self, graph: FlowGraph) -> str:
        """Render the flow graph into its string representation."""
        ...

    def supports_format(self) -> RenderFormat:
        """Return the RenderFormat this renderer produces."""
        ...
