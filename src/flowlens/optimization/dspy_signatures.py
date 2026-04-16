"""DSPy signature definitions — ClassifyFlowNode, AssignActor, AnnotateFlowEdge, DetectFlowGap.

All InputField/OutputField have descriptive `desc` strings.
No optimizer compilation — that happens in dspy_compiler.py.
Traces to: R-7.3 (provider-agnostic prompt interface)
"""

from __future__ import annotations

# DSPy is an optional dependency; signatures are defined structurally
# so that the module compiles even without dspy installed.
# At runtime, dspy.Signature is the actual base class (wired in Slice 4).


try:
    import dspy  # type: ignore[import-untyped,import-not-found]

    _Signature = dspy.Signature
    _InputField = dspy.InputField
    _OutputField = dspy.OutputField
except ImportError:  # pragma: no cover — dspy not installed in dev
    from typing import Any as _Any

    class _Signature:  # type: ignore[no-redef]
        """Stub base class when dspy is not installed."""

    def _InputField(desc: str = "") -> _Any:  # type: ignore[assignment]
        return desc

    def _OutputField(desc: str = "") -> _Any:  # type: ignore[assignment]
        return desc


class ClassifyFlowNode(_Signature):  # type: ignore[misc]
    """Classify a single flow node's type given source code context.

    Traces to: R-1.2 (classify paths), R-5.1.1 (confidence).
    """

    source_code: str = _InputField(
        desc="Python source code snippet containing the node"
    )
    call_context: str = _InputField(
        desc="Call chain leading to this node (caller → callee)"
    )
    node_label: str = _InputField(
        desc="Human-readable label of the node being classified"
    )

    node_type: str = _OutputField(
        desc="One of: entry, function_call, branch, exception_handler, "
        "middleware, return, raise, unknown"
    )
    rationale: str = _OutputField(
        desc="Step-by-step reasoning for the classification decision"
    )
    confidence: float = _OutputField(
        desc="Confidence score between 0.0 and 1.0"
    )
    security_note: str = _OutputField(
        desc="Security observation if applicable, empty string otherwise"
    )


class AssignActor(_Signature):  # type: ignore[misc]
    """Assign an actor role to a flow node for sequence diagram placement.

    Traces to: R-4.1.1 (sequence diagram actors).
    """

    node_type: str = _InputField(desc="Classified node type")
    call_position: str = _InputField(
        desc="Position in call chain (e.g. 'entry', 'leaf', 'middleware')"
    )
    framework_metadata: str = _InputField(
        desc="Framework-specific context (route, dependency, handler)"
    )

    actor: str = _OutputField(
        desc="One of: client, framework, handler, service, database, "
        "external_api, middleware"
    )


class AnnotateFlowEdge(_Signature):  # type: ignore[misc]
    """Annotate an edge between two flow nodes with path type and conditions.

    Traces to: R-3.3–R-3.4 (path labeling), R-4.2.3 (condition per transition).
    """

    source_node: str = _InputField(desc="Label of the source node")
    target_node: str = _InputField(desc="Label of the target node")
    code_condition: str = _InputField(
        desc="Python condition expression guarding this edge, if any"
    )

    path_type: str = _OutputField(
        desc="One of: desired, undesirable, missing, unknown"
    )
    condition_label: str = _OutputField(
        desc="Human-readable description of the branching condition"
    )
    condition_vars: list = _OutputField(  # type: ignore[assignment]
        desc="List of boolean condition variable names extracted"
    )


class DetectFlowGap(_Signature):  # type: ignore[misc]
    """Reason about a missing condition combination to determine gap criticality.

    Uses Chain-of-Thought prompting for step-by-step reasoning.
    Traces to: R-3.5 (missing paths), R-6.1–R-6.5 (gap handling).
    """

    conditions_table: str = _InputField(
        desc="Full truth table as a formatted text block"
    )
    endpoint_context: str = _InputField(
        desc="Endpoint description including HTTP method and route"
    )
    missing_combo: str = _InputField(
        desc="The specific unhandled condition combination"
    )

    is_critical: bool = _OutputField(  # type: ignore[assignment]
        desc="True if the missing combination is security-critical"
    )
    recommended_handler: str = _OutputField(
        desc="Suggested handler or fix for this gap"
    )
    gap_label: str = _OutputField(
        desc="Concise label describing the gap"
    )

