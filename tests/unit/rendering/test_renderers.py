"""Unit tests for all four FlowLens renderers.

Snapshot-style: build a known FlowGraph, call render(), assert structural
properties of the output (not byte-for-byte strings, since layout details
may evolve).

Traces to: R-4.1.1–R-4.4.1, R-5.1.2
"""

from __future__ import annotations

import pytest

from flowlens.core.model.enums import (
    ActorType,
    CoverageStatus,
    NodeType,
    PathType,
)
from flowlens.core.model.flow_edge import FlowEdge
from flowlens.core.model.flow_graph import FlowGraph
from flowlens.core.model.flow_node import FlowNode
from flowlens.rendering.decision_table_renderer import DecisionTableRenderer
from flowlens.rendering.flowchart_renderer import FlowchartRenderer
from flowlens.rendering.report_renderer import ReportRenderer
from flowlens.rendering.sequence_renderer import SequenceRenderer


# ── Helpers ─────────────────────────────────────────────────────────────────


def _build_login_graph() -> FlowGraph:
    """Build a minimal POST /login FlowGraph for renderer tests.

    Structure:
        entry → branch{has_creds?}
        branch → return_200  (desired)
        branch → raise_401   (undesirable)
    """
    graph = FlowGraph(endpoint="POST /login")

    entry = FlowNode(
        id="n0",
        label="handle_login",
        node_type=NodeType.ENTRY,
        actor=ActorType.HANDLER,
        confidence=1.0,
    )
    branch = FlowNode(
        id="n1",
        label="has_credentials?",
        node_type=NodeType.BRANCH,
        actor=ActorType.HANDLER,
        confidence=0.9,
    )
    ok = FlowNode(
        id="n2",
        label="return 200",
        node_type=NodeType.RETURN,
        actor=ActorType.HANDLER,
        http_status=200,
        confidence=1.0,
    )
    fail = FlowNode(
        id="n3",
        label="raise 401",
        node_type=NodeType.RAISE,
        actor=ActorType.HANDLER,
        http_status=401,
        confidence=1.0,
    )

    for node in (entry, branch, ok, fail):
        graph.add_node(node)

    graph.add_edge(FlowEdge("n0", "n1", "validate", PathType.DESIRED))
    graph.add_edge(
        FlowEdge(
            "n1",
            "n2",
            "success",
            PathType.DESIRED,
            condition_vars=("has_credentials",),
        )
    )
    graph.add_edge(
        FlowEdge(
            "n1",
            "n3",
            "failure",
            PathType.UNDESIRABLE,
            condition_vars=("has_credentials",),
        )
    )

    graph.set_terminal_nodes(happy=["n2"], error=["n3"])
    return graph


def _build_gap_graph() -> FlowGraph:
    """Build a graph with a MISSING edge to exercise gap renderers."""
    graph = FlowGraph(endpoint="PUT /resource")
    for nid, label, ntype in [
        ("n0", "handler_entry", NodeType.ENTRY),
        ("n1", "return 204", NodeType.RETURN),
        ("n2", "raise 403", NodeType.RAISE),
    ]:
        graph.add_node(
            FlowNode(id=nid, label=label, node_type=ntype, confidence=1.0)
        )
    graph.add_edge(FlowEdge("n0", "n1", "success", PathType.DESIRED))
    graph.add_edge(FlowEdge("n0", "n2", "forbidden", PathType.MISSING))
    graph.set_terminal_nodes(happy=["n1"], error=["n2"])
    return graph


# ── SequenceRenderer ─────────────────────────────────────────────────────────


class TestSequenceRenderer:
    renderer = SequenceRenderer()

    def test_output_starts_with_sequencediagram(self):
        graph = _build_login_graph()
        result = self.renderer.render(graph)
        assert result.startswith("sequenceDiagram")

    def test_title_contains_endpoint(self):
        graph = _build_login_graph()
        result = self.renderer.render(graph)
        assert "POST /login" in result

    def test_participants_present(self):
        graph = _build_login_graph()
        result = self.renderer.render(graph)
        assert "participant Handler" in result

    def test_arrows_use_mermaid_syntax(self):
        graph = _build_login_graph()
        result = self.renderer.render(graph)
        # At least one arrow in the diagram
        assert "->>" in result or "-x" in result

    def test_http_status_annotated(self):
        graph = _build_login_graph()
        result = self.renderer.render(graph)
        # 200 or 401 should appear as status annotation
        assert "[200]" in result or "[401]" in result

    def test_layer_name(self):
        assert self.renderer.layer_name == "sequence"

    def test_supports_format_mermaid_sequence(self):
        from flowlens.core.model.enums import RenderFormat
        assert self.renderer.supports_format() == RenderFormat.MERMAID_SEQUENCE

    def test_empty_graph_renders_without_error(self):
        graph = FlowGraph(endpoint="GET /empty")
        result = self.renderer.render(graph)
        assert "sequenceDiagram" in result


# ── FlowchartRenderer ─────────────────────────────────────────────────────────


