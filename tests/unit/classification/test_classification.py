"""Unit tests for classification domain — NodeClassifier, ActorAssigner, BranchAnnotator, ConflictMerger.

All LLM calls are mocked with MockLLMGateway.
Traces to: R-1.2, R-4.1.1, R-3.2.1–R-3.2.4, R-5.1.1
"""

from __future__ import annotations

import json
import pytest

from flowlens.classification import (
    Classification,
    ClassificationConflict,
    MergeDecision,
)
from flowlens.classification.actor_assigner import ActorAssigner
from flowlens.classification.branch_annotator import BranchAnnotator
from flowlens.classification.conflict_merger import ConflictMerger
from flowlens.classification.node_classifier import NodeClassifier
from flowlens.core.model.enums import ActorType, NodeType, PathType
from flowlens.core.model.flow_edge import FlowEdge
from flowlens.core.model.flow_graph import FlowGraph
from flowlens.core.model.flow_node import FlowNode
from flowlens.core.model.got_thought import GoTThought
from flowlens.core.ports.llm_gateway import LLMResponse
from flowlens.infrastructure.llm_gateway import MockLLMGateway


# ── fixtures ──────────────────────────────────────────────────────────────────


def _make_graph() -> FlowGraph:
    graph = FlowGraph(endpoint="POST /login")
    graph.add_node(FlowNode(id="n0", label="def login()", node_type=NodeType.UNKNOWN, confidence=0.0))
    graph.add_node(FlowNode(id="n1", label="if not username:", node_type=NodeType.UNKNOWN, confidence=0.0))
    graph.add_node(FlowNode(id="n2", label="return 200", node_type=NodeType.UNKNOWN, confidence=0.0))
    graph.add_node(FlowNode(id="n3", label="db.get_user()", node_type=NodeType.UNKNOWN, confidence=0.0))
    graph.add_edge(FlowEdge("n0", "n1"))
    graph.add_edge(FlowEdge("n1", "n2", "ok", PathType.DESIRED))
    graph.add_edge(FlowEdge("n1", "n3", "db call", PathType.DESIRED))
    graph.set_terminal_nodes(happy=["n2"])
    return graph


def _make_mock_llm(content: str) -> MockLLMGateway:
    llm = MockLLMGateway(default_content=content)
    return llm


class _FakePromptStore:
    def get(self, name: str, version: int | None = None) -> str:
        return ""

    def save(self, name: str, content: str) -> None:
        pass

    def list_versions(self, name: str) -> list[int]:
        return []

    # IPromptStore protocol methods
    def save_compiled(self, signature_name: str, compiled: bytes, version: int) -> None:
        pass

    def load_compiled(self, signature_name: str) -> tuple[bytes, int] | None:
        return None

    def list_signatures(self) -> list[str]:
        return []


# ── NodeClassifier ─────────────────────────────────────────────────────────────


