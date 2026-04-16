# Architecture Decision Records

> **Purpose:** Record every significant architectural decision, its context, alternatives considered, and rationale.
> **Convention:** Each ADR is numbered, immutable once accepted. New decisions get new ADR entries.

---

## ADR-001: Hexagonal Architecture (Ports & Adapters)

**Status:** Accepted
**Date:** 2026-03-24
**Decision:** Adopt Hexagonal Architecture (Ports & Adapters) as the overall system architecture.

### Context

The system must:
- Support multiple LLM providers without code changes (R-7.3, R-7.4)
- Support multiple Python web frameworks (FastAPI + Flask) behind a unified interface (R-2.4.4)
- Accept optional supplementary inputs (coverage data) that should not gate core functionality (R-2.5.2)
- Isolate domain logic from infrastructure concerns (LLM calls, persistence, logging)

### Alternatives Considered

| Architecture | Pros | Cons | Verdict |
|---|---|---|---|
| **Layered (traditional)** | Simple, well-understood | Hard to swap providers — LLM calls embedded in service layer; optional inputs require special-casing | Rejected |
| **Clean Architecture (Onion)** | Strong dependency inversion | More ceremony than needed; use-case layer is redundant since we have a single pipeline flow | Rejected |
| **Hexagonal (Ports & Adapters)** | Ports make provider swapping a single adapter change; optional inputs are simply adapters that may/may not be wired; domain services own all logic | Slightly more files | **Selected** |
| **Event-Driven / CQRS** | Excellent decoupling | Overkill for a pipeline that runs sequentially per endpoint; adds eventual consistency complexity | Rejected |

### Consequences

- Every external dependency (LLM, DB, filesystem, framework inspectors) is accessed through a `typing.Protocol` defined in `core/ports/`
- Domain services (`extraction/`, `classification/`, etc.) contain ALL business logic and import ONLY from `core/`
- `infrastructure/` contains ZERO business logic — only adapter implementations
- Swapping LLM provider = changing one adapter binding in `di_container.py`
- Adding a new framework = adding one inspector adapter without touching any domain service

---

## ADR-002: LangGraph for Pipeline Orchestration

**Status:** Accepted
**Date:** 2026-03-24
**Decision:** Use LangGraph as the orchestration framework for the multi-phase analysis pipeline.

### Context

The pipeline has:
- 8 sequential phases with two conditional feedback loops (gap closure, coherence)
- Shared mutable state (FlowGraph) that all phases read and write
- Checkpoint requirements for recovery from mid-pipeline failures (R-NEW-5.1)
- Future need for multi-agent sub-agent spawning (README Section 8)

### Alternatives Considered

| Framework | Pros | Cons | Verdict |
|---|---|---|---|
| **Custom Python loop** | Simple; no external dep | No conditional routing abstraction; checkpoint logic must be hand-built; no agent support | Rejected |
| **Prefect / Airflow** | Mature orchestration, retries, UI | Designed for data pipelines, not LLM agent loops; heavyweight; poor fit for GoT iteration loops | Rejected |
| **LangGraph** | Native conditional edges; StateGraph with typed state; checkpoint persistence (Redis/SQLite); supervisor pattern for multi-agent; LangSmith integration for observability | Relatively new; API still evolving | **Selected** |
| **AutoGen / CrewAI** | Built for multi-agent patterns | Agent-first, not pipeline-first; harder to express the specific loop topology we need; less control over state management | Rejected |

### Consequences

- Pipeline phases are LangGraph nodes; conditional loops are conditional edges
- FlowGraph is the LangGraph state schema — natively typed and checkpointable
- Sub-agent management in future (Slice 2+) will use LangGraph supervisor pattern
- LangGraph version pinned in `pyproject.toml` to avoid breaking changes

---

## ADR-003: DSPy for Prompt Management

**Status:** Accepted
**Date:** 2026-03-24
**Decision:** Use DSPy as the primary prompt optimization framework for classification phases (1-3), supplemented by GEPA for label-free optimization (Phase 4) and TextGrad for cross-layer coherence (Phase 6).

### Context

The system has 4+ distinct LLM call types (node classification, actor assignment, edge annotation, gap detection), each with different input/output structures. Requirements mandate:
- LLM provider independence (R-7.3)
- Accuracy improvement over time without manual prompt editing (R-7.1, R-7.2)
- Function across major LLM providers (R-7.4)

### Alternatives Considered

