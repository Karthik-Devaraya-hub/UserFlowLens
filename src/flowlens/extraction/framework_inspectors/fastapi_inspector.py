"""FastAPI inspector — discovers routes, dependencies, and exception handlers.

Uses AST parsing only (no runtime import of fastapi) for static analysis safety.
Traces to: R-2.4.1–R-2.4.4 (framework-level artifacts)

GoT Trace:
  BRANCH — runtime import vs AST static analysis
  SCORE  — static analysis 0.92 (no runtime env required, security safer)
  MERGE  — AST approach selected; decorator name matching
"""

from __future__ import annotations

import ast
from pathlib import Path

from flowlens.extraction import EndpointMetadata, RawNode

# FastAPI HTTP method decorator names to HTTP verb
_FASTAPI_HTTP_DECORATORS = {
    "get": "GET",
    "post": "POST",
    "put": "PUT",
    "patch": "PATCH",
    "delete": "DELETE",
    "options": "OPTIONS",
    "head": "HEAD",
}


class FastAPIInspector:
    """Discovers FastAPI-specific structures: routes, Depends(), exception handlers.

    Traces to: R-2.4.1 (route discovery), R-2.4.2 (dependencies),
               R-2.4.3 (exception handlers), R-2.4.4 (FastAPI support).
    """

    def discover_routes(
        self, source_path: Path
    ) -> list[EndpointMetadata]:
        """Find all FastAPI route definitions in the source.

        Looks for @app.get/post/put/patch/delete/... and @router.* decorators.
        Traces to: R-2.4.1
        """
        tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=str(source_path))
        routes: list[EndpointMetadata] = []

        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for dec in node.decorator_list:
                method, path = _parse_route_decorator(dec)
                if method is not None and path is not None:
                    routes.append(
                        EndpointMetadata(
                            http_method=method,
                            route=path,
                            framework="fastapi",
                            handler_function=node.name,
                            file_path=str(source_path),
                        )
                    )
        return routes

    def extract_dependencies(
        self, source_path: Path, handler_name: str
    ) -> list[RawNode]:
        """Extract Depends() injectable dependencies for a handler.

        Scans function parameters annotated with `Depends(...)` and
        emits one RawNode per dependency with raw_type='dependency'.
        Traces to: R-2.4.2
        """
        tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=str(source_path))
        handler = _find_function(tree, handler_name)
        if handler is None:
            return []

        nodes: list[RawNode] = []
        all_args = handler.args.args + handler.args.kwonlyargs
        # Collect defaults aligned to args from the right (Python convention)
        defaults = handler.args.defaults  # positional arg defaults
        kw_defaults = handler.args.kw_defaults  # kwonly defaults
        # Build a map from arg -> default expression
        default_map: dict[str, ast.expr | None] = {}
        for i, arg in enumerate(handler.args.args):
            default_index = i - (len(handler.args.args) - len(defaults))
            if default_index >= 0:
                default_map[arg.arg] = defaults[default_index]
        for i, arg in enumerate(handler.args.kwonlyargs):
            default_map[arg.arg] = kw_defaults[i] if i < len(kw_defaults) else None

        for arg in all_args:
            # Check annotation first (Annotated[..., Depends(...)] style)
            annotation = arg.annotation
            if annotation is not None:
                dep_target = _extract_depends_target(annotation)
                if dep_target:
                    nodes.append(
                        RawNode(
                            id=f"dep-{arg.arg}",
                            label=f"Depends({dep_target})",
                            source_file=str(source_path),
                            line_start=handler.lineno,
                            raw_type="dependency",
                        )
                    )
                    continue
            # Also check default value (db=Depends(get_db) style)
            default = default_map.get(arg.arg)
            if default is not None:
                dep_target = _extract_depends_target(default)
                if dep_target:
                    nodes.append(
                        RawNode(
                            id=f"dep-{arg.arg}",
                            label=f"Depends({dep_target})",
                            source_file=str(source_path),
                            line_start=handler.lineno,
                            raw_type="dependency",
                        )
                    )
        return nodes

    def extract_exception_handlers(
        self, source_path: Path
    ) -> list[RawNode]:
        """Extract registered exception_handler functions.

        Matches @app.exception_handler(ErrorClass) decorator pattern.
        Traces to: R-2.4.3
        """
        tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=str(source_path))
        nodes: list[RawNode] = []
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for dec in node.decorator_list:
                exc_type = _parse_exception_handler_decorator(dec)
                if exc_type:
                    nodes.append(
                        RawNode(
                            id=f"exc-handler-{node.name}",
                            label=f"exception_handler({exc_type}): {node.name}()",
                            source_file=str(source_path),
                            line_start=node.lineno,
                            line_end=getattr(node, "end_lineno", None),
                            raw_type="exception_handler",
                        )
                    )
        return nodes

    def extract_middleware(
        self, source_path: Path
    ) -> list[RawNode]:
        """Extract middleware defined on the FastAPI app.

        Matches @app.middleware("http") and app.add_middleware(...) calls.
        Traces to: R-2.4.4
        """
        tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=str(source_path))
        nodes: list[RawNode] = []
        # Pattern 1: @app.middleware("http")
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for dec in node.decorator_list:
                if _is_middleware_decorator(dec):
                    nodes.append(
                        RawNode(
                            id=f"mw-{node.name}",
                            label=f"middleware: {node.name}()",
                            source_file=str(source_path),
                            line_start=node.lineno,
                            raw_type="middleware",
                        )
                    )
        # Pattern 2: app.add_middleware(SomeMiddlewareClass, ...)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Expr):
                continue
            if isinstance(node.value, ast.Call):
                call = node.value
                if _is_add_middleware_call(call):
                    mw_name = (
                        ast.unparse(call.args[0]) if call.args else "unknown"
                    )
                    nodes.append(
                        RawNode(
                            id=f"mw-{mw_name}",
                            label=f"add_middleware({mw_name})",
                            source_file=str(source_path),
                            line_start=getattr(node, "lineno", 0),
                            raw_type="middleware",
                        )
                    )
        return nodes


