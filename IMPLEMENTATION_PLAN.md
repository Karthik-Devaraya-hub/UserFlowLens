# FlowLens — Agile Implementation Plan

> **Version:** 1.0
> **Date:** 2026-03-24
> **Method:** Agile slices with continuous requirement traceability
> **Prerequisite Documents:** `REQUIREMENTS.md` (55 requirements), `README.md` (design rationale)

---

## Implementation Strategy

Four ordered slices, each building on the previous, each delivering verifiable progress:

```
SLICE 1: Architecture & Design       → Project skeleton, domain boundaries, interaction contracts
SLICE 2: Strategic Design (DDD)       → DI container, orchestrator, bounded contexts, aggregates
SLICE 3: Tactical Design (Interfaces) → All interfaces, class stubs, function signatures, type hints
SLICE 4: Implementation & Testing     → Function bodies, unit tests, integration tests, E2E
```

Each slice has:
- **Deliverables:** Concrete artifacts produced
- **Requirements Achieved:** Which R-x.x are satisfied or advanced
- **Acceptance Criteria:** How to verify the slice is complete
- **New/Refined Requirements:** Discovered during GoT assessment

---

## Requirements Refinements (Discovered During Planning)

GoT assessment of the 55 existing requirements against a four-slice implementation revealed gaps. These are NEW requirements needed for implementability:

| ID | Requirement | Rationale | Traces To |
|----|-------------|-----------|-----------|
| R-NEW-1.1 | The system SHALL expose a programmatic Python API (library interface) as its primary invocation mechanism | Original R-1.1 describes WHAT the system does but not HOW it is invoked; needed for Slice 1 domain boundary definition | M1 |
| R-NEW-1.2 | The system SHALL also expose a CLI interface that delegates to the library API | Developers need a command-line entry point; CLI is a thin adapter over the library | M1 |
| R-NEW-2.1 | The system SHALL validate input files exist and are readable before beginning analysis | R-2.2.1 requires valid Python but doesn't check file system access; needed for error handling in Slice 2 | M2 |
| R-NEW-5.1 | The system SHALL persist FlowGraph state between pipeline phases using a checkpointable store | README defines LangGraph checkpoint but requirements don't mandate persistence; critical for gap closure loop recovery | M5 |
| R-NEW-5.2 | The system SHALL log each pipeline phase's start, completion, and error state with sufficient detail for debugging | No observability requirement exists; needed for Slice 4 testing and production operation | M5 |
| R-NEW-7.5 | The system SHALL store and version optimized DSPy compiled prompts separately from application code | R-7.1 mandates improvement over time; compiled prompts need persistence to survive restarts | M7 |
| R-NEW-9.1 | The system SHALL define explicit timeout and token-limit budgets per LLM call to prevent runaway cost | No cost-control requirement exists; essential for production safety | M9 |
| R-NEW-9.2 | The system SHALL support configuration of LLM provider, model name, and API credentials via environment or config file, never hardcoded | R-7.3 prohibits provider-specific syntax but doesn't mandate configuration mechanism | M7, M9 |

These are added to the requirements corpus as `R-NEW-x.x` and traced throughout the slices below.

---

## SLICE 1: High-Level Architecture & Design

### 1.1 Objective

Establish the project skeleton, identify all domains and their boundaries, define inter-domain communication contracts, and create the folder structure that maps 1:1 to bounded contexts.

### 1.2 Deliverables

#### 1.2.1 Project Structure

