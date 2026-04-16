"""Message bus — typed message routing between orchestrator and sub-agents.

Traces to: README Section 8.3 (agent communication), R-6.3 (no silent path dropping)

GoT Trace:
  BRANCH — 3 designs: direct function calls, event-driven bus, typed envelope protocol
  SCORE  — typed envelope scored 0.93 (serializable, auditable, supports multi-agent)
  MERGE  — MessageEnvelope with 6 typed message types; in-process bus with handlers
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum, unique
from typing import Any, Callable


@unique
class MessageType(str, Enum):
    """Types of messages exchanged between orchestrator and agents.

    Traces to: IMPLEMENTATION_PLAN §2.2.11 (agent message protocol).
    """

    TASK_ASSIGN = "task_assign"       # orchestrator → sub-agent
    RESULT = "result"                 # sub-agent → orchestrator
    GRAPH_PATCH = "graph_patch"       # sub-agent → FlowGraph (direct write)
    CONFLICT = "conflict"             # sub-agent → orchestrator (needs resolution)
    GRADIENT = "gradient"             # coherence agent → specific layer agent
    ESCALATE = "escalate"             # any agent → human review queue


@dataclass(frozen=True)
class MessageEnvelope:
    """Typed, serializable message envelope for inter-agent communication.

    Traces to: R-6.3 (no silent path dropping — every message is tracked).
    """

    sender: str
    """Agent ID of the sender."""

    recipient: str
    """Agent ID, 'orchestrator', or 'shared_store'."""

    msg_type: MessageType
    """Discriminator for payload interpretation."""

    payload: dict[str, Any] = field(default_factory=dict)
    """Typed per msg_type — contents depend on message type."""

    node_ids: tuple[str, ...] = field(default_factory=tuple)
    """FlowGraph node IDs this message pertains to."""

    confidence: float = 0.0
    """Confidence level for RESULT messages."""

    iteration: int = 0
    """GoT iteration this message belongs to."""

    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    """Creation timestamp."""

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a plain dict for logging / persistence."""
        return {
            "sender": self.sender,
            "recipient": self.recipient,
            "msg_type": self.msg_type.value,
            "payload": self.payload,
            "node_ids": list(self.node_ids),
            "confidence": self.confidence,
            "iteration": self.iteration,
            "timestamp": self.timestamp.isoformat(),
        }


# Type alias for message handlers
MessageHandler = Callable[[MessageEnvelope], None]


class MessageBus:
    """In-process message bus for routing MessageEnvelopes to handlers.

    Supports subscribe/publish pattern. All messages are logged for audit trail.
    """

    def __init__(self) -> None:
        self._handlers: dict[MessageType, list[MessageHandler]] = {
            mt: [] for mt in MessageType
        }
        self._history: list[MessageEnvelope] = []

    def subscribe(self, msg_type: MessageType, handler: MessageHandler) -> None:
        """Register a handler for a specific message type."""
        self._handlers[msg_type].append(handler)

    def publish(self, message: MessageEnvelope) -> None:
        """Dispatch a message to all subscribed handlers and record in history."""
        self._history.append(message)
        for handler in self._handlers.get(message.msg_type, []):
            handler(message)

    def history(self, msg_type: MessageType | None = None) -> list[MessageEnvelope]:
        """Return message history, optionally filtered by type."""
        if msg_type is None:
            return list(self._history)
        return [m for m in self._history if m.msg_type == msg_type]

    def clear_history(self) -> None:
        """Clear message history (testing utility)."""
        self._history.clear()
