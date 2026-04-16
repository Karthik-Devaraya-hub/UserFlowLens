"""Core ports — abstract interfaces (typing.Protocol) for all domain boundaries.

Every domain service depends on ports defined here, never on concrete implementations.
Infrastructure adapters implement these protocols.

Architecture: Hexagonal / Ports & Adapters
Traces to: R-7.3 (LLM provider independence), R-7.4 (provider swappability)
"""

from flowlens.core.ports.checkpoint import ICheckpointStore
from flowlens.core.ports.classification import IClassifier
from flowlens.core.ports.coherence import CoherenceCheck, CoherenceReport, ICoherenceValidator
from flowlens.core.ports.extraction import IExtractor
from flowlens.core.ports.gap_detection import IGapDetector
from flowlens.core.ports.llm_gateway import ILLMGateway, LLMRequest, LLMResponse
from flowlens.core.ports.prompt_store import IPromptStore
from flowlens.core.ports.rendering import IRenderer

__all__ = [
    "CoherenceCheck",
    "CoherenceReport",
    "ICheckpointStore",
    "IClassifier",
    "ICoherenceValidator",
    "IExtractor",
    "IGapDetector",
    "ILLMGateway",
    "IPromptStore",
    "IRenderer",
    "LLMRequest",
    "LLMResponse",
]