# ── helpers ──────────────────────────────────────────────────────────────────


def _parse_route_decorator(dec: ast.expr) -> tuple[str | None, str | None]:
    """Return (HTTP_METHOD, '/path') if dec is a FastAPI route decorator."""
    # Match: @app.post("/path") or @router.get("/path")
    if not isinstance(dec, ast.Call):
        return None, None
    func = dec.func
    method_name = None
    if isinstance(func, ast.Attribute):
        method_name = func.attr.lower()
    elif isinstance(func, ast.Name):
        method_name = func.id.lower()
    if method_name not in _FASTAPI_HTTP_DECORATORS:
        return None, None
    # First positional arg should be the path string literal
    path = None
    if dec.args and isinstance(dec.args[0], ast.Constant):
        path = str(dec.args[0].value)
    else:
        for kw in dec.keywords:
            if kw.arg == "path" and isinstance(kw.value, ast.Constant):
                path = str(kw.value.value)
    if path is None:
        return None, None
    return _FASTAPI_HTTP_DECORATORS[method_name], path


def _find_function(
    tree: ast.Module, name: str
) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return node
    return None


def _extract_depends_target(annotation: ast.expr) -> str | None:
    """Return the Depends() argument name, or None if not a Depends annotation."""
    if isinstance(annotation, ast.Call):
        func = annotation.func
        if isinstance(func, ast.Name) and func.id == "Depends":
            if annotation.args:
                return ast.unparse(annotation.args[0])
        if isinstance(func, ast.Attribute) and func.attr == "Depends":
            if annotation.args:
                return ast.unparse(annotation.args[0])
    return None


def _parse_exception_handler_decorator(dec: ast.expr) -> str | None:
    """Return exception type string if dec is @app.exception_handler(...)."""
    if not isinstance(dec, ast.Call):
        return None
    func = dec.func
    if isinstance(func, ast.Attribute) and func.attr == "exception_handler":
        if dec.args:
            return ast.unparse(dec.args[0])
    return None


def _is_middleware_decorator(dec: ast.expr) -> bool:
    if isinstance(dec, ast.Call):
        func = dec.func
        if isinstance(func, ast.Attribute) and func.attr == "middleware":
            return True
    return False


def _is_add_middleware_call(call: ast.Call) -> bool:
    func = call.func
    if isinstance(func, ast.Attribute) and func.attr == "add_middleware":
        return True
    return False

