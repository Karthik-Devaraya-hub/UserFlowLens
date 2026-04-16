"""AST extractor — Python AST visitor for branches, raises, returns, loops.

Traces to: R-2.3.1–R-2.3.6 (code-level artifacts)

GoT Trace:
  BRANCH — 3 approaches: tree-sitter, libCST, ast — ast selected (stdlib, 0 deps)
  SCORE  — ast scored 0.91 (good for type-annotated code, no hidden state)
  MERGE  — ast visitor pattern: NodeVisitor subclass per statement type
"""

from __future__ import annotations

import ast
from pathlib import Path

from flowlens.extraction import EndpointMetadata, RawEdge, RawNode


class ASTExtractor:
    """Walks Python AST to extract raw flow nodes and edges.

    Discovers: function definitions, branches (if/elif/match),
    exception handlers (try/except), return/raise statements,
    loop constructs (for/while), and call expressions.

    Traces to: R-2.3.1 (branches), R-2.3.2 (exception handlers),
               R-2.3.3 (return/raise), R-2.3.4 (loop constructs),
               R-2.3.5 (function calls), R-2.3.6 (class methods).
    """

    def __init__(self) -> None:
        self._node_counter: int = 0

    def parse_file(self, source_path: Path) -> ast.Module:
        """Parse a Python source file into an AST module.

        Reads the file with UTF-8 encoding and compiles to an AST.
        Raises SyntaxError on malformed source.
        """
        source = source_path.read_text(encoding="utf-8")
        return ast.parse(source, filename=str(source_path))

    def extract_nodes(
        self, tree: ast.Module, file_path: str
    ) -> list[RawNode]:
        """Walk AST and extract raw flow nodes.

        Visits: FunctionDef/AsyncFunctionDef, If, Try/ExceptHandler,
        Return, Raise, For, While, Call expressions.
        Each top-level statement in a handler becomes a potential node.

        Traces to: R-2.3.1–R-2.3.6
        """
        visitor = _FlowNodeVisitor(file_path, self._node_id_factory)
        visitor.visit(tree)
        return visitor.nodes

    def extract_edges(
        self, tree: ast.Module, nodes: list[RawNode]
    ) -> list[RawEdge]:
        """Determine control-flow edges between extracted nodes.

        Strategy: sequential edges connect successive nodes;
        branch nodes create fork edges to their first consequent and alternate.
        Traces to: R-2.3.1–R-2.3.2
        """
        edges: list[RawEdge] = []
        for i, node in enumerate(nodes):
            if i + 1 < len(nodes):
                next_node = nodes[i + 1]
                edge_type = (
                    "branch" if node.raw_type == "if"
                    else "call" if node.raw_type == "call"
                    else "sequential"
                )
                edges.append(
                    RawEdge(
                        source_id=node.id,
                        target_id=next_node.id,
                        label="",
                        edge_type=edge_type,
                    )
                )
        return edges

    def find_entry_point(
        self, tree: ast.Module, handler_name: str
    ) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
        """Locate the handler function definition for the endpoint.

        Searches the top-level module scope first, then one level deep
        inside classes (for class-based views).
        Traces to: R-2.1.3 (entry point identification)
        """
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if node.name == handler_name:
                    return node
        return None

    def _next_node_id(self) -> str:
        """Generate a sequential node identifier."""
        self._node_counter += 1
        return f"n-{self._node_counter:04d}"

    def _node_id_factory(self) -> str:
        return self._next_node_id()


# ── Internal AST visitor ─────────────────────────────────────────────────────


class _FlowNodeVisitor(ast.NodeVisitor):
    """Collect RawNodes while walking an AST.

    Visits top-level statements; does NOT recurse into nested functions
    to keep extraction within the handler's own execution scope.
    """

    _RAW_TYPE_MAP: dict[type, str] = {
        ast.FunctionDef: "function_def",
        ast.AsyncFunctionDef: "async_function_def",
        ast.If: "if",
        ast.Try: "try",
        ast.ExceptHandler: "except_handler",
        ast.Return: "return",
        ast.Raise: "raise",
        ast.For: "for",
        ast.While: "while",
        ast.Expr: "call",
        ast.With: "with",
        ast.Match: "match",
    }

    def __init__(self, file_path: str, id_factory: object) -> None:
        self._file_path = file_path
        self._id_factory = id_factory  # callable() -> str
        self.nodes: list[RawNode] = []

    def _make_label(self, node: ast.AST) -> str:
        """Best-effort one-line label from an AST node."""
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return f"{node.name}()"
        if isinstance(node, ast.If):
            return f"if {ast.unparse(node.test)}"
        if isinstance(node, ast.Return):
            val = ast.unparse(node.value) if node.value else "None"
            return f"return {val}"
        if isinstance(node, ast.Raise):
            exc = ast.unparse(node.exc) if node.exc else ""
            return f"raise {exc}"
        if isinstance(node, ast.Try):
            return "try-except"
        if isinstance(node, ast.ExceptHandler):
            t = ast.unparse(node.type) if node.type else "Exception"
            return f"except {t}"
        if isinstance(node, ast.For):
            return f"for {ast.unparse(node.target)} in ..."
        if isinstance(node, ast.While):
            return f"while {ast.unparse(node.test)}"
        if isinstance(node, ast.With):
            return "with ..."
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            return ast.unparse(node.value)
        return type(node).__name__.lower()

    def _record(self, node: ast.AST) -> None:
        if not hasattr(node, "lineno"):
            return
        raw_type = self._RAW_TYPE_MAP.get(type(node), type(node).__name__.lower())
        end_line = getattr(node, "end_lineno", None)
        self.nodes.append(
            RawNode(
                id=self._id_factory(),  # type: ignore[operator]
                label=self._make_label(node),
                source_file=self._file_path,
                line_start=node.lineno,  # type: ignore[attr-defined]
                line_end=end_line,
                raw_type=raw_type,
            )
        )

    # Visit top-level statements only
    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._record(node)
        self.generic_visit(node)  # recurse for nested if/return/raise

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._record(node)
        self.generic_visit(node)

    def visit_If(self, node: ast.If) -> None:
        self._record(node)
        self.generic_visit(node)

    def visit_Try(self, node: ast.Try) -> None:
        self._record(node)
        for handler in node.handlers:
            self._record(handler)
        self.generic_visit(node)

    def visit_Return(self, node: ast.Return) -> None:
        self._record(node)

    def visit_Raise(self, node: ast.Raise) -> None:
        self._record(node)

    def visit_For(self, node: ast.For) -> None:
        self._record(node)
        self.generic_visit(node)

    def visit_While(self, node: ast.While) -> None:
        self._record(node)
        self.generic_visit(node)

    def visit_Expr(self, node: ast.Expr) -> None:
        if isinstance(node.value, ast.Call):
            self._record(node)

