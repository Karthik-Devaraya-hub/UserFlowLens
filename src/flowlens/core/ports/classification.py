"""IClassifier — port for node/edge classification services.

Traces to: R-1.2 (classify paths), R-5.1.1 (confidence)

GoT Trace:
  BRANCH — considered separate NodeClassifier/EdgeClassifier ports vs unified
  SCORE  — unified scored 0.85, separate scored 0.80 (more DI complexity)
  MERGE  — unified IClassifier selected; batch classify + conflict resolution
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from flowlens.classification import Classification
from flowlens.core.model.flow_graph import FlowGraph


@runtime_checkable
class IClassifier(Protocol):
    """Port for classifying nodes and edges in the flow graph."""

    def classify_nodes(
        self, graph: FlowGraph, node_ids: list[str]
    ) -> list[Classification]:
        """Classify a batch of nodes, returning one Classification per node."""
        ...

    def resolve_conflict(
        self, candidates: list[Classification]
    ) -> Classification:
        """Resolve conflicting classifications into a single winner."""
        ...
