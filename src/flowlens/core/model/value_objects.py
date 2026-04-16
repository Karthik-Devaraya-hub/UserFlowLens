"""Additional value objects used across the FlowLens domain.

Traces to: R-3.1.1 (FlowPath), R-2.2.1 (InputValidationResult),
           Slice 3 §3.2.4 (DTOs & Events)

GoT Trace:
  BRANCH — separate files per VO vs single value_objects module
  SCORE  — single module scored 0.88 (collocated, fewer imports)
  MERGE  — single value_objects.py for small cross-cutting VOs
"""

from __future__ import annotations

from dataclasses import dataclass

from flowlens.core.model.enums import PathType


@dataclass(frozen=True)
class EndpointId:
    """Unique identifier for a REST endpoint.

    Traces to: R-2.1.1 (endpoint specification)
    """

    method: str
    route: str

    def __str__(self) -> str:
        return f"{self.method} {self.route}"


@dataclass(frozen=True)
class FlowPath:
    """Ordered sequence of node IDs forming a single execution path.

    Traces to: R-3.1.1 (flow = ordered node sequence)
    """

    node_ids: tuple[str, ...]
    path_type: PathType = PathType.UNKNOWN
    score: float = 0.0


@dataclass(frozen=True)
class InputValidationResult:
    """Result of validating source input before extraction.

    Traces to: R-2.2.1 (valid Python input), R-NEW-2.1 (file access check)
    """

    valid: bool
    errors: tuple[str, ...] = ()


@dataclass(frozen=True)
class EdgeAnnotation:
    """Annotation output from branch annotator for a single edge.

    Traces to: R-3.3–R-3.4 (path labeling)
    """

    edge_source: str
    edge_target: str
    path_type: PathType = PathType.UNKNOWN
    condition_label: str = ""
    condition_vars: tuple[str, ...] = ()
    confidence: float = 0.0
