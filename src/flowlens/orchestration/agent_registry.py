"""Agent registry — sub-agent registration, spawning, and health check.

Traces to: README Section 8.2 (agent inventory)

GoT Trace:
  BRANCH — static registry vs dynamic agent discovery vs plugin-based
  SCORE  — static registry scored 0.90 (predictable, auditable, fail-fast)
  MERGE  — explicit register/spawn pattern; agents are callables with typed protocol
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, unique
from typing import Any, Callable, Protocol

from flowlens.orchestration.message_bus import MessageEnvelope


@unique
class AgentStatus(str, Enum):
    """Runtime status of a registered agent."""

    IDLE = "idle"
    BUSY = "busy"
    ERROR = "error"
    STOPPED = "stopped"


class AgentCallable(Protocol):
    """Protocol that all sub-agents must satisfy."""

    def handle(self, message: MessageEnvelope) -> MessageEnvelope:
        """Process an incoming message and return a result envelope."""
        ...


@dataclass
class AgentDescriptor:
    """Metadata describing a registered sub-agent."""

    agent_id: str
    """Unique identifier (e.g. 'extraction_agent', 'classifier_agent')."""

    callable: AgentCallable
    """The agent implementation."""

    tier: str = "standard"
    """Cost tier: 'cheap' (GPT-3.5-level), 'standard' (GPT-4-level), 'premium'."""

    status: AgentStatus = AgentStatus.IDLE
    """Current runtime status."""

    invocation_count: int = 0
    """Total invocations since registration."""

    last_error: str | None = None
    """Last error message if status is ERROR."""


class AgentRegistry:
    """Registry for sub-agent lifecycle management.

    Supports:
      - Registration with deduplication
      - Spawning (invoking) agents by ID
      - Health/status querying

    Traces to: README Section 8.2, IMPLEMENTATION_PLAN §2.2.11.
    """

    def __init__(self) -> None:
        self._agents: dict[str, AgentDescriptor] = {}

    def register(self, descriptor: AgentDescriptor) -> None:
        """Register a sub-agent. Raises if ID already registered."""
        if descriptor.agent_id in self._agents:
            raise ValueError(
                f"Agent '{descriptor.agent_id}' is already registered"
            )
        self._agents[descriptor.agent_id] = descriptor

    def unregister(self, agent_id: str) -> None:
        """Remove a sub-agent from the registry."""
        if agent_id not in self._agents:
            raise KeyError(f"Agent '{agent_id}' not found in registry")
        del self._agents[agent_id]

    def spawn(self, agent_id: str, message: MessageEnvelope) -> MessageEnvelope:
        """Invoke a registered agent with a message envelope.

        Updates status and invocation count. Captures errors.
        """
        descriptor = self._agents.get(agent_id)
        if descriptor is None:
            raise KeyError(f"Agent '{agent_id}' not found in registry")

        descriptor.status = AgentStatus.BUSY
        descriptor.invocation_count += 1
        try:
            result = descriptor.callable.handle(message)
            descriptor.status = AgentStatus.IDLE
            return result
        except Exception as exc:
            descriptor.status = AgentStatus.ERROR
            descriptor.last_error = str(exc)
            raise

    def get_status(self, agent_id: str) -> AgentStatus:
        """Query the current status of a registered agent."""
        descriptor = self._agents.get(agent_id)
        if descriptor is None:
            raise KeyError(f"Agent '{agent_id}' not found in registry")
        return descriptor.status

    def list_agents(self) -> list[AgentDescriptor]:
        """Return all registered agent descriptors."""
        return list(self._agents.values())

    def agent_ids(self) -> list[str]:
        """Return all registered agent IDs."""
        return list(self._agents.keys())
