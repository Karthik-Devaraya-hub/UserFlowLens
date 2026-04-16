"""FlowNode — entity representing a single step in an API execution flow.

Carries classification, confidence, actor assignment, coverage status,
GoT reasoning candidates, and arbitrary annotations.

Traces to: R-3.1.4 (identifiable code unit), R-5.1.1 (confidence per node)

GoT Trace:
  BRANCH — considered immutable VO vs mutable entity
  SCORE  — entity scored 0.95 (nodes evolve through classification phases)
  MERGE  — mutable dataclass chosen; GoT candidates attach as list for BRANCH/MERGE ops
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from flowlens.core.model.enums import ActorType, CoverageStatus, NodeType
from flowlens.core.model.got_thought import GoTThought


@dataclass
class SourceRef:
    """Value object pointing to a location in source code.

    Traces to: R-4.1.2 (source traceability)
    """

    file_path: str
    line_start: int
    line_end: int | None = None
    function_name: str = ""

    def __str__(self) -> str:
        loc = f"{self.file_path}:{self.line_start}"
        if self.line_end and self.line_end != self.line_start:
            loc += f"-{self.line_end}"
        return loc


@dataclass
class FlowNode:
    """A single identifiable step in an API execution flow.

    Entity — identity defined by ``id``, mutable through pipeline phases.
    """

    id: str
    """Unique node identifier (e.g. 'n-001')."""

    label: str
    """Human-readable description (e.g. 'validate_credentials()')."""

    node_type: NodeType = NodeType.UNKNOWN
    """Classification of this node."""

    source_ref: SourceRef | None = None
    """Location in source code (None for injected gap nodes)."""

    actor: ActorType = ActorType.HANDLER
    """Actor responsible for this step in sequence diagrams."""

    http_status: int | None = None
    """HTTP status code (set on terminal response nodes)."""

    coverage: CoverageStatus = CoverageStatus.UNKNOWN
    """Test coverage status."""

    confidence: float = 0.0
    """Classification confidence (0.0–1.0). Traces to R-5.1.1."""

    got_candidates: list[GoTThought] = field(default_factory=list)
    """GoT BRANCH candidates attached during classification."""

    annotations: dict[str, Any] = field(default_factory=dict)
    """Extensible metadata (framework-specific, security flags, etc.)."""

    def winning_thought(self) -> GoTThought | None:
        """Return the highest-confidence GoT candidate, or None."""
        if not self.got_candidates:
            return None
        return max(self.got_candidates, key=lambda t: t.confidence)

    def is_terminal(self) -> bool:
        """Return True if this node is a return or raise (terminal in flow)."""
        return self.node_type in (NodeType.RETURN, NodeType.RAISE)
