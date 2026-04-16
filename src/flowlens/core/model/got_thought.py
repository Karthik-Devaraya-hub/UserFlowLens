"""GoTThought — value object representing a single Graph-of-Thought reasoning candidate.

Generated during GoT BRANCH operations, scored during SCORE, and
collapsed during MERGE. Preserves rationale for audit trail.

Traces to: README Section 6 (GoT integration)

GoT Trace:
  BRANCH — thought is itself a GoT artefact; self-referential design validated
  SCORE  — confidence 0.95 (clean separation of GoT metadata from domain data)
  MERGE  — frozen dataclass chosen for immutability (value object semantics)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(frozen=True)
class GoTThought:
    """A single reasoning candidate produced by a GoT BRANCH operation.

    Value object — immutable, compared by value.
    """

    thought_id: str
    """Unique identifier for this thought (e.g. 'got-branch-3-candidate-1')."""

    content: str
    """The reasoning text or proposed classification."""

    confidence: float
    """Score assigned during SCORE operation (0.0–1.0)."""

    rationale: str
    """Explanation of why this candidate was proposed."""

    source_agent: str = ""
    """Agent that produced this thought (empty if single-agent mode)."""

    iteration: int = 0
    """GoT iteration that spawned this thought."""

    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    """Timestamp of creation."""

    merged_into: str | None = None
    """If this thought was merged, the ID of the winning thought."""

    def is_winner(self) -> bool:
        """Return True if this thought was selected as the merge winner."""
        return self.merged_into is None and self.confidence > 0.0
