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
from gspgemma.evaluation.benchmark import (
    run_benchmark,
    run_benchmark_matrix,
    write_benchmark_matrix_reports,
    write_benchmark_reports,
)
from gspgemma.graph.pipeline import (
    build_graph_index,
    build_graph_task_projection,
    graph_retrieve,
    write_graph_index_reports,
    write_graph_retrieval_report,
)
from gspgemma.ingest.pipeline import build_corpus_index
from gspgemma.models.mock import answer_with_mock
from gspgemma.models.ollama import (
    DEFAULT_OLLAMA_BASE_URL,
    DEFAULT_OLLAMA_MODEL,
    OllamaConnectionError,
    OllamaProvider,
    validate_thinking_mode,
)
from gspgemma.observability import (
    inspect_corpus,
    run_trace,
    write_benchmark_trace_reports,
    write_corpus_inspection_reports,
    write_trace_reports,
)
from gspgemma.paths import (
    FIXTURE_ROOT,
    HASH_MANIFEST,
    SCHEMA_ROOT,
    reports_root,
    set_reports_root_override,
)
from gspgemma.projection.pipeline import build_task_projection
from gspgemma.reports import write_report
from gspgemma.retrieval.pipeline import retrieve_evidence
from gspgemma.retrieval.sqlite_store import build_sqlite_store, retrieve_evidence_sqlite
from gspgemma.ui import serve_ui, write_ui_assets

app = typer.Typer(no_args_is_help=True, help="GSP-Gemma compiler slice CLI.")
console = Console()


@app.callback()
def main(
    reports_dir: Annotated[
        Path | None,
        typer.Option(
            "--reports-dir",
            help="Override report output directory for this CLI invocation.",
        ),
    ] = None,
) -> None:
    set_reports_root_override(reports_dir)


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


def validate_store(store: str) -> None:
    if store not in {"json", "sqlite"}:
        console.print("[red]store must be json or sqlite.[/red]")
        raise typer.Exit(1)


@app.command()
def ingest(
    corpus_dir: Path,
    store: Annotated[str, typer.Option("--store")] = "json",
) -> None:
    validate_store(store)
    index = build_corpus_index(corpus_dir)
    report_path = write_report("corpus_index.json", index)
    sqlite_path = None
    if store == "sqlite":
        sqlite_path = reports_root() / "corpus.sqlite"
        build_sqlite_store(index, sqlite_path)
    console.print(
        f"[green]Corpus indexed.[/green] documents={len(index['documents'])} "
        f"chunks={len(index['chunks'])} report={report_path}"
    )
    if sqlite_path:
        console.print(f"[green]SQLite store written.[/green] db={sqlite_path}")


@app.command()
def retrieve(
    query: Annotated[str, typer.Option("--query")],
    top_k: Annotated[int, typer.Option("--top-k", min=1)] = 5,
    store: Annotated[str, typer.Option("--store")] = "json",
) -> None:
    validate_store(store)
    if store == "sqlite":
        bundle = retrieve_evidence_sqlite(
            query,
            db_path=reports_root() / "corpus.sqlite",
            top_k=top_k,
        )
    else:
        bundle = retrieve_evidence(query, top_k=top_k)
    catalog = load_schema_catalog()
    validate_instance(bundle, catalog.schema("evidence.bundle"), build_schema_registry(catalog))
    report_path = write_report("evidence_bundle.json", bundle)
    console.print(
        f"[green]EvidenceBundle written.[/green] "
        f"items={len(bundle['evidence_items'])} report={report_path}"
    )


@app.command("graph-build")
def graph_build(
    corpus_dir: Path,
    store: Annotated[str, typer.Option("--store")] = "sqlite",
) -> None:
    validate_store(store)
    if store != "sqlite":
        console.print("[red]graph-build currently requires --store sqlite.[/red]")
        raise typer.Exit(1)
    payload = build_graph_index(corpus_dir, db_path=reports_root() / "corpus.sqlite")
    write_graph_index_reports(payload, reports_root())
    console.print(
        f"[green]GSP graph index written.[/green] "
        f"nodes={payload['node_count']} edges={payload['edge_count']} reports={reports_root()}"
    )


