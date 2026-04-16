"""Unit tests for infrastructure adapters.

Covers: config loading, LLM gateway budget guard, mock gateway,
        checkpoint store round-trip, DI container profiles.
Traces to: R-NEW-9.1, R-NEW-9.2, R-NEW-5.1, R-7.3, R-7.4
"""

import os
import pytest

from flowlens.infrastructure.config import FlowLensConfig, LLMConfig, PipelineConfig, Profile
from flowlens.infrastructure.llm_gateway import (
    LiteLLMGateway,
    LLMBudgetExceededError,
    MockLLMGateway,
)
from flowlens.infrastructure.checkpoint_store import (
    CheckpointNotFoundError,
    InMemoryCheckpointStore,
)
from flowlens.infrastructure.di_container import DIContainer, DIContainerError
from flowlens.core.model.flow_graph import FlowGraph
from flowlens.core.model.flow_node import FlowNode
from flowlens.core.model.enums import NodeType
from flowlens.core.model.value_objects import EndpointId
from flowlens.core.ports.llm_gateway import LLMRequest, LLMResponse


# ── Config ───────────────────────────────────────────────────────────────────

class TestConfig:
    def test_defaults(self):
        cfg = FlowLensConfig()
        assert cfg.profile == Profile.FULL
        assert cfg.llm.model == "gpt-4o"
        assert cfg.pipeline.max_gap_iterations == 3

    def test_from_env(self, monkeypatch):
        monkeypatch.setenv("FLOWLENS_PROFILE", "test")
        monkeypatch.setenv("FLOWLENS_LLM_MODEL", "gpt-4o-mini")
        monkeypatch.setenv("FLOWLENS_COST_BUDGET_USD", "5.0")
        cfg = FlowLensConfig.from_env()
        assert cfg.profile == Profile.TEST
        assert cfg.llm.model == "gpt-4o-mini"
        assert cfg.llm.cost_budget_usd == pytest.approx(5.0)

    def test_from_env_invalid_profile_defaults_to_full(self, monkeypatch):
        monkeypatch.setenv("FLOWLENS_PROFILE", "bogus")
        cfg = FlowLensConfig.from_env()
        assert cfg.profile == Profile.FULL


# ── LiteLLM Gateway ──────────────────────────────────────────────────────────

class TestLiteLLMGateway:
    def _gateway(self, budget: float = 10.0) -> LiteLLMGateway:
        return LiteLLMGateway(LLMConfig(cost_budget_usd=budget))

    def test_complete_returns_response(self):
        gw = self._gateway()
        req = LLMRequest(messages=[{"role": "user", "content": "hi"}])
        resp = gw.complete(req)
        assert isinstance(resp, LLMResponse)

    def test_budget_exceeded_raises(self):
        gw = self._gateway(budget=0.0)
        gw._total_cost_usd = 0.01  # Force over budget
        req = LLMRequest(messages=[{"role": "user", "content": "hi"}])
        with pytest.raises(LLMBudgetExceededError):
            gw.complete(req)

    def test_respects_max_tokens_from_config(self):
        gw = self._gateway()
        gw._config.max_tokens = 100
        req = LLMRequest(messages=[{"role": "user", "content": "hi"}], max_tokens=9999)
        # Should not raise — max_tokens capped internally
        resp = gw.complete(req)
        assert resp is not None

    def test_complete_batch(self):
        gw = self._gateway()
        requests = [
            LLMRequest(messages=[{"role": "user", "content": f"q{i}"}])
            for i in range(3)
        ]
        responses = gw.complete_batch(requests)
        assert len(responses) == 3


# ── Mock LLM Gateway ─────────────────────────────────────────────────────────

class TestMockLLMGateway:
    def test_returns_canned_responses(self):
        gw = MockLLMGateway()
        gw.set_responses([
            LLMResponse(content="answer1", model="mock"),
            LLMResponse(content="answer2", model="mock"),
        ])
        assert gw.complete(LLMRequest(messages=[])).content == "answer1"
        assert gw.complete(LLMRequest(messages=[])).content == "answer2"

    def test_falls_back_to_default(self):
        gw = MockLLMGateway(default_content="default")
        resp = gw.complete(LLMRequest(messages=[]))
        assert resp.content == "default"

    def test_tracks_call_count(self):
        gw = MockLLMGateway()
        gw.complete(LLMRequest(messages=[]))
        gw.complete(LLMRequest(messages=[]))
        assert gw.call_count == 2


