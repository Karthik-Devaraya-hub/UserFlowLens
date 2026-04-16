"""Coherence validator — runs all coherence checks and aggregates results.

Traces to: R-5.2.4 (coherence before output), R-5.3.1 (no output on failure)

GoT Trace:
  BRANCH — sequential rule execution vs parallel vs short-circuit
  SCORE  — sequential 0.91 (deterministic, full audit trail)
  MERGE  — run all rules, aggregate into CoherenceReport, return
"""

from __future__ import annotations

from flowlens.coherence import CoherenceCheckResult, CoherenceRuleName, CoherenceSession
from flowlens.coherence.coherence_rules import ALL_RULES
from flowlens.core.model.flow_graph import FlowGraph
from flowlens.core.ports.coherence import CoherenceCheck, CoherenceReport
from flowlens.core.ports.llm_gateway import ILLMGateway, LLMRequest


class CoherenceValidator:
    """Orchestrates all coherence rule evaluations and aggregates results.

    Implements ICoherenceValidator protocol.
    Traces to: R-5.2.1–R-5.2.4, R-5.3.1–R-5.3.3.
    """

    def __init__(self, llm: ILLMGateway) -> None:
        self._llm = llm

    def validate(self, graph: FlowGraph) -> CoherenceReport:
        """Run all coherence rules and return a consolidated report.

        Traces to: R-5.2.1–R-5.2.4, R-5.3.3 (overall score)
        """
        report = CoherenceReport()
        total = len(ALL_RULES)
        for rule_fn in ALL_RULES:
            check: CoherenceCheck = rule_fn(graph)
            if check.passed:
                report.checks_passed.append(check)
            else:
                report.checks_failed.append(check)
        report.overall_score = (
            len(report.checks_passed) / total if total else 0.0
        )
        return report

    def compute_gradient(
        self, report: CoherenceReport
    ) -> str | None:
        """Generate a TextGrad-style gradient for failed coherence checks.

        Summarises what needs to change to make the graph coherent.
        Returns None if all checks passed.
        Traces to: R-5.3 (self-verification gradient)
        """
        if not report.checks_failed:
            return None
        failing_names = [c.rule_name for c in report.checks_failed]
        prompt = (
            f"These coherence checks failed: {failing_names}\n"
            + "\n".join(f"  - {c.message}" for c in report.checks_failed)
            + "\nsList the minimal graph changes needed to pass all checks."
        )
        request = LLMRequest(
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=256,
        )
        response = self._llm.complete(request)
        return response.content.strip() or None

    def to_session(
        self, report: CoherenceReport
    ) -> CoherenceSession:
        """Convert a CoherenceReport to a domain CoherenceSession aggregate.

        Maps core port CoherenceCheck objects to domain CoherenceCheckResult objects.
        Traces to: anti-corruption layer pattern
        """
        session = CoherenceSession(
            overall_score=report.overall_score,
            gradient_feedback=report.gradient,
        )
        for check in report.checks_passed + report.checks_failed:
            # Map rule_name string to CoherenceRuleName enum (with fallback)
            try:
                rule_enum = CoherenceRuleName(check.rule_name)
            except ValueError:
                rule_enum = CoherenceRuleName.ACTOR_COHERENCE
            session.record_check(
                CoherenceCheckResult(
                    rule=rule_enum,
                    passed=check.passed,
                    message=check.message,
                    affected_node_ids=list(check.affected_node_ids),
                )
            )
        return session

