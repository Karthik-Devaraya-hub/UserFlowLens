"""Extraction domain — turns Python source code into a raw FlowGraph.

Bounded context: ExtractionResult aggregate.
Adapters: ASTExtractor, CallGraphExtractor, FastAPI/Flask inspectors, CoverageLoader.
Anti-corruption layer: ExtractionResult → FlowGraph mapper.

Domain Interaction Rule: depends on core/ only. Never imports from other domains.
Traces to: R-2.1–R-2.5 (input specification)
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class EndpointMetadata:
    http_method: str
    route: str
    framework: str  # "fastapi" | "flask"
    handler_function: str
    file_path: str


@dataclass
class RawNode:
    id: str
    label: str
    source_file: str
    line_start: int
    line_end: int | None = None
    raw_type: str = ""  # ast node type before classification


@dataclass
class RawEdge:
    source_id: str
    target_id: str
    label: str = ""
    edge_type: str = ""  # "call", "branch", "raise", "return"


@dataclass
class CoverageOverlay:
    covered_lines: dict[str, set[int]]  # file_path -> set of line numbers
    total_lines: int = 0
    covered_count: int = 0


@dataclass
class ExtractionResult:
    """Aggregate root for the Extraction bounded context."""
    raw_nodes: list[RawNode] = field(default_factory=list)
    raw_edges: list[RawEdge] = field(default_factory=list)
    endpoint_metadata: EndpointMetadata | None = None
    coverage_overlay: CoverageOverlay | None = None
