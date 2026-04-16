"""ICheckpointStore — port for FlowGraph state persistence between pipeline phases.

Traces to: R-NEW-5.1 (checkpointable state)

GoT Trace:
  BRANCH — file-based vs DB-based vs in-memory checkpoint
  SCORE  — port abstraction scored 1.0 (adapter decides storage; all three viable)
  MERGE  — protocol port; concrete adapters provided by infrastructure layer
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from flowlens.core.model.flow_graph import FlowGraph
from flowlens.core.model.value_objects import EndpointId


@runtime_checkable
class ICheckpointStore(Protocol):
    """Port for persisting and restoring FlowGraph state."""

    def save(self, graph: FlowGraph, phase: str) -> None:
        """Persist the current graph state for the given phase."""
        ...

    def load(
        self, endpoint: EndpointId, phase: str
    ) -> FlowGraph | None:
        """Restore a graph from the latest checkpoint for endpoint+phase."""
        ...

    def list_checkpoints(self, endpoint: EndpointId) -> list[str]:
        """List all checkpoint phases stored for the given endpoint."""
        ...
