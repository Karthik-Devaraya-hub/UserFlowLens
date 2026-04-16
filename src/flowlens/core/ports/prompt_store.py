"""IPromptStore — port for compiled prompt persistence and versioning.

Traces to: R-7.1 (improve over time), R-NEW-7.5 (prompt versioning)

GoT Trace:
  BRANCH — file-based vs DB-based prompt storage
  SCORE  — port abstraction scored 1.0 (adapter decides storage backend)
  MERGE  — protocol port; concrete adapter in optimization/prompt_store.py
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class IPromptStore(Protocol):
    """Port for persisting and loading compiled DSPy prompts."""

    def save_compiled(
        self, signature_name: str, compiled: bytes, version: int
    ) -> None:
        """Persist a compiled prompt for the given signature."""
        ...

    def load_compiled(
        self, signature_name: str
    ) -> tuple[bytes, int] | None:
        """Load the latest compiled prompt and its version, or None."""
        ...

    def list_signatures(self) -> list[str]:
        """Return all signature names that have compiled prompts stored."""
        ...
