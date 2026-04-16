"""ILLMGateway — port for LLM provider abstraction.

All LLM calls go through this port. Concrete adapters implement provider-specific logic.
Traces to: R-7.3 (provider independence), R-7.4 (provider swappability), R-NEW-9.1 (cost control)

GoT Trace:
  BRANCH — direct provider SDKs vs LiteLLM wrapper vs custom abstraction
  SCORE  — LiteLLM wrapper scored 0.93 (50+ providers, drop-in replacement)
  MERGE  — protocol port with LiteLLM concrete adapter in infrastructure
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, TypeVar, runtime_checkable

T = TypeVar("T")


@dataclass(frozen=True)
class LLMRequest:
    """Value object encapsulating an LLM call request."""

    messages: list[dict[str, str]]
    model: str = ""
    temperature: float = 0.0
    max_tokens: int = 4096
    timeout: float = 60.0
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class LLMResponse:
    """Value object encapsulating an LLM call response."""

    content: str
    model: str = ""
    usage: dict[str, int] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class ILLMGateway(Protocol):
    """Port for sending requests to language models.

    Traces to: R-7.3 (provider independence), R-NEW-9.1 (cost budgets).
    """

    def complete(self, request: LLMRequest) -> LLMResponse:
        """Send a completion request and return the response."""
        ...

    def complete_batch(
        self, requests: list[LLMRequest]
    ) -> list[LLMResponse]:
        """Send multiple requests (may batch for efficiency)."""
        ...

    def complete_structured(
        self,
        messages: list[dict[str, str]],
        model: str,
        response_schema: type[T],
        max_tokens: int = 4096,
        timeout: float = 60.0,
    ) -> T:
        """Send a completion expecting a structured (parsed) response."""
        ...
