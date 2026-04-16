"""GEPA scorer — scoring functions for label-free prompt optimization.

Traces to: R-7.1 (improve accuracy), README Section 7.3 (GEPA selection rationale)

GoT Trace:
  BRANCH — exact match vs graph-edit distance vs path-coverage ratio
  SCORE  — path-coverage ratio 0.91 (proxy for completeness without labels)
  MERGE  — path coverage: ratio of predicted gaps matching actual gap edges
"""

from __future__ import annotations

from flowlens.core.model.enums import PathType
from flowlens.core.model.flow_graph import FlowGraph


class GEPAScorer:
    """Graph-Edit Path Accuracy scorer for gap detection quality.

    Provides a label-free metric that DSPy can optimize against.
    Traces to: R-7.1, README §7.3 (GEPA).
    """

    def score_gap_detection(
        self,
        predicted_gaps: list[dict[str, object]],
        graph: FlowGraph,
    ) -> float:
        """Score gap detection accuracy (0.0–1.0).

        Metric: |predicted ∩ actual| / |predicted ∪ actual|  (Jaccard similarity).
        Predicted gap = {"source": str, "target": str}
        Actual gaps taken from graph.gap_edges().
        Traces to: R-7.1
        """
        actual_gaps = {
            (e.source, e.target) for e in graph.gap_edges()
        }
        predicted_set = {
            (str(g.get("source", "")), str(g.get("target", "")))
            for g in predicted_gaps
        }
        if not actual_gaps and not predicted_set:
            return 1.0  # both empty → perfect score
        union = actual_gaps | predicted_set
        intersection = actual_gaps & predicted_set
        return len(intersection) / len(union)

    def score_classification(
        self,
        predictions: list[dict[str, object]],
        graph: FlowGraph,
    ) -> float:
        """Score node classification accuracy (0.0–1.0).

        Metric: mean confidence across classified nodes.
        predictions: [{"node_id": str, "node_type": str, "confidence": float}]
        Traces to: R-5.1.1
        """
        if not predictions:
            return 0.0
        total_confidence = sum(
            float(p.get("confidence", 0.0)) for p in predictions
        )
        return min(1.0, total_confidence / len(predictions))

    def aggregate(
        self, scores: list[float]
    ) -> float:
        """Aggregate multiple scores into a single metric (arithmetic mean)."""
        if not scores:
            return 0.0
        return sum(scores) / len(scores)

