"""Unit tests for coherence and synthesis domains.

Traces to: R-5.2.1–R-5.2.4, R-8.1–R-8.3
"""

from __future__ import annotations

import pytest

from flowlens.coherence import CoherenceCheckResult, CoherenceRuleName, CoherenceSession
from flowlens.coherence.coherence_rules import (
    ALL_RULES,
    check_actor_coherence,
    check_branch_coherence,
    check_security_coherence,
    check_terminal_coherence,
)
from flowlens.coherence.coherence_validator import CoherenceValidator
from flowlens.core.model.enums import ActorType, NodeType, PathType, Severity
from flowlens.core.model.flow_edge import FlowEdge
from flowlens.core.model.flow_graph import FlowGraph
from flowlens.core.model.flow_node import FlowNode
from flowlens.core.model.value_objects import FlowPath
from flowlens.infrastructure.llm_gateway import MockLLMGateway
from flowlens.synthesis import SecurityFinding, TestCaseDescription
from flowlens.synthesis.security_reviewer import SecurityReviewer
from flowlens.synthesis.test_suggester import TestSuggester


# ── Shared graph builders ─────────────────────────────────────────────────────


def _coherent_graph() -> FlowGraph:
    """A fully coherent graph that should pass all rules."""
    graph = FlowGraph(endpoint="POST /login")
    graph.add_node(FlowNode(id="n0", label="entry", node_type=NodeType.ENTRY,
                             actor=ActorType.HANDLER, confidence=1.0))
    graph.add_node(FlowNode(id="n1", label="if valid?", node_type=NodeType.BRANCH,
                             actor=ActorType.HANDLER, confidence=0.9))
    graph.add_node(FlowNode(id="n2", label="return 200", node_type=NodeType.RETURN,
                             actor=ActorType.HANDLER, http_status=200, confidence=1.0))
    graph.add_node(FlowNode(id="n3", label="raise 401", node_type=NodeType.RAISE,
                             actor=ActorType.HANDLER, http_status=401, confidence=1.0))
    graph.add_edge(FlowEdge("n0", "n1"))
    graph.add_edge(FlowEdge("n1", "n2", "ok", PathType.DESIRED))
    graph.add_edge(FlowEdge("n1", "n3", "fail", PathType.UNDESIRABLE))
    graph.set_terminal_nodes(happy=["n2"], error=["n3"])
    return graph


def _incoherent_graph() -> FlowGraph:
    """A graph with multiple coherence issues."""
    graph = FlowGraph(endpoint="POST /broken")
    # BRANCH node with only ONE outgoing edge
    graph.add_node(FlowNode(id="n0", label="branch?", node_type=NodeType.BRANCH,
                             actor=ActorType.HANDLER, confidence=0.9))
    # RETURN node with no http_status
    graph.add_node(FlowNode(id="n1", label="return", node_type=NodeType.RETURN,
                             actor=ActorType.HANDLER, http_status=None, confidence=1.0))
    # RAISE node with no http_status — security coherence failure
    graph.add_node(FlowNode(id="n2", label="throw error", node_type=NodeType.RAISE,
                             actor=ActorType.HANDLER, http_status=None, confidence=1.0))
    graph.add_edge(FlowEdge("n0", "n1"))  # only one outgoing from BRANCH
    graph.set_terminal_nodes(happy=["n1"], error=["n2"])
    return graph


# ── CoherenceRules ────────────────────────────────────────────────────────────


