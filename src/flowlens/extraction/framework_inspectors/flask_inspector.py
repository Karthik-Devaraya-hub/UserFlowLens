"""Flask inspector — discovers routes, error handlers, and before_request hooks.

Uses AST parsing only (no runtime import of flask) for static-analysis safety.
Traces to: R-2.4.1–R-2.4.4 (framework-level artifacts)

GoT Trace:
  BRANCH — runtime reflection vs AST static scan
  SCORE  — AST 0.90 (portable, no flask install required)
  MERGE  — AST chosen; decorator-name pattern matching
"""

from __future__ import annotations

import ast
from pathlib import Path

from flowlens.extraction import EndpointMetadata, RawNode

_FLASK_HTTP_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"}


class FlaskInspector:
    """Discovers Flask-specific structures: routes, errorhandler, before_request.

    Traces to: R-2.4.1 (route discovery), R-2.4.3 (error handlers),
               R-2.4.4 (Flask support).
    """

    def discover_routes(
        self, source_path: Path
    ) -> list[EndpointMetadata]:
        """Find all Flask route definitions in the source.

        Matches @app.route("/path", methods=[...]) and @app.get/post/etc.
        Traces to: R-2.4.1
        """
        tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=str(source_path))
        routes: list[EndpointMetadata] = []
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for dec in node.decorator_list:
                found = _parse_flask_route_decorator(dec)
                for method, path in found:
                    routes.append(
                        EndpointMetadata(
                            http_method=method,
                            route=path,
                            framework="flask",
                            handler_function=node.name,
                            file_path=str(source_path),
                        )
                    )
        return routes

    def extract_error_handlers(
        self, source_path: Path
    ) -> list[RawNode]:
        """Extract @app.errorhandler decorated functions.

        Matches @app.errorhandler(404) and @bp.errorhandler(HTTPException).
        Traces to: R-2.4.3
        """
        tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=str(source_path))
        nodes: list[RawNode] = []
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for dec in node.decorator_list:
                code = _parse_errorhandler_decorator(dec)
                if code:
                    nodes.append(
                        RawNode(
                            id=f"err-{node.name}",
                            label=f"errorhandler({code}): {node.name}()",
                            source_file=str(source_path),
                            line_start=node.lineno,
                            line_end=getattr(node, "end_lineno", None),
                            raw_type="exception_handler",
                        )
                    )
        return nodes

    def extract_before_request_hooks(
        self, source_path: Path
    ) -> list[RawNode]:
        """Extract @app.before_request hooks as middleware nodes.

        Traces to: R-2.4.4
        """
        tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=str(source_path))
        nodes: list[RawNode] = []
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for dec in node.decorator_list:
                if _is_before_request_decorator(dec):
                    nodes.append(
                        RawNode(
                            id=f"before-{node.name}",
                            label=f"before_request: {node.name}()",
                            source_file=str(source_path),
                            line_start=node.lineno,
                            raw_type="middleware",
                        )
                    )
        return nodes

    def extract_blueprints(
        self, source_path: Path
    ) -> list[str]:
        """Discover registered Flask blueprints.

        Matches bp = Blueprint("name", ...) and app.register_blueprint(bp).
        Traces to: R-2.4.4
        """
        tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=str(source_path))
        blueprints: list[str] = []
        for node in ast.walk(tree):
            # Pattern: some_var = Blueprint("name", ...)
            if isinstance(node, ast.Assign):
                if isinstance(node.value, ast.Call):
                    call = node.value
                    name = _blueprint_name(call)
                    if name:
                        blueprints.append(name)
            # Pattern: app.register_blueprint(bp, url_prefix="/x")
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
                call = node.value
                if (
                    isinstance(call.func, ast.Attribute)
                    and call.func.attr == "register_blueprint"
                    and call.args
                ):
                    blueprints.append(ast.unparse(call.args[0]))
        return list(dict.fromkeys(blueprints))  # deduplicate, preserve order


# ── helpers ──────────────────────────────────────────────────────────────────


def _parse_flask_route_decorator(
    dec: ast.expr,
) -> list[tuple[str, str]]:
    """Return list of (method, path) tuples from a Flask route decorator."""
    if not isinstance(dec, ast.Call):
        return []
    func = dec.func
    # shorthand @app.get / @app.post / etc.
    if isinstance(func, ast.Attribute) and func.attr.upper() in _FLASK_HTTP_METHODS:
        path = _first_str_arg(dec)
        if path:
            return [(func.attr.upper(), path)]
        return []
    # @app.route("/path", methods=["GET", "POST"])
    if isinstance(func, ast.Attribute) and func.attr == "route":
        path = _first_str_arg(dec)
        if not path:
            return []
        methods: list[str] = ["GET"]  # default
        for kw in dec.keywords:
            if kw.arg == "methods" and isinstance(kw.value, ast.List):
                methods = [
                    elt.value.upper()
                    for elt in kw.value.elts
                    if isinstance(elt, ast.Constant)
                ]
        return [(m, path) for m in methods]
    return []


def _first_str_arg(call: ast.Call) -> str | None:
    if call.args and isinstance(call.args[0], ast.Constant):
        return str(call.args[0].value)
    return None


def _parse_errorhandler_decorator(dec: ast.expr) -> str | None:
    if isinstance(dec, ast.Call):
        func = dec.func
        if isinstance(func, ast.Attribute) and func.attr == "errorhandler":
            if dec.args:
                return ast.unparse(dec.args[0])
    return None


def _is_before_request_decorator(dec: ast.expr) -> bool:
    if isinstance(dec, ast.Attribute) and dec.attr == "before_request":
        return True
    if isinstance(dec, ast.Call):
        return _is_before_request_decorator(dec.func)
    return False


def _blueprint_name(call: ast.Call) -> str | None:
    """Return blueprint name string if call is Blueprint("name", ...)."""
    func = call.func
    if isinstance(func, ast.Name) and func.id == "Blueprint":
        if call.args and isinstance(call.args[0], ast.Constant):
            return str(call.args[0].value)
    return None

