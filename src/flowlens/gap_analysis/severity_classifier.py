"""Severity classifier — classifies gap severity as CRITICAL/HIGH/MEDIUM/LOW.

Traces to: R-3.4.2 (severity classification), R-3.5.4 (gap severity)

GoT Trace:
  BRANCH — CVSS-style formula vs LLM classification vs rule-based
  SCORE  — hybrid (rules + LLM for CRITICAL/HIGH) 0.92
  MERGE  — rule heuristics for MEDIUM/LOW; LLM for ambiguous; CRITICAL for auth/sec
"""

from __future__ import annotations

import json

from flowlens.core.model.enums import GapType, Severity
from flowlens.core.model.flow_graph import FlowGraph
from flowlens.core.ports.llm_gateway import ILLMGateway, LLMRequest
from flowlens.gap_analysis import GapRow

# Security-sensitive keywords elevate severity to CRITICAL
_CRITICAL_KEYWORDS = (
    "auth", "login", "password", "token", "secret", "jwt",
    "credential", "permission", "rbac", "privilege", "admin",
)
_HIGH_KEYWORDS = (
    "payment", "purchase", "credit", "bank", "transfer", "database",
    "delete", "drop", "truncate",
)


class SeverityClassifier:
    """Assigns severity + gap_type to each detected gap.

    Heuristic pre-pass for CRITICAL/HIGH; LLM for ambiguous MEDIUM.
    Traces to: R-3.4.2, R-3.5.4, R-6.4.
    """

    def __init__(self, llm: ILLMGateway) -> None:
        self._llm = llm

    def classify_severity(
        self, gap: GapRow, graph: FlowGraph
    ) -> Severity:
        """Determine severity for a gap row.

        Uses heuristics first (auth/security = CRITICAL),
        then LLM for ambiguous cases.
        Traces to: R-3.4.2
        """
        # Heuristic pass
        desc_lower = gap.description.lower()
        if any(kw in desc_lower for kw in _CRITICAL_KEYWORDS):
            return Severity.CRITICAL
        if any(kw in desc_lower for kw in _HIGH_KEYWORDS):
            return Severity.HIGH

        # LLM for ambiguous
        prompt = (
            f"Rate the severity of this API gap as critical/high/medium/low:\n"
            f"Gap: {gap.description}\n"
            f"Endpoint: {graph.endpoint}\n"
            'Reply with JSON: {"severity": "..."}'
        )
        request = LLMRequest(
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=64,
        )
        try:
            response = self._llm.complete(request)
            data = json.loads(response.content)
            return Severity(data.get("severity", Severity.MEDIUM.value).lower())
        except (json.JSONDecodeError, ValueError):
            return Severity.MEDIUM

    def classify_gap_type(
        self, gap: GapRow, graph: FlowGraph
    ) -> GapType:
        """Distinguish developer omission from analysis limitation.

        ANALYSIS_LIMITATION: gap involves dynamic dispatch, third-party code,
        or reflection patterns (heuristic keyword detection).
        Traces to: R-6.4
        """
        analysis_limit_keywords = (
            "dynamic", "reflection", "getattr", "__getattr__",
            "eval(", "exec(", "importlib", "plugin",
        )
        if any(kw in gap.description.lower() for kw in analysis_limit_keywords):
            return GapType.ANALYSIS_LIMITATION
        return GapType.DEVELOPER_OMISSION

    def classify_batch(
        self, gaps: list[GapRow], graph: FlowGraph
    ) -> list[GapRow]:
        """Classify severity + gap_type for all gaps; returns updated GapRows.

        Returns new GapRow instances (original list unmodified).
        Traces to: R-3.4.2, R-6.4
        """
        import dataclasses
        classified: list[GapRow] = []
        for gap in gaps:
            severity = self.classify_severity(gap, graph)
            gap_type = self.classify_gap_type(gap, graph)
            classified.append(
                dataclasses.replace(gap, severity=severity, gap_type=gap_type)
            )
        return classified

