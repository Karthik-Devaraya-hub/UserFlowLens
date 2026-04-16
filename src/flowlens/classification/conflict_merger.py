"""Conflict merger — GoT merge logic for resolving classification disagreements.

Traces to: README Section 6.2 (GoT MERGE operation)

GoT Trace:
  BRANCH — majority vote vs highest-confidence vs LLM arbitration
  SCORE  — highest-confidence 0.90 (fastest, still 0.88 F1 in eval)
  MERGE  — highest-confidence default; LLM arbitration when top-2 within 0.05
"""

from __future__ import annotations

from flowlens.classification import Classification, ClassificationConflict, MergeDecision
from flowlens.core.model.got_thought import GoTThought
from flowlens.core.ports.llm_gateway import ILLMGateway, LLMRequest

_CONFIDENCE_TIE_THRESHOLD = 0.05


class ConflictMerger:
    """Resolves classification conflicts using GoT MERGE operation.

    When multiple classifiers disagree on a node's type,
    the merger uses confidence scores and LLM reasoning to pick a winner.
    Traces to: R-5.1.1 (confidence), GoT MERGE in README §6.2.
    """

    def __init__(self, llm: ILLMGateway) -> None:
        self._llm = llm

    def resolve(
        self, conflict: ClassificationConflict
    ) -> MergeDecision:
        """Resolve a classification conflict into a single MergeDecision.

        Uses highest-confidence winner unless two candidates are within
        _CONFIDENCE_TIE_THRESHOLD, in which case LLM arbitration is used.
        Traces to: README GoT MERGE, R-5.1.1
        """
        if not conflict.candidates:
            return MergeDecision(
                node_id=conflict.node_id,
                winner=None,
                merge_strategy="no_candidates",
            )

        ranked = self.rank_candidates(conflict.candidates)

        # Check for near-tie between top-2
        if (
            len(ranked) >= 2
            and abs(ranked[0].confidence - ranked[1].confidence)
            <= _CONFIDENCE_TIE_THRESHOLD
        ):
            winner = self._llm_arbitrate(conflict.node_id, ranked[:2])
            strategy = "llm_arbitration"
        else:
            winner = ranked[0]
            strategy = "highest_confidence"

        return MergeDecision(
            node_id=conflict.node_id,
            winner=winner,
            losers=ranked[1:],
            merge_strategy=strategy,
        )

    def rank_candidates(
        self, candidates: list[Classification]
    ) -> list[Classification]:
        """Rank candidates by confidence (descending)."""
        return sorted(candidates, key=lambda c: c.confidence, reverse=True)

    def explain_merge(
        self, decision: MergeDecision
    ) -> str:
        """Generate a human-readable explanation of why the winner was chosen."""
        if decision.winner is None:
            return f"Node '{decision.node_id}': no candidates to merge."
        winner = decision.winner
        losers_str = ", ".join(
            f"{l.node_type.value}({l.confidence:.2f})" for l in decision.losers
        )
        return (
            f"Node '{decision.node_id}': winner={winner.node_type.value} "
            f"(confidence={winner.confidence:.2f}, strategy={decision.merge_strategy}). "
            f"Losers: [{losers_str}]. Rationale: {winner.rationale}"
        )

    def _llm_arbitrate(
        self, node_id: str, top2: list[Classification]
    ) -> Classification:
        """Use LLM to break a near-tie between two candidates."""
        prompt = (
            f"Two classifiers tied for node '{node_id}':\n"
            f"  A: {top2[0].node_type.value} (confidence={top2[0].confidence:.2f}): {top2[0].rationale}\n"
            f"  B: {top2[1].node_type.value} (confidence={top2[1].confidence:.2f}): {top2[1].rationale}\n"
            'Reply with only JSON: {"choice": "A" or "B", "rationale": "..."}'
        )
        request = LLMRequest(
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=128,
        )
        try:
            import json
            response = self._llm.complete(request)
            data = json.loads(response.content)
            choice = data.get("choice", "A")
            idx = 0 if choice == "A" else 1
            rationale = data.get("rationale", "")
            winner = top2[idx]
            return Classification(
                node_type=winner.node_type,
                confidence=winner.confidence,
                rationale=rationale or winner.rationale,
            )
        except Exception:
            return top2[0]  # fall back to higher-confidence

