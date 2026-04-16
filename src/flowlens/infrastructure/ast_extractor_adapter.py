"""AST extractor adapter — bridges IExtractor port to the ASTExtractor + inspectors.

Wires together:
  - ASTExtractor (node/edge extraction)
  - FastAPIInspector  (route metadata, Depends)
  - FlaskInspector    (route metadata, errorhandlers)
  - CoverageLoader    (optional overlay)

Traces to: R-2.1–R-2.5, R-NEW-2.1
"""

from __future__ import annotations

import ast
from pathlib import Path

from flowlens.core.model.value_objects import EndpointId, InputValidationResult
from flowlens.extraction import EndpointMetadata, ExtractionResult
from flowlens.extraction.ast_extractor import ASTExtractor
from flowlens.extraction.framework_inspectors.fastapi_inspector import FastAPIInspector
from flowlens.extraction.framework_inspectors.flask_inspector import FlaskInspector


class ASTExtractorAdapter:
    """Concrete IExtractor adapter backed by ASTExtractor + framework inspectors.

    Tries FastAPI inspector first, then Flask; falls back to pure-AST extraction
    if neither finds routes.

    Traces to: R-2.4 (framework-specific metadata).
    """

    def __init__(self) -> None:
        self._ast = ASTExtractor()
        self._fastapi = FastAPIInspector()
        self._flask = FlaskInspector()

    # ------------------------------------------------------------------
    # IExtractor protocol
    # ------------------------------------------------------------------

    def extract(
        self, source_path: Path, endpoint: EndpointId | None = None
    ) -> ExtractionResult:
        """Extract raw nodes, edges, and endpoint metadata from *source_path*.

        If *endpoint* is supplied the metadata is matched; otherwise the first
        discovered route is used.
        """
        tree = self._ast.parse_file(source_path)
        raw_nodes = self._ast.extract_nodes(tree, str(source_path))
        raw_edges = self._ast.extract_edges(tree, raw_nodes)

        # Try to discover framework routes
        endpoint_meta = self._discover_endpoint_meta(
            source_path, endpoint, tree
        )

        return ExtractionResult(
            raw_nodes=raw_nodes,
            raw_edges=raw_edges,
            endpoint_metadata=endpoint_meta,
        )

    def validate_input(self, source_path: Path) -> InputValidationResult:
        """Check file exists and is valid Python."""
        if not source_path.exists():
            return InputValidationResult(
                valid=False,
                errors=(f"File not found: {source_path}",),
            )
        try:
            text = source_path.read_text(encoding="utf-8")
            ast.parse(text)
            return InputValidationResult(valid=True, errors=())
        except SyntaxError as exc:
            return InputValidationResult(
                valid=False,
                errors=(f"SyntaxError: {exc}",),
            )

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------

    def _discover_endpoint_meta(
        self,
        source_path: Path,
        endpoint: EndpointId | None,
        tree: ast.Module,
    ) -> EndpointMetadata | None:
        """Try FastAPI then Flask; return first matching route if endpoint given."""
        routes: list[EndpointMetadata] = []

        try:
            fastapi_routes = self._fastapi.discover_routes(source_path)
            routes.extend(fastapi_routes)
        except Exception:  # noqa: BLE001
            pass

        try:
            flask_routes = self._flask.discover_routes(source_path)
            routes.extend(flask_routes)
        except Exception:  # noqa: BLE001
            pass

        if not routes:
            return None

        if endpoint is not None:
            # Find best match by method + route
            target_method = endpoint.method.upper()
            target_route = endpoint.route
            for r in routes:
                if r.http_method.upper() == target_method and r.route == target_route:
                    return r
            # Fuzzy: match by route only
            for r in routes:
                if r.route == target_route:
                    return r

        # Fall back to first discovered route
        return routes[0]