# ── Checkpoint Store ─────────────────────────────────────────────────────────

class TestInMemoryCheckpointStore:
    def _make_graph(self, endpoint: str = "POST /test") -> FlowGraph:
        g = FlowGraph(endpoint=endpoint)
        g.add_node(FlowNode(id="n1", label="entry", node_type=NodeType.ENTRY, confidence=0.9))
        return g

    def test_save_and_load_round_trip(self):
        store = InMemoryCheckpointStore()
        eid = EndpointId("POST", "/test")
        g = self._make_graph("POST /test")
        store.save(g, "extract")
        g2 = store.load(eid, "extract")
        assert g2 is not None
        assert g2.endpoint == "POST /test"
        assert g2.node_count() == 1

    def test_load_missing_returns_none(self):
        store = InMemoryCheckpointStore()
        result = store.load(EndpointId("GET", "/missing"), "extract")
        assert result is None

    def test_list_checkpoints(self):
        store = InMemoryCheckpointStore()
        eid = EndpointId("POST", "/test")
        g = self._make_graph("POST /test")
        store.save(g, "extract")
        store.save(g, "classify")
        phases = store.list_checkpoints(eid)
        assert set(phases) == {"extract", "classify"}

    def test_delete_checkpoint(self):
        store = InMemoryCheckpointStore()
        eid = EndpointId("POST", "/test")
        g = self._make_graph("POST /test")
        store.save(g, "extract")
        store.delete(eid, "extract")
        assert store.load(eid, "extract") is None

    def test_delete_nonexistent_raises(self):
        store = InMemoryCheckpointStore()
        with pytest.raises(CheckpointNotFoundError):
            store.delete(EndpointId("GET", "/x"), "extract")

    def test_overwrite_preserves_latest(self):
        store = InMemoryCheckpointStore()
        eid = EndpointId("POST", "/test")
        g1 = self._make_graph("POST /test")
        store.save(g1, "extract")
        g1.add_node(FlowNode(id="n2", label="branch", node_type=NodeType.BRANCH))
        store.save(g1, "extract")  # overwrite
        g2 = store.load(eid, "extract")
        assert g2 is not None
        assert g2.node_count() == 2


# ── DI Container ──────────────────────────────────────────────────────────────

class TestDIContainer:
    def test_register_and_resolve(self):
        from flowlens.core.ports.llm_gateway import ILLMGateway
        cfg = FlowLensConfig(profile=Profile.TEST)
        container = DIContainer(cfg)
        mock_gw = MockLLMGateway()
        container.register(ILLMGateway, mock_gw)
        resolved = container.resolve(ILLMGateway)
        assert resolved is mock_gw

    def test_resolve_missing_raises(self):
        from flowlens.core.ports.llm_gateway import ILLMGateway
        cfg = FlowLensConfig(profile=Profile.TEST)
        container = DIContainer(cfg)
        with pytest.raises(DIContainerError):
            container.resolve(ILLMGateway)

    def test_factory_registered_and_resolved(self):
        from flowlens.core.ports.llm_gateway import ILLMGateway
        cfg = FlowLensConfig(profile=Profile.TEST)
        container = DIContainer(cfg)
        container.register_factory(ILLMGateway, lambda: MockLLMGateway())
        resolved = container.resolve(ILLMGateway)
        assert isinstance(resolved, MockLLMGateway)
        # Second resolve returns same cached instance
        resolved2 = container.resolve(ILLMGateway)
        assert resolved is resolved2

    def test_wire_test_profile(self):
        from flowlens.core.ports.llm_gateway import ILLMGateway
        from flowlens.core.ports.checkpoint import ICheckpointStore
        cfg = FlowLensConfig(profile=Profile.TEST)
        container = DIContainer(cfg)
        container.wire_profile()
        assert container.is_registered(ILLMGateway)
        assert container.is_registered(ICheckpointStore)

    def test_wire_full_profile(self):
        from flowlens.core.ports.llm_gateway import ILLMGateway
        from flowlens.core.ports.checkpoint import ICheckpointStore
        cfg = FlowLensConfig(profile=Profile.FULL)
        container = DIContainer(cfg)
        container.wire_profile()
        assert container.is_registered(ILLMGateway)
        assert container.is_registered(ICheckpointStore)

    def test_validate_returns_missing(self):
        cfg = FlowLensConfig(profile=Profile.FULL)
        container = DIContainer(cfg)
        missing = container.validate()
        # Nothing registered → several missing
        assert len(missing) > 0
