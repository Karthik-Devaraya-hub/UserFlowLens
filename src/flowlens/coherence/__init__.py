"""Coherence domain — validates cross-layer consistency of output representations.

Bounded context: CoherenceReport aggregate.
Rules: actor_coherence, branch_coherence, terminal_coherence, security_coherence.

Domain Interaction Rule: depends on core/ only. Never imports from other domains.
Traces to: R-5.2 (cross-view coherence), R-5.3 (self-verification), R-4.4.3 (no contradictions)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, unique


@unique
class CoherenceRuleName(str, Enum):
    """Names of the four cross-layer coherence checks.

    Traces to: R-5.2.1–R-5.2.4.
    """

    ACTOR_COHERENCE = "actor_coherence"
    BRANCH_COHERENCE = "branch_coherence"
    TERMINAL_COHERENCE = "terminal_coherence"
    SECURITY_COHERENCE = "security_coherence"


@dataclass
class CoherenceCheckResult:
    """Outcome of a single coherence rule evaluation."""

    rule: CoherenceRuleName
    passed: bool
    message: str = ""
    affected_node_ids: list[str] = field(default_factory=list)


@dataclass
class CoherenceSession:
    """Aggregate root for the Coherence bounded context.

    Collects results from each rule and computes an overall score.
    Traces to: R-5.2.1–R-5.2.4, R-5.3.3 (overall score).
    """

    checks_passed: list[CoherenceCheckResult] = field(default_factory=list)
    checks_failed: list[CoherenceCheckResult] = field(default_factory=list)
    overall_score: float = 0.0
    gradient_feedback: str | None = None  # TextGrad output for failed checks
    iteration: int = 0

    @property
    def is_coherent(self) -> bool:
        """True when all checks passed."""
        return len(self.checks_failed) == 0

    def record_check(self, result: CoherenceCheckResult) -> None:
        """Record a check result and recompute the overall score."""
        if result.passed:
            self.checks_passed.append(result)
        else:
            self.checks_failed.append(result)
        self._recompute_score()

    def _recompute_score(self) -> None:
        total = len(self.checks_passed) + len(self.checks_failed)
        self.overall_score = len(self.checks_passed) / total if total else 0.0
