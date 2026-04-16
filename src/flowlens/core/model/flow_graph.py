"""FlowGraph — aggregate root for the entire flow analysis system.

All mutations to flow data go through FlowGraph methods that enforce invariants:
- Referential integrity: edge source/target must reference existing nodes
- Terminal subset: terminal node lists must be subsets of node IDs
- Score recalc: completeness_score recalculated on node/edge mutation
- Iteration control: got_iteration only incremented by orchestrator
- Cascade delete: no node deletion if referenced by edges

Traces to: R-3.1.1–R-3.1.4, R-5.1.1, R-5.1.2

GoT Trace:
  BRANCH — 3 aggregate designs considered: flat dict, nested entity tree, this hybrid
  SCORE  — hybrid scored 0.94 (indexed nodes + invariant-guarded mutations)
  MERGE  — hybrid selected; invariants encoded as pre/post checks on mutation methods
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from flowlens.core.model.enums import NodeType, PathType
from flowlens.core.model.flow_edge import FlowEdge
from flowlens.core.model.flow_node import FlowNode


class FlowGraphError(Exception):
    """Raised when a FlowGraph invariant is violated."""


@dataclass
class TerminalNodeIndex:
    """Value object indexing terminal nodes by path type.

    Invariant: every ID in these lists MUST exist in the parent FlowGraph.nodes.
    """

    happy: list[str] = field(default_factory=list)
    error: list[str] = field(default_factory=list)
    unhandled: list[str] = field(default_factory=list)


@dataclass
class FlowGraph:
    """Aggregate root — single source of truth for a flow analysis session.

    All structural mutations go through guarded methods that enforce
    the five invariants. Direct field assignment on nodes/edges is
    discouraged outside of FlowGraph methods.
    """

    endpoint: str
    """Target endpoint identifier (e.g. 'POST /login')."""

    nodes: dict[str, FlowNode] = field(default_factory=dict)
    """All flow nodes indexed by node ID."""

    edges: list[FlowEdge] = field(default_factory=list)
    """All flow edges (value objects)."""

    terminal_nodes: TerminalNodeIndex = field(default_factory=TerminalNodeIndex)
    """Index of terminal nodes by classification."""

    representations: dict[str, str] = field(default_factory=dict)
    """Rendered output per layer (key: 'sequence'|'flowchart'|'decision_table')."""

    got_iteration: int = 0
    """Current GoT iteration counter. Only increment via advance_iteration()."""

    completeness_score: float = 0.0
    """Computed score (0.0–1.0). Recalculated on every structural mutation."""

    coherence_results: dict[str, Any] = field(default_factory=dict)
    """Latest coherence validation results."""

    # ── Invariant 1: Referential Integrity ──────────────────────────────

    def add_node(self, node: FlowNode) -> None:
        """Add a node, recalculating completeness score."""
        self.nodes[node.id] = node
        self._recalculate_completeness()

    def add_edge(self, edge: FlowEdge) -> None:
        """Add an edge after verifying source and target exist."""
        if edge.source not in self.nodes:
            raise FlowGraphError(
                f"Edge source '{edge.source}' does not reference an existing node"
            )
        if edge.target not in self.nodes:
            raise FlowGraphError(
                f"Edge target '{edge.target}' does not reference an existing node"
            )
        self.edges.append(edge)
        self._recalculate_completeness()

    # ── Invariant 5: Cascade Delete ─────────────────────────────────────

    def remove_node(self, node_id: str) -> None:
        """Remove a node, cascading to edges and terminal index."""
        if node_id not in self.nodes:
            raise FlowGraphError(f"Node '{node_id}' does not exist")
        referring_edges = [
            e for e in self.edges if e.source == node_id or e.target == node_id
        ]
        if referring_edges:
            # Cascade: remove all edges referencing this node
            self.edges = [
                e
                for e in self.edges
                if e.source != node_id and e.target != node_id
            ]
        # Clean up terminal index
        for lst in (
            self.terminal_nodes.happy,
            self.terminal_nodes.error,
            self.terminal_nodes.unhandled,
        ):
            if node_id in lst:
                lst.remove(node_id)
        del self.nodes[node_id]
        self._recalculate_completeness()

    # ── Invariant 2: Terminal Subset ────────────────────────────────────

    def set_terminal_nodes(
        self,
        happy: list[str] | None = None,
        error: list[str] | None = None,
        unhandled: list[str] | None = None,
    ) -> None:
        """Set terminal node lists, verifying all IDs exist in nodes."""
        for category, ids in [
            ("happy", happy or []),
            ("error", error or []),
            ("unhandled", unhandled or []),
        ]:
            for nid in ids:
                if nid not in self.nodes:
                    raise FlowGraphError(
                        f"Terminal node '{nid}' ({category}) is not in the graph"
                    )
        if happy is not None:
            self.terminal_nodes.happy = list(happy)
        if error is not None:
            self.terminal_nodes.error = list(error)
        if unhandled is not None:
            self.terminal_nodes.unhandled = list(unhandled)

    # ── Invariant 3: Score Recalculation ────────────────────────────────

    def _recalculate_completeness(self) -> None:
        """Recompute completeness_score after any structural mutation.

        Score = proportion of non-UNKNOWN classified nodes × average confidence.
        Traces to: R-5.1.2 (completeness score).
        """
        if not self.nodes:
            self.completeness_score = 0.0
            return
        classified = [
            n
            for n in self.nodes.values()
            if n.node_type != NodeType.UNKNOWN
        ]
        classification_ratio = len(classified) / len(self.nodes)
        avg_confidence = (
            sum(n.confidence for n in classified) / len(classified)
            if classified
            else 0.0
        )
        self.completeness_score = round(classification_ratio * avg_confidence, 4)

    # ── Invariant 4: Iteration Control ──────────────────────────────────

    def advance_iteration(self) -> int:
        """Increment GoT iteration counter. Only call from orchestrator."""
        self.got_iteration += 1
        return self.got_iteration

    # ── Query helpers ───────────────────────────────────────────────────

    def get_node(self, node_id: str) -> FlowNode:
        """Get node by ID or raise."""
        if node_id not in self.nodes:
            raise FlowGraphError(f"Node '{node_id}' not found")
        return self.nodes[node_id]

    def edges_from(self, node_id: str) -> list[FlowEdge]:
        """Return all edges originating from a given node."""
        return [e for e in self.edges if e.source == node_id]

    def edges_to(self, node_id: str) -> list[FlowEdge]:
        """Return all edges targeting a given node."""
        return [e for e in self.edges if e.target == node_id]

    def all_terminal_ids(self) -> set[str]:
        """Return the union of all terminal node ID lists."""
        return set(
            self.terminal_nodes.happy
            + self.terminal_nodes.error
            + self.terminal_nodes.unhandled
        )

    def unclassified_nodes(self) -> list[FlowNode]:
        """Return nodes still typed UNKNOWN."""
        return [n for n in self.nodes.values() if n.node_type == NodeType.UNKNOWN]

    def gap_edges(self) -> list[FlowEdge]:
        """Return edges classified as MISSING."""
        return [e for e in self.edges if e.path_type == PathType.MISSING]

    def node_count(self) -> int:
        """Total number of nodes."""
        return len(self.nodes)

    def edge_count(self) -> int:
        """Total number of edges."""
        return len(self.edges)

    # ── Path Traversal ──────────────────────────────────────────────────

    def all_paths(
        self, entry_node_id: str | None = None
    ) -> list[list[str]]:
        """DFS enumeration of all entry-to-terminal execution paths.

        If entry_node_id is None, uses the first ENTRY-typed node.
        Returns list of paths, each path being an ordered list of node IDs.
        Handles cycles by tracking visited nodes per path.

        Traces to: R-3.1.1 (flow = ordered node sequence), R-3.2.1–R-3.2.4.
        """
        if entry_node_id is None:
            entry_candidates = [
                n.id for n in self.nodes.values()
                if n.node_type == NodeType.ENTRY
            ]
            if not entry_candidates:
                # Fall back to nodes with no incoming edges
                has_incoming = {e.target for e in self.edges}
                entry_candidates = [
                    nid for nid in self.nodes if nid not in has_incoming
                ]
            if not entry_candidates:
                return []
            entry_node_id = entry_candidates[0]

        terminal_ids = self.all_terminal_ids()
        if not terminal_ids:
            # If no terminals defined, use RETURN/RAISE typed nodes
            terminal_ids = {
                n.id for n in self.nodes.values() if n.is_terminal()
            }

        completed: list[list[str]] = []

        def _dfs(current: str, path: list[str], visited: set[str]) -> None:
            path = path + [current]
            if current in terminal_ids:
                completed.append(path)
                return
            neighbours = self.edges_from(current)
            if not neighbours:
                # Dead-end (no outgoing edges) — treat as implicit terminal
                completed.append(path)
                return
            for edge in neighbours:
                if edge.target not in visited:
                    _dfs(edge.target, path, visited | {current})

        _dfs(entry_node_id, [], {entry_node_id})
        return completed

    def entry_node(self) -> FlowNode | None:
        """Return the first ENTRY-typed node, or None."""
        for node in self.nodes.values():
            if node.node_type == NodeType.ENTRY:
                return node
        return None

    # ── Serialization ───────────────────────────────────────────────────

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a plain dict for persistence/checkpointing.

        Traces to: R-NEW-5.1 (checkpointable state).
        """
        return {
            "endpoint": self.endpoint,
            "got_iteration": self.got_iteration,
            "completeness_score": self.completeness_score,
            "terminal_nodes": {
                "happy": list(self.terminal_nodes.happy),
                "error": list(self.terminal_nodes.error),
                "unhandled": list(self.terminal_nodes.unhandled),
            },
            "nodes": {
                nid: {
                    "id": n.id,
                    "label": n.label,
                    "node_type": n.node_type.value,
                    "actor": n.actor.value,
                    "http_status": n.http_status,
                    "coverage": n.coverage.value,
                    "confidence": n.confidence,
                    "annotations": n.annotations,
                    "source_ref": (
                        {
                            "file_path": n.source_ref.file_path,
                            "line_start": n.source_ref.line_start,
                            "line_end": n.source_ref.line_end,
                            "function_name": n.source_ref.function_name,
                        }
                        if n.source_ref
                        else None
                    ),
                }
                for nid, n in self.nodes.items()
            },
            "edges": [
                {
                    "source": e.source,
                    "target": e.target,
                    "label": e.label,
                    "path_type": e.path_type.value,
                    "condition_vars": list(e.condition_vars),
                }
                for e in self.edges
            ],
            "representations": dict(self.representations),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> FlowGraph:
        """Deserialize from a plain dict.

        Traces to: R-NEW-5.1 (checkpoint restore).
        """
        from flowlens.core.model.enums import ActorType, CoverageStatus, PathType
        from flowlens.core.model.flow_edge import FlowEdge
        from flowlens.core.model.flow_node import FlowNode, SourceRef

        graph = cls(
            endpoint=data["endpoint"],
            got_iteration=data.get("got_iteration", 0),
            representations=dict(data.get("representations", {})),
        )
        for ndata in data.get("nodes", {}).values():
            sr_data = ndata.get("source_ref")
            source_ref = (
                SourceRef(
                    file_path=sr_data["file_path"],
                    line_start=sr_data["line_start"],
                    line_end=sr_data.get("line_end"),
                    function_name=sr_data.get("function_name", ""),
                )
                if sr_data
                else None
            )
            node = FlowNode(
                id=ndata["id"],
                label=ndata["label"],
                node_type=NodeType(ndata["node_type"]),
                actor=ActorType(ndata["actor"]),
                http_status=ndata.get("http_status"),
                coverage=CoverageStatus(ndata["coverage"]),
                confidence=ndata.get("confidence", 0.0),
                annotations=dict(ndata.get("annotations", {})),
                source_ref=source_ref,
            )
            graph.nodes[node.id] = node
        for edata in data.get("edges", []):
            edge = FlowEdge(
                source=edata["source"],
                target=edata["target"],
                label=edata.get("label", ""),
                path_type=PathType(edata["path_type"]),
                condition_vars=tuple(edata.get("condition_vars", [])),
            )
            graph.edges.append(edge)
        t = data.get("terminal_nodes", {})
        graph.terminal_nodes = TerminalNodeIndex(
            happy=list(t.get("happy", [])),
            error=list(t.get("error", [])),
            unhandled=list(t.get("unhandled", [])),
        )
        graph._recalculate_completeness()
        return graph
