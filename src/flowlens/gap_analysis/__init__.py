"""Gap analysis domain — finds and classifies missing execution paths.

Bounded context: GapReport aggregate.
Services: ConditionExtractor, TruthTableBuilder, GapDetector, GapCloser, SeverityClassifier.

Domain Interaction Rule: depends on core/ only. Never imports from other domains.
Traces to: R-3.5 (missing paths), R-6.1–R-6.5 (gap handling)
"""

from __future__ import annotations

from dataclasses import dataclass, field

from flowlens.core.model.enums import GapType, Severity


@dataclass
class TruthTableRow:
    conditions: dict[str, bool] = field(default_factory=dict)
    has_matching_path: bool = False
    matching_edge_labels: list[str] = field(default_factory=list)


@dataclass
class TruthTable:
    condition_variables: list[str] = field(default_factory=list)
    rows: list[TruthTableRow] = field(default_factory=list)


@dataclass
class GapRow:
    conditions: dict[str, bool] = field(default_factory=dict)
    severity: Severity = Severity.MEDIUM
    gap_type: GapType = GapType.DEVELOPER_OMISSION
    description: str = ""
    recommended_handler: str | None = None


@dataclass
class GapReport:
    """Aggregate root for the Gap Analysis bounded context."""
    condition_variables: list[str] = field(default_factory=list)
    truth_table: TruthTable | None = None
    covered_rows: list[TruthTableRow] = field(default_factory=list)
    gap_rows: list[GapRow] = field(default_factory=list)
    injected_node_ids: list[str] = field(default_factory=list)
