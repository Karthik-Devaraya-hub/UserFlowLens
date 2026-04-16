"""Orchestrator — supervisor agent logic for routing, merging, re-spawning, escalation.

Traces to: README Section 8 (multi-agent architecture)

GoT Trace:
  BRANCH — centralised orchestrator vs peer-to-peer agent mesh
  SCORE  — centralised scored 0.92 (deterministic routing, easier debugging)
  MERGE  — hub-and-spoke orchestrator with typed MessageEnvelope protocol
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from flowlens.core.model.flow_graph import FlowGraph
from flowlens.orchestration.convergence import ConvergenceChecker, ConvergenceConfig
from flowlens.orchestration.message_bus import (
    MessageBus,
    MessageEnvelope,
    MessageType,
)


@dataclass
class OrchestratorConfig:
    """Settings governing orchestrator behaviour.

    Traces to: IMPLEMENTATION_PLAN §2.2.2 (orchestrator decision logic).
    """

    convergence: ConvergenceConfig = field(default_factory=ConvergenceConfig)
    max_conflicts_before_escalate: int = 5
    """Escalate to human review if conflicts exceed this count."""


class Orchestrator:
    """Supervisor agent — routes tasks to sub-agents, collects results, decides loops.

    Responsibilities:
      1. Dispatch TASK_ASSIGN messages to registered sub-agents
      2. Collect RESULT / CONFLICT / GRAPH_PATCH messages
      3. Merge GoT candidates and resolve conflicts
      4. Decide loop continuation via ConvergenceChecker
      5. Escalate unresolvable conflicts to human review queue

    Traces to: R-6.3 (no silent path dropping), R-5.3.2 (re-examine on failure).
    """

    def __init__(
        self,
        bus: MessageBus,
        config: OrchestratorConfig | None = None,
    ) -> None:
        self._bus = bus
        self._config = config or OrchestratorConfig()
        self._checker = ConvergenceChecker(self._config.convergence)
        self._pending_conflicts: list[MessageEnvelope] = []

        # Subscribe to result channels
        self._bus.subscribe(MessageType.RESULT, self._handle_result)
        self._bus.subscribe(MessageType.CONFLICT, self._handle_conflict)
        self._bus.subscribe(MessageType.GRAPH_PATCH, self._handle_graph_patch)
        self._bus.subscribe(MessageType.ESCALATE, self._handle_escalate)

    # ── Task dispatching ────────────────────────────────────────────

    def dispatch_task(
        self,
        agent_id: str,
        payload: dict[str, Any],
        node_ids: tuple[str, ...] = (),
        iteration: int = 0,
    ) -> None:
        """Send a TASK_ASSIGN message to a specific sub-agent."""
        msg = MessageEnvelope(
            sender="orchestrator",
            recipient=agent_id,
            msg_type=MessageType.TASK_ASSIGN,
            payload=payload,
            node_ids=node_ids,
            iteration=iteration,
        )
        self._bus.publish(msg)

    # ── Loop decision helpers ───────────────────────────────────────

    def should_continue_gap_loop(self, graph: FlowGraph) -> bool:
        """Delegate to convergence checker for gap closure decision."""
        return self._checker.should_continue_gap_closure(graph)

    def should_continue_coherence_loop(
        self, coherence_score: float, iteration: int
    ) -> bool:
        """Delegate to convergence checker for coherence loop decision."""
        return self._checker.should_continue_coherence(coherence_score, iteration)

    # ── Message handlers ────────────────────────────────────────────

    def _handle_result(self, msg: MessageEnvelope) -> None:
        """Process a RESULT message from a sub-agent.

        Placeholder — real logic (GoT merge, confidence check) in Slice 4.
        """

    def _handle_conflict(self, msg: MessageEnvelope) -> None:
        """Queue a CONFLICT for resolution or escalation."""
        self._pending_conflicts.append(msg)
        if len(self._pending_conflicts) > self._config.max_conflicts_before_escalate:
            self._escalate_conflicts()

    def _handle_graph_patch(self, msg: MessageEnvelope) -> None:
        """Apply a direct graph mutation from a sub-agent.

        Placeholder — real patch application in Slice 4.
        """

    def _handle_escalate(self, msg: MessageEnvelope) -> None:
        """Record an escalation request for human review.

        Placeholder — real escalation queue in Slice 4.
        """

    def _escalate_conflicts(self) -> None:
        """Escalate pending conflicts that exceed threshold."""
        escalation = MessageEnvelope(
            sender="orchestrator",
            recipient="human_review",
            msg_type=MessageType.ESCALATE,
            payload={
                "reason": "conflict_threshold_exceeded",
                "conflict_count": len(self._pending_conflicts),
            },
        )
        self._bus.publish(escalation)
        self._pending_conflicts.clear()

    @property
    def pending_conflict_count(self) -> int:
        """Number of unresolved conflicts."""
        return len(self._pending_conflicts)