```
flowlens/
├── pyproject.toml                    # Project metadata, dependencies, entry points
├── README.md                         # (existing) — design rationale
├── REQUIREMENTS.md                   # (existing) — atomic requirements
├── IMPLEMENTATION_PLAN.md            # (this file)
│
├── src/
│   └── flowlens/
│       ├── __init__.py               # Package root, version
│       │
│       ├── core/                     # ── DOMAIN: Core Model ──
│       │   ├── __init__.py
│       │   ├── model/                # FlowGraph, FlowNode, FlowEdge, enums
│       │   │   ├── __init__.py
│       │   │   ├── flow_graph.py     # FlowGraph aggregate root
│       │   │   ├── flow_node.py      # FlowNode entity
│       │   │   ├── flow_edge.py      # FlowEdge value object
│       │   │   ├── enums.py          # NodeType, PathType, CoverageStatus, Severity
│       │   │   └── got_thought.py    # GoTThought value object
│       │   ├── ports/                # Abstract interfaces (inbound + outbound)
│       │   │   ├── __init__.py
│       │   │   ├── extraction.py     # IExtractor protocol
│       │   │   ├── classification.py # IClassifier protocol
│       │   │   ├── rendering.py      # IRenderer protocol
│       │   │   ├── gap_detection.py  # IGapDetector protocol
│       │   │   ├── coherence.py      # ICoherenceValidator protocol
│       │   │   ├── checkpoint.py     # ICheckpointStore protocol
│       │   │   └── llm_gateway.py    # ILLMGateway protocol
│       │   └── events.py            # Domain events (PhaseCompleted, GapFound, etc.)
│       │
│       ├── extraction/              # ── DOMAIN: Code Extraction ──
│       │   ├── __init__.py
│       │   ├── ast_extractor.py     # Python AST parsing adapter
│       │   ├── callgraph_extractor.py # pyan3 call graph adapter
│       │   ├── framework_inspectors/
│       │   │   ├── __init__.py
│       │   │   ├── fastapi_inspector.py
│       │   │   └── flask_inspector.py
│       │   └── coverage_loader.py   # Optional coverage.py data loader
│       │
│       ├── classification/          # ── DOMAIN: Node Classification ──
│       │   ├── __init__.py
│       │   ├── node_classifier.py   # DSPy-based node type classification
│       │   ├── actor_assigner.py    # DSPy-based actor assignment
│       │   ├── branch_annotator.py  # DSPy-based edge annotation
│       │   └── conflict_merger.py   # GoT merge for classification conflicts
│       │
│       ├── gap_analysis/            # ── DOMAIN: Gap Detection & Closure ──
│       │   ├── __init__.py
│       │   ├── condition_extractor.py  # Extract condition variables from edges
│       │   ├── truth_table_builder.py  # Build exhaustive condition combos
│       │   ├── gap_detector.py         # Identify missing rows
│       │   ├── gap_closer.py           # Recommend fixes for gaps
│       │   └── severity_classifier.py  # Classify gap severity
│       │
│       ├── coherence/               # ── DOMAIN: Cross-Layer Coherence ──
│       │   ├── __init__.py
│       │   ├── coherence_validator.py  # TextGrad-based validation
│       │   └── coherence_rules.py      # Individual coherence check functions
│       │
│       ├── rendering/               # ── DOMAIN: Output Rendering ──
│       │   ├── __init__.py
│       │   ├── sequence_renderer.py    # FlowGraph → Mermaid Sequence
│       │   ├── flowchart_renderer.py   # FlowGraph → Mermaid Flowchart
│       │   ├── decision_table_renderer.py # FlowGraph → Decision Table
│       │   └── report_renderer.py      # FlowGraph → Completeness Report
│       │
│       ├── synthesis/               # ── DOMAIN: Output Synthesis ──
│       │   ├── __init__.py
│       │   ├── test_suggester.py    # Generate test case descriptions
│       │   └── security_reviewer.py # OWASP alignment check
│       │
│       ├── optimization/            # ── DOMAIN: Prompt Optimization ──
│       │   ├── __init__.py
│       │   ├── dspy_signatures.py   # DSPy Signature definitions
│       │   ├── dspy_compiler.py     # MIPROv2 compilation wrapper
│       │   ├── gepa_scorer.py       # GEPA scoring functions
│       │   ├── opro_optimizer.py    # OPRO iterative refinement
│       │   └── prompt_store.py      # Compiled prompt versioning
│       │
│       ├── orchestration/           # ── DOMAIN: Pipeline Orchestration ──
│       │   ├── __init__.py
│       │   ├── pipeline.py          # LangGraph StateGraph definition
│       │   ├── orchestrator.py      # Supervisor agent logic
│       │   ├── agent_registry.py    # Sub-agent registration + spawning
│       │   ├── message_bus.py       # Agent message protocol
│       │   └── convergence.py       # Loop termination logic
│       │
│       ├── infrastructure/          # ── CROSS-CUTTING: Infrastructure ──
│       │   ├── __init__.py
│       │   ├── config.py            # Configuration loading (env + file)
│       │   ├── di_container.py      # Dependency injection container
│       │   ├── llm_gateway.py       # LLM provider abstraction (concrete)
│       │   ├── checkpoint_store.py  # FlowGraph persistence (concrete)
│       │   └── logging.py           # Structured logging setup
│       │
│       └── cli/                     # ── ADAPTER: CLI Entry Point ──
│           ├── __init__.py
│           └── main.py              # CLI argument parsing, invokes library API
│
├── tests/
│   ├── unit/                        # Per-domain unit tests
│   │   ├── core/
│   │   ├── extraction/
│   │   ├── classification/
│   │   ├── gap_analysis/
│   │   ├── coherence/
│   │   ├── rendering/
│   │   ├── synthesis/
│   │   └── orchestration/
│   ├── integration/                 # Cross-domain integration tests
│   └── e2e/                         # Full pipeline end-to-end tests
│       └── fixtures/                # Sample FastAPI/Flask apps for testing
│
└── docs/
    ├── architecture.md              # Generated in this slice
    └── domain_map.md                # Domain interactions diagram
```

#### 1.2.2 Domain Map & Interactions

The system decomposes into **10 domains** organized by the Hexagonal Architecture (Ports & Adapters) pattern:

```
CORE (inner hexagon — no external dependencies):
  core/model     — FlowGraph aggregate, entities, value objects, enums
  core/ports     — Abstract interfaces (protocols) for all domain boundaries
  core/events    — Domain events for inter-domain communication

DOMAIN SERVICES (middle layer — depend only on core):
  extraction       — Turns source code into raw FlowGraph
  classification   — Types nodes and edges using LLM
  gap_analysis     — Finds and classifies missing paths
  coherence        — Validates cross-layer consistency
  rendering        — FlowGraph → output representations
  synthesis        — Generates actionable artifacts (tests, security)
  optimization     — Manages prompt improvement lifecycle

ORCHESTRATION (outer coordination — depends on domain services via ports):
  orchestration    — LangGraph pipeline, sub-agent management, convergence

INFRASTRUCTURE (outermost — concrete adapters):
  infrastructure   — LLM providers, persistence, configuration, DI
  cli              — User-facing command line adapter
```

**Domain Interaction Rules:**
1. All domains depend on `core/model` and `core/ports` — never on each other directly
2. Domains communicate through the orchestrator via domain events, not direct calls
3. Infrastructure adapters implement `core/ports` interfaces
4. No domain imports from `infrastructure` or `cli`

#### 1.2.3 Architecture Decision: Hexagonal (Ports & Adapters)

**Why Hexagonal over Layered or Clean Architecture:**
- R-7.3 mandates LLM provider independence → LLM is an outbound port, not a hardcoded layer
- R-7.4 mandates provider swappability → ports make swapping a single adapter change
- R-2.4.4 mandates FastAPI + Flask support → framework inspectors are inbound adapters behind one port
- R-2.5.2 mandates optional coverage data → coverage loader is an adapter that may or may not be wired
- Domain services carry ALL business logic; infrastructure has ZERO business logic

### 1.3 Requirements Coverage

| Slice 1 Artifact | Requirements Addressed | How |
|-----------------|----------------------|-----|
| Project structure | R-NEW-1.1, R-NEW-1.2 | Library API as core, CLI as adapter |
| Domain boundaries | R-2.4.4 | Separate framework inspectors behind one port |
| Port definitions (listed) | R-7.3, R-7.4 | LLM as outbound port, not provider-locked |
| Config design | R-NEW-9.2 | Configuration domain identified in infrastructure |
| Checkpoint design | R-NEW-5.1 | Checkpoint store port + concrete adapter |
| Event system | R-6.3 | Domain events prevent silent path dropping |

### 1.4 Acceptance Criteria

