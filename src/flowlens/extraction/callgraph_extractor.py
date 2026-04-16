"""Call graph extractor — AST-based inter-function call graph construction.

Does NOT require pyan3; uses pure stdlib AST for safety and portability.
Traces to: R-2.3.5 (function calls), R-2.1.3 (cross-file tracing)

GoT Trace:
  BRANCH — pyan3 runtime vs AST walk for call detection
  SCORE  — AST 0.88 (no optional dep, deterministic output)
  MERGE  — AST selected; pyan3 optional future upgrade path
"""

from __future__ import annotations

import ast
from pathlib import Path

from flowlens.extraction import RawEdge, RawNode


class CallGraphExtractor:
    """Builds inter-function call edges using static analysis.

    Traces to: R-2.1.3 (multi-file), R-2.3.5 (function call discovery).
    """

    def __init__(self) -> None:
        self._visited_files: list[str] = []

    def build_call_graph(
        self, source_paths: list[Path]
    ) -> tuple[list[RawNode], list[RawEdge]]:
        """Analyse source files and return caller→callee nodes + edges.

        For each file, finds all function definitions and all Call expressions
        inside them. Returns one RawNode per function and one RawEdge per call.
        Traces to: R-2.3.5
        """
        nodes: list[RawNode] = []
        edges: list[RawEdge] = []
        seen_func_ids: set[str] = set()

        for path in source_paths:
            self._visited_files.append(str(path))
            try:
                tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            except SyntaxError:
                continue

            for func_node in ast.walk(tree):
                if not isinstance(func_node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                func_id = f"{path}::{func_node.name}"
                if func_id not in seen_func_ids:
                    nodes.append(
                        RawNode(
                            id=func_id,
                            label=f"{func_node.name}()",
                            source_file=str(path),
                            line_start=func_node.lineno,
                            line_end=getattr(func_node, "end_lineno", None),
                            raw_type="function_def",
                        )
                    )
                    seen_func_ids.add(func_id)

                for call in ast.walk(func_node):
                    if not isinstance(call, ast.Call):
                        continue
                    callee_name = None
                    if isinstance(call.func, ast.Name):
                        callee_name = call.func.id
                    elif isinstance(call.func, ast.Attribute):
                        callee_name = call.func.attr
                    if callee_name:
                        edges.append(
                            RawEdge(
                                source_id=func_id,
                                target_id=callee_name,
                                label=f"calls {callee_name}()",
                                edge_type="call",
                            )
                        )
        return nodes, edges

    def resolve_imports(
        self, source_path: Path
    ) -> dict[str, str]:
        """Map imported names to their defining module paths.

        Returns a dict of {alias_or_name: module_path_string}.
        Traces to: R-2.1.3
        """
        try:
            tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=str(source_path))
        except SyntaxError:
            return {}

        imports: dict[str, str] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    key = alias.asname or alias.name
                    imports[key] = alias.name
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                for alias in node.names:
                    key = alias.asname or alias.name
                    imports[key] = f"{module}.{alias.name}"
        return imports

    def merge_with_ast_nodes(
        self,
        call_nodes: list[RawNode],
        ast_nodes: list[RawNode],
    ) -> list[RawNode]:
        """Deduplicate and merge call-graph nodes with AST-extracted nodes.

        AST nodes (with full source_ref) take precedence; call-graph nodes
        are appended only if their label is not already present.
        Traces to: R-2.3.5
        """
        seen_labels: set[str] = {n.label for n in ast_nodes}
        merged = list(ast_nodes)
        for n in call_nodes:
            if n.label not in seen_labels:
                merged.append(n)
                seen_labels.add(n.label)
        return merged

