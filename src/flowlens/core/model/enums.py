"""Core model enums — NodeType, PathType, CoverageStatus, Severity, ActorType, GapType.

All enums used across the FlowGraph model. Defined here to avoid circular imports.
Traces to: R-3.4.2 (severity), R-6.4 (gap type), R-3.1.4 (identifiable code unit),
           R-3.3.1-R-3.3.3 (desired path), R-3.4.1-R-3.4.3 (undesirable path)

GoT Trace:
  BRANCH — 6 enum candidates identified from requirements scan
  SCORE  — each enum scored by requirement coverage (all ≥ 0.9)
  MERGE  — consolidated into single module to prevent circular imports
"""

from __future__ import annotations

from enum import Enum, unique


@unique
class NodeType(str, Enum):
    """Type of a flow node in the execution graph.

    Traces to: R-3.1.4 (identifiable code unit)
    """

    ENTRY = "entry"                # endpoint handler entry point
    FUNCTION_CALL = "function_call"  # call to another function
    BRANCH = "branch"              # if/elif/match conditional
    EXCEPTION_HANDLER = "exception_handler"  # try/except block
    MIDDLEWARE = "middleware"       # framework middleware / dependency
    RETURN = "return"              # return statement
    RAISE = "raise"                # raise statement
    UNKNOWN = "unknown"            # not yet classified (Phase 0 default)


@unique
class PathType(str, Enum):
    """Classification of an execution path (edge) between nodes.

    Traces to: R-1.2 (classify paths), R-3.3.1 (desired), R-3.4.1 (undesirable),
               R-3.5.1 (missing)
    """

    DESIRED = "desired"            # happy‐path / expected behaviour
    UNDESIRABLE = "undesirable"    # error / mishandled / security risk
    MISSING = "missing"            # gap — no code handles this path
    UNKNOWN = "unknown"            # not yet classified


@unique
class CoverageStatus(str, Enum):
    """Whether a flow node is covered by existing tests.

    Traces to: R-2.5.1–R-2.5.3 (optional coverage data)
    """

    COVERED = "covered"
    NOT_COVERED = "not_covered"
    PARTIAL = "partial"
    UNKNOWN = "unknown"            # coverage data not supplied


@unique
class Severity(str, Enum):
    """Severity level for gaps and security findings.

    Traces to: R-3.4.2 (severity classification), R-6.2 (severity per gap)
    """

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@unique
class ActorType(str, Enum):
    """Actor role in sequence diagrams.

    Traces to: R-4.1.1 (sequence diagram actors)
    """

    CLIENT = "client"
    FRAMEWORK = "framework"
    HANDLER = "handler"
    SERVICE = "service"
    DATABASE = "database"
    EXTERNAL_API = "external_api"
    MIDDLEWARE = "middleware"


@unique
class GapType(str, Enum):
    """Classification of why a gap exists.

    Traces to: R-6.4 (distinguish developer omission from analysis limitation)
    """

    DEVELOPER_OMISSION = "developer_omission"
    ANALYSIS_LIMITATION = "analysis_limitation"


@unique
class RenderFormat(str, Enum):
    """Output format produced by a renderer.

    Traces to: R-4.4.1 (three distinct output views)
    """

    MERMAID_SEQUENCE = "mermaid_sequence"
    MERMAID_FLOWCHART = "mermaid_flowchart"
    DECISION_TABLE = "decision_table"
    REPORT = "report"