- [x] Project structure exists as empty `__init__.py` files — every directory from 1.2.1 is present (66 .py files created)
- [x] `pyproject.toml` defines project metadata, Python version, ALL dependency sections (core, extraction, classification, optimization, dev)
- [x] Domain map diagram (Mermaid) committed showing all 10 domains and their allowed dependencies → `docs/domain_map.md`
- [x] Architecture Decision Records (ADRs) committed for: Hexagonal choice, LangGraph choice, DSPy choice → `docs/architecture.md` (5 ADRs)
- [x] No circular dependencies between domain folders (verified by AST import scan)

---

## SLICE 2: Strategic Design — DI, Orchestrator, Bounded Contexts

### 2.1 Objective

Wire up dependency injection, implement the orchestrator skeleton (LangGraph StateGraph with all phases and conditional edges), define all bounded context aggregates and their elements, and establish the agent message protocol.

### 2.2 Deliverables

#### 2.2.1 Dependency Injection Container

```
di_container.py will:
  - Register all port→adapter bindings
  - Support profile-based configuration:
      "full"    → all adapters, multi-agent mode
      "lite"    → single-agent mode, cheaper LLM, no optimization
      "test"    → mock LLM gateway, in-memory checkpoint
  - Resolve dependency graph at startup, fail-fast on missing bindings
  - Be framework-agnostic (no Flask/Django DI — use python-inject or manual)
```

**Requirements addressed:** R-7.3 (provider independence), R-7.4 (LLM swappability), R-NEW-9.2 (configuration)

#### 2.2.2 Orchestrator — LangGraph StateGraph

```
pipeline.py will define the full state graph:

  Nodes (one per pipeline phase):
    extract           → Phase 0
    classify          → Phase 1
    assign_actors     → Phase 2
    annotate_branches → Phase 3
    exhaust_conditions→ Phase 4
    close_gaps        → Phase 5
    validate_coherence→ Phase 6
    synthesize        → Phase 7

  Edges (linear):
    extract → classify → assign_actors → annotate_branches
    → exhaust_conditions → close_gaps

  Conditional Edges (loops):
    close_gaps → annotate_branches   IF unhandled > 0 AND iteration < 3
    close_gaps → validate_coherence  OTHERWISE

    validate_coherence → annotate_branches  IF coherence_score < threshold
    validate_coherence → synthesize         OTHERWISE

  Terminal:
    synthesize → END
```

**Requirements addressed:** R-5.3.2 (re-examine on coherence failure), R-5.3.1 (no output on failed checks), R-NEW-5.1 (checkpointable state)

#### 2.2.3 Bounded Context: Core Model Aggregate

The **FlowGraph** is the single aggregate root. All mutations go through it.

```
FlowGraph (Aggregate Root)
├── endpoint: str                           # "POST /login"
├── nodes: dict[str, FlowNode]              # FlowNode entities
│   └── FlowNode (Entity)
│       ├── id: str
│       ├── label: str
│       ├── node_type: NodeType             # enum value object
│       ├── source_ref: SourceRef           # value object (file:line)
│       ├── actor: ActorType                # enum value object
│       ├── http_status: int | None
│       ├── coverage: CoverageStatus        # enum value object
│       ├── confidence: float
│       ├── got_candidates: list[GoTThought]# value objects
│       └── annotations: dict[str, Any]
├── edges: list[FlowEdge]                   # FlowEdge value objects
│   └── FlowEdge (Value Object)
│       ├── source: str
│       ├── target: str
│       ├── label: str
│       ├── path_type: PathType             # enum value object
│       └── condition_vars: list[str]
├── terminal_nodes: TerminalNodeIndex       # value object
│   ├── happy: list[str]
│   ├── error: list[str]
│   └── unhandled: list[str]
├── representations: dict[str, str]         # rendered output per layer
├── got_iteration: int
├── completeness_score: float
└── coherence_results: CoherenceReport      # value object
```

**Invariants enforced by aggregate:**
- Every edge's source and target MUST reference existing nodes (referential integrity)
- Terminal node lists MUST be subsets of actual node IDs
- `completeness_score` recalculated on every node/edge mutation
- `got_iteration` only incremented by orchestrator, never by domain services
- No node can be deleted if it is an edge source or target (cascade required)

**Requirements addressed:** R-3.1.1–R-3.1.4 (flow definition), R-5.1.1 (confidence per node), R-5.1.2 (completeness score), R-4.1.2 (source traceability via SourceRef)

#### 2.2.4 Bounded Context: Extraction

```
Extraction Context
├── Aggregate: ExtractionResult
│   ├── raw_nodes: list[RawNode]            # pre-classification nodes
│   ├── raw_edges: list[RawEdge]            # pre-annotation edges
│   ├── endpoint_metadata: EndpointMetadata # HTTP method, route, framework
│   └── coverage_overlay: CoverageOverlay | None
│
├── Adapters (behind IExtractor port):
│   ├── ASTExtractor         → produces: function defs, branches, raises, returns
│   ├── CallGraphExtractor   → produces: caller→callee edges
│   ├── FastAPIInspector     → produces: route metadata, dependencies, exception handlers
│   ├── FlaskInspector       → produces: route metadata, error handlers, before_request hooks
│   └── CoverageLoader       → produces: coverage overlay (optional)
│
├── Anti-Corruption Layer:
│   └── ExtractionResult → FlowGraph mapper
│       (translates raw extraction output into core model,
│        setting all node_types to UNKNOWN for Phase 1)
```

**Requirements addressed:** R-2.1.1–R-2.1.3, R-2.2.1–R-2.2.3, R-2.3.1–R-2.3.6, R-2.4.1–R-2.4.4, R-2.5.1–R-2.5.3

#### 2.2.5 Bounded Context: Classification

```
Classification Context
├── Aggregate: ClassificationSession
│   ├── target_nodes: list[str]              # node IDs to classify
│   ├── classified: dict[str, Classification]
│   ├── conflicts: list[ClassificationConflict]
│   └── merge_decisions: list[MergeDecision]
│
├── Services:
│   ├── NodeClassifier     → DSPy ClassifyFlowNode signature
│   ├── ActorAssigner      → DSPy AssignActor signature
│   ├── BranchAnnotator    → DSPy AnnotateFlowEdge signature
│   └── ConflictMerger     → GoT merge when multiple classifiers disagree
│
├── GoT Operations:
│   ├── branch_node()      → spawn candidate shadow nodes
│   ├── score_candidates() → confidence per candidate
│   └── merge_nodes()      → collapse to winner, preserve rationale
```

