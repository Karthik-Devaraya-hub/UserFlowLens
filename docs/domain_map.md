# FlowLens — Domain Map

> **Purpose:** Visualize all 10 domains and their allowed dependency directions.
> **Architecture:** Hexagonal (Ports & Adapters)
> **Rule:** Arrows show "depends on" — inner layers never depend on outer layers.

## Domain Interaction Diagram

```mermaid
graph TD
    subgraph OUTER["Outer — Adapters & Entry Points"]
        CLI["cli/
        CLI Adapter
        (R-NEW-1.2)"]
        INFRA["infrastructure/
        Config, DI, LLM Gateway,
        Checkpoint, Logging
        (R-7.3, R-NEW-9.1, R-NEW-9.2)"]
    end

    subgraph ORCHESTRATION["Orchestration Layer"]
        ORCH["orchestration/
        Pipeline, Orchestrator,
        AgentRegistry, MessageBus,
        Convergence
        (R-5.3, R-NEW-5.1)"]
    end

    subgraph DOMAINS["Domain Services — depend on core/ only"]
        EXT["extraction/
        AST, CallGraph,
        FastAPI/Flask Inspectors,
        Coverage Loader
        (R-2.1–R-2.5)"]

        CLASS["classification/
        NodeClassifier, ActorAssigner,
        BranchAnnotator, ConflictMerger
        (R-1.2, R-3.3–R-3.4)"]

        GAP["gap_analysis/
        ConditionExtractor, TruthTable,
        GapDetector, GapCloser,
        SeverityClassifier
        (R-3.5, R-6.1–R-6.5)"]

        COH["coherence/
        CoherenceValidator,
        CoherenceRules
        (R-5.2, R-5.3)"]

        REND["rendering/
        Sequence, Flowchart,
        DecisionTable, Report
        (R-4.1–R-4.4)"]

        SYNTH["synthesis/
        TestSuggester,
        SecurityReviewer
        (R-8.1–R-8.3)"]

        OPT["optimization/
        DSPy, GEPA, OPRO,
        PromptStore
        (R-7.1, R-7.2, R-NEW-7.5)"]
    end

    subgraph CORE["Core — Inner Hexagon (zero external deps)"]
        MODEL["core/model/
        FlowGraph, FlowNode,
        FlowEdge, GoTThought, Enums
        (R-3.1, R-5.1)"]
        PORTS["core/ports/
        IExtractor, IClassifier,
        IRenderer, IGapDetector,
        ICoherenceValidator,
        ICheckpointStore, ILLMGateway
        (R-7.3, R-7.4)"]
        EVENTS["core/events
        Domain Events
        (R-NEW-5.2, R-6.3)"]
    end

    %% Dependency arrows (depends-on direction)

    %% Core has no outgoing deps
    MODEL --> PORTS
    EVENTS --> MODEL

    %% All domains depend on core
    EXT --> MODEL
    EXT --> PORTS
    CLASS --> MODEL
    CLASS --> PORTS
    GAP --> MODEL
    GAP --> PORTS
    COH --> MODEL
    COH --> PORTS
    REND --> MODEL
    REND --> PORTS
    SYNTH --> MODEL
    SYNTH --> PORTS
    OPT --> MODEL
    OPT --> PORTS

    %% Orchestration depends on core ports (not domains directly)
    ORCH --> PORTS
    ORCH --> EVENTS
    ORCH --> MODEL

    %% Infrastructure implements core ports
    INFRA -.->|implements| PORTS
    INFRA --> MODEL

    %% CLI depends on orchestration + infrastructure
    CLI --> ORCH
    CLI --> INFRA
```

## Dependency Rules (enforced by Slice 1 acceptance criteria)

| Rule | Description |
|------|-------------|
| **R1** | `core/` imports from NOTHING outside core |
| **R2** | Domain services (`extraction/`, `classification/`, etc.) import ONLY from `core/` |
| **R3** | Domain services NEVER import from each other |
| **R4** | `orchestration/` imports from `core/ports` and `core/events` — never from domain service internals |
| **R5** | `infrastructure/` implements `core/ports` protocols — contains zero business logic |
| **R6** | `cli/` imports from `orchestration/` and `infrastructure/` only |
| **R7** | All inter-domain data flow goes through `FlowGraph` (core model) or domain events |

## Data Flow Through the System

```mermaid
flowchart LR
    SOURCE["Python
    Source Code"] --> EXT2["Extraction"]
    EXT2 --> FG["FlowGraph
    (shared state)"]
    FG --> CLASS2["Classification"]
    CLASS2 --> FG
    FG --> REND2["Rendering
    ├ Sequence
    ├ Flowchart
    └ Decision Table"]
    FG --> GAP2["Gap Analysis"]
    GAP2 --> FG
    FG --> COH2["Coherence
    Validation"]
    COH2 -->|fix gradient| FG
    FG --> SYNTH2["Synthesis
    ├ Test Cases
    └ Security Review"]
    SYNTH2 --> OUTPUT["Final Output
    ├ 3 Views
    ├ Completeness Report
    ├ Test Suggestions
    └ Security Findings"]
```

## Port ↔ Adapter Mapping

| Port (core/ports/) | Concrete Adapter | Domain |
|---------------------|-----------------|--------|
| `IExtractor` | `ASTExtractor`, `CallGraphExtractor`, `FastAPIInspector`, `FlaskInspector`, `CoverageLoader` | extraction/ |
| `IClassifier` | `NodeClassifier`, `ActorAssigner`, `BranchAnnotator`, `ConflictMerger` | classification/ |
| `IRenderer` | `SequenceRenderer`, `FlowchartRenderer`, `DecisionTableRenderer`, `ReportRenderer` | rendering/ |
| `IGapDetector` | `ConditionExtractor`, `TruthTableBuilder`, `GapDetector`, `GapCloser`, `SeverityClassifier` | gap_analysis/ |
| `ICoherenceValidator` | `CoherenceValidator` | coherence/ |
| `ICheckpointStore` | `SQLiteCheckpointStore` | infrastructure/ |
| `ILLMGateway` | `LiteLLMGateway` | infrastructure/ |
| `IPromptStore` | `FilePromptStore` | optimization/ |
