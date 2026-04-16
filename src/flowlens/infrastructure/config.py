"""Configuration — loads settings from environment variables and TOML config file.

Traces to: R-NEW-9.2 (config via env/file, never hardcoded)

GoT Trace:
  BRANCH — considered pydantic-settings, dynaconf, plain dataclass + os.environ
  SCORE  — plain dataclass scored 0.90 (zero extra deps, sufficient for MVP)
  MERGE  — dataclass with env override pattern selected
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from enum import Enum, unique
from typing import Any


@unique
class Profile(str, Enum):
    """DI container profile controlling which adapters are wired.

    Traces to: IMPLEMENTATION_PLAN §2.2.1 (3 profiles).
    """

    FULL = "full"   # all adapters, multi-agent mode
    LITE = "lite"   # single-agent, cheaper LLM, no optimization
    TEST = "test"   # mock LLM gateway, in-memory checkpoint


@dataclass
class LLMConfig:
    """LLM provider configuration."""

    provider: str = "openai"
    model: str = "gpt-4o"
    api_key: str = ""
    temperature: float = 0.0
    max_tokens: int = 4096
    cost_budget_usd: float = 10.0  # R-NEW-9.1 (cost control)


@dataclass
class PipelineConfig:
    """Pipeline loop and convergence settings."""

    max_gap_iterations: int = 3
    max_coherence_iterations: int = 2
    coherence_threshold: float = 0.8


@dataclass
class FlowLensConfig:
    """Root configuration object.

    Traces to: R-NEW-9.2 (config via env/file, never hardcoded).
    """

    profile: Profile = Profile.FULL
    llm: LLMConfig = field(default_factory=LLMConfig)
    pipeline: PipelineConfig = field(default_factory=PipelineConfig)
    log_level: str = "INFO"
    checkpoint_dir: str = ".flowlens/checkpoints"

    @classmethod
    def from_env(cls) -> FlowLensConfig:
        """Create config from environment variables with sensible defaults.

        Env vars: FLOWLENS_PROFILE, FLOWLENS_LLM_PROVIDER, FLOWLENS_LLM_MODEL,
                  FLOWLENS_LLM_API_KEY, FLOWLENS_LOG_LEVEL, etc.
        """
        profile_str = os.environ.get("FLOWLENS_PROFILE", "full").lower()
        profile = Profile(profile_str) if profile_str in Profile.__members__.values() else Profile.FULL

        return cls(
            profile=profile,
            llm=LLMConfig(
                provider=os.environ.get("FLOWLENS_LLM_PROVIDER", "openai"),
                model=os.environ.get("FLOWLENS_LLM_MODEL", "gpt-4o"),
                api_key=os.environ.get("FLOWLENS_LLM_API_KEY", ""),
                temperature=float(os.environ.get("FLOWLENS_LLM_TEMPERATURE", "0.0")),
                max_tokens=int(os.environ.get("FLOWLENS_LLM_MAX_TOKENS", "4096")),
                cost_budget_usd=float(
                    os.environ.get("FLOWLENS_COST_BUDGET_USD", "10.0")
                ),
            ),
            pipeline=PipelineConfig(
                max_gap_iterations=int(
                    os.environ.get("FLOWLENS_MAX_GAP_ITERATIONS", "3")
                ),
                max_coherence_iterations=int(
                    os.environ.get("FLOWLENS_MAX_COHERENCE_ITERATIONS", "2")
                ),
                coherence_threshold=float(
                    os.environ.get("FLOWLENS_COHERENCE_THRESHOLD", "0.8")
                ),
            ),
            log_level=os.environ.get("FLOWLENS_LOG_LEVEL", "INFO"),
            checkpoint_dir=os.environ.get(
                "FLOWLENS_CHECKPOINT_DIR", ".flowlens/checkpoints"
            ),
        )
