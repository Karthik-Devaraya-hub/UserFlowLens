"""Classification domain — types nodes and edges using LLM + GoT reasoning.

Bounded context: ClassificationSession aggregate.
Services: NodeClassifier, ActorAssigner, BranchAnnotator, ConflictMerger.
GoT operations: branch_node, score_candidates, merge_nodes.

Domain Interaction Rule: depends on core/ only. Never imports from other domains.
Traces to: R-1.2 (classify paths), R-3.3–R-3.4 (path labeling), R-5.1.1 (confidence)
"""

from __future__ import annotations

from dataclasses import dataclass, field

from flowlens.core.model.enums import NodeType


@dataclass
class Classification:
    node_type: NodeType
    confidence: float
    rationale: str = ""


@dataclass
class ClassificationConflict:
    node_id: str
    candidates: list[Classification] = field(default_factory=list)
    resolved: bool = False
    resolution_rationale: str = ""


@dataclass
class MergeDecision:
    node_id: str
    winner: Classification | None = None
    losers: list[Classification] = field(default_factory=list)
    merge_strategy: str = ""  # "highest_confidence", "got_merge", "manual"


@dataclass
class ClassificationSession:
    """Aggregate root for the Classification bounded context."""
    target_nodes: list[str] = field(default_factory=list)
    classified: dict[str, Classification] = field(default_factory=dict)
    conflicts: list[ClassificationConflict] = field(default_factory=list)
    merge_decisions: list[MergeDecision] = field(default_factory=list)