**Requirements addressed:** R-1.2 (classify paths), R-3.3.1–R-3.3.3 (desired path labeling), R-3.4.1–R-3.4.3 (undesirable path labeling), R-5.1.1 (confidence per node)

#### 2.2.6 Bounded Context: Gap Analysis

```
Gap Analysis Context
├── Aggregate: GapReport
│   ├── condition_variables: list[str]
│   ├── truth_table: TruthTable
│   ├── covered_rows: list[TruthTableRow]
│   ├── gap_rows: list[GapRow]
│   │   └── GapRow
│   │       ├── conditions: dict[str, bool]
│   │       ├── severity: Severity
│   │       ├── gap_type: GapType (developer_omission | analysis_limitation)
│   │       ├── description: str
│   │       └── recommended_handler: str | None
│   └── injected_node_ids: list[str]
│
├── Services:
│   ├── ConditionExtractor   → collect condition_vars from all edges
│   ├── TruthTableBuilder    → enumerate 2^n combinations
│   ├── GapDetector          → find rows with no matching path
│   ├── SeverityClassifier   → CRITICAL/HIGH/MEDIUM/LOW per gap
│   └── GapCloser            → reason about recommended handlers
```

**Requirements addressed:** R-3.5.1–R-3.5.4 (missing path definition), R-6.1–R-6.5 (gap handling), R-3.4.2 (severity classification)

#### 2.2.7 Bounded Context: Coherence

```
Coherence Context
├── Aggregate: CoherenceReport
│   ├── checks_passed: list[CoherenceCheck]
│   ├── checks_failed: list[CoherenceCheck]
│   ├── overall_score: float
│   └── gradient: str | None             # TextGrad output for failed checks
│
├── Rules (individual check functions):
│   ├── actor_coherence      → sequence actors ↔ flowchart node actors
│   ├── branch_coherence     → flowchart edges ↔ decision table rows
│   ├── terminal_coherence   → all terminal nodes have HTTP status codes
│   └── security_coherence   → security nodes present in all 3 layers
```

**Requirements addressed:** R-5.2.1–R-5.2.4, R-5.3.1–R-5.3.3, R-4.4.3 (no contradictions)

#### 2.2.8 Bounded Context: Rendering

```
Rendering Context
├── No aggregate — stateless transformation
│
├── Renderers (behind IRenderer port):
│   ├── SequenceRenderer      → FlowGraph → Mermaid Sequence Diagram
│   ├── FlowchartRenderer     → FlowGraph → Mermaid Flowchart
│   ├── DecisionTableRenderer → FlowGraph → Markdown Decision Table
│   └── ReportRenderer        → FlowGraph → Completeness Report
```

**Requirements addressed:** R-4.1.1–R-4.1.3, R-4.2.1–R-4.2.3, R-4.3.1–R-4.3.3, R-4.4.1–R-4.4.2

#### 2.2.9 Bounded Context: Synthesis

```
Synthesis Context
├── Aggregate: SynthesisReport
│   ├── test_cases: list[TestCaseDescription]
│   │   └── TestCaseDescription
│   │       ├── path_id: str
│   │       ├── input_conditions: dict
│   │       ├── expected_outcome: str
│   │       ├── flow_path: list[str]
│   │       └── path_type: PathType
│   ├── security_findings: list[SecurityFinding]
│   │   └── SecurityFinding
│   │       ├── node_id: str
│   │       ├── risk_category: str
│   │       └── description: str
│   └── completeness_summary: CompletenessSummary
```

**Requirements addressed:** R-8.1–R-8.3 (test suggestions, security annotations)

#### 2.2.10 Bounded Context: Optimization

```
Optimization Context
├── Aggregate: OptimizationState
│   ├── compiled_signatures: dict[str, CompiledSignature]
│   ├── compilation_version: int
│   ├── accuracy_history: list[AccuracyRecord]
│   └── last_compiled: datetime
│
├── Services:
│   ├── DSPyCompiler      → compile signatures with MIPROv2
│   ├── GEPAScorer        → scoring functions for label-free optimization
│   ├── OPROOptimizer     → iterative prompt refinement
│   └── PromptStore       → version and persist compiled prompts
```

**Requirements addressed:** R-7.1 (improve over time), R-7.2 (no manual editing), R-NEW-7.5 (prompt versioning)

#### 2.2.11 Agent Message Protocol

```
Message Types:
  TASK_ASSIGN    orchestrator → sub-agent
  RESULT         sub-agent → orchestrator
  GRAPH_PATCH    sub-agent → FlowGraph (direct write)
  CONFLICT       sub-agent → orchestrator (needs resolution)
  GRADIENT       coherence agent → specific layer agent
  ESCALATE       any agent → human review queue

Message Envelope:
  sender:     agent_id
  recipient:  agent_id | "orchestrator" | "shared_store"
  msg_type:   MessageType
  payload:    Any (typed per msg_type)
  node_ids:   list[str]
  confidence: float
  iteration:  int
  timestamp:  datetime
```

### 2.3 Requirements Coverage

| Slice 2 Artifact | Requirements Addressed | How |
|-----------------|----------------------|-----|
| DI container | R-7.3, R-7.4, R-NEW-9.2 | Port→adapter binding, profile-based config |
| LangGraph pipeline | R-5.3.1, R-5.3.2, R-NEW-5.1 | Loop control, checkpoint, no output on failure |
| FlowGraph aggregate | R-3.1.1–R-3.1.4, R-5.1.1, R-5.1.2 | Flow definition, confidence, completeness |
| Extraction context | R-2.1–R-2.5 (all) | All input requirements covered |
| Classification context | R-1.2, R-3.3, R-3.4, R-5.1.1 | Path classification, severity, confidence |
| Gap Analysis context | R-3.5, R-6.1–R-6.5 | Gap definition, severity, escalation |
| Coherence context | R-5.2, R-5.3, R-4.4.3 | Cross-view validation |
| Rendering context | R-4.1–R-4.4 (all) | All output requirements covered |
| Synthesis context | R-8.1–R-8.3 | Test suggestions, security review |
| Optimization context | R-7.1, R-7.2, R-NEW-7.5 | Self-improvement, prompt versioning |
| Message protocol | R-6.3 | Ensures no silent path dropping |

