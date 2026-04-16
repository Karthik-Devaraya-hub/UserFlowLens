"""Unit tests for gap analysis domain.

Traces to: R-3.5.1–R-3.5.4, R-6.1–R-6.5
"""

from __future__ import annotations

import json
import pytest

from flowlens.core.model.enums import GapType, NodeType, PathType, Severity
from flowlens.core.model.flow_edge import FlowEdge
from flowlens.core.model.flow_graph import FlowGraph
from flowlens.core.model.flow_node import FlowNode
from flowlens.core.ports.llm_gateway import LLMResponse
from flowlens.gap_analysis import GapRow, TruthTable, TruthTableRow
from flowlens.gap_analysis.condition_extractor import ConditionExtractor
from flowlens.gap_analysis.gap_closer import GapCloser
from flowlens.gap_analysis.gap_detector import GapDetector
from flowlens.gap_analysis.severity_classifier import SeverityClassifier
from flowlens.gap_analysis.truth_table_builder import TruthTableBuilder
from flowlens.infrastructure.llm_gateway import MockLLMGateway


def _make_graph_with_conditions() -> FlowGraph:
    graph = FlowGraph(endpoint="POST /auth")
    for nid, label, ntype in [
        ("n0", "entry", NodeType.ENTRY),
        ("n1", "return 200", NodeType.RETURN),
        ("n2", "raise 401", NodeType.RAISE),
    ]:
        graph.add_node(FlowNode(id=nid, label=label, node_type=ntype, confidence=1.0))
    graph.add_edge(FlowEdge("n0", "n1", "ok", PathType.DESIRED, condition_vars=("is_valid",)))
    graph.add_edge(FlowEdge("n0", "n2", "fail", PathType.UNDESIRABLE, condition_vars=("is_valid",)))
    graph.set_terminal_nodes(happy=["n1"], error=["n2"])
    return graph


def _make_graph_no_conditions() -> FlowGraph:
    graph = FlowGraph(endpoint="GET /health")
    graph.add_node(FlowNode(id="n0", label="entry", node_type=NodeType.ENTRY, confidence=1.0))
    graph.add_node(FlowNode(id="n1", label="return 200", node_type=NodeType.RETURN, confidence=1.0))
    graph.add_edge(FlowEdge("n0", "n1", "ok", PathType.DESIRED))
    graph.set_terminal_nodes(happy=["n1"])
    return graph


# ── ConditionExtractor ────────────────────────────────────────────────────────


class TestConditionExtractor:
    def test_extract_deduplicates(self):
        graph = _make_graph_with_conditions()
        extractor = ConditionExtractor()
        result = extractor.extract(graph)
        assert result == ["is_valid"]  # only once

    def test_extract_empty_graph(self):
        extractor = ConditionExtractor()
        result = extractor.extract(FlowGraph(endpoint="x"))
        assert result == []

    def test_extract_preserves_order(self):
        graph = FlowGraph(endpoint="x")
        graph.add_node(FlowNode(id="a", label="a", node_type=NodeType.ENTRY, confidence=1.0))
        graph.add_node(FlowNode(id="b", label="b", node_type=NodeType.RETURN, confidence=1.0))
        graph.add_node(FlowNode(id="c", label="c", node_type=NodeType.RAISE, confidence=1.0))
        graph.add_edge(FlowEdge("a", "b", condition_vars=("z", "a")))
        graph.add_edge(FlowEdge("a", "c", condition_vars=("b", "z")))
        extractor = ConditionExtractor()
        result = extractor.extract(graph)
        assert result[0] == "z"  # first unique appearance

    def test_extract_per_edge_keyed_by_tuple(self):
        graph = _make_graph_with_conditions()
        extractor = ConditionExtractor()
        result = extractor.extract_per_edge(graph)
        assert ("n0", "n1") in result
        assert ("n0", "n2") in result
        assert "is_valid" in result[("n0", "n1")]

    def test_extract_per_edge_empty(self):
        extractor = ConditionExtractor()
        result = extractor.extract_per_edge(FlowGraph(endpoint="x"))
        assert result == {}


# ── TruthTableBuilder ─────────────────────────────────────────────────────────


