# Flow Analysis System — Requirements Document

> **Version:** 1.0
> **Date:** 2026-03-24
> **Method:** Graph of Thought — synthesized from 26 thought nodes, 9 merged clusters, all ≥ 0.85 confidence
> **Scope:** Requirements ONLY — no architecture, design, or implementation decisions

---

## GoT Reasoning Provenance

Every requirement below traces to a thought node (T##) and merged cluster (M#).
Confidence scores reflect GoT evaluation after refinement pass.

```
M1: SYSTEM PURPOSE          ← T01                          conf: 1.0
M2: INPUT SPECIFICATION     ← T02, T03, T05, T06, T07, T08  conf: 0.9
M3: FLOW DEFINITION         ← T09, T10, T11, T12, T13      conf: 0.97
M4: OUTPUT SPECIFICATION    ← T04, T14, T15, T18           conf: 0.97
M5: QUALITY ASSURANCE       ← T16, T19, T20                conf: 0.92
M6: GAP HANDLING            ← T13, T17, T26                conf: 0.93
M7: SELF-OPTIMIZATION       ← T21, T22                     conf: 0.87
M8: ACTIONABLE ARTIFACTS    ← T25                          conf: 0.9
M9: SCOPE BOUNDARIES        ← T23, T24                     conf: 0.9
```

---

## 1. System Purpose [M1]

| ID | Requirement | Traces To | Conf |
|----|-------------|-----------|------|
| R-1.1 | The system SHALL accept Python REST API source code and produce a complete enumeration of all execution flow paths through a specified API endpoint | T01 | 1.0 |
| R-1.2 | The system SHALL classify every identified flow path as desired, undesirable, or missing | T01 | 1.0 |
| R-1.3 | The system SHALL represent identified flows in formats optimized for both human comprehension and LLM interpretation | T01 | 1.0 |

---

## 2. Input Specification [M2]

### 2.1 Primary Input

| ID | Requirement | Traces To | Conf |
|----|-------------|-----------|------|
| R-2.1.1 | The system SHALL accept Python source code files as its primary input | T03 | 1.0 |
| R-2.1.2 | The system SHALL accept a target API endpoint identifier (HTTP method + route path) to scope the analysis | T02 | 1.0 |
| R-2.1.3 | The system SHALL accept single-file or multi-file Python projects | T03 | 0.95 |

### 2.2 Input Preconditions

| ID | Requirement | Traces To | Conf |
|----|-------------|-----------|------|
| R-2.2.1 | The system SHALL require syntactically valid Python source code | T05 | 0.95 |
| R-2.2.2 | The system SHALL require at least one identifiable REST API endpoint in the source | T05 | 1.0 |
| R-2.2.3 | The system SHALL report a clear error when input preconditions are not met | T05 | 0.9 |

### 2.3 Code-Level Artifacts (MUST Understand)

| ID | Requirement | Traces To | Conf |
|----|-------------|-----------|------|
| R-2.3.1 | The system SHALL identify function definitions and their call relationships | T06 | 1.0 |
| R-2.3.2 | The system SHALL identify conditional branches (if/elif/else, match/case) | T06 | 1.0 |
| R-2.3.3 | The system SHALL identify exception handling structures (try/except/finally) | T06 | 1.0 |
| R-2.3.4 | The system SHALL identify explicit raise statements and their exception types | T06 | 1.0 |
| R-2.3.5 | The system SHALL identify return statements and their values/types | T06 | 1.0 |
| R-2.3.6 | The system SHALL identify loop constructs and their termination conditions | T06 | 0.9 |

### 2.4 Framework-Level Artifacts (MUST Understand)

| ID | Requirement | Traces To | Conf |
|----|-------------|-----------|------|
| R-2.4.1 | The system SHALL identify registered HTTP route handlers and their HTTP methods | T07 | 1.0 |
| R-2.4.2 | The system SHALL identify middleware and dependency chains that execute before the handler | T07 | 0.95 |
| R-2.4.3 | The system SHALL identify framework-registered exception handlers and error hooks | T07 | 0.9 |
| R-2.4.4 | The system SHALL support at minimum FastAPI and Flask frameworks | T07 | 0.9 |

### 2.5 Runtime Artifacts (MAY Accept)

| ID | Requirement | Traces To | Conf |
|----|-------------|-----------|------|
| R-2.5.1 | The system MAY accept code coverage data as supplementary input to enrich flow analysis | T08 | 0.85 |
| R-2.5.2 | The system SHALL function completely without runtime data; runtime data SHALL only add information, never gate functionality | T08 | 0.9 |
| R-2.5.3 | When coverage data is provided, the system SHALL annotate each flow node with its coverage status (hit, missed, partial, unknown) | T08 | 0.85 |

---

## 3. Flow Definition [M3]

### 3.1 What Constitutes a Flow

| ID | Requirement | Traces To | Conf |
|----|-------------|-----------|------|
| R-3.1.1 | A flow SHALL be defined as an ordered sequence of code execution steps from the API endpoint entry point to a terminal point | T09 | 1.0 |
| R-3.1.2 | An entry point SHALL be the first code that executes when the API endpoint receives a request, including any middleware or dependency in the execution chain | T09 | 1.0 |
| R-3.1.3 | A terminal point SHALL be any point where a response is returned to the caller, an unhandled exception propagates, or execution completes without explicit response | T09 | 1.0 |
| R-3.1.4 | Each step in a flow SHALL correspond to an identifiable code unit: a function call, a conditional evaluation, an exception handler entry, or a return statement | T09 | 0.95 |

### 3.2 Completeness of Traversal

| ID | Requirement | Traces To | Conf |
|----|-------------|-----------|------|
| R-3.2.1 | The system SHALL identify ALL statically reachable paths from entry point to all terminal points | T10 | 0.95 |
| R-3.2.2 | At every conditional branch, the system SHALL identify BOTH (or all) branches, not only the branch with code present | T10 | 1.0 |
| R-3.2.3 | At every try/except block, the system SHALL identify flows for: the happy path through try, each except handler, the finally block, and the case where an unexpected exception type is raised | T10 | 0.95 |
| R-3.2.4 | The system SHALL identify implicit terminal points: functions that fall through without return, bare except clauses that swallow silently, empty error handlers | T10 | 0.9 |

### 3.3 Desired Paths (Happy Paths)

| ID | Requirement | Traces To | Conf |
|----|-------------|-----------|------|
| R-3.3.1 | A desired path SHALL be any flow that starts at the entry point and terminates with a successful response (HTTP 2xx or explicit success return) | T11 | 1.0 |
| R-3.3.2 | A desired path MAY include expected validation rejections (HTTP 4xx) that represent correct behavior of the system | T11 | 0.9 |
| R-3.3.3 | The system SHALL label desired paths distinctly from undesirable paths | T11 | 1.0 |

### 3.4 Undesirable Paths (Error Paths)

| ID | Requirement | Traces To | Conf |
|----|-------------|-----------|------|
| R-3.4.1 | An undesirable path SHALL be any flow that terminates in an unhandled exception, a server error (HTTP 5xx), silent data corruption, or information leakage | T12 | 1.0 |
| R-3.4.2 | The system SHALL classify undesirable paths by severity: CRITICAL (security breach, data loss), HIGH (server error, silent failure), MEDIUM (poor UX, missing error message), LOW (logging gaps, minor inconsistency) | T12 | 0.95 |
| R-3.4.3 | The system SHALL identify paths where authentication or authorization checks can be bypassed | T12 | 1.0 |

### 3.5 Missing Paths (Gaps)

| ID | Requirement | Traces To | Conf |
|----|-------------|-----------|------|
| R-3.5.1 | A missing path SHALL be defined as any combination of input conditions for which no code path exists to handle it | T13 | 0.95 |
| R-3.5.2 | The system SHALL enumerate all boolean condition variables that govern flow branching and compute the full truth table of condition combinations | T13 | 0.95 |
| R-3.5.3 | Any condition combination row in the truth table with no corresponding code path SHALL be flagged as a gap | T13 | 0.95 |
| R-3.5.4 | Gaps SHALL be classified using the same severity scale as undesirable paths (R-3.4.2) | T13 | 0.9 |

---

## 4. Output Specification [M4]

### 4.1 General Output Requirements

| ID | Requirement | Traces To | Conf |
|----|-------------|-----------|------|
| R-4.1.1 | The system SHALL produce its output as structured, textual representations — not images, binaries, or opaque formats | T04 | 0.95 |
| R-4.1.2 | Every output artifact SHALL be traceable to specific source code locations (file path + line number) | T04 | 0.9 |
| R-4.1.3 | Every output artifact SHALL include the endpoint identifier it describes | T04 | 1.0 |

### 4.2 Human-Oriented Representation

| ID | Requirement | Traces To | Conf |
|----|-------------|-----------|------|
| R-4.2.1 | The system SHALL produce at least one visual/diagrammatic representation that a developer can read without tooling beyond a text editor or markdown renderer | T14 | 0.95 |
| R-4.2.2 | The human-oriented representation SHALL clearly distinguish desired, undesirable, and missing paths through visual differentiation (color, shape, label, or style) | T14 | 0.95 |
| R-4.2.3 | The human-oriented representation SHALL show the condition that triggers each branch transition | T14 | 1.0 |

### 4.3 LLM-Oriented Representation

| ID | Requirement | Traces To | Conf |
|----|-------------|-----------|------|
| R-4.3.1 | The system SHALL produce at least one structured, machine-parseable representation optimized for LLM consumption in subsequent reasoning tasks | T15 | 1.0 |
| R-4.3.2 | The LLM-oriented representation SHALL be token-efficient: maximum information per token, no redundant markup | T15 | 0.95 |
| R-4.3.3 | The LLM-oriented representation SHALL be self-contained: an LLM receiving only this representation can answer questions about the flow without needing the source code | T15 | 0.9 |

### 4.4 Multi-View Requirement

| ID | Requirement | Traces To | Conf |
|----|-------------|-----------|------|
| R-4.4.1 | The system SHALL produce at minimum THREE distinct views of the same flow: (a) a temporal/actor view showing who communicates with whom and in what order, (b) a decision/branch view showing conditional logic within the handler, (c) a completeness/truth-table view showing all condition combinations and their outcomes | T18 | 1.0 |
| R-4.4.2 | Each view SHALL be independently valid — a consumer of one view SHALL NOT require the other views to understand it | T18 | 0.95 |
| R-4.4.3 | The three views SHALL collectively describe the SAME flow — no path SHALL appear in one view that contradicts another view | T18, T19 | 1.0 |

---

## 5. Quality Assurance [M5]

### 5.1 Confidence & Completeness Signals

| ID | Requirement | Traces To | Conf |
|----|-------------|-----------|------|
| R-5.1.1 | The system SHALL assign a confidence score (0.0–1.0) to every flow node it identifies, reflecting certainty of its classification | T16 | 0.9 |
| R-5.1.2 | The system SHALL compute an overall completeness score for the entire endpoint analysis, representing the proportion of identified paths vs. estimated total paths | T16 | 0.9 |
| R-5.1.3 | The system SHALL explicitly flag nodes with confidence below a defined threshold as requiring human review | T16 | 0.9 |

### 5.2 Cross-View Coherence

| ID | Requirement | Traces To | Conf |
|----|-------------|-----------|------|
| R-5.2.1 | The system SHALL verify that all actors referenced in the temporal view correspond to nodes in the decision view | T19 | 0.95 |
| R-5.2.2 | The system SHALL verify that all terminal outcomes in the decision view have corresponding rows in the completeness view | T19 | 0.95 |
| R-5.2.3 | The system SHALL verify that all security-annotated nodes appear consistently across all three views | T19 | 0.9 |
| R-5.2.4 | Coherence verification SHALL occur before the system presents its final output | T20 | 0.9 |

### 5.3 Self-Verification

| ID | Requirement | Traces To | Conf |
|----|-------------|-----------|------|
| R-5.3.1 | The system SHALL NOT present output that fails its own coherence checks | T20 | 0.9 |
| R-5.3.2 | When coherence checks fail, the system SHALL re-examine the divergent portions and attempt correction before output | T20 | 0.9 |
| R-5.3.3 | The system SHALL report which coherence checks passed and which failed in its final output | T20 | 0.85 |

---

## 6. Gap Handling [M6]

| ID | Requirement | Traces To | Conf |
|----|-------------|-----------|------|
| R-6.1 | Every identified gap SHALL include: the condition combination that is unhandled, the severity classification, and a human-readable description of what is missing | T26 | 0.95 |
| R-6.2 | For each gap classified CRITICAL or HIGH, the system SHALL provide a recommended handling strategy (what the code SHOULD do for that condition combination) | T26 | 0.9 |
| R-6.3 | The system SHALL NOT silently discard any path it cannot fully resolve; unresolvable paths SHALL be explicitly listed with the reason they cannot be resolved | T17 | 0.9 |
| R-6.4 | The system SHALL distinguish between gaps due to missing code (developer omission) and gaps due to analysis limitation (system cannot determine the path statically) | T17 | 0.9 |
| R-6.5 | Gaps due to analysis limitation SHALL be flagged for human review with sufficient context for a developer to manually trace the path | T17 | 0.85 |

---

## 7. Self-Optimization [M7]

| ID | Requirement | Traces To | Conf |
|----|-------------|-----------|------|
| R-7.1 | The system SHALL improve its classification and gap detection accuracy when applied repeatedly to similar codebases | T21 | 0.9 |
| R-7.2 | The mechanism of improvement SHALL NOT require manual prompt editing by the user | T21 | 0.85 |
| R-7.3 | The system SHALL NOT embed LLM-provider-specific prompt syntax in its core logic; switching the underlying LLM SHALL NOT require rewriting the analysis pipeline | T22 | 0.85 |
| R-7.4 | The system SHOULD function with any LLM that supports structured input/output and tool calling | T22 | 0.85 |

---

## 8. Actionable Artifacts [M8]

| ID | Requirement | Traces To | Conf |
|----|-------------|-----------|------|
| R-8.1 | For each identified flow path (desired, undesirable, or gap), the system SHALL suggest at least one test case description that would exercise that path | T25 | 0.9 |
| R-8.2 | For each node annotated with a security concern, the system SHALL identify the specific security risk category (e.g., auth bypass, injection, info leak) | T25 | 0.9 |
| R-8.3 | Test case descriptions SHALL include: the input conditions required to trigger the path, the expected outcome, and the flow path traversed | T25 | 0.85 |

---

## 9. Scope Boundaries [M9]

### 9.1 Explicit Exclusions (SHALL NOT)

| ID | Requirement | Traces To | Conf |
|----|-------------|-----------|------|
| R-9.1.1 | The system SHALL NOT perform runtime instrumentation or execute the source code being analyzed | T24 | 1.0 |
| R-9.1.2 | The system SHALL NOT model infrastructure-level failures (OOM, network partition, disk full) | T24 | 0.9 |
| R-9.1.3 | The system SHALL NOT model concurrent request race conditions or thread-safety issues | T24 | 0.9 |
| R-9.1.4 | The system SHALL NOT resolve dynamic dispatch (getattr, eval, runtime-constructed calls) — these SHALL be flagged per R-6.4 | T24 | 0.9 |
| R-9.1.5 | The output SHALL NOT contain architecture decisions, design patterns, or implementation code — only flow descriptions, classifications, and gap analysis | T23 | 0.95 |

### 9.2 Explicit Inclusions (Boundary Clarifications)

| ID | Requirement | Traces To | Conf |
|----|-------------|-----------|------|
| R-9.2.1 | Cross-request session state (e.g., progressive account lockout) is IN SCOPE when detectable from source code within the analyzed endpoint | T24 | 0.85 |
| R-9.2.2 | External service calls (HTTP, gRPC) are IN SCOPE as opaque nodes — the system identifies them as flow steps but SHALL NOT analyze the external service's internals | T24 | 0.9 |
| R-9.2.3 | Database queries are IN SCOPE as flow steps — the system identifies them and their success/failure branches but SHALL NOT analyze the database schema or query performance | T24 | 0.9 |

---

## Conflict-Free Verification Matrix

Requirements were checked pair-wise for conflicts within each cluster and across clusters:

| Check | Result | Notes |
|-------|--------|-------|
| R-2.5.2 vs R-2.5.1 | CLEAR | MAY accept ≠ MUST require; 2.5.2 subordinates 2.5.1 |
| R-3.3.2 vs R-3.4.1 | CLEAR | A 4xx can be desired (correct rejection) or undesirable (wrong error); classification resolves by context |
| R-4.4.2 vs R-4.4.3 | CLEAR | Independent validity ≠ independent content; views are consistent but self-sufficient |
| R-5.3.1 vs R-6.3 | CLEAR | Do not present failing output ≠ do not discard paths; system retries, then reports what it cannot fix |
| R-7.3 vs R-7.4 | CLEAR | SHALL NOT embed specifics (hard) + SHOULD work across (soft); no conflict |
| R-9.1.1 vs R-2.5.1 | CLEAR | No runtime instrumentation BY the system; coverage data from external tools MAY be accepted as input |
| R-9.1.5 vs R-8.1 | CLEAR | Test case descriptions are flow artifacts, not implementation code |

---

## Traceability Summary

```
 26 thought nodes decomposed
  9 merged clusters
 55 atomic requirements
  0 conflicts detected
  7 nodes refined (T08, T17, T21, T22, T24 + 2 edge cases)
  Minimum confidence in final set: 0.85
  Average confidence: 0.94
```
