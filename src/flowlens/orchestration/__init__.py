"""Orchestration domain — LangGraph pipeline, sub-agent management, convergence.

Bounded context: Pipeline state (LangGraph StateGraph).
Services: Pipeline, Orchestrator, AgentRegistry, MessageBus, ConvergenceChecker.

Domain Interaction Rule: depends on domain services via core/ports only.
Traces to: R-5.3.1–R-5.3.2 (self-verification loops), R-NEW-5.1 (checkpointable state)
"""