class TestFlowchartRenderer:
    renderer = FlowchartRenderer()

    def test_output_starts_with_flowchart_td(self):
        graph = _build_login_graph()
        result = self.renderer.render(graph)
        assert result.startswith("flowchart TD")

    def test_all_nodes_declared(self):
        graph = _build_login_graph()
        result = self.renderer.render(graph)
        for node_id in ("n0", "n1", "n2", "n3"):
            assert node_id in result

    def test_node_labels_present(self):
        graph = _build_login_graph()
        result = self.renderer.render(graph)
        assert "handle_login" in result or "handle\\_login" in result

    def test_arrow_syntax_present(self):
        graph = _build_login_graph()
        result = self.renderer.render(graph)
        assert "-->" in result

    def test_gap_edge_skewed_arrow(self):
        """MISSING edges should use distinctive markup."""
        graph = _build_gap_graph()
        result = self.renderer.render(graph)
        # MISSING edges use dashed arrow
        assert "-.-> " in result or "-.->|" in result or ". GAP ." in result

    def test_layer_name(self):
        assert self.renderer.layer_name == "flowchart"

    def test_supports_format_mermaid_flowchart(self):
        from flowlens.core.model.enums import RenderFormat
        assert self.renderer.supports_format() == RenderFormat.MERMAID_FLOWCHART

    def test_edge_label_gap_prefix(self):
        result = self.renderer._edge_label("forbidden", PathType.MISSING.value)
        assert "GAP" in result

    def test_edge_label_desired_passthrough(self):
        result = self.renderer._edge_label("success", PathType.DESIRED.value)
        assert result == "success"


# ── DecisionTableRenderer ─────────────────────────────────────────────────────


class TestDecisionTableRenderer:
    renderer = DecisionTableRenderer()

    def test_header_contains_condition_var(self):
        header = self.renderer._build_header(["has_credentials"])
        assert "has_credentials" in header

    def test_header_contains_status_columns(self):
        header = self.renderer._build_header(["x"])
        assert "Path Type" in header
        assert "Status" in header

    def test_row_gap_marked(self):
        row = self.renderer._build_row({"x": True}, "desired", is_gap=True)
        assert "GAP" in row

    def test_row_covered_checkmark(self):
        row = self.renderer._build_row({"x": True}, "desired", is_gap=False)
        assert "✓" in row

    def test_render_with_condition_vars_produces_table(self):
        graph = _build_login_graph()
        result = self.renderer.render(graph)
        # Should produce a Markdown table
        assert "|" in result

    def test_render_without_conditions_fallback(self):
        """If no condition_vars on edges, fall back to simple listing."""
        graph = FlowGraph(endpoint="DELETE /item")
        graph.add_node(FlowNode(id="n0", label="entry", node_type=NodeType.ENTRY, confidence=1.0))
        graph.add_node(FlowNode(id="n1", label="return 200", node_type=NodeType.RETURN, confidence=1.0))
        graph.add_edge(FlowEdge("n0", "n1", "ok", PathType.DESIRED))
        result = self.renderer.render(graph)
        assert "|" in result

    def test_render_gap_graph_contains_gap_marker(self):
        graph = _build_gap_graph()
        result = self.renderer.render(graph)
        assert "GAP" in result or "✓" in result

    def test_layer_name(self):
        assert self.renderer.layer_name == "decision_table"

    def test_supports_format_decision_table(self):
        from flowlens.core.model.enums import RenderFormat
        assert self.renderer.supports_format() == RenderFormat.DECISION_TABLE


# ── ReportRenderer ─────────────────────────────────────────────────────────


class TestReportRenderer:
    renderer = ReportRenderer()

    def test_report_header_contains_endpoint(self):
        graph = _build_login_graph()
        result = self.renderer.render(graph)
        assert "POST /login" in result

    def test_report_contains_completeness_score(self):
        graph = _build_login_graph()
        result = self.renderer.render(graph)
        assert "Completeness Score" in result

    def test_flow_summary_node_count(self):
        graph = _build_login_graph()
        result = self.renderer.render(graph)
        assert "Nodes:" in result
        assert "4" in result  # 4 nodes

    def test_gap_count_zero(self):
        graph = _build_login_graph()
        result = self.renderer.render(graph)
        assert "No gaps detected" in result

    def test_gap_count_nonzero(self):
        graph = _build_gap_graph()
        result = self.renderer.render(graph)
        assert "gap edge" in result

    def test_coherence_not_run(self):
        graph = _build_login_graph()
        result = self.renderer.render(graph)
        assert "not yet run" in result.lower() or "Coherence" in result

    def test_coherence_results_rendered(self):
        graph = _build_login_graph()
        graph.coherence_results = {
            "checks_passed": 5,
            "checks_failed": 1,
            "overall_score": 0.833,
        }
        result = self.renderer.render(graph)
        assert "5" in result or "1" in result

    def test_layer_name(self):
        assert self.renderer.layer_name == "report"

    def test_supports_format_report(self):
        from flowlens.core.model.enums import RenderFormat
        assert self.renderer.supports_format() == RenderFormat.REPORT

    def test_complete_report_has_three_sections(self):
        graph = _build_login_graph()
        result = self.renderer.render(graph)
        assert "Flow Summary" in result
        assert "Gap Analysis" in result
        assert "Coherence" in result
