"""Convergence checker — gap closure loop and coherence loop termination logic.

Traces to: R-5.3.1 (no output on failed checks), R-5.3.2 (re-examine on failure)

GoT Trace:
  BRANCH — considered fixed iteration count vs adaptive convergence criteria
  SCORE  — adaptive scored 0.88 (avoids wasting iterations when already converged)
  MERGE  — adaptive with hard max_iterations safety cap selected
"""

from __future__ import annotations

from dataclasses import dataclass

from flowlens.core.model.flow_graph import FlowGraph


@dataclass
class ConvergenceConfig:
    """Configuration for pipeline loop termination.

    Traces to: R-5.3.2 (re-examine on coherence failure),
               IMPLEMENTATION_PLAN §2.2.2 (conditional edges).
    """

    max_gap_iterations: int = 3
    """Maximum iterations for the gap closure loop."""

    max_coherence_iterations: int = 2
    """Maximum iterations for the coherence validation loop."""

    coherence_threshold: float = 0.8
    """Minimum coherence score to pass validation (0.0–1.0)."""

    min_completeness_delta: float = 0.01
    """Minimum completeness improvement to justify another iteration."""


class ConvergenceChecker:
    """Decides whether gap closure and coherence loops should continue or exit.

    Used by the LangGraph conditional edges to determine next node.
    """

    def __init__(self, config: ConvergenceConfig | None = None) -> None:
        self.config = config or ConvergenceConfig()
        self._prev_completeness: float = 0.0

    def should_continue_gap_closure(self, graph: FlowGraph) -> bool:
        """Return True if the gap closure loop should run another iteration.

        Conditions to CONTINUE (all must be true):
        1. There are unhandled terminal nodes remaining
        2. GoT iteration < max_gap_iterations
        3. Completeness score improved by at least min_completeness_delta
        """
        has_unhandled = len(graph.terminal_nodes.unhandled) > 0
        under_max = graph.got_iteration < self.config.max_gap_iterations
        improving = (
            graph.completeness_score - self._prev_completeness
            >= self.config.min_completeness_delta
        )
        self._prev_completeness = graph.completeness_score
        return has_unhandled and under_max and improving

    def should_continue_coherence(
        self, coherence_score: float, iteration: int
    ) -> bool:
        """Return True if the coherence validation loop should re-examine.

        Conditions to CONTINUE (all must be true):
        1. coherence_score < coherence_threshold
        2. iteration < max_coherence_iterations
        """
        below_threshold = coherence_score < self.config.coherence_threshold
        under_max = iteration < self.config.max_coherence_iterations
        return below_threshold and under_max

    def reset(self) -> None:
        """Reset state for a new pipeline run."""
        self._prev_completeness = 0.0
