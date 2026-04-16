"""Optimization domain — manages prompt improvement lifecycle.

Bounded context: OptimizationState aggregate.
Services: DSPyCompiler, GEPAScorer, OPROOptimizer, PromptStore.

Domain Interaction Rule: depends on core/ only. Never imports from other domains.
Traces to: R-7.1 (improve over time), R-7.2 (no manual editing), R-NEW-7.5 (prompt versioning)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class CompiledSignature:
    name: str
    version: int = 0
    compiled_prompt: str = ""
    accuracy: float = 0.0


@dataclass
class AccuracyRecord:
    signature_name: str
    version: int
    accuracy: float
    evaluated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class OptimizationState:
    """Aggregate root for the Optimization bounded context."""
    compiled_signatures: dict[str, CompiledSignature] = field(default_factory=dict)
    compilation_version: int = 0
    accuracy_history: list[AccuracyRecord] = field(default_factory=list)
    last_compiled: datetime | None = None
