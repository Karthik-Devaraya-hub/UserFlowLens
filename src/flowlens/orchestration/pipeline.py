"""Pipeline — LangGraph StateGraph definition with all phases and conditional edges.

Traces to: R-5.3.2 (loop on coherence failure), R-NEW-5.1 (checkpointable state)

GoT Trace:
  BRANCH — 2 graph layouts: flat linear with manual loops vs StateGraph with conditional edges
  SCORE  — StateGraph scored 0.95 (native checkpointing, visual debugging, conditional routing)
  MERGE  — LangGraph StateGraph with 8 nodes, 2 conditional edges

Nodes (one per pipeline phase):
  extract            → Phase 0
  classify           → Phase 1
  assign_actors      → Phase 2
  annotate_branches  → Phase 3
  exhaust_conditions → Phase 4
  close_gaps         → Phase 5
  validate_coherence → Phase 6
  synthesize         → Phase 7

Conditional Edges:
  close_gaps → annotate_branches   IF unhandled > 0 AND iteration < max
  close_gaps → validate_coherence  OTHERWISE

  validate_coherence → annotate_branches  IF coherence_score < threshold
  validate_coherence → synthesize         OTHERWISE
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, TypedDict

from flowlens.core.model.flow_graph import FlowGraph
from flowlens.orchestration.convergence import ConvergenceChecker, ConvergenceConfig


# ── Pipeline State (shared across all nodes) ────────────────────────

class PipelineState(TypedDict, total=True):
    """Typed state dict flowing through the LangGraph StateGraph.

    Each node reads and writes to this shared state dict.
    Traces to: R-NEW-5.1 (checkpointable state).
    """

    source_path: str
    endpoint: str
    graph: FlowGraph | None
    coherence_score: float
    gap_iteration: int
    coherence_iteration: int
    error: str | None
    phase: str
    metadata: dict[str, Any]
    # Domain service container (optional; set by caller for real runs)
    _container: Any


# ── Node functions (phase implementations) ──────────────────────────
# Each function: reads state, calls domain services if _container present,
# writes results back to state.  Safe to call without a container (no-op fallback).


def extract(state: PipelineState) -> PipelineState:
    """Phase 0: Extract raw flow nodes and edges from source code.

    Calls ASTExtractor + FastAPI/Flask inspector if source_path is set.
    Traces to: R-2.3.1–R-2.4.4
    """
    state["phase"] = "extract"
    source_path = state.get("source_path", "")
    container = state.get("_container")
    if not source_path or not container:
        return state

    try:
        from pathlib import Path
        from flowlens.core.ports.extraction import IExtractor
        from flowlens.core.model.value_objects import EndpointId
        extractor = container.resolve(IExtractor)
        # Parse endpoint string "METHOD /path" → EndpointId
        endpoint_str = state.get("endpoint", "")
        ep_parts = endpoint_str.split(" ", 1)
        endpoint_id: EndpointId | None = None
        if len(ep_parts) == 2:
            endpoint_id = EndpointId(method=ep_parts[0], route=ep_parts[1])
        result = extractor.extract(Path(source_path), endpoint_id)  # type: ignore[call-arg]
        from flowlens.extraction.acl import to_flow_graph
        state["graph"] = to_flow_graph(result)
    except Exception as exc:  # noqa: BLE001
        state["error"] = f"extract phase error: {exc}"
    return state


def classify(state: PipelineState) -> PipelineState:
    """Phase 1: Classify node types using LLM (DSPy signature).

    Calls NodeClassifier.classify_batch() for all UNKNOWN nodes.
    Traces to: R-1.2, R-5.1.1
    """
    state["phase"] = "classify"
    graph: FlowGraph | None = state.get("graph")
    container = state.get("_container")
    if graph is None or container is None:
        return state

    try:
        from flowlens.core.ports.classification import IClassifier
        classifier = container.resolve(IClassifier)
        unknown_ids = [n.id for n in graph.unclassified_nodes()]
        if unknown_ids:
            results = classifier.classify_batch(graph, unknown_ids)
            for node_id, classification in zip(unknown_ids, results):
                node = graph.nodes[node_id]
                node.node_type = classification.node_type
                node.confidence = classification.confidence
    except Exception as exc:  # noqa: BLE001
        state["error"] = f"classify phase error: {exc}"
    return state


def assign_actors(state: PipelineState) -> PipelineState:
    """Phase 2: Assign actor roles for sequence diagram placement.

    Calls ActorAssigner.assign_actors() on the current graph.
    Traces to: R-4.1.1
    """
    state["phase"] = "assign_actors"
    graph: FlowGraph | None = state.get("graph")
    container = state.get("_container")
    if graph is None or container is None:
        return state

    try:
        from flowlens.core.ports.llm_gateway import ILLMGateway
        from flowlens.classification.actor_assigner import ActorAssigner
        llm = container.resolve(ILLMGateway)
        assigner = ActorAssigner(llm)
        assignments = assigner.assign_actors(graph)
        for node_id, actor_type in assignments.items():
            if node_id in graph.nodes:
                graph.nodes[node_id].actor = actor_type
    except Exception as exc:  # noqa: BLE001
        state["error"] = f"assign_actors phase error: {exc}"
    return state


def annotate_branches(state: PipelineState) -> PipelineState:
    """Phase 3: Annotate edges with path type and condition variables.

    Calls BranchAnnotator.annotate_edges() and applies annotations.
    Traces to: R-3.2.1–R-3.2.4, R-4.2.3
    """
    state["phase"] = "annotate_branches"
    graph: FlowGraph | None = state.get("graph")
    container = state.get("_container")
    if graph is None or container is None:
        return state

    try:
        from flowlens.core.ports.llm_gateway import ILLMGateway
        from flowlens.classification.branch_annotator import BranchAnnotator
        from flowlens.core.model.flow_edge import FlowEdge
        llm = container.resolve(ILLMGateway)
        annotator = BranchAnnotator(llm)
        annotations = annotator.annotate_edges(graph)
        # Rebuild edges with updated path_type and condition_vars
        annotation_map = {
            (a.edge_source, a.edge_target): a for a in annotations
        }
        new_edges = []
        for edge in graph.edges:
            ann = annotation_map.get((edge.source, edge.target))
            if ann:
                new_edges.append(
                    FlowEdge(
                        source=edge.source,
                        target=edge.target,
                        label=ann.condition_label or edge.label,
                        path_type=ann.path_type,
                        condition_vars=ann.condition_vars,
                    )
                )
            else:
                new_edges.append(edge)
        graph.edges = new_edges
    except Exception as exc:  # noqa: BLE001
        state["error"] = f"annotate_branches phase error: {exc}"
    return state


def exhaust_conditions(state: PipelineState) -> PipelineState:
    """Phase 4: Build truth table, enumerate all condition combinations.

    Calls ConditionExtractor + TruthTableBuilder to get full table.
    Traces to: R-3.5.2
    """
    state["phase"] = "exhaust_conditions"
    graph: FlowGraph | None = state.get("graph")
    if graph is None:
        return state

    try:
        from flowlens.gap_analysis.condition_extractor import ConditionExtractor
        from flowlens.gap_analysis.truth_table_builder import TruthTableBuilder
        extractor = ConditionExtractor()
        builder = TruthTableBuilder()
        condition_vars = extractor.extract(graph)
        truth_table = builder.build(condition_vars, graph)
        meta = state.get("metadata") or {}
        meta["truth_table_rows"] = len(truth_table.rows)
        meta["condition_variables"] = condition_vars
        state["metadata"] = meta
    except Exception as exc:  # noqa: BLE001
        state["error"] = f"exhaust_conditions phase error: {exc}"
    return state


def close_gaps(state: PipelineState) -> PipelineState:
    """Phase 5: Detect gaps and inject missing-path nodes.

    Calls GapDetector + SeverityClassifier + GapCloser.
    After this phase, a conditional edge decides whether to loop back.
    Traces to: R-3.5.1, R-6.2
    """
    state["phase"] = "close_gaps"
    graph: FlowGraph | None = state.get("graph")
    container = state.get("_container")
    if graph is None:
        graph.advance_iteration() if graph else None
        return state

    graph.advance_iteration()

    try:
        from flowlens.gap_analysis.condition_extractor import ConditionExtractor
        from flowlens.gap_analysis.truth_table_builder import TruthTableBuilder
        from flowlens.gap_analysis.gap_detector import GapDetector

        extractor = ConditionExtractor()
        builder = TruthTableBuilder()
        condition_vars = extractor.extract(graph)
        truth_table = builder.build(condition_vars, graph)

        detector = GapDetector()
        gaps = detector.detect(truth_table, graph)

        if gaps and container:
            from flowlens.core.ports.llm_gateway import ILLMGateway
            from flowlens.gap_analysis.severity_classifier import SeverityClassifier
            from flowlens.gap_analysis.gap_closer import GapCloser
            llm = container.resolve(ILLMGateway)
            severity_cls = SeverityClassifier(llm)
            closer = GapCloser(llm)
            classified_gaps = severity_cls.classify_batch(gaps, graph)
            for gap in classified_gaps:
                closer.inject_placeholder_node(gap, graph)
    except Exception as exc:  # noqa: BLE001
        state["error"] = f"close_gaps phase error: {exc}"
    return state


def validate_coherence(state: PipelineState) -> PipelineState:
    """Phase 6: Validate cross-layer coherence of the 3-layer output.

    Calls CoherenceValidator.validate(); stores score in state.
    Traces to: R-5.2.1–R-5.2.4, R-5.3.3
    """
    state["phase"] = "validate_coherence"
    state.setdefault("coherence_iteration", 0)
    state["coherence_iteration"] = state["coherence_iteration"] + 1
    graph: FlowGraph | None = state.get("graph")
    container = state.get("_container")
    if graph is None or container is None:
        state["coherence_score"] = 0.0
        return state

    try:
        from flowlens.core.ports.llm_gateway import ILLMGateway
        from flowlens.coherence.coherence_validator import CoherenceValidator
        llm = container.resolve(ILLMGateway)
        validator = CoherenceValidator(llm)
        report = validator.validate(graph)
        state["coherence_score"] = report.overall_score
        graph.coherence_results = {
            "checks_passed": len(report.checks_passed),
            "checks_failed": len(report.checks_failed),
            "overall_score": report.overall_score,
        }
    except Exception as exc:  # noqa: BLE001
        state["error"] = f"validate_coherence phase error: {exc}"
        state["coherence_score"] = 0.0
    return state


def synthesize(state: PipelineState) -> PipelineState:
    """Phase 7: Generate test suggestions, security review, completeness report.

    Calls TestSuggester + SecurityReviewer + all 4 renderers.
    Traces to: R-8.1–R-8.3, R-4.4.1
    """
    state["phase"] = "synthesize"
    graph: FlowGraph | None = state.get("graph")
    if graph is None:
        return state

    try:
        from flowlens.synthesis.test_suggester import TestSuggester
        from flowlens.synthesis.security_reviewer import SecurityReviewer
        from flowlens.classification.branch_annotator import BranchAnnotator
        from flowlens.rendering.sequence_renderer import SequenceRenderer
        from flowlens.rendering.flowchart_renderer import FlowchartRenderer
        from flowlens.rendering.decision_table_renderer import DecisionTableRenderer
        from flowlens.rendering.report_renderer import ReportRenderer
        from flowlens.infrastructure.llm_gateway import MockLLMGateway

        container = state.get("_container")
        llm = container.resolve(__import__("flowlens.core.ports.llm_gateway", fromlist=["ILLMGateway"]).ILLMGateway) if container else MockLLMGateway()

        # Trace paths
        annotator = BranchAnnotator(llm)
        paths = annotator.trace_all_paths(graph)

        # Test suggestions
        suggester = TestSuggester()
        suggestions = suggester.suggest_all(graph, paths)
        gap_tests = suggester.suggest_for_gaps(graph)

        # Security review
        reviewer = SecurityReviewer()
        findings = reviewer.review(graph)

        # Render all 3 layers + report
        graph.representations["sequence"] = SequenceRenderer().render(graph)
        graph.representations["flowchart"] = FlowchartRenderer().render(graph)
        graph.representations["decision_table"] = DecisionTableRenderer().render(graph)
        graph.representations["report"] = ReportRenderer().render(graph)

        meta = state.get("metadata") or {}
        meta["test_suggestions"] = len(suggestions) + len(gap_tests)
        meta["security_findings"] = len(findings)
        state["metadata"] = meta
    except Exception as exc:  # noqa: BLE001
        state["error"] = f"synthesize phase error: {exc}"
    return state


# ── Conditional edge routers ────────────────────────────────────────

def _gap_loop_router(state: PipelineState) -> str:
    """Decide whether to loop back for gap closure or proceed to coherence.

    Traces to: IMPLEMENTATION_PLAN §2.2.2 conditional edge 1.
    """
    graph = state.get("graph")
    if graph is None:
        return "validate_coherence"
    checker = ConvergenceChecker()  # will be injected properly in Slice 4
    if checker.should_continue_gap_closure(graph):
        return "annotate_branches"
    return "validate_coherence"


def _coherence_loop_router(state: PipelineState) -> str:
    """Decide whether to loop back for coherence repair or proceed to synthesis.

    Traces to: IMPLEMENTATION_PLAN §2.2.2 conditional edge 2.
    """
    score = state.get("coherence_score", 0.0)
    iteration = state.get("coherence_iteration", 0)
    checker = ConvergenceChecker()  # will be injected properly in Slice 4
    if checker.should_continue_coherence(score, iteration):
        return "annotate_branches"
    return "synthesize"


# ── Graph builder ───────────────────────────────────────────────────

@dataclass
class PipelineBuilder:
    """Builds the LangGraph StateGraph with 8 nodes and 2 conditional edges.

    Traces to: R-5.3.2 (re-examine on coherence failure),
               R-NEW-5.1 (checkpointable state).
    """

    convergence_config: ConvergenceConfig = field(
        default_factory=ConvergenceConfig
    )

    def build(self) -> dict[str, Any]:
        """Construct and return the compiled StateGraph.

        Returns the graph definition as a dict for now.
        Real LangGraph compilation happens when langgraph is installed (Slice 4).

        Graph structure:
          extract → classify → assign_actors → annotate_branches
          → exhaust_conditions → close_gaps
          close_gaps ─┬→ annotate_branches  (IF unhandled > 0 AND iteration < max)
                      └→ validate_coherence (OTHERWISE)
          validate_coherence ─┬→ annotate_branches  (IF score < threshold)
                              └→ synthesize         (OTHERWISE)
          synthesize → END
        """
        nodes = {
            "extract": extract,
            "classify": classify,
            "assign_actors": assign_actors,
            "annotate_branches": annotate_branches,
            "exhaust_conditions": exhaust_conditions,
            "close_gaps": close_gaps,
            "validate_coherence": validate_coherence,
            "synthesize": synthesize,
        }

        linear_edges = [
            ("extract", "classify"),
            ("classify", "assign_actors"),
            ("assign_actors", "annotate_branches"),
            ("annotate_branches", "exhaust_conditions"),
            ("exhaust_conditions", "close_gaps"),
        ]

        conditional_edges = [
            {
                "source": "close_gaps",
                "router": _gap_loop_router,
                "targets": {
                    "annotate_branches": "annotate_branches",
                    "validate_coherence": "validate_coherence",
                },
            },
            {
                "source": "validate_coherence",
                "router": _coherence_loop_router,
                "targets": {
                    "annotate_branches": "annotate_branches",
                    "synthesize": "synthesize",
                },
            },
        ]

        return {
            "nodes": nodes,
            "linear_edges": linear_edges,
            "conditional_edges": conditional_edges,
            "entry_point": "extract",
            "terminal": "synthesize",
        }