@app.command("graph-retrieve")
def graph_retrieve_command(
    query: Annotated[str, typer.Option("--query")],
    token_budget: Annotated[int, typer.Option("--token-budget", min=80)] = 420,
) -> None:
    db_path = reports_root() / "corpus.sqlite"
    if not db_path.exists():
        console.print("[yellow]graph-retrieve requires reports/corpus.sqlite.[/yellow]")
        raise typer.Exit(2)
    report = graph_retrieve(query, db_path=db_path, token_budget=token_budget)
    report_path = write_graph_retrieval_report(report, reports_root())
    console.print(
        f"[green]Graph retrieval written.[/green] "
        f"claims={len(report['claim_nodes'])} paths={len(report['path_cards'])} "
        f"report={report_path}"
    )


@app.command("inspect-corpus")
def inspect_corpus_command(
    corpus_dir: Annotated[
        Path | None,
        typer.Option("--corpus-dir", help="Corpus directory to index before inspection."),
    ] = None,
    store: Annotated[str, typer.Option("--store")] = "json",
) -> None:
    validate_store(store)
    report = inspect_corpus(corpus_dir=corpus_dir, store=store)
    write_corpus_inspection_reports(report)
    console.print(
        f"[green]Corpus inspection written.[/green] "
        f"documents={report['document_count']} chunks={report['chunk_count']} "
        f"reports={reports_root()}"
    )


@app.command()
def compile(query: Annotated[str, typer.Option("--query")]) -> None:
    root = reports_root()
    evidence_path = root / "evidence_bundle.json"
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
    compilation_path = reports_root() / "compilation_bundle.json"
    if not compilation_path.exists():
        console.print("[yellow]project requires reports/compilation_bundle.json.[/yellow]")
        raise typer.Exit(2)
    compilation_bundle = json.loads(compilation_path.read_text(encoding="utf-8"))
    projection = build_task_projection(compilation_bundle, query=query)
    catalog = load_schema_catalog()
    validate_instance(
        projection,
        catalog.schema("task.projection.bundle"),
        build_schema_registry(catalog),
    )
    report_path = write_report("task_projection_bundle.json", projection)
    console.print(
        f"[green]TaskProjectionBundle written.[/green] "
        f"blocks={len(projection['injected_blocks'])} report={report_path}"
    )


@app.command()
def answer(
    mode: Annotated[str, typer.Option("--mode")],
    query: Annotated[str, typer.Option("--query")],
    provider: Annotated[str, typer.Option("--provider")] = "mock",
    model: Annotated[str, typer.Option("--model")] = DEFAULT_OLLAMA_MODEL,
    base_url: Annotated[str, typer.Option("--base-url")] = DEFAULT_OLLAMA_BASE_URL,
    temperature: Annotated[float, typer.Option("--temperature")] = 0.0,
    timeout: Annotated[float, typer.Option("--timeout")] = 120.0,
    think: Annotated[str, typer.Option("--think", help="Thinking mode: off, on, or auto.")] = (
        "off"
    ),
) -> None:
    if provider not in {"mock", "ollama"}:
        console.print("[red]provider must be mock or ollama.[/red]")
        raise typer.Exit(1)
    if mode not in {"raw", "rag", "compiled", "graph-compiled"}:
        console.print("[red]mode must be raw, rag, compiled, or graph-compiled.[/red]")
        raise typer.Exit(1)
    try:
        validate_thinking_mode(think)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc

    evidence_bundle = None
    projection_bundle = None
    root = reports_root()
    evidence_path = root / "evidence_bundle.json"
    projection_path = root / "task_projection_bundle.json"
    graph_retrieval_path = root / "graph_retrieval.json"
    if evidence_path.exists():
        evidence_bundle = json.loads(evidence_path.read_text(encoding="utf-8"))
    if projection_path.exists():
        projection_bundle = json.loads(projection_path.read_text(encoding="utf-8"))

    if mode in {"raw", "rag"} and evidence_bundle is None:
        console.print("[yellow]answer raw/rag requires reports/evidence_bundle.json.[/yellow]")
        raise typer.Exit(2)
    if mode in {"compiled", "graph-compiled"} and projection_bundle is None:
        console.print(
            "[yellow]answer compiled modes require reports/task_projection_bundle.json.[/yellow]"
        )
        raise typer.Exit(2)
    if mode == "graph-compiled":
        if not graph_retrieval_path.exists():
            console.print(
                "[yellow]answer graph-compiled requires reports/graph_retrieval.json.[/yellow]"
            )
            raise typer.Exit(2)
        graph_report = json.loads(graph_retrieval_path.read_text(encoding="utf-8"))
        projection_bundle = build_graph_task_projection(
            query=query,
            graph_retrieval=graph_report,
            base_projection=projection_bundle or {},
            evidence_bundle=evidence_bundle,
        )

    if provider == "ollama":
        from gspgemma.evaluation.benchmark import build_prompt

        if evidence_bundle is None:
            console.print("[yellow]answer ollama requires reports/evidence_bundle.json.[/yellow]")
            raise typer.Exit(2)
        if projection_bundle is None:
            projection_bundle = {"injected_blocks": [], "mandatory_citations": []}
        prompt = build_prompt(
            mode=mode,
            query=query,
            evidence_bundle=evidence_bundle,
            projection_bundle=projection_bundle,
        )
        try:
            report = OllamaProvider(
                model=model,
                base_url=base_url,
                temperature=temperature,
                timeout=timeout,
                think=think,
            ).generate(mode=mode, query=query, prompt=prompt)
            report["prompt"] = report.get("prompt_sent_to_provider", prompt)
        except OllamaConnectionError as exc:
            console.print(f"[yellow]Ollama provider unavailable: {exc}[/yellow]")
            raise typer.Exit(2) from exc
    else:
        report = answer_with_mock(
            mode=mode,
            query=query,
            projection_bundle=projection_bundle,
            evidence_bundle=evidence_bundle,
        )
    report_path = write_report(f"answers_{mode}.json", report)
    console.print(f"[green]Answer written.[/green] mode={mode} report={report_path}")


