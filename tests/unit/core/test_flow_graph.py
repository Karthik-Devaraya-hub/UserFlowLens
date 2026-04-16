"""Unit tests for FlowGraph — invariants, path traversal, serialization.

Traces to: R-3.1.1–R-3.1.4, R-5.1.1, R-5.1.2
"""

import pytest

from flowlens.core.model.enums import ActorType, CoverageStatus, NodeType, PathType, Severity
from flowlens.core.model.flow_edge import FlowEdge
from flowlens.core.model.flow_graph import FlowGraph, FlowGraphError, TerminalNodeIndex
from flowlens.core.model.flow_node import FlowNode, SourceRef


# ── Helpers ──────────────────────────────────────────────────────────────────

def make_node(
    nid: str,
    label: str = "",
    node_type: NodeType = NodeType.UNKNOWN,
    confidence: float = 0.0,
) -> FlowNode:
    return FlowNode(
        id=nid,
        label=label or nid,
        node_type=node_type,
        confidence=confidence,
    )


def make_edge(src: str, tgt: str, label: str = "", path_type: PathType = PathType.UNKNOWN) -> FlowEdge:
    return FlowEdge(source=src, target=tgt, label=label, path_type=path_type)


def simple_graph() -> FlowGraph:
    """entry → branch → happy | error"""
    g = FlowGraph(endpoint="POST /login")
    g.add_node(make_node("n1", "entry", NodeType.ENTRY))
    g.add_node(make_node("n2", "branch", NodeType.BRANCH))
    g.add_node(make_node("n3", "ok", NodeType.RETURN, confidence=0.9))
    g.add_node(make_node("n4", "fail", NodeType.RAISE, confidence=0.9))
    g.add_edge(make_edge("n1", "n2"))
    g.add_edge(make_edge("n2", "n3", "success", PathType.DESIRED))
    g.add_edge(make_edge("n2", "n4", "failure", PathType.UNDESIRABLE))
    g.set_terminal_nodes(happy=["n3"], error=["n4"])
    return g


# ── Invariant 1: Referential Integrity ───────────────────────────────────────

class TestReferentialIntegrity:
    def test_add_edge_missing_source_raises(self):
        g = FlowGraph(endpoint="GET /x")
        g.add_node(make_node("n1"))
        with pytest.raises(FlowGraphError, match="source"):
            g.add_edge(make_edge("phantom", "n1"))

    def test_add_edge_missing_target_raises(self):
        g = FlowGraph(endpoint="GET /x")
        g.add_node(make_node("n1"))
        with pytest.raises(FlowGraphError, match="target"):
            g.add_edge(make_edge("n1", "phantom"))

    def test_valid_edge_accepted(self):
        g = FlowGraph(endpoint="GET /x")
        g.add_node(make_node("n1"))
        g.add_node(make_node("n2"))
        g.add_edge(make_edge("n1", "n2"))
        assert g.edge_count() == 1


# ── Invariant 2: Terminal Subset ─────────────────────────────────────────────

class TestTerminalSubset:
    def test_terminal_not_in_nodes_raises(self):
        g = FlowGraph(endpoint="GET /x")
        g.add_node(make_node("n1"))
        with pytest.raises(FlowGraphError, match="Terminal node"):
            g.set_terminal_nodes(happy=["ghost"])

    def test_valid_terminal_accepted(self):
        g = FlowGraph(endpoint="GET /x")
        g.add_node(make_node("n1"))
        g.set_terminal_nodes(happy=["n1"])
        assert "n1" in g.terminal_nodes.happy


# ── Invariant 3: Completeness Score ──────────────────────────────────────────

class TestCompletenessScore:
    def test_empty_graph_zero(self):
        g = FlowGraph(endpoint="GET /x")
        assert g.completeness_score == 0.0

    def test_all_unknown_zero(self):
        g = FlowGraph(endpoint="GET /x")
        g.add_node(make_node("n1"))
        assert g.completeness_score == 0.0

    def test_fully_classified_with_confidence(self):
        g = FlowGraph(endpoint="GET /x")
        g.add_node(make_node("n1", node_type=NodeType.ENTRY, confidence=1.0))
        assert g.completeness_score == pytest.approx(1.0)

    def test_partial_classification(self):
        g = FlowGraph(endpoint="GET /x")
        g.add_node(make_node("n1", node_type=NodeType.ENTRY, confidence=1.0))
        g.add_node(make_node("n2"))  # UNKNOWN
        # 1/2 classified, avg confidence = 1.0 → 0.5
        assert g.completeness_score == pytest.approx(0.5)

    def test_score_recalculated_on_remove(self):
        g = FlowGraph(endpoint="GET /x")
        g.add_node(make_node("n1", node_type=NodeType.ENTRY, confidence=1.0))
        before = g.completeness_score
        g.add_node(make_node("n2"))  # drops score
        assert g.completeness_score < before
        g.remove_node("n2")
        assert g.completeness_score == pytest.approx(before)


# ── Invariant 4: Iteration Control ───────────────────────────────────────────

class TestIterationControl:
    def test_advance_iteration_increments(self):
        g = FlowGraph(endpoint="GET /x")
        assert g.got_iteration == 0
        result = g.advance_iteration()
        assert result == 1
        assert g.got_iteration == 1

    def test_multiple_advances(self):
        g = FlowGraph(endpoint="GET /x")
        for i in range(1, 4):
            assert g.advance_iteration() == i


# ── Invariant 5: Cascade Delete ──────────────────────────────────────────────