class TestCoherenceRules:
    def test_actor_coherence_passes_clean_graph(self):
        result = check_actor_coherence(_coherent_graph())
        assert result.passed is True

    def test_actor_coherence_flags_db_as_handler(self):
        graph = FlowGraph(endpoint="x")
        graph.add_node(FlowNode(id="n0", label="db.execute()", node_type=NodeType.FUNCTION_CALL,
                                 actor=ActorType.HANDLER, confidence=1.0))
        result = check_actor_coherence(graph)
        assert result.passed is False
        assert "n0" in result.affected_node_ids

    def test_branch_coherence_passes_with_two_edges(self):
        result = check_branch_coherence(_coherent_graph())
        assert result.passed is True

    def test_branch_coherence_fails_single_outgoing(self):
        result = check_branch_coherence(_incoherent_graph())
        assert result.passed is False
        assert "n0" in result.affected_node_ids

    def test_terminal_coherence_passes_with_statuses(self):
        result = check_terminal_coherence(_coherent_graph())
        assert result.passed is True

    def test_terminal_coherence_fails_missing_status(self):
        result = check_terminal_coherence(_incoherent_graph())
        assert result.passed is False

    def test_security_coherence_passes_with_statuses(self):
        result = check_security_coherence(_coherent_graph())
        assert result.passed is True

    def test_security_coherence_fails_raise_without_status(self):
        result = check_security_coherence(_incoherent_graph())
        assert result.passed is False
        assert "n2" in result.affected_node_ids

    def test_all_rules_list_has_four(self):
        assert len(ALL_RULES) == 4


# ── CoherenceValidator ────────────────────────────────────────────────────────


class TestCoherenceValidator:
    def test_validate_coherent_graph(self):
        validator = CoherenceValidator(MockLLMGateway())
        report = validator.validate(_coherent_graph())
        assert report.overall_score > 0
        assert report.is_coherent is True

    def test_validate_incoherent_graph(self):
        validator = CoherenceValidator(MockLLMGateway())
        report = validator.validate(_incoherent_graph())
        assert not report.is_coherent
        assert report.overall_score < 1.0

    def test_compute_gradient_no_failures(self):
        validator = CoherenceValidator(MockLLMGateway())
        report = validator.validate(_coherent_graph())
        grad = validator.compute_gradient(report)
        assert grad is None

    def test_compute_gradient_with_failures(self):
        llm = MockLLMGateway(default_content="Assign http_status to all raise nodes.")
        validator = CoherenceValidator(llm)
        report = validator.validate(_incoherent_graph())
        grad = validator.compute_gradient(report)
        assert grad is not None
        assert llm.call_count == 1

    def test_to_session_conversion(self):
        validator = CoherenceValidator(MockLLMGateway())
        report = validator.validate(_coherent_graph())
        session = validator.to_session(report)
        assert isinstance(session, CoherenceSession)
        total = len(session.checks_passed) + len(session.checks_failed)
        expected = len(ALL_RULES)
        assert total == expected

    def test_overall_score_range(self):
        validator = CoherenceValidator(MockLLMGateway())
        for graph in [_coherent_graph(), _incoherent_graph()]:
            report = validator.validate(graph)
            assert 0.0 <= report.overall_score <= 1.0


# ── CoherenceSession ──────────────────────────────────────────────────────────


class TestCoherenceSession:
    def test_record_check_updates_score(self):
        session = CoherenceSession()
        session.record_check(
            CoherenceCheckResult(
                rule=CoherenceRuleName.ACTOR_COHERENCE, passed=True, message="ok"
            )
        )
        assert session.overall_score == 1.0

    def test_is_coherent_true_when_no_failures(self):
        session = CoherenceSession()
        session.record_check(
            CoherenceCheckResult(
                rule=CoherenceRuleName.TERMINAL_COHERENCE, passed=True, message=""
            )
        )
        assert session.is_coherent is True

    def test_is_coherent_false_on_failure(self):
        session = CoherenceSession()
        session.record_check(
            CoherenceCheckResult(
                rule=CoherenceRuleName.BRANCH_COHERENCE, passed=False, message="fail"
            )
        )
        assert session.is_coherent is False


# ── TestSuggester ─────────────────────────────────────────────────────────────