@app.command()
def trace(
    query: Annotated[str, typer.Option("--query")],
    provider: Annotated[str, typer.Option("--provider")] = "mock",
    model: Annotated[str, typer.Option("--model")] = DEFAULT_OLLAMA_MODEL,
    base_url: Annotated[str, typer.Option("--base-url")] = DEFAULT_OLLAMA_BASE_URL,
    temperature: Annotated[float, typer.Option("--temperature")] = 0.0,
    timeout: Annotated[float, typer.Option("--timeout")] = 120.0,
    think: Annotated[str, typer.Option("--think", help="Thinking mode: off, on, or auto.")] = (
        "off"
    ),
    corpus_dir: Annotated[Path, typer.Option("--corpus-dir")] = Path("examples/corpus"),
    top_k: Annotated[int, typer.Option("--top-k", min=1)] = 5,
    store: Annotated[str, typer.Option("--store")] = "json",
) -> None:
    validate_store(store)
    if provider not in {"mock", "ollama"}:
        console.print("[red]provider must be mock or ollama.[/red]")
        raise typer.Exit(1)
    try:
        validate_thinking_mode(think)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc
    try:
        report = run_trace(
            query=query,
            provider=provider,
            model=model,
            base_url=base_url,
            temperature=temperature,
            timeout=timeout,
            think=think,
            corpus_dir=corpus_dir,
            top_k=top_k,
            store=store,
        )
    except OllamaConnectionError as exc:
        console.print(f"[yellow]Ollama provider unavailable: {exc}[/yellow]")
        raise typer.Exit(2) from exc
    write_trace_reports(report)
    console.print(
        f"[green]Trace reports written.[/green] "
        f"modes={len(report['mode_traces'])} reports={reports_root()}"
    )