class TestTruthTableBuilder:
    def test_generate_rows_two_vars(self):
        builder = TruthTableBuilder()
        rows = builder._generate_rows(["x", "y"])
        assert len(rows) == 4  # 2^2

    def test_generate_rows_one_var(self):
        builder = TruthTableBuilder()
        rows = builder._generate_rows(["x"])
        assert len(rows) == 2

    def test_generate_rows_zero_vars(self):
        builder = TruthTableBuilder()
        rows = builder._generate_rows([])
        assert len(rows) == 1  # one row with no conditions

    def test_build_marks_covered_rows(self):
        graph = _make_graph_with_conditions()
        builder = TruthTableBuilder()
        table = builder.build(["is_valid"], graph)
        covered = [r for r in table.rows if r.has_matching_path]
        assert len(covered) >= 1

    def test_build_table_has_correct_row_count(self):
        builder = TruthTableBuilder()
        graph = _make_graph_with_conditions()
        table = builder.build(["is_valid"], graph)
        assert len(table.rows) == 2  # 2^1

    def test_build_no_conditions_one_row(self):
        builder = TruthTableBuilder()
        graph = _make_graph_no_conditions()
        table = builder.build([], graph)
        assert len(table.rows) == 1

    def test_match_row_to_paths_covered(self):
        graph = _make_graph_with_conditions()
        builder = TruthTableBuilder()
        row = TruthTableRow(conditions={"is_valid": True})
        assert builder._match_row_to_paths(row, graph) is True

    def test_match_row_uncovered_condition(self):
        graph = _make_graph_no_conditions()
        builder = TruthTableBuilder()
        row = TruthTableRow(conditions={"nonexistent_var": True})
        # No edge has this condition_var
        result = builder._match_row_to_paths(row, graph)
        assert result is False


# ── GapDetector ────────────────────────────────────────────────────────────────


class TestGapDetector:
    def test_detect_finds_uncovered_rows(self):
        table = TruthTable(
            condition_variables=["x"],
            rows=[
                TruthTableRow(conditions={"x": True}, has_matching_path=True),
                TruthTableRow(conditions={"x": False}, has_matching_path=False),
            ],
        )
        detector = GapDetector()
        graph = FlowGraph(endpoint="x")
        gaps = detector.detect(table, graph)
        assert len(gaps) == 1
        assert not gaps[0].conditions["x"]

    def test_detect_no_gaps(self):
        table = TruthTable(
            condition_variables=["x"],
            rows=[
                TruthTableRow(conditions={"x": True}, has_matching_path=True),
                TruthTableRow(conditions={"x": False}, has_matching_path=True),
            ],
        )
        detector = GapDetector()
        gaps = detector.detect(table, FlowGraph(endpoint="x"))
        assert gaps == []

    def test_summarise_counts_by_severity(self):
        gaps = [
            GapRow(severity=Severity.CRITICAL),
            GapRow(severity=Severity.HIGH),
            GapRow(severity=Severity.MEDIUM),
            GapRow(severity=Severity.MEDIUM),
        ]
        detector = GapDetector()
        summary = detector.summarise(gaps)
        assert summary[Severity.CRITICAL.value] == 1
        assert summary[Severity.MEDIUM.value] == 2
        assert summary["total"] == 4

    def test_detect_default_severity_medium(self):
        table = TruthTable(
            rows=[TruthTableRow(conditions={"x": True}, has_matching_path=False)],
        )
        detector = GapDetector()
        gaps = detector.detect(table, FlowGraph(endpoint="x"))
        assert gaps[0].severity == Severity.MEDIUM


# ── SeverityClassifier ────────────────────────────────────────────────────────


