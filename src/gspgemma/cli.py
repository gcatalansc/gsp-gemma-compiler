from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from gspgemma.contracts.fixture_replay import replay_fixtures
from gspgemma.contracts.guards import assert_no_local_schema_shadows
from gspgemma.contracts.hashes import verify_upstream_hashes
from gspgemma.contracts.validator import validate_contracts
from gspgemma.paths import FIXTURE_ROOT, HASH_MANIFEST, REPORTS_ROOT, SCHEMA_ROOT

app = typer.Typer(no_args_is_help=True, help="GSP-Gemma compiler slice CLI.")
console = Console()


def emit_report_result(report: dict[str, object], success_message: str) -> None:
    if report["status"] == "pass":
        console.print(f"[green]{success_message}[/green]")
        return
    console.print(json.dumps(report, indent=2, sort_keys=True))
    raise typer.Exit(1)


@app.command("verify-upstream-hashes")
def verify_upstream_hashes_command(
    manifest: Annotated[Path, typer.Option("--manifest", help="Upstream hash manifest.")] = (
        HASH_MANIFEST
    ),
) -> None:
    report = verify_upstream_hashes(manifest)
    emit_report_result(report, "Upstream hashes verified.")


@app.command("validate-contracts")
def validate_contracts_command(
    schema_root: Annotated[Path, typer.Option("--schema-root", help="Upstream schema root.")] = (
        SCHEMA_ROOT
    ),
) -> None:
    assert_no_local_schema_shadows()
    report = validate_contracts(schema_root)
    emit_report_result(report, "Contracts validated.")


@app.command("fixture-replay")
def fixture_replay_command(
    fixtures: Annotated[
        Path, typer.Option("--fixtures", help="Contract fixtures directory.")
    ] = FIXTURE_ROOT,
    schema_root: Annotated[Path, typer.Option("--schema-root", help="Upstream schema root.")] = (
        SCHEMA_ROOT
    ),
) -> None:
    assert_no_local_schema_shadows()
    report = replay_fixtures(fixtures, schema_root)
    emit_report_result(report, "Fixture replay passed.")


def phase_stub(command_name: str) -> None:
    console.print(
        f"[yellow]{command_name} is intentionally blocked in Phase 0/1. "
        "Run contract gates first; retrieval, compilation, projection, models, and benchmark "
        "are Phase 2+ work.[/yellow]"
    )
    raise typer.Exit(2)


@app.command()
def ingest(corpus_dir: Path) -> None:
    _ = corpus_dir
    phase_stub("ingest")


@app.command()
def retrieve(query: Annotated[str, typer.Option("--query")]) -> None:
    _ = query
    phase_stub("retrieve")


@app.command()
def compile(query: Annotated[str, typer.Option("--query")]) -> None:
    _ = query
    phase_stub("compile")


@app.command()
def project(query: Annotated[str, typer.Option("--query")]) -> None:
    _ = query
    phase_stub("project")


@app.command()
def answer(
    mode: Annotated[str, typer.Option("--mode")],
    query: Annotated[str, typer.Option("--query")],
    provider: Annotated[str, typer.Option("--provider")] = "mock",
) -> None:
    _ = (mode, query, provider)
    phase_stub("answer")


@app.command()
def benchmark(
    dataset: Annotated[Path, typer.Option("--dataset")],
    provider: Annotated[str, typer.Option("--provider")] = "mock",
) -> None:
    _ = (dataset, provider)
    contracts_report = REPORTS_ROOT / "contracts_validation.json"
    fixture_report = REPORTS_ROOT / "fixture_replay.json"
    if not contracts_report.exists() or not fixture_report.exists():
        console.print(
            "[yellow]benchmark is blocked until contract reports exist and pass.[/yellow]"
        )
    phase_stub("benchmark")
