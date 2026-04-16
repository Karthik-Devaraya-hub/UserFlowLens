"""Unit tests for extraction domain — ASTExtractor, inspectors, ACL, coverage.

All tests are deterministic: no LLM, no file system fixtures beyond tmp_path.
Traces to: R-2.3.1–R-2.5.3
"""

from __future__ import annotations

import ast
import json
import textwrap
from pathlib import Path

import pytest

from flowlens.extraction import (
    CoverageOverlay,
    EndpointMetadata,
    ExtractionResult,
    RawEdge,
    RawNode,
)
from flowlens.extraction.acl import to_flow_graph
from flowlens.extraction.ast_extractor import ASTExtractor
from flowlens.extraction.callgraph_extractor import CallGraphExtractor
from flowlens.extraction.coverage_loader import CoverageLoader
from flowlens.extraction.framework_inspectors.fastapi_inspector import FastAPIInspector
from flowlens.extraction.framework_inspectors.flask_inspector import FlaskInspector


# ── Shared source fixtures ───────────────────────────────────────────────────

_FASTAPI_SOURCE = textwrap.dedent("""\
    from fastapi import FastAPI, Depends, HTTPException

    app = FastAPI()

    def get_db():
        pass

    @app.post("/login")
    async def login(db=Depends(get_db)):
        if not db:
            raise HTTPException(status_code=401)
        return {"token": "abc"}

    @app.exception_handler(404)
    async def not_found_handler(request, exc):
        return {"detail": "not found"}

    @app.middleware("http")
    async def timing_middleware(request, call_next):
        return await call_next(request)
""")

_FLASK_SOURCE = textwrap.dedent("""\
    from flask import Flask, Blueprint

    app = Flask(__name__)
    auth = Blueprint("auth", __name__)

    @app.route("/login", methods=["POST"])
    def login():
        pass

    @app.route("/health")
    def health():
        return "ok"

    @app.errorhandler(404)
    def not_found(e):
        return "not found", 404

    @app.before_request
    def check_auth():
        pass

    app.register_blueprint(auth)
""")

_HANDLER_SOURCE = textwrap.dedent("""\
    def handle_login(username, password):
        if not username:
            raise ValueError("missing username")
        try:
            user = db.get_user(username)
        except DatabaseError as exc:
            raise HTTPException(status_code=500) from exc
        if user.password != password:
            return 401
        return 200
""")


def _write(tmp_path: Path, filename: str, content: str) -> Path:
    f = tmp_path / filename
    f.write_text(content, encoding="utf-8")
    return f


# ── ASTExtractor ─────────────────────────────────────────────────────────────