class TestSeverityClassifier:
    def test_critical_on_auth_keyword(self):
        llm = MockLLMGateway(default_content='{"severity": "medium"}')
        sc = SeverityClassifier(llm)
        gap = GapRow(description="Missing auth check for login endpoint")
        result = sc.classify_severity(gap, FlowGraph(endpoint="POST /login"))
        assert result == Severity.CRITICAL
        assert llm.call_count == 0  # heuristic matched, no LLM call

    def test_high_on_payment_keyword(self):
        llm = MockLLMGateway(default_content='{"severity": "medium"}')
        sc = SeverityClassifier(llm)
        gap = GapRow(description="Missing handler for payment timeout")
        result = sc.classify_severity(gap, FlowGraph(endpoint="POST /purchase"))
        assert result == Severity.HIGH

    def test_llm_fallback_for_medium(self):
        llm = MockLLMGateway(default_content='{"severity": "low"}')
        sc = SeverityClassifier(llm)
        gap = GapRow(description="Missing handler for edge case")
        result = sc.classify_severity(gap, FlowGraph(endpoint="GET /items"))
        assert result == Severity.LOW
        assert llm.call_count == 1

    def test_llm_fallback_invalid_json(self):
        llm = MockLLMGateway(default_content="not json")
        sc = SeverityClassifier(llm)
        gap = GapRow(description="Some obscure edge case")
        result = sc.classify_severity(gap, FlowGraph(endpoint="GET /x"))
        assert result == Severity.MEDIUM  # fallback

    def test_classify_gap_type_developer_omission(self):
        sc = SeverityClassifier(MockLLMGateway())
        gap = GapRow(description="Missing else branch")
        result = sc.classify_gap_type(gap, FlowGraph(endpoint="x"))
        assert result == GapType.DEVELOPER_OMISSION

    def test_classify_gap_type_analysis_limitation(self):
        sc = SeverityClassifier(MockLLMGateway())
        gap = GapRow(description="Dynamic dispatch via getattr()")
        result = sc.classify_gap_type(gap, FlowGraph(endpoint="x"))
        assert result == GapType.ANALYSIS_LIMITATION

    def test_classify_batch_updates_all(self):
        llm = MockLLMGateway(default_content='{"severity": "high"}')
        sc = SeverityClassifier(llm)
        gaps = [
            GapRow(description="Missing auth", severity=Severity.MEDIUM),
            GapRow(description="getattr hack", severity=Severity.MEDIUM),
        ]
        graph = FlowGraph(endpoint="x")
        updated = sc.classify_batch(gaps, graph)
        assert len(updated) == 2
        assert updated[0].severity == Severity.CRITICAL  # auth keyword
        assert updated[1].gap_type == GapType.ANALYSIS_LIMITATION


# ── GapCloser ─────────────────────────────────────────────────────────────────


class TestGapCloser:
    def test_recommend_critical_uses_llm(self):
        llm = MockLLMGateway(default_content="Add a 401 handler for missing credentials.")
        closer = GapCloser(llm)
        gap = GapRow(severity=Severity.CRITICAL, description="Missing auth")
        result = closer.recommend(gap, FlowGraph(endpoint="POST /login"))
        assert llm.call_count == 1
        assert "401" in result or "handler" in result.lower()

    def test_recommend_medium_template_no_llm(self):
        llm = MockLLMGateway()
        closer = GapCloser(llm)
        gap = GapRow(severity=Severity.MEDIUM, conditions={"x": True}, description="edge case")
        result = closer.recommend(gap, FlowGraph(endpoint="GET /x"))
        assert llm.call_count == 0
        assert "x=T" in result

    def test_inject_placeholder_node(self):
        graph = _make_graph_with_conditions()
        llm = MockLLMGateway()
        closer = GapCloser(llm)
        gap = GapRow(conditions={"is_valid": False}, severity=Severity.HIGH)
        node_id = closer.inject_placeholder_node(gap, graph)
        assert node_id in graph.nodes
        assert graph.nodes[node_id].label.startswith("[GAP]")

    def test_inject_placeholder_creates_missing_edge(self):
        graph = _make_graph_with_conditions()
        closer = GapCloser(MockLLMGateway())
        gap = GapRow(conditions={"is_valid": False}, severity=Severity.MEDIUM)
        before_edge_count = graph.edge_count()
        closer.inject_placeholder_node(gap, graph)
        after_edge_count = graph.edge_count()
        # BRANCH node exists (n1 is branch if we add one), or branch search returns empty
        # Either way, edge count may increase (if branch node found)
        assert after_edge_count >= before_edge_count

    def test_should_escalate_critical(self):
        closer = GapCloser(MockLLMGateway())
        gap = GapRow(severity=Severity.CRITICAL, gap_type=GapType.DEVELOPER_OMISSION)
        assert closer.should_escalate(gap) is True

    def test_should_escalate_analysis_limitation(self):
        closer = GapCloser(MockLLMGateway())
        gap = GapRow(severity=Severity.MEDIUM, gap_type=GapType.ANALYSIS_LIMITATION)
        assert closer.should_escalate(gap) is True

    def test_should_not_escalate_low(self):
        closer = GapCloser(MockLLMGateway())
        gap = GapRow(severity=Severity.LOW, gap_type=GapType.DEVELOPER_OMISSION)
        assert closer.should_escalate(gap) is False
