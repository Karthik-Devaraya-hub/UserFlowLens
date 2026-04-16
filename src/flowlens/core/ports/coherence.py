"""ICoherenceValidator — port for cross-layer coherence validation.

Traces to: R-5.2 (cross-view coherence), R-5.3 (self-verification)

GoT Trace:
  BRANCH — per-rule ports vs single validator with internal rules
  SCORE  — single validator scored 0.91 (rules change frequently, one port simpler)
  MERGE  — single ICoherenceValidator with validate() returning structured result
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

from flowlens.core.model.flow_graph import FlowGraph


@dataclass
class CoherenceCheck:
    """Result of a single coherence rule evaluation."""

    rule_name: str
    passed: bool
    message: str = ""
    affected_node_ids: list[str] = field(default_factory=list)


@dataclass
class CoherenceReport:
    """Aggregate result of all coherence checks.

    Traces to: R-5.2.1–R-5.2.4 (individual rules), R-5.3.3 (overall score).
    """

    checks_passed: list[CoherenceCheck] = field(default_factory=list)
    checks_failed: list[CoherenceCheck] = field(default_factory=list)
    overall_score: float = 0.0
    gradient: str | None = None  # TextGrad output for failed checks

    @property
    def is_coherent(self) -> bool:
        """True if all checks passed."""
        return len(self.checks_failed) == 0


@runtime_checkable
class ICoherenceValidator(Protocol):
    """Port for validating cross-layer coherence of the flow graph."""

    def validate(self, graph: FlowGraph) -> CoherenceReport:
        """Run all coherence rules and return a consolidated report."""
        ...

    def compute_gradient(self, report: CoherenceReport) -> str | None:
        """Generate a TextGrad gradient for failed coherence checks.

        Returns an actionable fix description, or None if no gradient needed.
        """
        ...