| Approach | Pros | Cons | Verdict |
|---|---|---|---|
| **Hand-written prompts** | Simple; no framework dep | Brittle; model-dependent; no automatic improvement; confidence scores unreliable | Rejected |
| **DSPy alone** | Signature compilation; model-agnostic; few-shot bootstrap | Needs labeled examples (available for Phase 1-3 but not Phase 4) | Selected for Phases 1-3 |
| **GEPA alone** | Label-free evolutionary optimization | Less precise than DSPy when labels ARE available | Selected for Phase 4 scoring |
| **TextGrad alone** | Cross-layer gradient propagation | Single-pass, not suitable for per-node classification | Selected for Phase 6 only |
| **OPRO** | Lightweight iterative meta-prompt | Best for loop refinement, not initial classification | Selected for Phase 5 gap closure loop |
| **EvoPrompt / ProTeGi / PromptBreeder** | Various evolutionary approaches | Less mature ecosystems; limited advantages over DSPy+GEPA combo | Rejected |

### Consequences

- DSPy Signatures define the contract between prompts and code (4 signature classes)
- MIPROv2 optimizer requires 15-20 labeled examples per signature (one-time annotation cost)
- Compiled prompts are versioned and persisted separately from code (R-NEW-7.5)
- Switching LLMs requires only DSPy recompilation — zero prompt rewrites
- GEPA, OPRO, and TextGrad are isolated to their specific phases via ports

---

## ADR-004: Three-Layer Hybrid Output Representation

**Status:** Accepted
**Date:** 2026-03-24
**Decision:** Produce three distinct output views — Mermaid Sequence Diagram, Mermaid Flowchart, and Decision Table — rather than a single representation format.

### Context

No single representation format covers all five dimensions of flow analysis:
- Multi-actor temporal flow
- Internal branch detail
- Guard completeness / gap detection
- Async/parallel paths
- Missing condition discovery

(See README Section 3.2 for the full evaluation matrix)

### Alternatives Considered

Seven formats were evaluated (README Section 3.1):
1. Mermaid Flowchart (9.0/10) → selected for Layer 2
2. Mermaid Sequence Diagram (8.5/10) → selected for Layer 1
3. State Machine / FSM Table (8.2/10) → kept as optional extension
4. Annotated Control Flow Graph JSON (7.8/10) → used as internal format only
5. Decision Table (7.5/10) → selected for Layer 3
6. PlantUML Activity Diagram (6.5/10) → rejected (Mermaid covers same ground)
7. BPMN XML (4.0/10) → rejected (token-inefficient)

### Consequences

- Three renderers must be maintained (`SequenceRenderer`, `FlowchartRenderer`, `DecisionTableRenderer`)
- Cross-layer coherence validation (Phase 6) is required to prevent contradictions (R-4.4.3)
- Token budget per LLM call must account for feeding multiple representations (R-NEW-9.1)
- The internal `FlowGraph` JSON format serves as the single source of truth from which all three views are rendered
- LLM feeding follows progressive order: Sequence → Flowchart → Decision Table (broad → narrow → verification)

---

## ADR-005: Graph of Thought as Unifying Reasoning Strategy

**Status:** Accepted
**Date:** 2026-03-24
**Decision:** Use Graph of Thought (GoT) — not Chain-of-Thought or Tree-of-Thought — as the LLM reasoning strategy, with the FlowGraph itself serving as the GoT working memory.

### Context

Code flows are graphs (nodes converge after branching). The reasoning strategy must:
- Handle ambiguous classifications by exploring alternatives (BRANCH)
- Score and select the best interpretation (SCORE + MERGE)
- Inject discovered gaps back into the graph for re-processing (INJECT + LOOP)

### Alternatives Considered

| Strategy | Mechanism | Limitation for This Problem | Verdict |
|---|---|---|---|
| Chain-of-Thought | Linear reasoning steps | Can't represent branching/merging flows | Rejected |
| Tree-of-Thought | Branch and explore | Trees don't merge — can't handle converging paths | Rejected |
| Graph-of-Thought | Branch + Score + Merge on shared graph | Matches the domain structure perfectly | **Selected** |

### Consequences

- `FlowGraph` serves double duty: it IS the code flow AND the GoT working memory
- GoT operations (`branch_node`, `score_candidates`, `merge_nodes`, `inject_gap_node`) are implemented as tools available to LLM agents
- No separate "thought graph" data structure needed — eliminates synchronization overhead
- Confidence scores on every node are first-class citizens, not afterthoughts
- Gap closure loop directly maps to GoT LOOP operation with termination condition