class TestASTExtractor:
    def test_parse_file_returns_module(self, tmp_path: Path):
        src = _write(tmp_path, "app.py", _HANDLER_SOURCE)
        extractor = ASTExtractor()
        tree = extractor.parse_file(src)
        assert isinstance(tree, ast.Module)

    def test_parse_file_syntax_error(self, tmp_path: Path):
        bad = _write(tmp_path, "bad.py", "def (\n")
        extractor = ASTExtractor()
        with pytest.raises(SyntaxError):
            extractor.parse_file(bad)

    def test_extract_nodes_finds_function_def(self, tmp_path: Path):
        src = _write(tmp_path, "app.py", _HANDLER_SOURCE)
        extractor = ASTExtractor()
        tree = extractor.parse_file(src)
        nodes = extractor.extract_nodes(tree, str(src))
        labels = [n.label for n in nodes]
        assert any("handle_login" in lb for lb in labels)

    def test_extract_nodes_finds_if_branch(self, tmp_path: Path):
        src = _write(tmp_path, "app.py", _HANDLER_SOURCE)
        extractor = ASTExtractor()
        tree = extractor.parse_file(src)
        nodes = extractor.extract_nodes(tree, str(src))
        raw_types = [n.raw_type for n in nodes]
        assert "if" in raw_types

    def test_extract_nodes_finds_return(self, tmp_path: Path):
        src = _write(tmp_path, "app.py", _HANDLER_SOURCE)
        extractor = ASTExtractor()
        tree = extractor.parse_file(src)
        nodes = extractor.extract_nodes(tree, str(src))
        raw_types = [n.raw_type for n in nodes]
        assert "return" in raw_types

    def test_extract_nodes_finds_raise(self, tmp_path: Path):
        src = _write(tmp_path, "app.py", _HANDLER_SOURCE)
        extractor = ASTExtractor()
        tree = extractor.parse_file(src)
        nodes = extractor.extract_nodes(tree, str(src))
        raw_types = [n.raw_type for n in nodes]
        assert "raise" in raw_types

    def test_extract_nodes_finds_try(self, tmp_path: Path):
        src = _write(tmp_path, "app.py", _HANDLER_SOURCE)
        extractor = ASTExtractor()
        tree = extractor.parse_file(src)
        nodes = extractor.extract_nodes(tree, str(src))
        raw_types = [n.raw_type for n in nodes]
        assert "try" in raw_types

    def test_node_ids_are_unique(self, tmp_path: Path):
        src = _write(tmp_path, "app.py", _HANDLER_SOURCE)
        extractor = ASTExtractor()
        tree = extractor.parse_file(src)
        nodes = extractor.extract_nodes(tree, str(src))
        ids = [n.id for n in nodes]
        assert len(ids) == len(set(ids))

    def test_extract_edges_sequential(self, tmp_path: Path):
        src = _write(tmp_path, "app.py", _HANDLER_SOURCE)
        extractor = ASTExtractor()
        tree = extractor.parse_file(src)
        nodes = extractor.extract_nodes(tree, str(src))
        edges = extractor.extract_edges(tree, nodes)
        assert len(edges) == len(nodes) - 1

    def test_find_entry_point_existing(self, tmp_path: Path):
        src = _write(tmp_path, "app.py", _HANDLER_SOURCE)
        extractor = ASTExtractor()
        tree = extractor.parse_file(src)
        func = extractor.find_entry_point(tree, "handle_login")
        assert func is not None
        assert func.name == "handle_login"

    def test_find_entry_point_missing(self, tmp_path: Path):
        src = _write(tmp_path, "app.py", _HANDLER_SOURCE)
        extractor = ASTExtractor()
        tree = extractor.parse_file(src)
        func = extractor.find_entry_point(tree, "nonexistent")
        assert func is None

    def test_next_node_id_sequential(self):
        extractor = ASTExtractor()
        id1 = extractor._next_node_id()
        id2 = extractor._next_node_id()
        assert id1 == "n-0001"
        assert id2 == "n-0002"


# ── FastAPIInspector ──────────────────────────────────────────────────────────


class TestFastAPIInspector:
    def test_discover_routes_finds_post(self, tmp_path: Path):
        src = _write(tmp_path, "app.py", _FASTAPI_SOURCE)
        inspector = FastAPIInspector()
        routes = inspector.discover_routes(src)
        methods = {r.http_method for r in routes}
        assert "POST" in methods

    def test_discover_routes_correct_path(self, tmp_path: Path):
        src = _write(tmp_path, "app.py", _FASTAPI_SOURCE)
        inspector = FastAPIInspector()
        routes = inspector.discover_routes(src)
        paths = {r.route for r in routes}
        assert "/login" in paths

    def test_discover_routes_framework_is_fastapi(self, tmp_path: Path):
        src = _write(tmp_path, "app.py", _FASTAPI_SOURCE)
        inspector = FastAPIInspector()
        routes = inspector.discover_routes(src)
        assert all(r.framework == "fastapi" for r in routes)

    def test_discover_routes_handler_name(self, tmp_path: Path):
        src = _write(tmp_path, "app.py", _FASTAPI_SOURCE)
        inspector = FastAPIInspector()
        routes = inspector.discover_routes(src)
        names = {r.handler_function for r in routes}
        assert "login" in names

    def test_extract_exception_handlers(self, tmp_path: Path):
        src = _write(tmp_path, "app.py", _FASTAPI_SOURCE)
        inspector = FastAPIInspector()
        handlers = inspector.extract_exception_handlers(src)
        assert len(handlers) >= 1
        assert any("not_found_handler" in h.label or "404" in h.label for h in handlers)

    def test_extract_middleware(self, tmp_path: Path):
        src = _write(tmp_path, "app.py", _FASTAPI_SOURCE)
        inspector = FastAPIInspector()
        mw = inspector.extract_middleware(src)
        assert len(mw) >= 1
        assert any("middleware" in m.raw_type for m in mw)

    def test_extract_dependencies_with_depends(self, tmp_path: Path):
        src = _write(tmp_path, "app.py", _FASTAPI_SOURCE)
        inspector = FastAPIInspector()
        deps = inspector.extract_dependencies(src, "login")
        # login has db=Depends(get_db)
        assert len(deps) >= 1
        assert any("get_db" in d.label for d in deps)

    def test_extract_dependencies_no_handler(self, tmp_path: Path):
        src = _write(tmp_path, "app.py", _FASTAPI_SOURCE)
        inspector = FastAPIInspector()
        deps = inspector.extract_dependencies(src, "nonexistent")
        assert deps == []


