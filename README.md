# FlowLens — AI-Powered REST API Flow Analysis System

> **Version:** 1.0
> **Created:** 2026-03-24
> **Status:** Requirements & Design Rationale (Pre-Implementation)
> **Purpose:** Authoritative reference document for all future sessions

---

## Table of Contents

1. [The Problem](#1-the-problem)
2. [The Intent](#2-the-intent)
3. [Solution Journey — Options Explored](#3-solution-journey--options-explored)
4. [Selected Solution — Hybrid Three-Layer Representation](#4-selected-solution--hybrid-three-layer-representation)
5. [Pipeline Architecture — Evolution](#5-pipeline-architecture--evolution)
6. [Graph of Thought Integration](#6-graph-of-thought-integration)
7. [Prompt Optimization Layer — DSPy, GEPA & Alternatives](#7-prompt-optimization-layer--dspy-gepa--alternatives)
8. [Multi-Agent Deep Architecture](#8-multi-agent-deep-architecture)
9. [What This System Cannot Solve](#9-what-this-system-cannot-solve)
10. [Key Decisions Log](#10-key-decisions-log)
11. [Related Artifacts](#11-related-artifacts)

---

## 1. The Problem

### 1.1 Core Problem Statement

When building or reviewing a REST API endpoint, developers need to understand **every possible execution path** — not just the happy path. A `POST /login` endpoint might have 7+ distinct execution paths (rate limited, bad schema, user not found, account locked, wrong password with lockout logic, token generation failure, success). In practice:

- **Developers miss paths.** Manual code reading skips implicit flows — what happens when `bcrypt.verify` itself throws? What if the user record exists but has a `status` field value nobody coded for (`deleted`, `suspended`)?
- **Code reviews are linear.** Reviewers read top-to-bottom, following one path mentally. Branching logic with nested conditions creates combinatorial explosion that human working memory cannot hold.
- **Documentation drifts.** Hand-drawn flow diagrams go stale the moment code changes. Nobody maintains them because the cost of re-drawing exceeds the perceived benefit.
- **LLMs can help but lack structure.** Asking an LLM "what are all the flows in this endpoint?" produces prose — useful but unverifiable, inconsistent, and not machine-actionable for subsequent reasoning.

### 1.2 Why Existing Approaches Fail

| Approach | Failure Mode |
|----------|-------------|
| Manual code reading | Misses implicit paths, can't hold combinatorial branches in working memory |
| Unit tests as documentation | Tests document what IS tested, not what SHOULD be tested; gaps are invisible |
| OpenAPI/Swagger | Describes inputs/outputs, not internal decision logic or error paths |
| Static analysis tools (pylint, mypy) | Find type/style issues, not missing business logic branches |
| Call graph generators (pyan3) | Show who-calls-whom, not what conditions trigger which calls |
| Generic LLM prompting | Produces prose, not structured/verifiable flows; misses paths silently |

### 1.3 The Specific Gap

No existing tool answers: **"For this API endpoint, what are ALL possible execution paths (desired, error, and missing), represented in a format that both humans and LLMs can reason over, with confidence scores and gap detection?"**

---

## 2. The Intent

### 2.1 Primary Intent

Build an LLM-agent-powered system that accepts Python REST API source code and automatically produces a **complete, verified, multi-view flow representation** of every execution path through a specified endpoint — including paths the developer forgot to implement.

### 2.2 Success Criteria

The system succeeds when:
1. A developer can look at the output and see every path their endpoint takes, including ones they missed
2. An LLM receiving the output can reason about the flow without needing the original source code
3. The output is self-consistent across all views (no contradictions between representations)
4. Gaps are explicitly named, classified by severity, and come with suggested handling strategies
5. The system improves its accuracy over repeated use without manual prompt editing

### 2.3 Non-Goals (Explicit)

- This system does NOT execute source code or perform runtime analysis
- This system does NOT model concurrent request races or infrastructure failures
- This system does NOT produce architecture, design, or implementation recommendations
- This system does NOT analyze external services called by the endpoint — it treats them as opaque nodes

---

## 3. Solution Journey — Options Explored

### 3.1 Flow Representation Formats Evaluated

The first design question was: **how should flows be represented for LLM consumption and human reading?**

Seven formats were evaluated:

#### Option 1: Mermaid Flowchart — Score: 9.0/10 (selected for Layer 2)

```
flowchart TD
    A[POST /login] --> B{Rate limit?}
    B -- exceeded --> R1[429]
    B -- ok --> C{Schema valid?}
```

**Strengths:**
- LLMs are heavily trained on Mermaid syntax — generation and comprehension are both reliable
- Compact token footprint (high information density per token)
- Renders in GitHub, VS Code, most documentation tools without plugins
- Explicitly models branching with diamond nodes and labeled edges
- Human-readable as raw text even without rendering

**Weaknesses:**
- Cannot show multi-actor interactions (no swim lanes)
- Poor at representing parallel/async execution
- No concept of temporal ordering between actors
- Branches get visually cluttered beyond ~15 nodes

**Why selected:** Best available format for single-handler conditional logic. The weaknesses are addressed by other layers.

#### Option 2: Mermaid Sequence Diagram — Score: 8.5/10 (selected for Layer 1)

```
sequenceDiagram
    Client->>+RateLimiter: POST /login
    RateLimiter-->>Client: 429 (if exceeded)
    RateLimiter->>+AuthHandler: pass
```

**Strengths:**
- Shows WHO (actors/participants) and WHEN (temporal order)
- Models async patterns naturally (parallel blocks, alt blocks)
- Makes external service calls visible as distinct actors
- LLMs generate and parse this format reliably

**Weaknesses:**
- Becomes verbose and noisy with deep conditional branching
- Cannot show internal function-level decision trees
- Error branches appear as return arrows that are easy to miss visually

**Why selected:** Fixes Mermaid Flowchart's biggest miss — multi-actor temporal interaction. Together, they complement each other: sequence for WHO+WHEN, flowchart for WHAT DECISIONS.

#### Option 3: State Machine / FSM Table — Score: 8.2/10 (considered, not selected as primary)

```
| Current State   | Event          | Guard         | Next State | Output |
|-----------------|----------------|---------------|------------|--------|
| UNAUTHENTICATED | POST /login    | token missing | UNAUTH     | 401    |
```

**Strengths:**
- Zero ambiguity on transitions
- Ideal for session-dependent, multi-step APIs (wizards, OAuth flows)
- Extremely compact

**Weaknesses:**
- Doesn't show internal call chains or code structure
- Not intuitive for simple CRUD endpoints
- LLMs handle it well but developers find it less readable than diagrams

**Why not selected as primary:** Most REST API endpoints are stateless within a single request. FSM adds value only for cross-request state, which is a documented scope boundary (R-9.2.1). Kept as optional extension for stateful endpoints.

#### Option 4: Annotated Control Flow Graph (JSON) — Score: 7.8/10 (used internally, not as output)

```json
{
  "nodes": [{"id": "auth", "type": "guard", "confidence": 0.95}],
  "edges": [{"from": "auth", "to": "validate", "condition": "token_valid"}]
}
```

**Strengths:**
- Machine-parseable, tool-actionable
- Richest metadata support (confidence scores, coverage status, security annotations)
- LLM agents can traverse it programmatically via tools
- Supports arbitrary annotations without format constraints

**Weaknesses:**
- Not human-scannable — requires rendering step
- Verbose in tokens compared to Mermaid
- JSON syntax overhead reduces information density

**Why selected as internal format, not output format:** This is the FlowGraph working memory — the shared state that all agent passes read and mutate. It's the internal representation. The three output layers are rendered FROM this format.

#### Option 5: Decision Table — Score: 7.5/10 (selected for Layer 3)

```
| rate_ok | schema_valid | user_exists | pwd_match | Result |
|---------|--------------|-------------|-----------|--------|
| N       | -            | -           | -         | 429    |
| Y       | N            | -           | -         | 422    |
```

**Strengths:**
- Forces exhaustive enumeration of all condition combinations
- **Missing rows = discovered gaps** — this is the only format that makes gaps visible by absence
- LLMs read and generate tables with very high reliability
- Zero ambiguity on what combination produces what outcome

**Weaknesses:**
- Only models INPUT→OUTPUT, not the journey between them
- Cannot show sequential steps, service interactions, or async flows
- Combinatorial explosion with many conditions (2^n rows)

**Why selected:** No other format reveals **missing condition combinations**. This is the gap-detection engine. The flowchart shows you WHAT happens; the decision table shows you what DOESN'T happen but SHOULD.

#### Option 6: PlantUML Activity Diagram — Score: 6.5/10 (not selected)

**Strengths:** Swim lanes separate actors clearly; handles parallel (fork/join) natively
**Weaknesses:** LLMs are significantly less trained on PlantUML than Mermaid; verbose syntax; heavier tooling required to render

**Why not selected:** Mermaid Sequence + Flowchart covers everything PlantUML does, with better LLM compatibility and lighter tooling. No unique capability justifies the additional format.

#### Option 7: BPMN XML — Score: 4.0/10 (not selected)

**Strengths:** Industry standard, rich tool ecosystem
**Weaknesses:** XML is extremely token-inefficient; LLMs struggle with verbose XML markup; designed for enterprise business processes, not API code flows

**Why not selected:** Token cost alone disqualifies it. A Mermaid flowchart encoding the same information uses 5-10x fewer tokens.

### 3.2 Why No Single Format Suffices

Each format was evaluated against five dimensions of flow representation:

| Dimension | Sequence | Flowchart | Decision Table |
|-----------|----------|-----------|----------------|
| Multi-actor temporal flow | YES | no | no |
| Internal branch detail | no | YES | no |
| Guard completeness / gap detection | no | no | YES |
| Async/parallel paths | YES | no | no |
| Missing condition discovery | no | no | YES |

**No single format scores YES on more than two dimensions.** This motivated the hybrid approach.

---

## 4. Selected Solution — Hybrid Three-Layer Representation

### 4.1 The Three Layers

```
┌──────────────────────────────────────────────────────────┐
│  Layer 1 — Mermaid SEQUENCE DIAGRAM                       │
│  Question answered: WHO communicates with WHOM, and WHEN? │
│  Captures: actors, temporal order, async patterns,        │
│            external service calls, error return paths     │
├──────────────────────────────────────────────────────────┤
│  Layer 2 — Mermaid FLOWCHART                              │
│  Question answered: WHAT decisions does the handler make? │
│  Captures: conditional branches, progressive logic,       │
│            security annotations, exception paths          │
├──────────────────────────────────────────────────────────┤
│  Layer 3 — DECISION TABLE                                 │
│  Question answered: Are ALL condition combinations        │
│                     handled?                              │
│  Captures: exhaustive truth table, gap rows, coverage     │
└──────────────────────────────────────────────────────────┘
```

### 4.2 How the Layers Cover Each Other's Gaps

| Gap in Layer X | Covered by Layer Y | Mechanism |
|----------------|-------------------|-----------|
| Flowchart misses multi-actor interactions | Sequence diagram | Named participants with message arrows |
| Sequence diagram is noisy for deep branching | Flowchart | Diamond decision nodes with labeled edges |
| Both miss unhandled condition combos | Decision Table | Exhaustive truth table; missing row = gap |
| Decision Table doesn't show sequential steps | Flowchart + Sequence | Both show the journey, not just input→output |
| Flowchart misses async patterns | Sequence diagram | par/alt blocks in sequence syntax |

### 4.3 What the Hybrid Still Cannot Cover

Identified at design time, documented as scope boundaries:

| Gap | Why It Persists | Mitigation |
|-----|----------------|------------|
| Cross-request session state | Three layers model ONE request | Optional FSM layer for stateful endpoints |
| Race conditions / concurrency | Static analysis cannot observe concurrent execution | Flag nodes for runtime instrumentation |
| External system failures & retry logic | Sequence shows one failure arrow, not retry loops | Annotate edges with retry metadata |
| Data shape / payload contracts | None of the three formats capture field schemas | Pair with OpenAPI as supplementary input |
| Side effects (logs, events, metrics) | Flow shows response path, not observability | Side-effect annotation table |
| Infrastructure-level failures (OOM, etc.) | Pre-application-code; unreachable by static analysis | Out of scope (R-9.1.2) |

### 4.4 Progressive LLM Feeding Strategy

For subsequent LLM calls that need to reason about the flow, the three layers are fed in a specific order:

```
Call 1: Sequence diagram in system prompt
        → LLM understands the architecture: who talks to whom
        
Call 2: Flowchart added
        → LLM understands the decision logic within each actor
        
Call 3: Decision table added
        → LLM can verify completeness and find gaps
```

**Why this order:** Broad context (actors) → narrow context (decisions) → verification context (completeness). This mirrors how a human reviewer approaches an endpoint: "what services are involved?" → "what does the handler decide?" → "did they handle every case?"

---

## 5. Pipeline Architecture — Evolution

### 5.1 Original Pipeline (v1 — Starting Point)

```
Source code → pyan3 + ast → Call graph → LLM pass 1 (annotate) → Mermaid → LLM pass 2+ (reason)
```

**Limitations identified:**
- Single output format (Mermaid Flowchart only)
- Linear annotation — no retry on ambiguity, no gap detection
- Hand-written prompts — brittle, model-dependent
- No self-verification — output may be internally inconsistent
- No convergence guarantee — pipeline runs once and stops

### 5.2 Revised Pipeline (v2 — Hybrid + GoT)

```
PHASE 0: EXTRACTION
  pyan3 + ast + coverage.py + framework inspector → Raw FlowGraph

PHASE 1: NODE CLASSIFICATION [DSPy MIPROv2]
  GoT Branch/Score/Merge → all nodes typed with confidence scores

PHASE 2: ACTOR ASSIGNMENT [DSPy MIPROv2]
  Group nodes by actor → Render Mermaid SEQUENCE

PHASE 3: BRANCH ANNOTATION [DSPy MIPROv2]
  Label all edges → Render Mermaid FLOWCHART

PHASE 4: CONDITION EXHAUSTION [DSPy CoT + GEPA]
  Build truth table → Inject UNHANDLED gap nodes → Render DECISION TABLE

PHASE 5: GAP CLOSURE LOOP [GEPA / OPRO]
  For each gap: reason, score, recommend fix
  LOOP back to Phase 3 if unhandled > 0 and iteration < 3

PHASE 6: CROSS-LAYER COHERENCE [TextGrad]
  Validate all three layers are consistent
  LOOP back to Phase 3 if coherence < threshold

PHASE 7: SYNTHESIS
  Merge all three views + completeness report + test suggestions
```

**Key improvements over v1:**
- Three-layer output instead of one
- GoT reasoning (branch on ambiguity, merge winners) instead of single-shot classification
- Two feedback loops (gap closure + coherence) with LangGraph conditional routing
- Self-verification before output
- Prompt optimization (DSPy/GEPA/TextGrad) instead of static prompts

### 5.3 Multi-Agent Pipeline (v3 — Deep Agent Architecture)

The v2 pipeline was transformed into a multi-agent system where each phase maps to specialized sub-agents:

**Architectural change: single sequential agent → orchestrator + 15 specialized sub-agents**

```
ORCHESTRATOR AGENT (supervisor, strongest model)
  │
  ├── PHASE 0: 3 parallel extractor sub-agents
  │   ├── Extractor-Static (pyan3 + ast)
  │   ├── Extractor-Framework (route/middleware inspection)
  │   └── Extractor-Coverage (coverage.py)
  │
  ├── PHASE 1: N parallel classifier sub-agents + 1 merger
  │   ├── Classifier-A (nodes 0..N/3) ──┐
  │   ├── Classifier-B (nodes N/3..)  ──┼── Merger Agent resolves conflicts
  │   └── Classifier-C (nodes 2N/3..) ──┘
  │
  ├── PHASE 2+3: 2 parallel layer-building agents
  │   ├── Actor-Sequence Agent (Layer 1)
  │   └── Branch-Flowchart Agent (Layer 2)
  │
  ├── PHASE 4: 3 parallel domain-specialized gap detectors
  │   ├── Gap-Detector-Auth (auth/permission combos)
  │   ├── Gap-Detector-Validation (input schema combos)
  │   └── Gap-Detector-Data (DB/state/integrity combos)
  │
  ├── PHASE 5: 2 parallel gap closers (by severity)
  │   ├── Gap-Closer-Critical (strongest model)
  │   └── Gap-Closer-Warn (lighter model)
  │
  ├── PHASE 6: Coherence-Validator Agent (TextGrad)
  │
  └── PHASE 7: 3 parallel synthesis agents
      ├── Test-Gen Agent
      ├── Report Agent
      └── Security-Review Agent
```

**Why multi-agent is better than single-agent for this problem:**

| Concern | Single Agent | Multi-Agent | Why It Matters |
|---------|-------------|-------------|----------------|
| Node classification | Sequential, one model | Parallel batches, conflict resolution | 3x throughput; cross-validation catches errors |
| Gap detection | Generic, all-domains-at-once | Specialized per domain (auth, validation, data) | Domain expertise produces higher-quality gaps |
| Failure recovery | One failure = pipeline stall | Sub-agent failure → orchestrator re-spawns | Resilience; partial progress preserved |
| Model cost | Same model for everything | Cheap model for extraction, expensive for security | 40-60% cost reduction on large codebases |
| Low confidence | Flag and continue | Orchestrator spawns second-opinion agent | Adaptive quality via re-routing |
| Coherence fix | Re-run entire Phase 3-6 | Re-spawn ONLY the divergent layer's agent | Targeted repair, not full re-do |

---

## 6. Graph of Thought Integration

### 6.1 Why GoT, Not Chain-of-Thought or Tree-of-Thought

| Approach | Mechanism | Limitation for This Problem |
|----------|-----------|---------------------------|
| Chain-of-Thought (CoT) | Linear reasoning steps | Code flows are graphs, not chains; CoT follows one path and misses branches |
| Tree-of-Thought (ToT) | Branch and explore alternatives | Trees don't merge; when two branches converge to the same node, ToT can't represent it |
| Graph-of-Thought (GoT) | Branch + Score + Merge on a shared graph | **Flows are graphs.** GoT's merge operation handles converging paths. The FlowGraph IS the GoT working memory |

### 6.2 GoT Operations Mapped to Flow Analysis

| GoT Operation | Flow Analysis Use | Example |
|---------------|------------------|---------|
| **BRANCH** | When a node's type is ambiguous, spawn 2-3 candidate classifications as shadow nodes | `check_user()` could be DB_READ or SERVICE — branch both |
| **SCORE** | Each candidate gets a confidence score based on code patterns | DB_READ: 0.85 (has SQL query), SERVICE: 0.3 (no HTTP call) |
| **MERGE** | Highest-confidence candidate wins; shadow nodes deleted, winning rationale preserved | DB_READ wins at 0.85; annotation records why |
| **INJECT** | Decision table reveals missing condition combo → inject UNHANDLED node back into graph | `acct_status=deleted` has no handler; inject gap node after `User found?` check |
| **LOOP** | Re-run annotation passes with gap nodes present until unhandled count reaches zero | Iteration 1: 3 gaps found; Iteration 2: 1 remains; Iteration 3: 0 → converged |

### 6.3 Why GoT is the Unifying Layer

The FlowGraph data structure serves double duty:
1. **It is the code flow being analyzed** (nodes = code units, edges = control flow)
2. **It is the GoT working memory** (nodes carry confidence, candidates, annotations; GoT operations mutate it)

This avoids the common problem of GoT implementations where the thought graph and the problem domain are separate data structures that must be synchronized. Here, they are the same object.

---

## 7. Prompt Optimization Layer — DSPy, GEPA & Alternatives

### 7.1 The Problem with Hand-Written Prompts

The v1 pipeline had hand-crafted prompts for each pass. Issues:
- **Brittle:** Small wording changes cause classification drift
- **Model-dependent:** Prompts optimized for GPT-4 may degrade on Claude or Gemini
- **Uncalibrated:** Confidence scores from hand-written prompts are unreliable
- **Static:** Prompts don't improve from experience

### 7.2 Frameworks Evaluated

Seven prompt optimization frameworks were evaluated:

| # | Framework | Mechanism | Needs Labels? | Score |
|---|-----------|-----------|---------------|-------|
| 1 | **DSPy** | Signature compilation + few-shot bootstrap | Yes (10-20) | 9/10 |
| 2 | **GEPA** | Evolutionary search + simulated annealing | No (just metric) | 8/10 |
| 3 | **TextGrad** | Automatic differentiation through text | No (loss fn) | 8.5/10 |
| 4 | **OPRO** | LLM-as-optimizer — iterative prompt rewriting | No (metric) | 7.5/10 |
| 5 | **EvoPrompt** | Genetic algorithm on prompt population | No (metric) | 7/10 |
| 6 | **ProTeGi** | Error-based beam search on prompts | Partial | 6.5/10 |
| 7 | **PromptBreeder** | Self-referential mutation tasks | No | 6/10 |

### 7.3 Selected Stack and Rationale

#### Phases 1-3 (Classification, Actor, Branch): DSPy with MIPROv2

**Why DSPy:**
- These phases have **clear structured inputs and outputs** (source code → NodeType enum, rationale, confidence)
- Labeled examples ARE available — a developer can annotate 15-20 flow nodes in ~30 minutes
- DSPy's `Signature` abstraction enforces output structure via `Assert`/`Suggest` constraints
- `MIPROv2` optimizer auto-generates optimal few-shot demonstrations
- Switching LLMs requires only recompilation, zero prompt rewrites

**Why not GEPA here:** GEPA is label-free but less effective when labels ARE available. DSPy's supervised optimization produces tighter results when supervision data exists.

#### Phase 4 (Gap Detection): DSPy ChainOfThought + GEPA Scoring

**Why hybrid DSPy + GEPA:**
- Gap detection requires **reasoning** (is this missing combo actually a problem?) → DSPy ChainOfThought forces step-by-step reasoning before answering
- But **ground truth for gaps is hard to label** — you'd need to know which gaps are real before the system finds them
- GEPA fills this gap: it uses a scoring function (not labels) to evolve the prompt
- Scoring function: `0.4 * type_consistency + 0.3 * calibration + 0.3 * security_coverage` — computable without labeled gaps

**Why not DSPy alone:** No labeled gap training data available at startup. GEPA bootstraps quality from metrics.

#### Phase 5 (Gap Closure Loop): OPRO

**Why OPRO:**
- The gap closure loop runs iteratively — OPRO's "LLM rewrites its own prompt based on past performance" maps perfectly to iterative refinement
- Lighter weight than GEPA (no population management)
- Self-improving: each loop iteration's prompt is better than the last

**Why not GEPA here:** GEPA's evolutionary search is overkill for iterative refinement within a single run. OPRO's lightweight meta-prompting is more appropriate.

#### Phase 6 (Cross-Layer Coherence): TextGrad

**Why TextGrad:**
- **The only framework that propagates feedback across all three representation layers simultaneously**
- DSPy and GEPA optimize each prompt independently — they cannot detect that the sequence diagram's actors don't match the flowchart's nodes
- TextGrad treats the entire multi-layer output as a "differentiable variable" and computes textual gradients (= "what to change and why")
- Loss function checks: actor coherence, branch coherence, terminal coherence, security coherence

**Why no other framework here:** Cross-layer consistency is a global property, not a per-prompt property. Only TextGrad's loss-backpropagation mechanism addresses global consistency.

#### Orchestration: LangGraph

**Why LangGraph:**
- GoT feedback loops (gap closure until unhandled=0, coherence until threshold met) map directly to LangGraph's conditional edge routing
- Sub-agent spawn/wait/merge maps to LangGraph supervisor pattern
- Checkpoint persistence (Redis/SQLite) enables recovery from mid-pipeline failures
- State graph is the natural home for the FlowGraph shared working memory

### 7.4 Optimization Layer Summary

```
┌──────────┬───────────────────────────┬──────────────────┬──────────────────────────────┐
│ Phase    │ Task                      │ Optimizer        │ Selection Rationale          │
├──────────┼───────────────────────────┼──────────────────┼──────────────────────────────┤
│ 1-3      │ Node/Actor/Branch         │ DSPy MIPROv2     │ Labels available; structured │
│          │ classification            │                  │ I/O; enum outputs            │
├──────────┼───────────────────────────┼──────────────────┼──────────────────────────────┤
│ 4        │ Gap detection             │ DSPy CoT + GEPA  │ CoT for reasoning; GEPA for  │
│          │                           │                  │ label-free scoring           │
├──────────┼───────────────────────────┼──────────────────┼──────────────────────────────┤
│ 5        │ Gap closure loop          │ OPRO             │ Iterative self-improvement;  │
│          │                           │                  │ lightweight                  │
├──────────┼───────────────────────────┼──────────────────┼──────────────────────────────┤
│ 6        │ Cross-layer coherence     │ TextGrad         │ Only tool for global multi-  │
│          │                           │                  │ layer consistency            │
├──────────┼───────────────────────────┼──────────────────┼──────────────────────────────┤
│ All      │ Loop control + agent      │ LangGraph        │ Native conditional routing + │
│          │ orchestration             │                  │ supervisor pattern           │
└──────────┴───────────────────────────┴──────────────────┴──────────────────────────────┘
```

---

## 8. Multi-Agent Deep Architecture

### 8.1 Why Multi-Agent (Not Single Agent)

The v2 pipeline could run as a single LLM agent with tools. The multi-agent architecture was chosen because:

1. **Parallelism.** Phases 0, 1, 4, and 7 contain independent subtasks that can run simultaneously. A single agent executes sequentially; multiple sub-agents execute in parallel.

2. **Specialization.** Gap detection for auth bypasses requires different reasoning than gap detection for data integrity. A single prompt cannot be optimal for both. Domain-specialized agents with domain-tuned DSPy signatures outperform generalist agents.

3. **Failure isolation.** If the auth gap detector fails, only auth gaps are lost. The validation and data gap detectors complete independently. The orchestrator re-spawns the failed agent.

4. **Cost optimization.** Not all phases need the strongest (most expensive) model:
   - Extraction: GPT-4o-mini (code parsing, no reasoning needed)
   - Classification: mid-tier model (pattern matching + light reasoning)
   - Critical gap closure: strongest model (security-sensitive reasoning)
   - Warning gap closure: GPT-4o-mini (low-stakes)

5. **Adaptive quality.** When a classifier returns confidence < 0.6, the orchestrator doesn't just flag it — it spawns a second-opinion classifier agent. This is impossible in a single-agent loop.

### 8.2 Agent Inventory

| Agent | Count | Phase | Model Tier | Role |
|-------|-------|-------|------------|------|
| Orchestrator | 1 | All | Strongest | Route work, merge results, control loops |
| Extractor-Static | 1 | 0 | Small | pyan3 + ast call graph |
| Extractor-Framework | 1 | 0 | Small | Route/middleware inspection |
| Extractor-Coverage | 1 | 0 | Small | coverage.py integration |
| Classifier | N (partitioned) | 1 | Mid | Node type classification |
| Merger | 1 | 1 | Mid | Resolve classification conflicts |
| Actor-Sequence | 1 | 2 | Mid | Actor assignment + sequence diagram |
| Branch-Flowchart | 1 | 3 | Mid | Edge annotation + flowchart |
| Gap-Detector-Auth | 1 | 4 | Mid | Auth/permission gaps |
| Gap-Detector-Validation | 1 | 4 | Mid | Input validation gaps |
| Gap-Detector-Data | 1 | 4 | Mid | Data integrity gaps |
| Gap-Closer-Critical | 1 | 5 | Strongest | CRITICAL severity gap resolution |
| Gap-Closer-Warn | 1 | 5 | Small | WARN severity gap resolution |
| Coherence-Validator | 1 | 6 | Strongest | TextGrad cross-layer validation |
| Test-Gen | 1 | 7 | Mid | Test case suggestions |
| Security-Review | 1 | 7 | Strongest | OWASP alignment review |
| Report | 1 | 7 | Mid | Completeness report synthesis |

### 8.3 Agent Communication

Agents communicate through a typed message protocol:

- **TASK_ASSIGN:** Orchestrator → sub-agent (here's your work + FlowGraph subset)
- **RESULT:** Sub-agent → orchestrator (here's my output + confidence)
- **GRAPH_PATCH:** Sub-agent → shared store (direct FlowGraph mutation)
- **CONFLICT:** Sub-agent → orchestrator (two interpretations, need resolution)
- **GRADIENT:** Coherence agent → specific layer agent (here's what's inconsistent)
- **ESCALATE:** Any agent → human queue (unresolvable, needs human judgment)

### 8.4 Orchestrator Decision Logic

```
IF result.confidence < 0.6:
    spawn second-opinion agent for same nodes

IF message.type == CONFLICT:
    spawn merger agent with both candidates

IF message.type == GRADIENT:
    re-spawn ONLY the divergent layer's agent (not all agents)

IF gap_closure.unhandled > 0 AND iteration < 3:
    loop back to Phase 3

IF coherence.score < threshold:
    loop back to Phase 3 (targeted at divergent layer)

IF node.type == UNRESOLVABLE:
    escalate to human review queue immediately
```

---

## 9. What This System Cannot Solve

Documented explicitly so future sessions don't attempt to solve these within the current architecture:

| Limitation | Root Cause | Status |
|-----------|-----------|--------|
| **Dynamic dispatch** (`getattr`, `eval`, runtime-constructed calls) | No static call graph edge exists | Flagged as UNRESOLVABLE; escalated to human |
| **Race conditions** (concurrent requests to same endpoint) | Requires runtime observation, not static analysis | Out of scope (R-9.1.3) |
| **Infrastructure failures** (OOM, disk full, network partition) | Pre-application-code; unreachable by any analysis | Out of scope (R-9.1.2) |
| **Novel vulnerability patterns** (zero-days) | Optimizers improve over known patterns; unknown patterns are unknown | Security-Review agent checks OWASP Top 10 explicitly; novel patterns need human |
| **Cross-request session state** (progressive lockout, session tokens) | Three layers model one request | IN SCOPE when detectable from single-endpoint code; cross-endpoint requires FSM extension |
| **External service internals** | System treats external calls as opaque nodes | By design — analyzing external services requires access to their source |
| **Payload schema correctness** | None of the three output layers capture field-level data shapes | Pair with OpenAPI spec as supplementary input (R-2.5 pattern) |

---

## 10. Key Decisions Log

Chronological record of every significant decision, its alternatives, and rationale:

| # | Decision | Alternatives Considered | Rationale |
|---|----------|------------------------|-----------|
| D1 | Three-layer hybrid output | Single Mermaid flowchart; single JSON graph; PlantUML | No single format covers actors + branches + completeness (Section 3.2) |
| D2 | Mermaid over PlantUML | PlantUML Activity, BPMN | LLM training data coverage; token efficiency; zero-tool rendering |
| D3 | Decision table as Layer 3 | FSM table; additional flowchart; JSON matrix | Only format that reveals gaps by absence (missing rows) |
| D4 | GoT over CoT/ToT | Chain-of-Thought; Tree-of-Thought | Code flows are graphs, not chains or trees; GoT merge handles converging paths |
| D5 | FlowGraph = GoT working memory | Separate thought graph + problem graph | Eliminates synchronization problem; single source of truth |
| D6 | DSPy for Phases 1-3 | GEPA; hand-written prompts; OPRO | Labeled examples available; structured I/O; model-agnostic compilation |
| D7 | GEPA for Phase 4 scoring | DSPy only; OPRO; EvoPrompt | No labeled ground truth for gaps; scoring function computable from code patterns |
| D8 | TextGrad for Phase 6 | DSPy per-layer; manual coherence rules | Only framework that backprops signal across all three layers simultaneously |
| D9 | OPRO for Phase 5 loops | GEPA; PromptBreeder | Lightweight iterative self-improvement; no population overhead |
| D10 | LangGraph for orchestration | Custom loop; Autogen; CrewAI | Native conditional edges; supervisor pattern; checkpoint persistence |
| D11 | Multi-agent over single-agent | Single ReAct agent with all tools | Parallelism; domain specialization; failure isolation; cost optimization |
| D12 | Domain-specialized gap detectors | Single generic gap detector | Auth gaps need different reasoning than data integrity gaps |
| D13 | Orchestrator spawns second opinion | Flag low-confidence and continue | Adaptive quality: worst-case gets two expert opinions, not one uncertain one |
| D14 | Escalate to human queue | Auto-resolve everything | Dynamic dispatch, novel vulns, and business-context criticality require human judgment |

---

## 11. Related Artifacts

| Artifact | Path | Description |
|----------|------|-------------|
| Requirements Document | `REQUIREMENTS.md` | 55 atomic requirements + 8 discovered, GoT-derived, conflict-free, traceable to thought nodes |
| README (this file) | `README.md` | Intent, problem, solution rationale, decision log |
| Implementation Plan | `IMPLEMENTATION_PLAN.md` | 4-slice agile plan with full requirement traceability, domain decomposition, and test strategy |

### Future Artifacts (to be created in subsequent sessions)

| Artifact | Purpose |
|----------|---------|
| `ARCHITECTURE.md` | System architecture derived from requirements — components, interfaces, data flow |
| `DATA_MODELS.md` | FlowGraph, FlowNode, FlowEdge, GoTThought, AgentMessage schemas |
| `AGENT_SPECS.md` | Per-agent specification: tools, DSPy signatures, model tier, I/O contracts |
| `PIPELINE_CONFIG.md` | LangGraph state graph definition, conditional edges, checkpoint strategy |
| `EVAL_STRATEGY.md` | How to measure system quality: node classification accuracy, gap detection recall, coherence score benchmarks |

---

> **Note for future sessions:** This document captures WHY decisions were made, not HOW to implement them. Start with `REQUIREMENTS.md` for what the system must do, then return here for the reasoning behind each design choice. Implementation should begin with `ARCHITECTURE.md` (not yet created).
