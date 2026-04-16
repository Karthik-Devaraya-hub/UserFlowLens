"""IExtractor — port for source code extraction adapters.

Traces to: R-2.1–R-2.5 (input specification), R-NEW-2.1 (input validation)

GoT Trace:
  BRANCH — considered single fat interface vs 5 fine-grained ports
  SCORE  — single port scored 0.87 (simpler DI), fine-grained scored 0.83
  MERGE  — single port selected; adapters compose internally
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

from flowlens.core.model.value_objects import EndpointId, InputValidationResult
from flowlens.extraction import ExtractionResult


@runtime_checkable
class IExtractor(Protocol):
    """Port for extracting raw flow data from source code.

    Implementations: ASTExtractor, CallGraphExtractor, FastAPIInspector,
    FlaskInspector, CoverageLoader.
    """

    def extract(
        self, source_path: Path, endpoint: EndpointId
    ) -> ExtractionResult:
        """Extract raw flow nodes, edges, and metadata for the endpoint."""
        ...

    def validate_input(self, source_path: Path) -> InputValidationResult:
        """Validate that source files exist, are readable, and are valid Python."""
        ...
