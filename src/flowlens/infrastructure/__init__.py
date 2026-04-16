"""Infrastructure — concrete adapters for cross-cutting concerns.

Implements core/ports interfaces with concrete technology choices.
Contains: Config, DI Container, LLM Gateway (LiteLLM), Checkpoint Store, Logging.

Domain Interaction Rule: implements core/ports protocols. No business logic here.
Traces to: R-7.3 (provider independence), R-NEW-9.1 (cost control), R-NEW-9.2 (configuration)
"""
