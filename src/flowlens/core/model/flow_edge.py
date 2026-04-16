"""FlowEdge — value object representing a control flow transition between nodes.

Immutable. Carries path type classification, condition label, and
the boolean condition variables that drive branching.

Traces to: R-3.2.2 (all branches identified), R-4.2.3 (condition on each transition)

GoT Trace:
  BRANCH — considered mutable entity vs frozen value object
  SCORE  — frozen VO scored 0.92 (edges are facts, not evolving state)
  MERGE  — frozen dataclass selected; condition_vars as tuple for hashability
"""

from __future__ import annotations

from dataclasses import dataclass, field

from flowlens.core.model.enums import PathType


@dataclass(frozen=True)
class FlowEdge:
    """An immutable transition between two FlowNodes.

    Value object — identity defined by (source, target, label).
    """

    source: str
    """Node ID of the origin node."""

    target: str
    """Node ID of the destination node."""

    label: str = ""
    """Human-readable description of the transition (e.g. 'raises ValueError')."""

    path_type: PathType = PathType.UNKNOWN
    """Classification of this path segment."""

    condition_vars: tuple[str, ...] = field(default_factory=tuple)
    """Boolean condition variables that guard this transition (for truth-table analysis)."""
