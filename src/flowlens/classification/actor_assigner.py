"""Actor assigner — LLM-based actor assignment per flow node.

Traces to: R-4.4.1(a) (temporal/actor view)

GoT Trace:
  BRANCH — keyword matching vs LLM per-node vs LLM batch
  SCORE  — keyword+batch 0.91 (cheap for obvious cases, LLM for ambiguous)
  MERGE  — heuristic pre-pass + LLM batch for UNKNOWN nodes
"""

from __future__ import annotations

import json

from flowlens.core.model.enums import ActorType, NodeType
from flowlens.core.model.flow_graph import FlowGraph
from flowlens.core.ports.llm_gateway import ILLMGateway, LLMRequest

# Keyword hints → ActorType
_ACTOR_HINTS: list[tuple[tuple[str, ...], ActorType]] = [
    (("db.", "database", "session", "query(", "orm"), ActorType.DATABASE),
    (("request", "client", "user_agent", "http_client"), ActorType.CLIENT),
    (("middleware", "before_request", "depends(", "fastapi"), ActorType.MIDDLEWARE),
    (("service", "usecase", "domain", "business"), ActorType.SERVICE),
    (("external_api", "requests.", "httpx.", "aiohttp"), ActorType.EXTERNAL_API),
    (("framework", "fastapi", "flask", "starlette"), ActorType.FRAMEWORK),
]


class ActorAssigner:
    """Assigns actor roles (CLIENT, SERVICE, DATABASE, …) to flow nodes.

    Uses heuristic keyword matching then LLM batch for remaining HANDLER defaults.
    Traces to: R-4.1.1 (sequence diagram actors), IMPLEMENTATION_PLAN §3.2.2.
    """

    def __init__(self, llm: ILLMGateway) -> None:
        self._llm = llm

    def assign_actors(
        self, graph: FlowGraph
    ) -> dict[str, ActorType]:
        """Assign actor roles to all nodes. Returns node_id → ActorType map.

        1. Heuristic keyword pass: cheap, no LLM.
        2. LLM batch call for nodes that stay HANDLER (ambiguous).
        Traces to: R-4.1.1
        """
        assignments: dict[str, ActorType] = {}
        needs_llm: list[str] = []

        for node in graph.nodes.values():
            actor = _heuristic_actor(node.label)
            if actor is not None:
                assignments[node.id] = actor
            else:
                # ENTRY nodes are always HANDLER
                if node.node_type == NodeType.ENTRY:
                    assignments[node.id] = ActorType.HANDLER
                else:
                    needs_llm.append(node.id)

        if needs_llm:
            llm_assignments = self._llm_assign_batch(graph, needs_llm)
            assignments.update(llm_assignments)

        return assignments

    def detect_async_patterns(
        self, graph: FlowGraph
    ) -> list[str]:
        """Identify node IDs that represent async/background operations.

        Detects: async def, await, background_tasks, celery, asyncio.create_task.
        Traces to: R-4.1.1 (actor interactions including async)
        """
        async_keywords = (
            "async def", "await ", "background_tasks", "create_task",
            "celery", "asyncio", ".delay(", ".apply_async(",
        )
        return [
            nid
            for nid, node in graph.nodes.items()
            if any(kw in node.label.lower() for kw in async_keywords)
        ]

    def _llm_assign_batch(
        self, graph: FlowGraph, node_ids: list[str]
    ) -> dict[str, ActorType]:
        valid_actors = [a.value for a in ActorType]
        labels = {nid: graph.nodes[nid].label for nid in node_ids}
        prompt = (
            f"Assign one actor role from {valid_actors} to each node.\n"
            + "Nodes (id: label):\n"
            + "\n".join(f"  {nid}: {lb}" for nid, lb in labels.items())
            + "\nReturn JSON: {\"node_id\": \"actor_value\", ...}"
        )
        request = LLMRequest(
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=512,
        )
        response = self._llm.complete(request)
        result: dict[str, ActorType] = {}
        try:
            data = json.loads(response.content)
            for nid in node_ids:
                raw = data.get(nid, ActorType.HANDLER.value)
                try:
                    result[nid] = ActorType(raw)
                except ValueError:
                    result[nid] = ActorType.HANDLER
        except (json.JSONDecodeError, TypeError):
            for nid in node_ids:
                result[nid] = ActorType.HANDLER
        return result


def _heuristic_actor(label: str) -> ActorType | None:
    lower = label.lower()
    for keywords, actor in _ACTOR_HINTS:
        if any(kw in lower for kw in keywords):
            return actor
    return None