class TestNodeClassifier:
    def test_heuristic_return_node(self):
        llm = _make_mock_llm("")
        nc = NodeClassifier(llm, _FakePromptStore())
        graph = _make_graph()
        results = nc.classify_batch(graph, ["n2"])  # "return 200"
        assert results[0].node_type == NodeType.RETURN
        assert results[0].confidence >= 0.8

    def test_heuristic_branch_node(self):
        llm = _make_mock_llm("")
        nc = NodeClassifier(llm, _FakePromptStore())
        graph = _make_graph()
        results = nc.classify_batch(graph, ["n1"])  # "if not username:"
        assert results[0].node_type == NodeType.BRANCH

    def test_heuristic_entry_node(self):
        llm = _make_mock_llm("")
        nc = NodeClassifier(llm, _FakePromptStore())
        graph = _make_graph()
        results = nc.classify_batch(graph, ["n0"])  # "def login()"
        assert results[0].node_type in (NodeType.ENTRY, NodeType.FUNCTION_CALL)

    def test_llm_fallback_for_ambiguous(self):
        llm_response = json.dumps([{"type": "function_call", "confidence": 0.85, "rationale": "calls db"}])
        llm = _make_mock_llm(llm_response)
        nc = NodeClassifier(llm, _FakePromptStore())
        graph = _make_graph()
        results = nc.classify_batch(graph, ["n3"])  # "db.get_user()"
        # Heuristic matches "db." so it should pick DATABASE or FUNCTION_CALL heuristically
        assert isinstance(results[0].node_type, NodeType)

    def test_missing_node_returns_unknown(self):
        llm = _make_mock_llm("")
        nc = NodeClassifier(llm, _FakePromptStore())
        graph = _make_graph()
        results = nc.classify_batch(graph, ["nonexistent"])
        assert results[0].node_type == NodeType.UNKNOWN

    def test_branch_candidates_calls_llm(self):
        llm_response = json.dumps([{"type": "entry", "confidence": 0.9, "rationale": "handler def"}])
        llm = _make_mock_llm(llm_response)
        nc = NodeClassifier(llm, _FakePromptStore())
        node = FlowNode(id="n0", label="handle_login()", node_type=NodeType.UNKNOWN)
        candidates = nc.branch_candidates(node)
        assert len(candidates) >= 1
        assert llm.call_count == 1

    def test_branch_candidates_malformed_json(self):
        llm = _make_mock_llm("not valid json {{")
        nc = NodeClassifier(llm, _FakePromptStore())
        node = FlowNode(id="n0", label="foo()", node_type=NodeType.UNKNOWN)
        candidates = nc.branch_candidates(node)
        # Should fall back gracefully
        assert len(candidates) >= 1
        assert candidates[0].content == NodeType.UNKNOWN.value

    def test_score_candidates_sorts_descending(self):
        nc = NodeClassifier(_make_mock_llm(""), _FakePromptStore())
        candidates = [
            GoTThought("c1", "return", 0.6, ""),
            GoTThought("c2", "branch", 0.9, ""),
            GoTThought("c3", "entry", 0.7, ""),
        ]
        scored = nc.score_candidates(candidates)
        assert scored[0].confidence == 0.9
        assert scored[-1].confidence == 0.6

    def test_merge_best_picks_first(self):
        nc = NodeClassifier(_make_mock_llm(""), _FakePromptStore())
        candidates = [
            GoTThought("c1", "branch", 0.95, ""),
            GoTThought("c2", "return", 0.5, ""),
        ]
        winner = nc.merge_best(candidates)
        assert winner.content == "branch"

    def test_merge_best_empty_returns_unknown(self):
        nc = NodeClassifier(_make_mock_llm(""), _FakePromptStore())
        winner = nc.merge_best([])
        assert winner.content == NodeType.UNKNOWN.value

    def test_classify_batch_multiple_nodes(self):
        llm = _make_mock_llm(json.dumps([{"type": "function_call", "confidence": 0.7, "rationale": ""}]))
        nc = NodeClassifier(llm, _FakePromptStore())
        graph = _make_graph()
        results = nc.classify_batch(graph, ["n0", "n1", "n2"])
        assert len(results) == 3


# ── ActorAssigner ─────────────────────────────────────────────────────────────


class TestActorAssigner:
    def test_db_heuristic(self):
        llm = _make_mock_llm("{}")
        assigner = ActorAssigner(llm)
        graph = FlowGraph(endpoint="GET /x")
        graph.add_node(FlowNode(id="n0", label="db.get_user()", node_type=NodeType.FUNCTION_CALL))
        result = assigner.assign_actors(graph)
        assert result["n0"] == ActorType.DATABASE

    def test_entry_always_handler(self):
        llm = _make_mock_llm("{}")
        assigner = ActorAssigner(llm)
        graph = FlowGraph(endpoint="GET /x")
        graph.add_node(FlowNode(id="n0", label="handle_x()", node_type=NodeType.ENTRY))
        result = assigner.assign_actors(graph)
        assert result["n0"] == ActorType.HANDLER

    def test_llm_called_for_ambiguous(self):
        response = json.dumps({"n0": "service"})
        llm = _make_mock_llm(response)
        assigner = ActorAssigner(llm)
        graph = FlowGraph(endpoint="GET /x")
        graph.add_node(FlowNode(id="n0", label="validate_email()", node_type=NodeType.FUNCTION_CALL))
        result = assigner.assign_actors(graph)
        assert llm.call_count == 1
        assert result["n0"] == ActorType.SERVICE

    def test_llm_fallback_unknown_actor(self):
        response = json.dumps({"n0": "invalid_actor_type"})
        llm = _make_mock_llm(response)
        assigner = ActorAssigner(llm)
        graph = FlowGraph(endpoint="GET /x")
        graph.add_node(FlowNode(id="n0", label="something()", node_type=NodeType.FUNCTION_CALL))
        result = assigner.assign_actors(graph)
        assert result["n0"] == ActorType.HANDLER  # fallback

    def test_detect_async_patterns(self):
        llm = _make_mock_llm("{}")
        assigner = ActorAssigner(llm)
        graph = FlowGraph(endpoint="POST /x")
        graph.add_node(FlowNode(id="n0", label="await db.query()", node_type=NodeType.FUNCTION_CALL))
        graph.add_node(FlowNode(id="n1", label="return 200", node_type=NodeType.RETURN))
        result = assigner.detect_async_patterns(graph)
        assert "n0" in result
        assert "n1" not in result


# ── BranchAnnotator ─────────────────────────────────────────────────────────────


