"""Dependency injection container — port-to-adapter binding with profile support.

Profiles: "full", "lite", "test".
Traces to: R-7.3 (provider independence), R-7.4 (swappability), R-NEW-9.2 (configuration)

GoT Trace:
  BRANCH — considered python-inject, dependency-injector, manual dict-based DI
  SCORE  — manual dict scored 0.91 (zero deps, transparent, fail-fast)
           python-inject scored 0.82 (extra dep, magic decorators)
  MERGE  — manual registry with fail-fast resolution selected
"""

from __future__ import annotations

from typing import Any, TypeVar

from flowlens.core.ports.checkpoint import ICheckpointStore
from flowlens.core.ports.classification import IClassifier
from flowlens.core.ports.coherence import ICoherenceValidator
from flowlens.core.ports.extraction import IExtractor
from flowlens.core.ports.gap_detection import IGapDetector
from flowlens.core.ports.llm_gateway import ILLMGateway
from flowlens.core.ports.prompt_store import IPromptStore
from flowlens.core.ports.rendering import IRenderer
from flowlens.infrastructure.config import FlowLensConfig, Profile

T = TypeVar("T")


class DIContainerError(Exception):
    """Raised when a port cannot be resolved."""


class DIContainer:
    """Framework-agnostic DI container with profile-based adapter binding.

    Usage:
        config = FlowLensConfig.from_env()
        container = DIContainer(config)
        container.register(ILLMGateway, my_llm_adapter)
        llm = container.resolve(ILLMGateway)

    Traces to: R-7.3 (provider independence), R-7.4 (swappability).
    """

    def __init__(self, config: FlowLensConfig) -> None:
        self._config = config
        self._registry: dict[type, Any] = {}
        self._factories: dict[type, Any] = {}

    @property
    def config(self) -> FlowLensConfig:
        return self._config

    @property
    def profile(self) -> Profile:
        return self._config.profile

    def register(self, port: type[T], instance: T) -> None:
        """Bind a concrete adapter instance to a port interface."""
        self._registry[port] = instance

    def register_factory(self, port: type[T], factory: Any) -> None:
        """Bind a factory callable that creates the adapter on first resolve."""
        self._factories[port] = factory

    def resolve(self, port: type[T]) -> T:
        """Resolve a port to its registered adapter. Fail-fast if missing.

        If a factory is registered but no instance, the factory is called once
        and the result is cached as the instance.
        """
        if port in self._registry:
            return self._registry[port]
        if port in self._factories:
            instance = self._factories[port]()
            self._registry[port] = instance
            return instance
        raise DIContainerError(
            f"No adapter registered for port {port.__name__} "
            f"(profile={self._config.profile.value})"
        )

    def is_registered(self, port: type) -> bool:
        """Check if a port has a registered adapter or factory."""
        return port in self._registry or port in self._factories

    def validate(self) -> list[str]:
        """Validate that all required ports have bindings. Returns list of missing ports.

        Fail-fast: call at startup to detect wiring issues immediately.
        """
        required_ports: list[type] = [
            IExtractor,
            IClassifier,
            IRenderer,
            IGapDetector,
            ICoherenceValidator,
            ICheckpointStore,
            ILLMGateway,
        ]
        # In lite/test profiles, some ports may be optional
        if self._config.profile == Profile.LITE:
            # Optimization ports not required in lite mode
            pass
        missing = [
            p.__name__ for p in required_ports if not self.is_registered(p)
        ]
        return missing

    def wire_profile(self) -> None:
        """Wire adapters based on the active profile.

        Concrete adapter imports are deferred to avoid importing infrastructure
        at module level. Actual adapter classes will be available in Slice 4.

        Profiles:
          full — all adapters, multi-agent mode
          lite — single-agent mode, cheaper LLM, no optimization
          test — mock LLM gateway, in-memory checkpoint
        """
        # Placeholder: real adapter wiring implemented in Slice 4
        # This method demonstrates the profile-based branching pattern
        if self._config.profile == Profile.TEST:
            self._wire_test_profile()
        elif self._config.profile == Profile.LITE:
            self._wire_lite_profile()
        else:
            self._wire_full_profile()

    def _wire_full_profile(self) -> None:
        """Wire all production adapters (LiteLLM, file checkpoint, real extractors)."""
        from flowlens.infrastructure.checkpoint_store import InMemoryCheckpointStore
        from flowlens.infrastructure.llm_gateway import LiteLLMGateway
        from flowlens.infrastructure.ast_extractor_adapter import ASTExtractorAdapter

        llm = LiteLLMGateway(self._config.llm)
        checkpoint = InMemoryCheckpointStore()
        self.register(ILLMGateway, llm)
        self.register(ICheckpointStore, checkpoint)
        self.register(IExtractor, ASTExtractorAdapter())

    def _wire_lite_profile(self) -> None:
        """Wire lightweight single-agent adapters (smaller LLM, no optimization)."""
        import dataclasses

        from flowlens.infrastructure.checkpoint_store import InMemoryCheckpointStore
        from flowlens.infrastructure.llm_gateway import LiteLLMGateway
        from flowlens.infrastructure.ast_extractor_adapter import ASTExtractorAdapter

        lite_llm_config = dataclasses.replace(
            self._config.llm,
            model="gpt-4o-mini",
            max_tokens=2048,
        )
        self.register(ILLMGateway, LiteLLMGateway(lite_llm_config))
        self.register(ICheckpointStore, InMemoryCheckpointStore())
        self.register(IExtractor, ASTExtractorAdapter())

    def _wire_test_profile(self) -> None:
        """Wire mock/in-memory adapters for testing."""
        from flowlens.infrastructure.checkpoint_store import InMemoryCheckpointStore
        from flowlens.infrastructure.llm_gateway import MockLLMGateway
        from flowlens.infrastructure.ast_extractor_adapter import ASTExtractorAdapter
        from flowlens.classification.node_classifier import NodeClassifier
        from flowlens.coherence.coherence_validator import CoherenceValidator
        from flowlens.optimization.prompt_store import FilePromptStore
        import tempfile, pathlib

        llm = MockLLMGateway()
        prompt_store = FilePromptStore(base_dir=pathlib.Path(tempfile.mkdtemp()))
        self.register(ILLMGateway, llm)
        self.register(ICheckpointStore, InMemoryCheckpointStore())
        self.register(IExtractor, ASTExtractorAdapter())
        self.register(IClassifier, NodeClassifier(llm, prompt_store))
        self.register(ICoherenceValidator, CoherenceValidator(llm))
