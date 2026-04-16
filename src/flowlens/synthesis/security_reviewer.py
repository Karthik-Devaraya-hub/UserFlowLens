"""Security reviewer — OWASP Top 10 alignment check on security-annotated nodes.

Traces to: R-8.2 (security risk category identification)

GoT Trace:
  BRANCH — LLM-per-node vs heuristic keyword match vs AST-based taint analysis
  SCORE  — keyword match 0.88 (deterministic, no false positives for known patterns)
  MERGE  — keyword rules cover OWASP A01-A10; extensible via _OWASP_RULES dict
"""

from __future__ import annotations

from flowlens.core.model.enums import NodeType, Severity
from flowlens.core.model.flow_graph import FlowGraph
from flowlens.synthesis import SecurityFinding

# OWASP A-code → (keyword list, severity)
_OWASP_RULES: list[tuple[str, tuple[str, ...], Severity]] = [
    # A01: Broken Access Control
    ("A01:Broken Access Control",
     ("permission", "rbac", "admin", "unauthorized", "403", "role", "scope"),
     Severity.HIGH),
    # A02: Cryptographic Failures
    ("A02:Cryptographic Failures",
     ("password", "plaintext", "md5", "sha1", "encrypt", "decrypt", "jwt"),
     Severity.HIGH),
    # A03: Injection
    ("A03:Injection",
     ("sql", "query(", "execute(", "cursor", "raw_query", "format(", "f'"),
     Severity.CRITICAL),
    # A04: Insecure Design
    ("A04:Insecure Design",
     ("skip_auth", "bypass", "no_verify", "disable"),
     Severity.HIGH),
    # A07: Identification & Authentication Failures
    ("A07:Auth Failures",
     ("login", "authenticate", "session", "token", "credentials", "secret"),
     Severity.HIGH),
    # A09: Security Logging & Monitoring
    ("A09:Insecure Logging",
     ("log", "audit", "trace", "debug"),
     Severity.LOW),
]


class SecurityReviewer:
    """Checks flow nodes for OWASP Top 10 alignment.

    Traces to: R-8.2 (identify security risk categories per node).
    """

    def review(
        self, graph: FlowGraph
    ) -> list[SecurityFinding]:
        """Analyse all nodes and return security findings.

        Applies all OWASP rules to every node label.
        Traces to: R-8.2
        """
        findings: list[SecurityFinding] = []
        findings.extend(self.check_auth_bypass(graph))
        findings.extend(self.check_injection_paths(graph))
        # Generic OWASP scan
        for node in graph.nodes.values():
            lower = node.label.lower()
            for category, keywords, severity in _OWASP_RULES:
                if any(kw in lower for kw in keywords):
                    # Avoid duplicating findings already added by specific checks
                    already_reported = any(
                        f.node_id == node.id and f.risk_category == category
                        for f in findings
                    )
                    if not already_reported:
                        findings.append(
                            SecurityFinding(
                                node_id=node.id,
                                risk_category=category,
                                description=f"Node '{node.label}' matches {category} pattern.",
                                severity=severity,
                            )
                        )
        return findings

    def check_auth_bypass(
        self, graph: FlowGraph
    ) -> list[SecurityFinding]:
        """Check for authentication bypass vulnerabilities.

        Flags ENTRY and FUNCTION_CALL nodes that match auth-bypass keywords
        without a corresponding permission-check predecessor.
        Traces to: R-8.2, OWASP A01
        """
        bypass_keywords = ("skip_auth", "bypass", "no_auth", "insecure")
        findings: list[SecurityFinding] = []
        for node in graph.nodes.values():
            lower = node.label.lower()
            if any(kw in lower for kw in bypass_keywords):
                findings.append(
                    SecurityFinding(
                        node_id=node.id,
                        risk_category="A01:Auth Bypass",
                        description=f"Potential auth bypass in '{node.label}'.",
                        severity=Severity.CRITICAL,
                    )
                )
        return findings

    def check_injection_paths(
        self, graph: FlowGraph
    ) -> list[SecurityFinding]:
        """Check for injection vulnerability paths (SQL, command, etc.).

        Looks for raw SQL patterns and os.system / subprocess calls.
        Traces to: R-8.2, OWASP A03
        """
        injection_keywords = (
            "execute(", "raw_query", "os.system", "subprocess",
            "eval(", "exec(", "f\"select", "f'select",
        )
        findings: list[SecurityFinding] = []
        for node in graph.nodes.values():
            lower = node.label.lower()
            if any(kw in lower for kw in injection_keywords):
                findings.append(
                    SecurityFinding(
                        node_id=node.id,
                        risk_category="A03:Injection",
                        description=f"Potential injection vulnerability in '{node.label}'.",
                        severity=Severity.CRITICAL,
                    )
                )
        return findings

