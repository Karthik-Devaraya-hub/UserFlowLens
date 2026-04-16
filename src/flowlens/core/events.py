"""Domain events — typed events emitted by pipeline phases for observability.

Events are fire-and-forget signals. No handler logic lives here.
The orchestrator and logging infrastructure subscribe to these.

Traces to: R-NEW-5.2 (logging per phase), R-6.3 (no silent path dropping)

GoT Trace:
  BRANCH — event-per-phase vs generic event with phase field
  SCORE  — typed events scored 0.90 (exhaustive pattern matching, IDE autocomplete)
  MERGE  — typed frozen dataclasses with common base; one per pipeline phase
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class DomainEvent:
    """Base class for all domain events."""

    event_type: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ExtractionCompleted(DomainEvent):
    """Emitted when Phase 0 (extraction) finishes.

    Traces to: R-NEW-5.2 (phase logging).
    """

    event_type: str = "extraction_completed"
    endpoint: str = ""
    node_count: int = 0
    edge_count: int = 0


@dataclass(frozen=True)
class ClassificationCompleted(DomainEvent):
    """Emitted when Phases 1–3 (classify, assign actors, annotate branches) finish.

    Traces to: R-NEW-5.2 (phase logging), R-5.1.1 (confidence tracked).
    """

    event_type: str = "classification_completed"
    classified_count: int = 0
    avg_confidence: float = 0.0
    conflicts_resolved: int = 0


@dataclass(frozen=True)
class GapAnalysisCompleted(DomainEvent):
    """Emitted when Phase 4–5 (exhaust conditions, close gaps) finish.

    Traces to: R-6.3 (no silent path dropping).
    """

    event_type: str = "gap_analysis_completed"
    gaps_found: int = 0
    gaps_closed: int = 0
    unhandled_remaining: int = 0
    iteration: int = 0


@dataclass(frozen=True)
class CoherenceValidated(DomainEvent):
    """Emitted when Phase 6 (validate coherence) finishes.

    Traces to: R-5.3.2 (re-examine on failure).
    """

    event_type: str = "coherence_validated"
    overall_score: float = 0.0
    checks_passed: int = 0
    checks_failed: int = 0
    will_loop: bool = False


@dataclass(frozen=True)
class ActorsAssigned(DomainEvent):
    """Emitted when Phase 2 (assign actors) finishes.

    Traces to: R-NEW-5.2 (phase logging), R-4.1.1 (sequence actors).
    """

    event_type: str = "actors_assigned"
    endpoint: str = ""
    actor_count: int = 0


@dataclass(frozen=True)
class BranchesAnnotated(DomainEvent):
    """Emitted when Phase 3 (annotate branches) finishes.

    Traces to: R-NEW-5.2 (phase logging), R-3.3–R-3.4 (path labeling).
    """

    event_type: str = "branches_annotated"
    endpoint: str = ""
    edge_count: int = 0
    low_confidence_count: int = 0


@dataclass(frozen=True)
class GapsDetected(DomainEvent):
    """Emitted when Phase 4 (exhaust conditions) identifies gaps.

    Traces to: R-6.3 (no silent path dropping).
    """

    event_type: str = "gaps_detected"
    endpoint: str = ""
    gap_count: int = 0
    critical_count: int = 0


@dataclass(frozen=True)
class GapsClosed(DomainEvent):
    """Emitted when Phase 5 (close gaps) finishes one iteration.

    Traces to: R-6.3 (no silent dropping), R-6.5 (escalation).
    """

    event_type: str = "gaps_closed"
    endpoint: str = ""
    remaining_count: int = 0
    iteration: int = 0


@dataclass(frozen=True)
class SynthesisCompleted(DomainEvent):
    """Emitted when Phase 7 (synthesize) finishes.

    Traces to: R-8.1–R-8.3 (test suggestions, security review).
    """

    event_type: str = "synthesis_completed"
    test_cases_generated: int = 0
    security_findings: int = 0


@dataclass(frozen=True)
class PipelineCompleted(DomainEvent):
    """Emitted when the entire pipeline successfully produces output.

    Traces to: R-5.3.1 (no output on failed checks — only emitted on success).
    """

    event_type: str = "pipeline_completed"
    endpoint: str = ""
    total_iterations: int = 0
    completeness_score: float = 0.0


@dataclass(frozen=True)
class PipelineFailed(DomainEvent):
    """Emitted when the pipeline cannot produce valid output.

    Traces to: R-5.3.1 (no output on failed checks).
    """

    event_type: str = "pipeline_failed"
    endpoint: str = ""
    reason: str = ""
    last_phase: str = ""