@app.command()
def benchmark(
    dataset: Annotated[Path, typer.Option("--dataset")],
    provider: Annotated[str, typer.Option("--provider")] = "mock",
    model: Annotated[str, typer.Option("--model")] = DEFAULT_OLLAMA_MODEL,
    base_url: Annotated[str, typer.Option("--base-url")] = DEFAULT_OLLAMA_BASE_URL,
    temperature: Annotated[float, typer.Option("--temperature")] = 0.0,
    timeout: Annotated[float, typer.Option("--timeout")] = 120.0,
    think: Annotated[str, typer.Option("--think", help="Thinking mode: off, on, or auto.")] = (
        "off"
    ),
    corpus_dir: Annotated[Path, typer.Option("--corpus-dir")] = Path("examples/corpus"),
    store: Annotated[str, typer.Option("--store")] = "json",
) -> None:
    validate_store(store)
    root = reports_root()
    contracts_report = root / "contracts_validation.json"
    fixture_report = root / "fixture_replay.json"
    if not contracts_report.exists() or not fixture_report.exists():
        console.print(
            "[yellow]benchmark is blocked until contract reports exist and pass.[/yellow]"
        )
        raise typer.Exit(2)
    for report_path in [contracts_report, fixture_report]:
        report = json.loads(report_path.read_text(encoding="utf-8"))
        if report.get("status") != "pass":
            console.print(
                f"[yellow]benchmark is blocked by failing report: {report_path}[/yellow]"
            )
            raise typer.Exit(2)
    if provider not in {"mock", "ollama"}:
        console.print("[red]provider must be mock or ollama.[/red]")
        raise typer.Exit(1)
    try:
        validate_thinking_mode(think)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc

    try:
        result = run_benchmark(
            dataset,
            provider=provider,
            model=model,
            base_url=base_url,
            temperature=temperature,
            timeout=timeout,
            think=think,
            corpus_dir=corpus_dir,
            store=store,
        )
    except OllamaConnectionError as exc:
        console.print(f"[yellow]Ollama provider unavailable: {exc}[/yellow]")
        raise typer.Exit(2) from exc
    write_benchmark_reports(result)
    corpus_report = inspect_corpus(corpus_dir=corpus_dir, store=store)
    write_corpus_inspection_reports(corpus_report)
    write_benchmark_trace_reports(result)
    write_ui_assets(root)
    console.print(
        f"[green]Benchmark reports written.[/green] "
        f"rows={len(result['rows'])} reports={root}"
    )


@app.command("benchmark-matrix")
def benchmark_matrix(
    dataset: Annotated[Path, typer.Option("--dataset")],
    provider: Annotated[str, typer.Option("--provider")] = "ollama",
    models: Annotated[
        str,
        typer.Option("--models", help="Comma-separated model names."),
    ] = DEFAULT_OLLAMA_MODEL,
    thinking_modes: Annotated[
        str,
        typer.Option("--thinking-modes", help="Comma-separated thinking modes."),
    ] = "off",
    skip_missing_models: Annotated[
        bool,
        typer.Option("--skip-missing-models", help="Skip models missing from Ollama."),
    ] = False,
    base_url: Annotated[str, typer.Option("--base-url")] = DEFAULT_OLLAMA_BASE_URL,
    temperature: Annotated[float, typer.Option("--temperature")] = 0.0,
    timeout: Annotated[float, typer.Option("--timeout")] = 120.0,
    corpus_dir: Annotated[Path, typer.Option("--corpus-dir")] = Path("examples/corpus"),
    store: Annotated[str, typer.Option("--store")] = "json",
) -> None:
    validate_store(store)
    if provider not in {"mock", "ollama"}:
        console.print("[red]provider must be mock or ollama.[/red]")
        raise typer.Exit(1)
    model_list = [item.strip() for item in models.split(",") if item.strip()]
    think_list = [item.strip() for item in thinking_modes.split(",") if item.strip()]
    try:
        for item in think_list:
            validate_thinking_mode(item)
        result = run_benchmark_matrix(
            dataset,
            provider=provider,
            models=model_list,
            thinking_modes=think_list,
            skip_missing_models=skip_missing_models,
            base_url=base_url,
            temperature=temperature,
            timeout=timeout,
            corpus_dir=corpus_dir,
            store=store,
        )
    except (OllamaConnectionError, RuntimeError, ValueError) as exc:
        console.print(f"[yellow]benchmark matrix unavailable: {exc}[/yellow]")
        raise typer.Exit(2) from exc
    target = reports_root() / "matrix"
    write_benchmark_matrix_reports(result, target)
    console.print(
        f"[green]Benchmark matrix reports written.[/green] "
        f"experiments={len(result['experiments'])} rows={len(result['rows'])} reports={target}"
    )


@app.command()
def ui(
    reports: Annotated[Path, typer.Option("--reports", help="Report directory to explore.")] = (
        Path("reports")
    ),
    host: Annotated[str, typer.Option("--host")] = "127.0.0.1",
    port: Annotated[int, typer.Option("--port", min=1, max=65535)] = 7860,
    build_only: Annotated[
        bool,
        typer.Option("--build-only", help="Write UI assets without starting the local server."),
    ] = False,
) -> None:
    reports_dir = reports.resolve()
    target = write_ui_assets(reports_dir)
    console.print(f"[green]Trace Explorer UI written.[/green] file={target}")
    if build_only:
        return
    console.print(f"[green]Serving Trace Explorer.[/green] http://{host}:{port}/ui/index.html")
    serve_ui(reports_dir, host=host, port=port)
