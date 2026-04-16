"""CLI entry point — Typer-based command line interface.

Thin adapter: parses arguments, resolves DI container, invokes pipeline.
Traces to: R-NEW-1.2 (CLI interface)
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional


def analyse(
    source_path: str,
    endpoint: str,
    output_dir: str = "./flowlens_output",
    profile: str = "test",
    coverage_path: Optional[str] = None,
    verbose: bool = False,
) -> dict:
    """Run the FlowLens analysis pipeline on a Python REST API.

    Returns a dict with keys: graph, output_files, errors.
    Traces to: R-NEW-1.1 (library API), R-NEW-1.2 (CLI delegates to library).
    """
    from flowlens.infrastructure.config import FlowLensConfig, Profile
    from flowlens.infrastructure.di_container import DIContainer
    from flowlens.orchestration.pipeline import PipelineState

    # Build config & container
    try:
        profile_enum = Profile(profile)
    except ValueError:
        profile_enum = Profile.TEST
    config = FlowLensConfig(profile=profile_enum)
    container = DIContainer(config)
    container.wire_profile()

    # Initial pipeline state
    initial_state: PipelineState = {
        "source_path": source_path,
        "endpoint": endpoint,
        "graph": None,
        "coherence_score": 0.0,
        "gap_iteration": 0,
        "coherence_iteration": 0,
        "error": None,
        "phase": "init",
        "metadata": {},
        "_container": container,
    }

    # Run pipeline nodes in sequence (LangGraph not required for library use)
    from flowlens.orchestration.pipeline import (
        extract,
        classify,
        assign_actors,
        annotate_branches,
        exhaust_conditions,
        close_gaps,
        validate_coherence,
        synthesize,
    )

    state = initial_state
    for fn in (
        extract,
        classify,
        assign_actors,
        annotate_branches,
        exhaust_conditions,
        close_gaps,
        validate_coherence,
        synthesize,
    ):
        state = fn(state)
        if state.get("error") and verbose:
            print(f"[warn] {state.get('error')}", file=sys.stderr)

    # Write output files
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    output_files: list[str] = []
    graph = state.get("graph")
    if graph is not None:
        from flowlens.rendering.sequence_renderer import SequenceRenderer
        from flowlens.rendering.flowchart_renderer import FlowchartRenderer
        from flowlens.rendering.decision_table_renderer import DecisionTableRenderer
        from flowlens.rendering.report_renderer import ReportRenderer

        for renderer_cls, filename in (
            (SequenceRenderer, "sequence.mmd"),
            (FlowchartRenderer, "flowchart.mmd"),
            (DecisionTableRenderer, "decision_table.md"),
            (ReportRenderer, "report.md"),
        ):
            content = renderer_cls().render(graph)
            file_path = out_path / filename
            file_path.write_text(content, encoding="utf-8")
            output_files.append(str(file_path))

    return {
        "graph": graph,
        "output_files": output_files,
        "errors": [state.get("error")] if state.get("error") else [],
        "coherence_score": state.get("coherence_score", 0.0),
        "phase": state.get("phase", "unknown"),
    }


def list_endpoints(
    source_path: str,
) -> list[str]:
    """Scan source code and list all discovered REST endpoints.

    Traces to: R-2.1.1 (endpoint specification).
    """
    from pathlib import Path as _Path
    from flowlens.extraction.framework_inspectors.fastapi_inspector import FastAPIInspector
    from flowlens.extraction.framework_inspectors.flask_inspector import FlaskInspector

    p = _Path(source_path)
    if not p.is_file():
        return []
    endpoints: list[str] = []
    for inspector_cls in (FastAPIInspector, FlaskInspector):
        try:
            inspector = inspector_cls()
            routes = inspector.discover_routes(p)
            for route in routes:
                endpoints.append(f"{route.http_method.upper()} {route.route}")
        except Exception:  # noqa: BLE001
            pass
    # Deduplicate while preserving order
    seen: set[str] = set()
    unique: list[str] = []
    for ep in endpoints:
        if ep not in seen:
            seen.add(ep)
            unique.append(ep)
    return unique


def main() -> None:
    """CLI entry point — minimal argparse-based runner.

    Full Typer/Rich wiring activates when 'typer' is installed.
    Traces to: R-NEW-1.2 (CLI interface).
    """
    try:
        import typer
        from typing import Annotated
        import typer

        app = typer.Typer(help="FlowLens — AI-powered REST API flow analyser")

        @app.command()
        def _analyse(
            source: Annotated[str, typer.Argument(help="Path to the Python source file or directory")],
            endpoint: Annotated[str, typer.Option("--endpoint", "-e", help="Endpoint to analyse, e.g. 'POST /login'")] = "",
            output_dir: Annotated[str, typer.Option("--output", "-o")] = "./flowlens_output",
            profile: Annotated[str, typer.Option("--profile", "-p")] = "test",
            verbose: Annotated[bool, typer.Option("--verbose", "-v")] = False,
        ) -> None:
            result = analyse(source, endpoint, output_dir, profile, verbose=verbose)
            if result["output_files"]:
                typer.echo(f"Output written to: {output_dir}")
                for f in result["output_files"]:
                    typer.echo(f"  {f}")
            if result["errors"]:
                typer.echo(f"Warnings: {result['errors']}", err=True)

        @app.command("list-endpoints")
        def _list(
            source: Annotated[str, typer.Argument(help="Path to the Python source file")],
        ) -> None:
            for ep in list_endpoints(source):
                typer.echo(ep)

        app()

    except ImportError:
        # Fallback: minimal argparse CLI when typer is not installed
        import argparse

        parser = argparse.ArgumentParser(description="FlowLens — REST API flow analyser")
        subparsers = parser.add_subparsers(dest="command")

        analyse_p = subparsers.add_parser("analyse", help="Analyse an endpoint")
        analyse_p.add_argument("source", help="Path to Python source file")
        analyse_p.add_argument("--endpoint", "-e", default="", help="Endpoint, e.g. 'POST /login'")
        analyse_p.add_argument("--output", "-o", default="./flowlens_output")
        analyse_p.add_argument("--profile", "-p", default="test")
        analyse_p.add_argument("--verbose", "-v", action="store_true")

        list_p = subparsers.add_parser("list-endpoints", help="List endpoints in source")
        list_p.add_argument("source", help="Path to Python source file")

        args = parser.parse_args()
        if args.command == "analyse":
            result = analyse(args.source, args.endpoint, args.output, args.profile, verbose=args.verbose)
            print(f"Done. Files: {result['output_files']}")
        elif args.command == "list-endpoints":
            for ep in list_endpoints(args.source):
                print(ep)
        else:
            parser.print_help()


if __name__ == "__main__":
    main()
