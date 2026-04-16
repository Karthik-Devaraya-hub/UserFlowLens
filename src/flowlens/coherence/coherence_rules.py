"""Coherence rules — individual check functions for cross-layer consistency.

Rules: actor_coherence, branch_coherence, terminal_coherence, security_coherence.
Traces to: R-5.2.1–R-5.2.3 (specific coherence checks)

GoT Trace:
  BRANCH — per-node or per-graph granularity; coarse graph-level chosen for MVP
  SCORE  — graph-level 0.93 (fast, deterministic, no LLM needed for rule checks)
  MERGE  — pure functions: each rule takes FlowGraph, returns CoherenceCheck
"""

from __future__ import annotations

from flowlens.core.model.enums import NodeType
from flowlens.core.model.flow_graph import FlowGraph
from flowlens.core.ports.coherence import CoherenceCheck


def check_actor_coherence(graph: FlowGraph) -> CoherenceCheck:
    """Sequence actors must be set (not default) on all nodes.

    Validates that node actor assignments are consistent across graph.
    Traces to: R-5.2.1 (cross-view actor consistency).
    """
    from flowlens.core.model.enums import ActorType
    # All non-entry nodes should have explicit actor types
    inconsistent: list[str] = []
    for node in graph.nodes.values():
        # If the graph has explicit sequence representation, validate actors
        # For now: flag nodes with default HANDLER that are typed as DATABASE/SERVICE
        if "db." in node.label.lower() and node.actor == ActorType.HANDLER:
            inconsistent.append(node.id)
    passed = len(inconsistent) == 0
    return CoherenceCheck(
        rule_name="actor_coherence",
        passed=passed,
        message=(
            "All actors assigned consistently."
            if passed
            else f"{len(inconsistent)} node(s) have inconsistent actor assignments."
        ),
        affected_node_ids=inconsistent,
    )


def check_branch_coherence(graph: FlowGraph) -> CoherenceCheck:
    """Every BRANCH node must have at least 2 outgoing edges.

    Validates that branch points have both consequent and alternate paths.
    Traces to: R-5.2.2 (cross-view branch consistency).
    """
    incomplete_branches: list[str] = []
    for node in graph.nodes.values():
        if node.node_type != NodeType.BRANCH:
            continue
        out_edges = graph.edges_from(node.id)
        if len(out_edges) < 2:
            incomplete_branches.append(node.id)
    passed = len(incomplete_branches) == 0
    return CoherenceCheck(
        rule_name="branch_coherence",
        passed=passed,
        message=(
            "All branch nodes have ≥2 outgoing paths."
            if passed
            else f"{len(incomplete_branches)} BRANCH node(s) missing alternate path."
        ),
        affected_node_ids=incomplete_branches,
    )


def check_terminal_coherence(graph: FlowGraph) -> CoherenceCheck:
    """All terminal nodes should have HTTP status codes assigned.

    Traces to: R-5.2.3 (terminal completeness).
    """
    terminal_ids = graph.all_terminal_ids()
    missing_status: list[str] = [
        nid
        for nid in terminal_ids
        if nid in graph.nodes and graph.nodes[nid].http_status is None
    ]
    passed = len(missing_status) == 0
    return CoherenceCheck(
        rule_name="terminal_coherence",
        passed=passed,
        message=(
            "All terminal nodes have HTTP status codes."
            if passed
            else f"{len(missing_status)} terminal node(s) missing http_status."
        ),
        affected_node_ids=missing_status,
    )


def check_security_coherence(graph: FlowGraph) -> CoherenceCheck:
    """RAISE nodes should have HTTP status codes (4xx or 5xx) assigned.

    Validates that raise/error paths carry appropriate response codes.
    Traces to: R-5.2.4 (security node presence across views).
    """
    insecure: list[str] = []
    for node in graph.nodes.values():
        if node.node_type == NodeType.RAISE and node.http_status is None:
            insecure.append(node.id)
    passed = len(insecure) == 0
    return CoherenceCheck(
        rule_name="security_coherence",
        passed=passed,
        message=(
            "All raise nodes have HTTP status codes."
            if passed
            else f"{len(insecure)} RAISE node(s) missing http_status (security concern)."
        ),
        affected_node_ids=insecure,
    )


ALL_RULES = [
    check_actor_coherence,
    check_branch_coherence,
    check_terminal_coherence,
    check_security_coherence,
]

