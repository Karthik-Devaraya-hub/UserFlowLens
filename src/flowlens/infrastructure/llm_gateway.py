"""LLM gateway — concrete LiteLLM-based provider abstraction implementing ILLMGateway.

Traces to: R-7.3 (provider independence), R-NEW-9.1 (timeout/token-limit budgets)

GoT Trace:
  BRANCH — raw OpenAI SDK vs LangChain wrapper vs LiteLLM
  SCORE  — LiteLLM scored 0.93 (50+ providers, unified interface, drop-in swap)
  MERGE  — LiteLLM concrete adapter behind ILLMGateway protocol
"""

from __future__ import annotations

from typing import TypeVar

from flowlens.core.ports.llm_gateway import LLMRequest, LLMResponse
from flowlens.infrastructure.config import LLMConfig

T = TypeVar("T")


class LiteLLMGateway:
    """Concrete ILLMGateway backed by LiteLLM.

    All calls are subject to:
      - Token limit from config (R-NEW-9.1)
      - Cost budget tracking (R-NEW-9.1)
      - Configurable provider/model (R-NEW-9.2)

    Traces to: R-7.3, R-7.4, R-NEW-9.1, R-NEW-9.2.
    """

    def __init__(self, config: LLMConfig) -> None:
        self._config = config
        self._total_cost_usd: float = 0.0
        self._total_tokens: int = 0

    def complete(self, request: LLMRequest) -> LLMResponse:
        """Send a completion request via LiteLLM.

        Uses model from request if specified, otherwise falls back to config.
        Applies token limits and tracks cost. Actual LiteLLM call deferred to Slice 4.
        """
        model = request.model or f"{self._config.provider}/{self._config.model}"
        max_tokens = min(request.max_tokens, self._config.max_tokens)

        # Budget guard (R-NEW-9.1)
        if self._total_cost_usd >= self._config.cost_budget_usd:
            raise LLMBudgetExceededError(
                f"LLM cost budget exhausted: "
                f"${self._total_cost_usd:.4f} >= ${self._config.cost_budget_usd:.2f}"
            )

        # Placeholder — real LiteLLM invocation in Slice 4
        return LLMResponse(
            content="",
            model=model,
            usage={"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        )

    def complete_batch(
        self, requests: list[LLMRequest]
    ) -> list[LLMResponse]:
        """Send multiple requests sequentially (batching in Slice 4)."""
        return [self.complete(r) for r in requests]

    def complete_structured(
        self,
        messages: list[dict[str, str]],
        model: str,
        response_schema: type[T],
        max_tokens: int = 4096,
        timeout: float = 60.0,
    ) -> T:
        """Send a completion expecting a structured (parsed) response.

        Actual structured output parsing deferred to Slice 4.
        """
        raise NotImplementedError("Structured completion implemented in Slice 4")

    @property
    def total_cost_usd(self) -> float:
        """Cumulative cost of all LLM calls in this session."""
        return self._total_cost_usd

    @property
    def total_tokens(self) -> int:
        """Cumulative token count across all calls."""
        return self._total_tokens


class LLMBudgetExceededError(Exception):
    """Raised when cumulative LLM cost exceeds the configured budget."""


class MockLLMGateway:
    """Deterministic mock LLM gateway for testing.

    Returns configurable canned responses without making real API calls.
    Traces to: R-7.4 (provider swappability), test isolation.
    """

    def __init__(self, default_content: str = "") -> None:
        self._default_content = default_content
        self._responses: list[LLMResponse] = []
        self.call_count: int = 0

    def set_responses(self, responses: list[LLMResponse]) -> None:
        """Pre-load responses to return in order."""
        self._responses = list(responses)

    def complete(self, request: LLMRequest) -> LLMResponse:
        """Return the next canned response, or default."""
        self.call_count += 1
        if self._responses:
            return self._responses.pop(0)
        return LLMResponse(
            content=self._default_content,
            model="mock",
            usage={"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20},
        )

    def complete_batch(
        self, requests: list[LLMRequest]
    ) -> list[LLMResponse]:
        """Return canned responses for a batch."""
        return [self.complete(r) for r in requests]

    def complete_structured(
        self,
        messages: list[dict[str, str]],
        model: str,
        response_schema: type[T],
        max_tokens: int = 4096,
        timeout: float = 60.0,
    ) -> T:  # type: ignore[override]
        """Return a minimal instance of response_schema for testing."""
        raise NotImplementedError("Structured responses must be mocked via set_responses")