### 2.4 Acceptance Criteria

- [x] DI container resolves all port→adapter bindings in "full", "lite", and "test" profiles without error
- [x] LangGraph StateGraph compiles with all 8 nodes and 2 conditional edges
- [x] FlowGraph aggregate enforces all 5 invariants (referential integrity, terminal subsets, score recalc, iteration control, cascade delete)
- [x] Each bounded context has its aggregate root defined with all entities and value objects
- [x] Anti-corruption layer between Extraction output and Core model exists
- [x] Agent message protocol envelopes are typed and serializable
- [x] No domain service directly imports another domain service

---

## SLICE 3: Tactical Design — Interfaces, Stubs, Type Hints

### 3.1 Objective

Define every interface (Protocol class), every concrete class, every function signature with full type hints — everything EXCEPT the code inside function bodies. This is the "skeleton that compiles" slice.

### 3.2 Deliverables

#### 3.2.1 Core Ports (Protocol Definitions)

```python
# All ports as typing.Protocol — no implementation

IExtractor:
  extract(source_path: Path, endpoint: EndpointId) → ExtractionResult
  validate_input(source_path: Path) → InputValidationResult

IClassifier:
  classify_nodes(graph: FlowGraph, node_ids: list[str]) → list[Classification]
  resolve_conflict(candidates: list[Classification]) → Classification

IRenderer:
  render(graph: FlowGraph) → str
  supports_format() → RenderFormat

IGapDetector:
  build_truth_table(graph: FlowGraph) → TruthTable
  detect_gaps(table: TruthTable, graph: FlowGraph) → list[GapRow]
  classify_severity(gap: GapRow, graph: FlowGraph) → Severity

ICoherenceValidator:
  validate(graph: FlowGraph) → CoherenceReport
  compute_gradient(report: CoherenceReport) → str | None

ICheckpointStore:
  save(graph: FlowGraph, phase: str) → None
  load(endpoint: EndpointId, phase: str) → FlowGraph | None
  list_checkpoints(endpoint: EndpointId) → list[str]

ILLMGateway:
  complete(messages: list[Message], model: str,
           max_tokens: int, timeout: float) → LLMResponse
  complete_structured(messages: list[Message], model: str,
                      response_schema: type[T]) → T

IPromptStore:
  save_compiled(signature_name: str, compiled: bytes, version: int) → None
  load_compiled(signature_name: str) → tuple[bytes, int] | None
```

#### 3.2.2 Domain Service Class Stubs

Each domain will have its service classes with full method signatures and docstrings, but function bodies contain only `raise NotImplementedError` or `...` (pass). The type system is the contract.

**Classification domain example pattern (applied to all domains):**

```python
class NodeClassifier:
    def __init__(self, llm: ILLMGateway, prompt_store: IPromptStore) → None: ...
    def classify_batch(self, graph: FlowGraph,
                       node_ids: list[str]) → list[NodeClassification]: ...
    def branch_candidates(self, node: FlowNode) → list[GoTThought]: ...
    def score_candidates(self, candidates: list[GoTThought]) → list[GoTThought]: ...
    def merge_best(self, candidates: list[GoTThought]) → GoTThought: ...

class ActorAssigner:
    def __init__(self, llm: ILLMGateway) → None: ...
    def assign_actors(self, graph: FlowGraph) → dict[str, ActorType]: ...
    def detect_async_patterns(self, graph: FlowGraph) → list[str]: ...

class BranchAnnotator:
    def __init__(self, llm: ILLMGateway) → None: ...
    def annotate_edges(self, graph: FlowGraph) → list[EdgeAnnotation]: ...
    def trace_all_paths(self, graph: FlowGraph) → list[FlowPath]: ...
    def score_path(self, path: FlowPath) → float: ...
```

**This pattern will be applied to all domain services:**

| Domain | Classes to Stub | Method Count (est.) |
|--------|----------------|-------------------|
| extraction | ASTExtractor, CallGraphExtractor, FastAPIInspector, FlaskInspector, CoverageLoader | ~15 |
| classification | NodeClassifier, ActorAssigner, BranchAnnotator, ConflictMerger | ~16 |
| gap_analysis | ConditionExtractor, TruthTableBuilder, GapDetector, GapCloser, SeverityClassifier | ~12 |
| coherence | CoherenceValidator, (4 rule functions) | ~8 |
| rendering | SequenceRenderer, FlowchartRenderer, DecisionTableRenderer, ReportRenderer | ~8 |
| synthesis | TestSuggester, SecurityReviewer | ~6 |
| optimization | DSPyCompiler, GEPAScorer, OPROOptimizer, PromptStore | ~10 |
| orchestration | Pipeline, Orchestrator, AgentRegistry, MessageBus, ConvergenceChecker | ~14 |
| infrastructure | Config, DIContainer, LLMGateway, CheckpointStore, Logger | ~12 |
| cli | CLI (argument parser, invoke) | ~3 |

**Total: ~104 method signatures stubbed**

#### 3.2.3 DSPy Signature Definitions

```python
# Full DSPy signature classes with InputField/OutputField — no optimizer compilation yet

ClassifyFlowNode(dspy.Signature):
  source_code: str       = InputField(desc=...)
  call_context: str      = InputField(desc=...)
  node_label: str        = InputField(desc=...)
  node_type: str         = OutputField(desc=...)
  rationale: str         = OutputField(desc=...)
  confidence: float      = OutputField(desc=...)
  security_note: str     = OutputField(desc=...)

AssignActor(dspy.Signature):
  node_type: str         = InputField(desc=...)
  call_position: str     = InputField(desc=...)
  framework_metadata: str= InputField(desc=...)
  actor: str             = OutputField(desc=...)

AnnotateFlowEdge(dspy.Signature):
  source_node: str       = InputField(desc=...)
  target_node: str       = InputField(desc=...)
  code_condition: str    = InputField(desc=...)
  path_type: str         = OutputField(desc=...)
  condition_label: str   = OutputField(desc=...)
  condition_vars: list   = OutputField(desc=...)

DetectFlowGap(dspy.ChainOfThought):
  conditions_table: str  = InputField(desc=...)
  endpoint_context: str  = InputField(desc=...)
  missing_combo: str     = InputField(desc=...)
  is_critical: bool      = OutputField(desc=...)
  recommended_handler: str = OutputField(desc=...)
  gap_label: str         = OutputField(desc=...)
```