# ── FlaskInspector ─────────────────────────────────────────────────────────────


class TestFlaskInspector:
    def test_discover_routes_finds_post(self, tmp_path: Path):
        src = _write(tmp_path, "app.py", _FLASK_SOURCE)
        inspector = FlaskInspector()
        routes = inspector.discover_routes(src)
        methods = {r.http_method for r in routes}
        assert "POST" in methods

    def test_discover_routes_default_get(self, tmp_path: Path):
        src = _write(tmp_path, "app.py", _FLASK_SOURCE)
        inspector = FlaskInspector()
        routes = inspector.discover_routes(src)
        # /health has no methods kwarg, defaults to GET
        methods_for_health = [r.http_method for r in routes if r.route == "/health"]
        assert "GET" in methods_for_health

    def test_discover_routes_framework_is_flask(self, tmp_path: Path):
        src = _write(tmp_path, "app.py", _FLASK_SOURCE)
        inspector = FlaskInspector()
        routes = inspector.discover_routes(src)
        assert all(r.framework == "flask" for r in routes)

    def test_extract_error_handlers(self, tmp_path: Path):
        src = _write(tmp_path, "app.py", _FLASK_SOURCE)
        inspector = FlaskInspector()
        handlers = inspector.extract_error_handlers(src)
        assert len(handlers) >= 1
        assert any("404" in h.label for h in handlers)

    def test_extract_before_request_hooks(self, tmp_path: Path):
        src = _write(tmp_path, "app.py", _FLASK_SOURCE)
        inspector = FlaskInspector()
        hooks = inspector.extract_before_request_hooks(src)
        assert len(hooks) >= 1
        assert any("check_auth" in h.label for h in hooks)

    def test_extract_blueprints(self, tmp_path: Path):
        src = _write(tmp_path, "app.py", _FLASK_SOURCE)
        inspector = FlaskInspector()
        bps = inspector.extract_blueprints(src)
        # "auth" blueprint is declared and registered
        assert any("auth" in bp for bp in bps)


# ── CallGraphExtractor ────────────────────────────────────────────────────────


class TestCallGraphExtractor:
    def test_build_call_graph_returns_nodes_and_edges(self, tmp_path: Path):
        src = _write(tmp_path, "app.py", _HANDLER_SOURCE)
        extractor = CallGraphExtractor()
        nodes, edges = extractor.build_call_graph([src])
        assert len(nodes) >= 1
        # handle_login calls db.get_user and others
        assert len(edges) >= 1

    def test_build_call_graph_skips_syntax_errors(self, tmp_path: Path):
        bad = _write(tmp_path, "bad.py", "def (\n")
        extractor = CallGraphExtractor()
        nodes, edges = extractor.build_call_graph([bad])
        assert nodes == []

    def test_resolve_imports(self, tmp_path: Path):
        source = "from pathlib import Path\nimport os\n"
        src = _write(tmp_path, "mod.py", source)
        extractor = CallGraphExtractor()
        imports = extractor.resolve_imports(src)
        assert "Path" in imports
        assert "os" in imports

    def test_merge_with_ast_nodes_deduplication(self):
        extractor = CallGraphExtractor()
        ast_nodes = [RawNode(id="a1", label="foo()", source_file="f.py", line_start=1)]
        call_nodes = [
            RawNode(id="b1", label="foo()", source_file="g.py", line_start=5),
            RawNode(id="b2", label="bar()", source_file="g.py", line_start=10),
        ]
        merged = extractor.merge_with_ast_nodes(call_nodes, ast_nodes)
        labels = [n.label for n in merged]
        assert labels.count("foo()") == 1
        assert "bar()" in labels


