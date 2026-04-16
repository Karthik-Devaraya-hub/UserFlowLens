"""CLI adapter — user-facing command line interface.

Thin adapter over the library API. Parses arguments, invokes pipeline, writes output.
Domain Interaction Rule: depends on orchestration and infrastructure. No business logic.
Traces to: R-NEW-1.2 (CLI interface)
"""
