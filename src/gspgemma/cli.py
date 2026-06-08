from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from gspgemma.compiler.pipeline import compile_evidence
from gspgemma.contracts.fixture_replay import replay_fixtures
from gspgemma.contracts.guards import assert_no_local_schema_shadows
from gspgemma.contracts.hashes import verify_upstream_hashes
from gspgemma.contracts.loader import load_schema_catalog
from gspgemma.contracts.validator import (
    build_schema_registry,
    validate_contracts,
    validate_instance,
)
from gspgemma.ingest.pipeline import build_corpus_index
from gspgemma.paths import FIXTURE_ROOT, HASH_MANIFEST, REPORTS_ROOT, SCHEMA_ROOT
from gspgemma.reports import write_report
from gspgemma.retrieval.pipeline import retrieve_evidence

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
    index = build_corpus_index(corpus_dir)
    report_path = write_report("corpus_index.json", index)
    console.print(
        f"[green]Corpus indexed.[/green] documents={len(index['documents'])} "
        f"chunks={len(index['chunks'])} report={report_path}"
    )


@app.command()
def retrieve(
    query: Annotated[str, typer.Option("--query")],
    top_k: Annotated[int, typer.Option("--top-k", min=1)] = 5,
) -> None:
    bundle = retrieve_evidence(query, top_k=top_k)
    catalog = load_schema_catalog()
    validate_instance(bundle, catalog.schema("evidence.bundle"), build_schema_registry(catalog))
    report_path = write_report("evidence_bundle.json", bundle)
    console.print(
        f"[green]EvidenceBundle written.[/green] "
        f"items={len(bundle['evidence_items'])} report={report_path}"
    )


@app.command()
def compile(query: Annotated[str, typer.Option("--query")]) -> None:
    evidence_path = REPORTS_ROOT / "evidence_bundle.json"
    if not evidence_path.exists():
        retrieve_evidence_bundle = retrieve_evidence(query)
    else:
        retrieve_evidence_bundle = json.loads(evidence_path.read_text(encoding="utf-8"))

    result = compile_evidence(retrieve_evidence_bundle)
    catalog = load_schema_catalog()
    registry = build_schema_registry(catalog)
    schema_names = {
        "candidate_bundle": "candidate.bundle",
        "compilation_bundle": "compilation.bundle",
        "validation_report": "validation.report",
        "uncertainty_map": "uncertainty.map",
    }
    for key, schema_name in schema_names.items():
        validate_instance(result[key], catalog.schema(schema_name), registry)

    write_report("candidate_bundle.json", result["candidate_bundle"])
    write_report("compilation_bundle.json", result["compilation_bundle"])
    write_report("validation_report.json", result["validation_report"])
    write_report("uncertainty_map.json", result["uncertainty_map"])
    console.print(
        f"[green]Compilation reports written.[/green] "
        f"frames={len(result['compilation_bundle']['frames'])}"
    )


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