#### 3.2.4 Data Transfer Objects & Events

```
Domain Events (all defined with fields, no handler logic):
  ExtractionCompleted(endpoint, node_count, edge_count)
  ClassificationCompleted(endpoint, classified_count, conflict_count)
  ActorsAssigned(endpoint, actor_count)
  BranchesAnnotated(endpoint, edge_count, low_score_count)
  GapsDetected(endpoint, gap_count, critical_count)
  GapsClosed(endpoint, remaining_count, iteration)
  CoherenceValidated(endpoint, score, passed, failed_checks)
  SynthesisCompleted(endpoint, test_count, security_finding_count)

Value Objects (all immutable, frozen dataclasses):
  SourceRef(file_path: str, line_number: int)
  EndpointId(method: str, route: str)
  FlowPath(node_ids: list[str], path_type: PathType, score: float)
  InputValidationResult(valid: bool, errors: list[str])
  LLMResponse(content: str, tokens_used: int, model: str)
```

### 3.3 Requirements Coverage

| Slice 3 Artifact | Requirements Addressed | How |
|-----------------|----------------------|-----|
| IExtractor.validate_input | R-2.2.1–R-2.2.3, R-NEW-2.1 | Input validation contract |
| ILLMGateway with max_tokens/timeout | R-NEW-9.1 | Cost control at interface level |
| DSPy Signatures | R-7.3 | Provider-agnostic prompt interface |
| IRenderer.supports_format() | R-4.4.1 | Ensure three distinct renderers registered |
| Domain events | R-NEW-5.2 | Observability events per phase |
| SourceRef on FlowNode | R-4.1.2 | Source traceability per node |
| FlowPath value object | R-3.1.1 | Flow = ordered node sequence |
| Severity enum | R-3.4.2 | CRITICAL/HIGH/MEDIUM/LOW |
| GapType enum | R-6.4 | developer_omission vs analysis_limitation |

### 3.4 Acceptance Criteria

- [x] All Protocol classes pass `mypy --strict` with no errors
- [x] All concrete class stubs pass `mypy --strict` — type signatures are complete and consistent
- [x] Every Protocol method has a corresponding concrete implementation stub in the correct domain
- [x] DSPy Signatures define all InputField/OutputField with descriptive `desc` strings
- [x] All domain events are defined with typed fields
- [x] All value objects are frozen dataclasses
- [x] Test imports work: `from flowlens.core.ports.extraction import IExtractor` succeeds
- [x] The full project passes `python -m py_compile` on every `.py` file

---

## SLICE 4: Implementation & Testing

### 4.1 Objective

Implement all function bodies, write unit tests per domain, integration tests across domains, and end-to-end tests with sample FastAPI/Flask apps.

### 4.2 Implementation Order

Implementation follows dependency order — core first, then domains that depend only on core, then domains that depend on other domain outputs, finally orchestration.

#### Phase 4A: Core Model + Enums (no external dependencies)

```
Implement:
  core/model/enums.py          — NodeType, PathType, CoverageStatus, Severity, ActorType, GapType
  core/model/got_thought.py    — GoTThought dataclass
  core/model/flow_node.py      — FlowNode with mutation methods
  core/model/flow_edge.py      — FlowEdge frozen dataclass
  core/model/flow_graph.py     — FlowGraph with invariant enforcement, path traversal, serialization

Test:
  FlowGraph invariant tests (referential integrity, terminal subset, cascade delete)
  FlowGraph path traversal (DFS all paths from entry to terminal)
  FlowGraph serialization round-trip
```

**Requirements tested:** R-3.1.1–R-3.1.4, R-5.1.1, R-5.1.2

#### Phase 4B: Infrastructure Adapters (depend on core ports only)

```
Implement:
  infrastructure/config.py         — load from env + TOML config file
  infrastructure/llm_gateway.py    — LiteLLM-based provider abstraction
  infrastructure/checkpoint_store.py — SQLite-based persistence
  infrastructure/logging.py        — structlog setup
  infrastructure/di_container.py   — binding registration + resolution

Test:
  Config loading with missing values → defaults
  LLM gateway mock: verify request structure, timeout enforcement
  Checkpoint store: save → load round-trip
  DI container: all profiles resolve without error
```

**Requirements tested:** R-NEW-9.1, R-NEW-9.2, R-NEW-5.1, R-NEW-5.2, R-7.3, R-7.4

#### Phase 4C: Extraction Domain (depends on core + infrastructure)

```
Implement:
  extraction/ast_extractor.py          — Python AST visitor for branches, raises, returns, loops
  extraction/callgraph_extractor.py    — pyan3 wrapper for call graph
  extraction/framework_inspectors/fastapi_inspector.py — route, dependency, exception handler discovery
  extraction/framework_inspectors/flask_inspector.py   — route, error handler, hook discovery
  extraction/coverage_loader.py        — coverage.py JSON report parser

Test:
  AST extractor on known Python code → expected nodes (parameterized)
  Call graph on known multi-file project → expected edges
  FastAPI inspector on sample app → routes, dependencies, exception handlers
  Flask inspector on sample app → routes, error handlers
  Coverage loader on sample coverage.json → overlay on nodes
  Integration: full extraction pipeline on fixture app → valid ExtractionResult
```

**Requirements tested:** R-2.1.1–R-2.5.3, R-2.3.1–R-2.4.4

**Test fixtures needed:**
```
tests/e2e/fixtures/
  fastapi_login_app/       — POST /login with auth, validation, DB, error paths
  flask_login_app/         — Equivalent Flask app
  multi_file_app/          — Cross-file call chain
  coverage_report.json     — Sample coverage.py output
```

#### Phase 4D: Rendering Domain (depends on core model only)