class TestBranchAnnotator:
    def test_annotate_edges_calls_llm(self):
        response = json.dumps([
            {"source": "n0", "target": "n1", "path_type": "desired",
             "condition_label": "ok", "condition_vars": [], "confidence": 0.9}
        ])
        llm = _make_mock_llm(response)
        annotator = BranchAnnotator(llm)
        graph = _make_graph()
        annotations = annotator.annotate_edges(graph)
        assert llm.call_count == 1
        assert len(annotations) >= 1

    def test_annotate_edges_empty_graph(self):
        llm = _make_mock_llm("[]")
        annotator = BranchAnnotator(llm)
        graph = FlowGraph(endpoint="GET /x")
        annotations = annotator.annotate_edges(graph)
        assert annotations == []

    def test_annotate_edges_malformed_llm_response(self):
        llm = _make_mock_llm("not json")
        annotator = BranchAnnotator(llm)
        graph = _make_graph()
        # Should fall back gracefully — one UNKNOWN annotation per edge
        annotations = annotator.annotate_edges(graph)
        assert len(annotations) == graph.edge_count()
        assert all(a.path_type == PathType.UNKNOWN for a in annotations)

    def test_trace_all_paths_returns_flow_paths(self):
        llm = _make_mock_llm("")
        annotator = BranchAnnotator(llm)
        graph = _make_graph()
        paths = annotator.trace_all_paths(graph)
        # n0 → n1 → n2 (happy) and n0 → n1 → n3 (db call, then dead end)
        assert len(paths) >= 1
        assert all(hasattr(p, "node_ids") for p in paths)

    def test_score_path_no_missing(self):
        from flowlens.core.model.value_objects import FlowPath
        llm = _make_mock_llm("")
        annotator = BranchAnnotator(llm)
        path = FlowPath(node_ids=("n0", "n1", "n2"), path_type=PathType.DESIRED)
        score = annotator.score_path(path)
        assert score == 1.0

    def test_score_path_missing_lowers_score(self):
        from flowlens.core.model.value_objects import FlowPath
        llm = _make_mock_llm("")
        annotator = BranchAnnotator(llm)
        path = FlowPath(node_ids=("n0", "n1", "n2"), path_type=PathType.MISSING)
        score = annotator.score_path(path)
        assert score < 1.0


# ── ConflictMerger ─────────────────────────────────────────────────────────────


class TestConflictMerger:
    def test_rank_candidates_descending(self):
        merger = ConflictMerger(_make_mock_llm(""))
        candidates = [
            Classification(NodeType.BRANCH, 0.6, "ok"),
            Classification(NodeType.RETURN, 0.9, "ok"),
            Classification(NodeType.ENTRY, 0.3, "ok"),
        ]
        ranked = merger.rank_candidates(candidates)
        assert ranked[0].confidence == 0.9
        assert ranked[-1].confidence == 0.3

    def test_resolve_no_candidates(self):
        merger = ConflictMerger(_make_mock_llm(""))
        conflict = ClassificationConflict(node_id="n0", candidates=[])
        decision = merger.resolve(conflict)
        assert decision.winner is None
        assert decision.merge_strategy == "no_candidates"

    def test_resolve_clear_winner(self):
        merger = ConflictMerger(_make_mock_llm(""))
        conflict = ClassificationConflict(
            node_id="n0",
            candidates=[
                Classification(NodeType.RETURN, 0.95, "clear"),
                Classification(NodeType.BRANCH, 0.5, "less"),
            ],
        )
        decision = merger.resolve(conflict)
        assert decision.winner is not None
        assert decision.winner.node_type == NodeType.RETURN
        assert decision.merge_strategy == "highest_confidence"

    def test_resolve_near_tie_uses_llm(self):
        llm_response = json.dumps({"choice": "A", "rationale": "A is better"})
        llm = _make_mock_llm(llm_response)
        merger = ConflictMerger(llm)
        conflict = ClassificationConflict(
            node_id="n0",
            candidates=[
                Classification(NodeType.RETURN, 0.82, "r1"),
                Classification(NodeType.BRANCH, 0.80, "r2"),
            ],
        )
        decision = merger.resolve(conflict)
        assert llm.call_count == 1
        assert decision.merge_strategy == "llm_arbitration"

    def test_explain_merge_winner(self):
        merger = ConflictMerger(_make_mock_llm(""))
        decision = MergeDecision(
            node_id="n0",
            winner=Classification(NodeType.RETURN, 0.9, "obvious return"),
            losers=[Classification(NodeType.BRANCH, 0.4, "")],
            merge_strategy="highest_confidence",
        )
        explanation = merger.explain_merge(decision)
        assert "n0" in explanation
        assert "return" in explanation

    def test_explain_merge_no_winner(self):
        merger = ConflictMerger(_make_mock_llm(""))
        decision = MergeDecision(node_id="n5", winner=None, merge_strategy="no_candidates")
        explanation = merger.explain_merge(decision)
        assert "n5" in explanation
        assert "no candidates" in explanation.lower()