# ── CoverageLoader ─────────────────────────────────────────────────────────────


class TestCoverageLoader:
    def _write_coverage(self, tmp_path: Path, data: dict) -> Path:
        p = tmp_path / "coverage.json"
        p.write_text(json.dumps(data), encoding="utf-8")
        return p

    def test_is_available_existing_file(self, tmp_path: Path):
        p = self._write_coverage(tmp_path, {"files": {}})
        loader = CoverageLoader()
        assert loader.is_available(p) is True

    def test_is_available_missing_file(self, tmp_path: Path):
        loader = CoverageLoader()
        assert loader.is_available(tmp_path / "missing.json") is False

    def test_load_basic_coverage(self, tmp_path: Path):
        data = {"files": {"app.py": {"executed_lines": [1, 2, 3], "missing_lines": [4]}}}
        p = self._write_coverage(tmp_path, data)
        loader = CoverageLoader()
        overlay = loader.load(p)
        assert isinstance(overlay, CoverageOverlay)
        assert 1 in overlay.covered_lines["app.py"]
        assert 4 not in overlay.covered_lines["app.py"]

    def test_overlay_on_nodes_all_covered(self, tmp_path: Path):
        overlay = CoverageOverlay(covered_lines={"app.py": {1, 2, 3}})
        loader = CoverageLoader()
        assert loader.overlay_on_nodes(overlay, "app.py", 1, 3) is True

    def test_overlay_on_nodes_partial(self, tmp_path: Path):
        overlay = CoverageOverlay(covered_lines={"app.py": {1, 2}})
        loader = CoverageLoader()
        assert loader.overlay_on_nodes(overlay, "app.py", 1, 3) is False

    def test_overlay_on_nodes_no_file(self, tmp_path: Path):
        overlay = CoverageOverlay(covered_lines={})
        loader = CoverageLoader()
        assert loader.overlay_on_nodes(overlay, "unknown.py", 1, None) is False


# ── ACL (to_flow_graph) ────────────────────────────────────────────────────────


class TestACL:
    def test_to_flow_graph_endpoint(self):
        result = ExtractionResult(
            endpoint_metadata=EndpointMetadata(
                http_method="POST",
                route="/login",
                framework="fastapi",
                handler_function="login",
                file_path="app.py",
            )
        )
        graph = to_flow_graph(result)
        assert graph.endpoint == "POST /login"

    def test_to_flow_graph_no_metadata(self):
        result = ExtractionResult()
        graph = to_flow_graph(result)
        assert graph.endpoint == ""

    def test_to_flow_graph_nodes_all_unknown(self):
        from flowlens.core.model.enums import NodeType
        result = ExtractionResult(
            raw_nodes=[
                RawNode(id="n1", label="foo()", source_file="app.py", line_start=1),
            ]
        )
        graph = to_flow_graph(result)
        assert graph.nodes["n1"].node_type == NodeType.UNKNOWN

    def test_to_flow_graph_edges_created(self):
        result = ExtractionResult(
            raw_nodes=[
                RawNode(id="n1", label="a()", source_file="app.py", line_start=1),
                RawNode(id="n2", label="b()", source_file="app.py", line_start=5),
            ],
            raw_edges=[RawEdge(source_id="n1", target_id="n2", label="call")],
        )
        graph = to_flow_graph(result)
        assert graph.edge_count() == 1
        assert graph.edges[0].source == "n1"

    def test_to_flow_graph_source_ref_set(self):
        result = ExtractionResult(
            raw_nodes=[
                RawNode(id="n1", label="foo()", source_file="app.py", line_start=10, line_end=15),
            ]
        )
        graph = to_flow_graph(result)
        node = graph.nodes["n1"]
        assert node.source_ref is not None
        assert node.source_ref.line_start == 10