```
Implement:
  rendering/sequence_renderer.py       — FlowGraph → Mermaid Sequence text
  rendering/flowchart_renderer.py      — FlowGraph → Mermaid Flowchart text
  rendering/decision_table_renderer.py — FlowGraph → Markdown table text
  rendering/report_renderer.py         — FlowGraph → Completeness Report markdown

Test:
  Each renderer on a known FlowGraph → expected output string (snapshot tests)
  Sequence renderer: actors match, message order correct
  Flowchart renderer: all branches present, node shapes correct per type
  Decision table: all condition combos present, gap rows marked
  Report: completeness score, gap count, confidence summary correct
```

**Requirements tested:** R-4.1.1–R-4.4.3

#### Phase 4E: Classification Domain (depends on core + LLM gateway)

```
Implement:
  classification/node_classifier.py    — DSPy ClassifyFlowNode invocation + GoT branch/merge
  classification/actor_assigner.py     — DSPy AssignActor invocation
  classification/branch_annotator.py   — DSPy AnnotateFlowEdge + path tracing
  classification/conflict_merger.py    — GoT merge logic for classifier disagreements

Test:
  Node classifier with mocked LLM → correct NodeType assignment
  GoT branch: ambiguous node → 2+ candidates generated
  GoT merge: highest-confidence candidate wins
  Actor assigner: middleware nodes → middleware actor, DB nodes → db actor
  Branch annotator: known branches → correct PathType labels
  Conflict merger: two conflicting classifications → merged with rationale
```

**Requirements tested:** R-1.2, R-3.3.1–R-3.4.3, R-5.1.1

#### Phase 4F: Gap Analysis Domain (depends on core + classification output)

```
Implement:
  gap_analysis/condition_extractor.py  — Walk edges, collect condition_vars
  gap_analysis/truth_table_builder.py  — 2^n row generation
  gap_analysis/gap_detector.py         — Row matching and gap identification
  gap_analysis/severity_classifier.py  — DSPy CoT for severity + GEPA scoring
  gap_analysis/gap_closer.py           — Recommend handlers for CRITICAL/HIGH gaps

Test:
  Condition extractor: known edges → expected variable list
  Truth table: 3 variables → 8 rows
  Gap detector: 8 rows, 6 covered → 2 gap rows
  Severity classifier with mocked LLM → correct severity assignments
  Gap closer: CRITICAL gap → recommended handler text
  Integration: full gap pipeline on known FlowGraph → expected gaps
```

**Requirements tested:** R-3.5.1–R-3.5.4, R-6.1–R-6.5

#### Phase 4G: Coherence Domain (depends on rendering output)

```
Implement:
  coherence/coherence_rules.py        — 4 individual check functions
  coherence/coherence_validator.py     — Run all checks, aggregate score, generate gradient

Test:
  Coherent FlowGraph → all 4 checks pass, score ≥ threshold
  FlowGraph with actor mismatch → actor_coherence fails
  FlowGraph with missing decision table row → branch_coherence fails
  FlowGraph with security node in sequence only → security_coherence fails
  Gradient generation on failed check → actionable fix description
```

**Requirements tested:** R-5.2.1–R-5.3.3

#### Phase 4H: Synthesis Domain (depends on gap analysis + rendering)

```
Implement:
  synthesis/test_suggester.py          — Generate TestCaseDescription per path
  synthesis/security_reviewer.py       — OWASP Top 10 alignment check

Test:
  Test suggester: happy path → test with 200 expected
  Test suggester: gap path → test with gap conditions as input
  Security reviewer: auth bypass node → finding with risk category
  Integration: full synthesis on login endpoint → test cases + findings
```

**Requirements tested:** R-8.1–R-8.3

#### Phase 4I: Optimization Domain (depends on classification + gap_analysis)

```
Implement:
  optimization/dspy_signatures.py     — 4 signature classes with field descriptions
  optimization/dspy_compiler.py       — MIPROv2 compile wrapper
  optimization/gepa_scorer.py         — Scoring functions for gap detection quality
  optimization/opro_optimizer.py      — Meta-prompt iterative refinement
  optimization/prompt_store.py        — File-based compiled prompt persistence

Test:
  DSPy signatures instantiate without error
  Compiler with mocked training set → compiled signature saved
  GEPA scorer: known results → expected score (deterministic scoring fn)
  OPRO optimizer: iteration produces revised prompt
  Prompt store: save → load round-trip, version increment
```

**Requirements tested:** R-7.1, R-7.2, R-NEW-7.5

#### Phase 4J: Orchestration Domain (depends on all domain services)

```
Implement:
  orchestration/pipeline.py           — LangGraph StateGraph with all nodes + conditional edges
  orchestration/orchestrator.py       — Supervisor logic: route, merge, re-spawn, escalate
  orchestration/agent_registry.py     — Sub-agent registration, spawn, health check
  orchestration/message_bus.py        — Message routing, typed envelopes
  orchestration/convergence.py        — Gap closure loop + coherence loop termination logic

Test:
  Pipeline: linear path through all phases → valid output
  Pipeline: gap found → loops back to annotate, re-runs gap detection
  Pipeline: coherence failure → loops back, re-runs coherence
  Pipeline: iteration limit reached → exits with partial report
  Orchestrator: low-confidence result → spawns second opinion
  Convergence: unhandled reaches 0 → loop exits
  Convergence: iteration reaches 3 → loop exits with remaining gaps flagged
```

**Requirements tested:** R-5.3.1, R-5.3.2, R-6.3 (no silent drops)

#### Phase 4K: CLI + End-to-End (depends on everything)

```
Implement:
  cli/main.py                          — Click/Typer CLI, invokes library API

Test:
  CLI: valid args → runs pipeline → output files written
  CLI: invalid source path → clear error message
  CLI: missing endpoint → list available endpoints
  E2E: FastAPI login app → 3 output views + completeness report + test suggestions
  E2E: Flask login app → same outputs
  E2E: Multi-file app → cross-file flow paths traced correctly
  E2E: App with known gaps → gaps detected and classified
```

**Requirements tested:** R-NEW-1.1, R-NEW-1.2, R-2.2.3, R-1.1 (end-to-end)

### 4.3 Testing Strategy Summary

