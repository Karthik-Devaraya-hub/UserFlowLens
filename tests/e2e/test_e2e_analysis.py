"""End-to-end tests — run the full FlowLens pipeline on fixture apps.

These tests use the TEST profile (MockLLMGateway) so no real LLM is called.
They verify that the pipeline runs without exceptions and produces output.
Traces to: R-NEW-1.1 (library API), R-2.1.1 (FastAPI/Flask source consumption)
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from flowlens.orchestration.pipeline import PipelineState

# Absolute paths to fixtures
FASTAPI_FIXTURE = Path(__file__).parent / "fixtures" / "fastapi_login_app" / "main.py"
FLASK_FIXTURE = Path(__file__).parent / "fixtures" / "flask_login_app" / "main.py"


# ---------------------------------------------------------------------------
# Helper: build a minimal DI container wired for test profile
# ---------------------------------------------------------------------------

def _make_container():
    from flowlens.infrastructure.config import FlowLensConfig, Profile
    from flowlens.infrastructure.di_container import DIContainer

    config = FlowLensConfig(profile=Profile.TEST)
    container = DIContainer(config)
    container.wire_profile()
    return container


# ---------------------------------------------------------------------------
# ASTExtractor direct tests on fixture sources (fast, no pipeline)
# ---------------------------------------------------------------------------

class TestFixtureParsing:
    """Validate that fixture apps have parseable AST and extractable nodes."""

    def test_fastapi_fixture_parseable(self):
        source = FASTAPI_FIXTURE.read_text(encoding="utf-8")
        tree = ast.parse(source)
        assert tree is not None

    def test_flask_fixture_parseable(self):
        source = FLASK_FIXTURE.read_text(encoding="utf-8")
        tree = ast.parse(source)
        assert tree is not None

    def test_fastapi_ast_extractor_finds_nodes(self):
        from flowlens.extraction.ast_extractor import ASTExtractor

        ex = ASTExtractor()
        tree = ex.parse_file(FASTAPI_FIXTURE)
        nodes = ex.extract_nodes(tree, str(FASTAPI_FIXTURE))
        assert len(nodes) > 0

    def test_flask_ast_extractor_finds_nodes(self):
        from flowlens.extraction.ast_extractor import ASTExtractor

        ex = ASTExtractor()
        tree = ex.parse_file(FLASK_FIXTURE)
        nodes = ex.extract_nodes(tree, str(FLASK_FIXTURE))
        assert len(nodes) > 0

    def test_fastapi_inspector_finds_login_route(self):
        from flowlens.extraction.framework_inspectors.fastapi_inspector import FastAPIInspector

        inspector = FastAPIInspector()
        routes = inspector.discover_routes(FASTAPI_FIXTURE)
        paths = [r.route for r in routes]
        assert "/login" in paths

    def test_fastapi_inspector_finds_multiple_routes(self):
        from flowlens.extraction.framework_inspectors.fastapi_inspector import FastAPIInspector

        inspector = FastAPIInspector()
        routes = inspector.discover_routes(FASTAPI_FIXTURE)
        assert len(routes) >= 3  # /login, /logout, /me

    def test_flask_inspector_finds_login_route(self):
        from flowlens.extraction.framework_inspectors.flask_inspector import FlaskInspector

        inspector = FlaskInspector()
        routes = inspector.discover_routes(FLASK_FIXTURE)
        paths = [r.route for r in routes]
        assert "/login" in paths

    def test_flask_inspector_finds_error_handlers(self):
        from flowlens.extraction.framework_inspectors.flask_inspector import FlaskInspector

        inspector = FlaskInspector()
        result = inspector.extract_error_handlers(FLASK_FIXTURE)
        assert len(result) >= 2  # 401, 404, 500


# ---------------------------------------------------------------------------
# Pipeline node-level E2E tests (mock LLM, no real network)
# ---------------------------------------------------------------------------

class TestPipelineExtractPhase:
    """Run only the extract phase of the pipeline on fixture files."""

    def _run_extract(self, fixture_path: Path) -> PipelineState:
        from flowlens.orchestration.pipeline import PipelineState, extract

        container = _make_container()
        # Register a minimal extractor stub that uses ASTExtractor
        from flowlens.core.ports.extraction import IExtractor
        from flowlens.extraction import ExtractionResult, EndpointMetadata
        from flowlens.extraction.ast_extractor import ASTExtractor

        class _DirectExtractor:
            def extract(self, path: Path, endpoint=None) -> ExtractionResult:
                ex = ASTExtractor()
                tree = ex.parse_file(path)
                nodes = ex.extract_nodes(tree, str(path))
                edges = ex.extract_edges(tree, nodes)
                return ExtractionResult(
                    raw_nodes=nodes,
                    raw_edges=edges,
                    endpoint_metadata=EndpointMetadata(
                        http_method="POST",
                        route="/login",
                        framework="fastapi",
                        handler_function="login",
                        file_path=str(path),
                    ),
                )

        container.register(IExtractor, _DirectExtractor())

        state: PipelineState = {
            "source_path": str(fixture_path),
            "endpoint": "POST /login",
            "graph": None,
            "coherence_score": 0.0,
            "gap_iteration": 0,
            "coherence_iteration": 0,
            "error": None,
            "phase": "init",
            "metadata": {},
            "_container": container,
        }
        return extract(state)

    def test_extract_fastapi_produces_graph(self):
        state = self._run_extract(FASTAPI_FIXTURE)
        assert state["graph"] is not None
        assert state["error"] is None

    def test_extract_flask_produces_graph(self):
        state = self._run_extract(FLASK_FIXTURE)
        assert state["graph"] is not None

    def test_extracted_graph_has_nodes(self):
        state = self._run_extract(FASTAPI_FIXTURE)
        graph = state["graph"]
        assert len(graph.nodes) > 0

    def test_extracted_graph_endpoint_set(self):
        state = self._run_extract(FASTAPI_FIXTURE)
        graph = state["graph"]
        assert graph.endpoint == "POST /login"


# ---------------------------------------------------------------------------
# CLI library API E2E tests
# ---------------------------------------------------------------------------

class TestCLIAnalyse:
    """Test the analyse() library function end-to-end."""

    def test_analyse_returns_dict(self, tmp_path):
        from flowlens.cli.main import analyse

        result = analyse(
            source_path=str(FASTAPI_FIXTURE),
            endpoint="POST /login",
            output_dir=str(tmp_path / "out"),
            profile="test",
            verbose=False,
        )
        assert isinstance(result, dict)
        assert "graph" in result
        assert "output_files" in result
        assert "errors" in result

    def test_analyse_creates_output_files(self, tmp_path):
        from flowlens.cli.main import analyse

        out_dir = tmp_path / "out"
        result = analyse(
            source_path=str(FASTAPI_FIXTURE),
            endpoint="POST /login",
            output_dir=str(out_dir),
            profile="test",
        )
        # Even if graph is None (no extractor registered), output_dir exists
        assert out_dir.exists()

    def test_analyse_no_crash_on_missing_source(self, tmp_path):
        from flowlens.cli.main import analyse

        # Non-existent path — should not raise; error captured in state
        result = analyse(
            source_path="/no/such/file.py",
            endpoint="POST /login",
            output_dir=str(tmp_path / "out"),
            profile="test",
        )
        assert isinstance(result, dict)

    def test_list_endpoints_fastapi(self):
        from flowlens.cli.main import list_endpoints

        endpoints = list_endpoints(str(FASTAPI_FIXTURE))
        # Should find POST /login at minimum
        assert any("/login" in ep for ep in endpoints)

    def test_list_endpoints_flask(self):
        from flowlens.cli.main import list_endpoints

        endpoints = list_endpoints(str(FLASK_FIXTURE))
        assert any("/login" in ep for ep in endpoints)

    def test_list_endpoints_returns_method_prefix(self):
        from flowlens.cli.main import list_endpoints

        endpoints = list_endpoints(str(FASTAPI_FIXTURE))
        # All entries should be "METHOD /path"
        for ep in endpoints:
            parts = ep.split(" ")
            assert len(parts) == 2, f"bad format: {ep}"
            assert parts[0].isupper(), f"method not uppercase: {ep}"


# ---------------------------------------------------------------------------
# Full pipeline E2E smoke test
# ---------------------------------------------------------------------------

class TestFullPipelineSmoke:
    """Smoke test the full 8-node pipeline on fixture sources."""

    def _build_initial_state(self, fixture_path: Path) -> PipelineState:
        """Build a PipelineState with a wired test container."""
        from flowlens.infrastructure.config import FlowLensConfig, Profile
        from flowlens.infrastructure.di_container import DIContainer
        from flowlens.core.ports.extraction import IExtractor
        from flowlens.extraction import ExtractionResult, EndpointMetadata
        from flowlens.extraction.ast_extractor import ASTExtractor
        from flowlens.orchestration.pipeline import PipelineState

        config = FlowLensConfig(profile=Profile.TEST)
        container = DIContainer(config)
        container.wire_profile()

        class _ASTDirectExtractor:
            def extract(self, path: Path, endpoint=None) -> ExtractionResult:
                ex = ASTExtractor()
                tree = ex.parse_file(path)
                nodes = ex.extract_nodes(tree, str(path))
                edges = ex.extract_edges(tree, nodes)
                return ExtractionResult(
                    raw_nodes=nodes,
                    raw_edges=edges,
                    endpoint_metadata=EndpointMetadata(
                        http_method="POST",
                        route="/login",
                        framework="fastapi",
                        handler_function="login",
                        file_path=str(path),
                    ),
                )

        container.register(IExtractor, _ASTDirectExtractor())

        state: PipelineState = {
            "source_path": str(fixture_path),
            "endpoint": "POST /login",
            "graph": None,
            "coherence_score": 0.0,
            "gap_iteration": 0,
            "coherence_iteration": 0,
            "error": None,
            "phase": "init",
            "metadata": {},
            "_container": container,
        }
        return state

    def test_full_pipeline_runs_without_exception(self):
        """Run all 8 pipeline nodes; none should raise an exception."""
        from flowlens.orchestration.pipeline import (
            extract, classify, assign_actors, annotate_branches,
            exhaust_conditions, close_gaps, validate_coherence, synthesize,
        )

        state = self._build_initial_state(FASTAPI_FIXTURE)
        for fn in (
            extract, classify, assign_actors, annotate_branches,
            exhaust_conditions, close_gaps, validate_coherence, synthesize,
        ):
            state = fn(state)
        # No unhandled exception — test passes

    def test_full_pipeline_graph_not_none_after_extract(self):
        from flowlens.orchestration.pipeline import extract, classify

        state = self._build_initial_state(FASTAPI_FIXTURE)
        state = extract(state)
        assert state["graph"] is not None
        state = classify(state)
        # Graph should still be there after classify
        assert state["graph"] is not None

    def test_full_pipeline_coherence_score_set(self):
        from flowlens.orchestration.pipeline import (
            extract, classify, assign_actors, annotate_branches,
            exhaust_conditions, close_gaps, validate_coherence,
        )

        state = self._build_initial_state(FASTAPI_FIXTURE)
        for fn in (
            extract, classify, assign_actors, annotate_branches,
            exhaust_conditions, close_gaps, validate_coherence,
        ):
            state = fn(state)
        assert "coherence_score" in state
        assert isinstance(state["coherence_score"], float)

    def test_full_pipeline_flask_fixture(self):
        """Same smoke test for the Flask fixture."""
        from flowlens.orchestration.pipeline import (
            extract, classify, assign_actors, annotate_branches,
            exhaust_conditions, close_gaps, validate_coherence, synthesize,
        )

        state = self._build_initial_state(FLASK_FIXTURE)
        for fn in (
            extract, classify, assign_actors, annotate_branches,
            exhaust_conditions, close_gaps, validate_coherence, synthesize,
        ):
            state = fn(state)

    def test_pipeline_phase_progression(self):
        """Each node should update the phase key."""
        from flowlens.orchestration.pipeline import (
            extract, classify, assign_actors,
        )

        state = self._build_initial_state(FASTAPI_FIXTURE)
        state = extract(state)
        assert state["phase"] == "extract"
        state = classify(state)
        assert state["phase"] == "classify"
        state = assign_actors(state)
        assert state["phase"] == "assign_actors"
