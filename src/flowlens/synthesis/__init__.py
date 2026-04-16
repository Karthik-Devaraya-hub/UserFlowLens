"""Synthesis domain — generates actionable artifacts from analyzed flows.

Bounded context: SynthesisReport aggregate.
Services: TestSuggester, SecurityReviewer.

Domain Interaction Rule: depends on core/ only. Never imports from other domains.
Traces to: R-8.1–R-8.3 (test suggestions, security annotations)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from flowlens.core.model.enums import PathType, Severity


@dataclass
class TestCaseDescription:
    path_id: str
    input_conditions: dict[str, Any] = field(default_factory=dict)
    expected_outcome: str = ""
    flow_path: list[str] = field(default_factory=list)
    path_type: PathType = PathType.DESIRED


@dataclass
class SecurityFinding:
    node_id: str
    risk_category: str = ""
    description: str = ""
    severity: Severity = Severity.MEDIUM


@dataclass
class CompletenessSummary:
    total_paths: int = 0
    desired_count: int = 0
    undesirable_count: int = 0
    missing_count: int = 0
    completeness_score: float = 0.0


@dataclass
class SynthesisReport:
    """Aggregate root for the Synthesis bounded context."""
    test_cases: list[TestCaseDescription] = field(default_factory=list)
    security_findings: list[SecurityFinding] = field(default_factory=list)
    completeness_summary: CompletenessSummary | None = None
