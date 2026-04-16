"""Rendering domain — transforms FlowGraph into output representations.

Stateless transformations; no aggregate.
Renderers: SequenceRenderer, FlowchartRenderer, DecisionTableRenderer, ReportRenderer.

Domain Interaction Rule: depends on core/ only. Never imports from other domains.
Traces to: R-4.1–R-4.4 (output specification, multi-view)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, unique


@unique
class OutputLayer(str, Enum):
    """The three-layer hybrid output plus completeness report.

    Traces to: R-4.1 (sequence), R-4.2 (flowchart), R-4.3 (decision table).
    """

    SEQUENCE = "sequence"
    FLOWCHART = "flowchart"
    DECISION_TABLE = "decision_table"
    REPORT = "report"


@dataclass
class RenderedOutput:
    """Value object holding one rendered layer's content."""

    layer: OutputLayer
    content: str
    format_hint: str = "mermaid"  # "mermaid" | "markdown"


@dataclass
class RenderingResult:
    """Collection of all rendered layers for one FlowGraph.

    Traces to: R-4.4.1 (consistent naming), R-4.4.2 (each layer self-contained).
    """

    outputs: dict[OutputLayer, RenderedOutput] = field(default_factory=dict)

    def add(self, output: RenderedOutput) -> None:
        """Add or replace a rendered layer."""
        self.outputs[output.layer] = output

    def get(self, layer: OutputLayer) -> RenderedOutput | None:
        """Retrieve a specific rendered layer."""
        return self.outputs.get(layer)

    @property
    def layer_count(self) -> int:
        return len(self.outputs)