class TestTestSuggester:
    def test_suggest_all_returns_one_per_path(self):
        graph = _coherent_graph()
        paths = [
            FlowPath(node_ids=("n0", "n1", "n2"), path_type=PathType.DESIRED),
            FlowPath(node_ids=("n0", "n1", "n3"), path_type=PathType.UNDESIRABLE),
        ]
        suggester = TestSuggester()
        results = suggester.suggest_all(graph, paths)
        assert len(results) == 2

    def test_suggest_all_path_type_preserved(self):
        graph = _coherent_graph()
        paths = [FlowPath(node_ids=("n0", "n1", "n3"), path_type=PathType.UNDESIRABLE)]
        suggester = TestSuggester()
        results = suggester.suggest_all(graph, paths)
        assert results[0].path_type == PathType.UNDESIRABLE

    def test_suggest_all_derives_expected_outcome(self):
        graph = _coherent_graph()
        paths = [FlowPath(node_ids=("n0", "n1", "n2"), path_type=PathType.DESIRED)]
        suggester = TestSuggester()
        results = suggester.suggest_all(graph, paths)
        assert "200" in results[0].expected_outcome

    def test_suggest_for_gaps_one_per_missing_edge(self):
        graph = FlowGraph(endpoint="POST /x")
        graph.add_node(FlowNode(id="a", label="entry", node_type=NodeType.ENTRY, confidence=1.0))
        graph.add_node(FlowNode(id="b", label="raise 404", node_type=NodeType.RAISE, confidence=1.0))
        graph.add_edge(FlowEdge("a", "b", "missing", PathType.MISSING))
        suggestion = TestSuggester()
        results = suggestion.suggest_for_gaps(graph)
        assert len(results) == 1
        assert results[0].path_type == PathType.MISSING

    def test_suggest_for_gaps_empty_when_no_gaps(self):
        graph = _coherent_graph()
        suggester = TestSuggester()
        results = suggester.suggest_for_gaps(graph)
        assert results == []

    def test_derive_input_conditions_from_conditions_vars(self):
        graph = FlowGraph(endpoint="x")
        graph.add_node(FlowNode(id="a", label="a", node_type=NodeType.ENTRY, confidence=1.0))
        graph.add_node(FlowNode(id="b", label="b", node_type=NodeType.RETURN, confidence=1.0))
        graph.add_edge(FlowEdge("a", "b", condition_vars=("has_token",)))
        suggester = TestSuggester()
        path = FlowPath(node_ids=("a", "b"))
        conditions = suggester._derive_input_conditions(path, graph)
        assert conditions.get("has_token") is True


# ── SecurityReviewer ──────────────────────────────────────────────────────────


class TestSecurityReviewer:
    def test_review_finds_auth_related(self):
        graph = FlowGraph(endpoint="POST /login")
        graph.add_node(FlowNode(id="n0", label="authenticate(username, password)", node_type=NodeType.FUNCTION_CALL,
                                 confidence=1.0))
        reviewer = SecurityReviewer()
        findings = reviewer.review(graph)
        categories = [f.risk_category for f in findings]
        assert any("A02" in c or "A07" in c for c in categories)

    def test_check_auth_bypass_flags_bypass_keyword(self):
        graph = FlowGraph(endpoint="x")
        graph.add_node(FlowNode(id="n0", label="skip_auth()", node_type=NodeType.FUNCTION_CALL, confidence=1.0))
        reviewer = SecurityReviewer()
        findings = reviewer.check_auth_bypass(graph)
        assert len(findings) == 1
        assert findings[0].severity == Severity.CRITICAL

    def test_check_auth_bypass_clean_graph(self):
        reviewer = SecurityReviewer()
        findings = reviewer.check_auth_bypass(_coherent_graph())
        assert findings == []

    def test_check_injection_paths_sql_pattern(self):
        graph = FlowGraph(endpoint="x")
        graph.add_node(FlowNode(id="n0", label="cursor.execute(query)", node_type=NodeType.FUNCTION_CALL,
                                 confidence=1.0))
        reviewer = SecurityReviewer()
        findings = reviewer.check_injection_paths(graph)
        assert len(findings) >= 1
        assert findings[0].severity == Severity.CRITICAL

    def test_check_injection_paths_clean(self):
        reviewer = SecurityReviewer()
        findings = reviewer.check_injection_paths(_coherent_graph())
        assert findings == []

    def test_review_no_findings_on_clean_graph(self):
        graph = FlowGraph(endpoint="GET /health")
        graph.add_node(FlowNode(id="n0", label="return_health_check()", node_type=NodeType.RETURN, confidence=1.0))
        reviewer = SecurityReviewer()
        findings = reviewer.review(graph)
        # No security keywords → no findings
        assert findings == []