| Level | Count (est.) | Scope | Mock Strategy |
|-------|-------------|-------|---------------|
| Unit | ~120 tests | Single class/function | LLM gateway fully mocked; deterministic |
| Integration | ~25 tests | Cross-domain (extraction→classification, gap→coherence) | LLM gateway mocked with recorded responses |
| E2E | ~10 tests | Full pipeline on fixture apps | LLM gateway: either mocked or recorded-replay |

### 4.4 Requirements Coverage — Full Traceability Matrix

| Requirement | Slice 1 | Slice 2 | Slice 3 | Slice 4 Phase | Test Phase |
|-------------|---------|---------|---------|--------------|------------|
| R-1.1 | structure | pipeline | API stub | 4K | E2E |
| R-1.2 | — | classification ctx | classifier stub | 4E | unit+E2E |
| R-1.3 | domain map | rendering ctx | renderer stubs | 4D | unit |
| R-2.1.1 | — | extraction ctx | extractor stub | 4C | unit |
| R-2.1.2 | — | extraction ctx | EndpointId | 4C | unit |
| R-2.1.3 | — | extraction ctx | multi-file support | 4C | integration |
| R-2.2.1 | — | — | validate_input | 4C | unit |
| R-2.2.2 | — | — | validate_input | 4C | unit |
| R-2.2.3 | — | — | InputValidationResult | 4C, 4K | unit+E2E |
| R-2.3.1–6 | — | extraction ctx | AST extractor stubs | 4C | unit |
| R-2.4.1–3 | — | extraction ctx | inspector stubs | 4C | unit |
| R-2.4.4 | structure | extraction ctx | both inspectors | 4C | integration |
| R-2.5.1–3 | — | extraction ctx | coverage loader | 4C | unit |
| R-3.1.1–4 | — | FlowGraph agg | FlowPath VO | 4A | unit |
| R-3.2.1–4 | — | — | trace_all_paths | 4A, 4E | unit |
| R-3.3.1–3 | — | classification ctx | classifier stubs | 4E | unit |
| R-3.4.1–3 | — | classification ctx | classifier stubs | 4E | unit |
| R-3.5.1–4 | — | gap analysis ctx | gap detector stubs | 4F | unit |
| R-4.1.1–3 | — | rendering ctx | renderer stubs | 4D | unit |
| R-4.2.1–3 | — | rendering ctx | sequence+flowchart | 4D | snapshot |
| R-4.3.1–3 | — | rendering ctx | all renderers | 4D | snapshot |
| R-4.4.1–3 | — | rendering ctx | 3 renderers | 4D, 4G | unit+integration |
| R-5.1.1–3 | — | FlowGraph agg | confidence field | 4A, 4E | unit |
| R-5.2.1–4 | — | coherence ctx | coherence stubs | 4G | unit |
| R-5.3.1–3 | — | pipeline | convergence stubs | 4G, 4J | unit+integration |
| R-6.1–5 | — | gap analysis ctx | gap stubs | 4F | unit |
| R-7.1–2 | — | optimization ctx | compiler stubs | 4I | unit |
| R-7.3–4 | DI design | DI container | ILLMGateway | 4B | unit |
| R-8.1–3 | — | synthesis ctx | test_suggester stubs | 4H | unit |
| R-9.1.1–5 | scope doc | — | — | — | design constraint |
| R-9.2.1–3 | scope doc | — | — | — | design constraint |
| R-NEW-1.1–1.2 | structure | — | CLI stub | 4K | E2E |
| R-NEW-2.1 | — | — | validate_input | 4C | unit |
| R-NEW-5.1 | — | pipeline | checkpoint stub | 4B | unit |
| R-NEW-5.2 | — | events | event types | 4B | unit |
| R-NEW-7.5 | — | optimization ctx | prompt store stub | 4I | unit |
| R-NEW-9.1 | — | — | ILLMGateway timeout | 4B | unit |
| R-NEW-9.2 | config design | DI container | Config class | 4B | unit |

### 4.5 Acceptance Criteria

- [ ] All ~120 unit tests pass
- [ ] All ~25 integration tests pass
- [ ] All ~10 E2E tests pass (with mocked LLM)
- [ ] `mypy --strict` passes on entire project
- [ ] Test coverage ≥ 85% on all domain services
- [ ] E2E on FastAPI login fixture produces all 3 views + report + test suggestions
- [ ] E2E on Flask login fixture produces equivalent output
- [ ] Pipeline with injected gaps → gaps detected, classified, and gap closure loop converges
- [ ] Pipeline with coherence failure → loop repairs divergence within 3 iterations
- [ ] No requirement from R-1.1 through R-NEW-9.2 is untested

---

## Dependency Graph Across Slices

```
SLICE 1 ─────────► SLICE 2 ─────────► SLICE 3 ─────────► SLICE 4
                                                           │
architecture        DI + aggregates    interfaces          ├─ 4A: core model
project structure   orchestrator       type stubs          ├─ 4B: infrastructure
domain boundaries   bounded contexts   DSPy signatures     ├─ 4C: extraction
                    message protocol   events + VOs        ├─ 4D: rendering
                                                           ├─ 4E: classification
                                                           ├─ 4F: gap analysis
                                                           ├─ 4G: coherence
                                                           ├─ 4H: synthesis
                                                           ├─ 4I: optimization
                                                           ├─ 4J: orchestration
                                                           └─ 4K: CLI + E2E
```

Slice 4 phases 4A→4B can run in parallel (no dependency).
Phases 4C and 4D depend on 4A.
Phase 4E depends on 4B (LLM gateway) + 4A.
Phase 4F depends on 4E (classification output).
Phase 4G depends on 4D + 4F.
Phase 4H depends on 4F + 4D.
Phase 4I depends on 4E + 4F.
Phase 4J depends on all domain phases.
Phase 4K depends on 4J.

---

## Summary Statistics

| Metric | Count |
|--------|-------|
| Original requirements | 55 |
| New requirements discovered | 8 |
| Total requirements | 63 |
| Domains identified | 10 |
| Bounded context aggregates | 8 |
| Protocol interfaces (ports) | 7 |
| Estimated method signatures | ~104 |
| Slice 4 implementation phases | 11 |
| Estimated unit tests | ~120 |
| Estimated integration tests | ~25 |
| Estimated E2E tests | ~10 |