class TestCascadeDelete:
    def test_remove_node_cascades_edges(self):
        g = FlowGraph(endpoint="GET /x")
        g.add_node(make_node("n1"))
        g.add_node(make_node("n2"))
        g.add_edge(make_edge("n1", "n2"))
        g.remove_node("n2")
        assert g.edge_count() == 0
        assert "n2" not in g.nodes

    def test_remove_node_cleans_terminal_index(self):
        g = FlowGraph(endpoint="GET /x")
        g.add_node(make_node("n1"))
        g.set_terminal_nodes(happy=["n1"])
        g.remove_node("n1")
        assert "n1" not in g.terminal_nodes.happy


# ── Query Helpers ────────────────────────────────────────────────────────────

class TestQueryHelpers:
    def test_edges_from(self):
        g = simple_graph()
        assert len(g.edges_from("n2")) == 2

    def test_edges_to(self):
        g = simple_graph()
        assert len(g.edges_to("n2")) == 1

    def test_all_terminal_ids(self):
        g = simple_graph()
        assert g.all_terminal_ids() == {"n3", "n4"}

    def test_unclassified_nodes(self):
        g = FlowGraph(endpoint="GET /x")
        g.add_node(make_node("n1", node_type=NodeType.ENTRY))
        g.add_node(make_node("n2"))  # UNKNOWN
        unclassified = g.unclassified_nodes()
        assert len(unclassified) == 1
        assert unclassified[0].id == "n2"

    def test_gap_edges(self):
        g = FlowGraph(endpoint="GET /x")
        g.add_node(make_node("a"))
        g.add_node(make_node("b"))
        g.add_edge(make_edge("a", "b", path_type=PathType.MISSING))
        assert len(g.gap_edges()) == 1

    def test_entry_node(self):
        g = simple_graph()
        assert g.entry_node().id == "n1"  # type: ignore[union-attr]

    def test_entry_node_none_when_empty(self):
        g = FlowGraph(endpoint="GET /x")
        assert g.entry_node() is None


# ── Path Traversal ───────────────────────────────────────────────────────────

class TestPathTraversal:
    def test_simple_two_paths(self):
        g = simple_graph()
        paths = g.all_paths("n1")
        assert len(paths) == 2
        assert ["n1", "n2", "n3"] in paths
        assert ["n1", "n2", "n4"] in paths

    def test_linear_single_path(self):
        g = FlowGraph(endpoint="GET /x")
        g.add_node(make_node("a", node_type=NodeType.ENTRY))
        g.add_node(make_node("b"))
        g.add_node(make_node("c", node_type=NodeType.RETURN))
        g.add_edge(make_edge("a", "b"))
        g.add_edge(make_edge("b", "c"))
        g.set_terminal_nodes(happy=["c"])
        paths = g.all_paths()
        assert paths == [["a", "b", "c"]]

    def test_cycle_handled(self):
        """A→B→C→B loop should not infinite-loop (cycle detection)."""
        g = FlowGraph(endpoint="GET /x")
        g.add_node(make_node("a", node_type=NodeType.ENTRY))
        g.add_node(make_node("b"))
        g.add_node(make_node("c", node_type=NodeType.RETURN))
        g.add_edge(make_edge("a", "b"))
        g.add_edge(make_edge("b", "c"))
        g.add_edge(make_edge("c", "b"))  # back edge — cycle
        g.set_terminal_nodes(happy=["c"])
        paths = g.all_paths("a")
        # At least one path exists — cycle won't crash
        assert any("c" in p for p in paths)

    def test_no_entry_returns_empty(self):
        g = FlowGraph(endpoint="GET /x")
        paths = g.all_paths()
        assert paths == []

    def test_auto_detects_entry_node(self):
        g = simple_graph()
        paths_with = g.all_paths("n1")
        paths_auto = g.all_paths()
        assert paths_with == paths_auto


# ── Serialization ────────────────────────────────────────────────────────────

class TestSerialization:
    def test_round_trip(self):
        g = simple_graph()
        data = g.to_dict()
        g2 = FlowGraph.from_dict(data)
        assert g2.endpoint == g.endpoint
        assert g2.node_count() == g.node_count()
        assert g2.edge_count() == g.edge_count()
        assert g2.terminal_nodes.happy == g.terminal_nodes.happy
        assert g2.terminal_nodes.error == g.terminal_nodes.error

    def test_round_trip_preserves_types(self):
        g = FlowGraph(endpoint="POST /test")
        g.add_node(FlowNode(
            id="n1",
            label="handler",
            node_type=NodeType.ENTRY,
            actor=ActorType.HANDLER,
            coverage=CoverageStatus.COVERED,
            confidence=0.95,
            source_ref=SourceRef(file_path="app.py", line_start=10, line_end=20),
        ))
        data = g.to_dict()
        g2 = FlowGraph.from_dict(data)
        n = g2.nodes["n1"]
        assert n.node_type == NodeType.ENTRY
        assert n.actor == ActorType.HANDLER
        assert n.coverage == CoverageStatus.COVERED
        assert n.confidence == pytest.approx(0.95)
        assert n.source_ref is not None
        assert n.source_ref.file_path == "app.py"
        assert n.source_ref.line_start == 10

    def test_empty_graph_round_trip(self):
        g = FlowGraph(endpoint="DELETE /x")
        g2 = FlowGraph.from_dict(g.to_dict())
        assert g2.endpoint == "DELETE /x"
        assert g2.node_count() == 0

    def test_got_iteration_preserved(self):
        g = FlowGraph(endpoint="GET /x")
        g.advance_iteration()
        g.advance_iteration()
        g2 = FlowGraph.from_dict(g.to_dict())
        assert g2.got_iteration == 2
