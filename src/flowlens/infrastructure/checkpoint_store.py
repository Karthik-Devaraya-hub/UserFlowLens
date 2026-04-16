"""Checkpoint store — in-memory FlowGraph persistence implementing ICheckpointStore.

Traces to: R-NEW-5.1 (checkpointable state)

GoT Trace:
  BRANCH — SQLite, JSON files, in-memory dict
  SCORE  — in-memory scored 0.88 (simplest for MVP), JSON files 0.85, SQLite 0.80
  MERGE  — in-memory for Slice 2/test; file-based for production in Slice 4
"""

from __future__ import annotations

from flowlens.core.model.flow_graph import FlowGraph
from flowlens.core.model.value_objects import EndpointId


class InMemoryCheckpointStore:
    """In-memory checkpoint store for testing and development.

    Implements ICheckpointStore protocol.
    Uses FlowGraph.to_dict() / from_dict() for full serialization.
    Traces to: R-NEW-5.1 (checkpointable state).
    """

    def __init__(self) -> None:
        self._store: dict[str, dict] = {}

    def save(self, graph: FlowGraph, phase: str) -> None:
        """Persist a full snapshot of the FlowGraph for the given phase."""
        key = f"{graph.endpoint}::{phase}"
        self._store[key] = graph.to_dict()

    def load(
        self, endpoint: EndpointId, phase: str
    ) -> FlowGraph | None:
        """Restore a FlowGraph from the checkpoint for endpoint+phase."""
        key = f"{endpoint}::{phase}"
        data = self._store.get(key)
        if data is None:
            return None
        return FlowGraph.from_dict(data)

    def list_checkpoints(self, endpoint: EndpointId) -> list[str]:
        """Return all checkpoint phase names for the given endpoint."""
        prefix = f"{endpoint}::"
        return [
            key.removeprefix(prefix)
            for key in self._store
            if key.startswith(prefix)
        ]

    def delete(self, endpoint: EndpointId, phase: str) -> None:
        """Remove a checkpoint."""
        key = f"{endpoint}::{phase}"
        if key not in self._store:
            raise CheckpointNotFoundError(f"Checkpoint '{key}' not found")
        del self._store[key]


class CheckpointNotFoundError(Exception):
    """Raised when a requested checkpoint does not exist."""
