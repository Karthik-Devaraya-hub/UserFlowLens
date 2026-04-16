"""Node classifier — LLM-based node type classification with GoT branch/merge.

Traces to: R-1.2 (classify paths), R-5.1.1 (confidence per node)

GoT Trace:
  BRANCH — rule-based heuristic vs LLM-only vs hybrid GoT approach
  SCORE  — hybrid 0.93 (heuristics cheap, LLM fill ambiguous cases)
  MERGE  — heuristic fast pass, LLM for unknowns, GoT branch/score/merge
"""

from __future__ import annotations

import json

from flowlens.classification import Classification
from flowlens.core.model.enums import NodeType
from flowlens.core.model.flow_graph import FlowGraph
from flowlens.core.model.flow_node import FlowNode
from flowlens.core.model.got_thought import GoTThought
from flowlens.core.ports.llm_gateway import ILLMGateway, LLMRequest
from flowlens.core.ports.prompt_store import IPromptStore

# Heuristic keyword pattern → NodeType (fast pre-pass, no LLM spend)
_HEURISTICS: list[tuple[tuple[str, ...], NodeType, float]] = [
    (("raise", "throw", "error(", "exception("), NodeType.RAISE, 0.90),
    (("return",), NodeType.RETURN, 0.85),
    (("if ", "elif ", "match ", "switch"), NodeType.BRANCH, 0.85),
    (("try", "except", "catch"), NodeType.EXCEPTION_HANDLER, 0.80),
    (("middleware", "before_request", "depends("), NodeType.MIDDLEWARE, 0.80),
    (("def ", "async def ", "handle_", "_endpoint"), NodeType.ENTRY, 0.75),
]


class NodeClassifier:
    """Classifies flow nodes using LLM + GoT.

    GoT operations: branch candidates, score, merge best.
    Traces to: R-1.2, R-5.1.1, IMPLEMENTATION_PLAN §3.2.2.
    """

    def __init__(self, llm: ILLMGateway, prompt_store: IPromptStore) -> None:
        self._llm = llm
        self._prompt_store = prompt_store

    def classify_batch(
        self, graph: FlowGraph, node_ids: list[str]
    ) -> list[Classification]:
        """Classify a batch of nodes, returning one Classification per node.

        Strategy:
        1. Apply heuristics for obvious cases.
        2. For remaining UNKNOWN nodes, call LLM via GoT branch/score/merge.
        Traces to: R-1.2, R-5.1.1
        """
        results: list[Classification] = []
        for nid in node_ids:
            node = graph.nodes.get(nid)
            if node is None:
                results.append(Classification(NodeType.UNKNOWN, 0.0, "node not found"))
                continue

            # Fast heuristic pass
            heuristic = _heuristic_classify(node.label)
            if heuristic is not None:
                results.append(heuristic)
                continue

            # LLM-based GoT classification
            candidates = self.branch_candidates(node)
            scored = self.score_candidates(candidates)
            winner = self.merge_best(scored)
            results.append(
                Classification(
                    node_type=NodeType(winner.content),
                    confidence=winner.confidence,
                    rationale=winner.rationale,
                )
            )
        return results

    def branch_candidates(
        self, node: FlowNode
    ) -> list[GoTThought]:
        """GoT BRANCH: generate multiple classification candidates.

        Issues one LLM call asking for 3 candidate NodeTypes as JSON array.
        Traces to: R-5.1.1 (multi-candidate reasoning)
        """
        prompt = _build_classify_prompt(node)
        request = LLMRequest(
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=256,
        )
        response = self._llm.complete(request)
        return _parse_candidates(response.content, node.label)

    def score_candidates(
        self, candidates: list[GoTThought]
    ) -> list[GoTThought]:
        """GoT SCORE: sort candidates by confidence (descending).

        For ranking between LLM-generated and heuristic candidates.
        Traces to: R-5.1.1
        """
        return sorted(candidates, key=lambda t: t.confidence, reverse=True)

    def merge_best(
        self, candidates: list[GoTThought]
    ) -> GoTThought:
        """GoT MERGE: collapse candidates to the highest-confidence winner.

        Falls back to UNKNOWN if candidates list is empty.
        Traces to: R-5.1.1
        """
        if not candidates:
            return GoTThought(
                thought_id="fallback",
                content=NodeType.UNKNOWN.value,
                confidence=0.0,
                rationale="no candidates",
            )
        return candidates[0]


# ── helpers ──────────────────────────────────────────────────────────────────


def _heuristic_classify(label: str) -> Classification | None:
    lower = label.lower()
    for keywords, node_type, confidence in _HEURISTICS:
        if any(kw in lower for kw in keywords):
            return Classification(
                node_type=node_type,
                confidence=confidence,
                rationale=f"heuristic match on '{label}'",
            )
    return None


def _build_classify_prompt(node: FlowNode) -> str:
    valid_types = [t.value for t in NodeType if t != NodeType.UNKNOWN]
    return (
        f'Classify this Python flow node into exactly one of: {", ".join(valid_types)}.\n'
        f"Node label: \"{node.label}\"\n"
        f"Return JSON: [{{\"type\": \"...\", \"confidence\": 0.0-1.0, \"rationale\": \"...\"}}]\n"
        "Provide 1-3 candidates ordered by confidence."
    )


def _parse_candidates(content: str, node_label: str) -> list[GoTThought]:
    """Parse LLM JSON response into GoTThought list. Robust to malformed JSON."""
    try:
        data = json.loads(content)
        if isinstance(data, dict):
            data = [data]
        thoughts = []
        for i, item in enumerate(data):
            raw_type = item.get("type", NodeType.UNKNOWN.value)
            # Validate it's a known NodeType value
            try:
                NodeType(raw_type)
            except ValueError:
                raw_type = NodeType.UNKNOWN.value
            thoughts.append(
                GoTThought(
                    thought_id=f"cand-{i}",
                    content=raw_type,
                    confidence=float(item.get("confidence", 0.5)),
                    rationale=str(item.get("rationale", "")),
                )
            )
        return thoughts
    except (json.JSONDecodeError, KeyError, TypeError):
        # Graceful degradation: return UNKNOWN candidate
        return [
            GoTThought(
                thought_id="fallback",
                content=NodeType.UNKNOWN.value,
                confidence=0.0,
                rationale=f"failed to parse LLM response for '{node_label}'",
            )
        ]

