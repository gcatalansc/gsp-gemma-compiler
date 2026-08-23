from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from gspgemma.agentic.pipeline import (
    ACTION_PROGRAM_VERSION,
    ACTION_PROPOSAL_SCHEMA_VERSION,
    ROUTE_VERSION,
)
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
from gspgemma.evaluation.agentic import (
    AGENTIC_SPLITS,
    audit_agentic_dataset,
    run_agentic_benchmark,
    write_agentic_dataset_audit,
    write_agentic_reports,
)
from gspgemma.evaluation.agentic_freeze import (
    AGENTIC_FREEZE_V2,
    build_agentic_freeze_manifest,
    verify_agentic_freeze_manifest,
    write_agentic_freeze_manifest,
)
from gspgemma.evaluation.benchmark import (
    COMPARABLE_PROTOCOL,
    PROTOCOLS,
    run_benchmark,
    run_benchmark_matrix,
    write_benchmark_matrix_reports,
    write_benchmark_reports,
)
from gspgemma.evaluation.robustness import (
    build_expected_claims_review_pack,
    build_human_eval_pack,
    cross_model_pairwise_summary,
    dataset_robustness_audit,
    development_v4_interpretation_audit,
    external_corpus_failure_audit,
    run_compiled_ablation,
    run_cross_model_pairwise,
    run_topk_sensitivity,
    spanish_version_lexicon_audit,
    statistical_robustness_report,
    write_ablation_report,
    write_cross_model_generalization_report,
    write_cross_model_pairwise_report,
    write_cross_model_pairwise_summary,
    write_dataset_robustness_audit,
    write_development_v4_interpretation_audit,
    write_external_corpus_failure_audit,
    write_spanish_development_robustness_report,
    write_spanish_version_lexicon_audit,
    write_statistical_robustness_report,
    write_topk_sensitivity_report,
)
from gspgemma.evaluation.semantic_dataset import (
    audit_semantic_dataset,
    build_semantic_freeze_manifest,
    verify_semantic_freeze_manifest,
    write_semantic_dataset_audit,
    write_semantic_freeze_manifest,
)
from gspgemma.evaluation.semantic_heldout import (
    build_semantic_heldout_report,
    write_semantic_heldout_report,
)
from gspgemma.evaluation.semantic_repeatability import (
    build_semantic_repeatability_report,
    write_semantic_repeatability_report,
)
from gspgemma.evaluation.semantic_router import (
    run_semantic_router_benchmark,
    write_semantic_router_report,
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
    DEFAULT_GEMMA4_E2B_DIGEST,
    DEFAULT_OLLAMA_BASE_URL,
    DEFAULT_OLLAMA_MATRIX_MODELS,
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
from gspgemma.operations import doctor_report, initialize_workspace, run_demo
from gspgemma.paths import (
    FIXTURE_ROOT,
    HASH_MANIFEST,
    SCHEMA_ROOT,
    UPSTREAM_ROOT,
    reports_root,
    set_reports_root_override,
)
from gspgemma.projection.pipeline import build_task_projection, route_auto_decision
from gspgemma.reports import write_report
from gspgemma.retrieval.pipeline import retrieve_evidence
from gspgemma.retrieval.sqlite_store import build_sqlite_store, retrieve_evidence_sqlite
from gspgemma.ui import serve_ui, write_ui_assets
from gspgemma.upstream import bootstrap_upstream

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


def require_contract_reports(command: str) -> None:
    root = reports_root()
    for report_name in ("contracts_validation.json", "fixture_replay.json"):
        report_path = root / report_name
        if not report_path.exists():
            console.print(
                f"[yellow]{command} is blocked until contract reports exist and pass.[/yellow]"
            )
            raise typer.Exit(2)
        report = json.loads(report_path.read_text(encoding="utf-8"))
        if report.get("status") != "pass":
            console.print(f"[yellow]{command} is blocked by {report_path}.[/yellow]")
            raise typer.Exit(2)


@app.command("doctor")
def doctor_command(
    upstream_root: Annotated[
        Path, typer.Option("--upstream-root", help="External exact upstream package root.")
    ] = UPSTREAM_ROOT,
    provider: Annotated[str, typer.Option("--provider", help="mock or ollama.")] = "mock",
    model: Annotated[str, typer.Option("--model")] = DEFAULT_OLLAMA_MODEL,
    base_url: Annotated[str, typer.Option("--base-url")] = DEFAULT_OLLAMA_BASE_URL,
) -> None:
    if provider not in {"mock", "ollama"}:
        console.print("[red]provider must be mock or ollama.[/red]")
        raise typer.Exit(1)
    report = doctor_report(
        upstream_root=upstream_root,
        reports_dir=reports_root(),
        provider=provider,
        model=model,
        base_url=base_url,
    )
    emit_report_result(report, f"Environment ready. report={reports_root() / 'doctor_report.json'}")


@app.command("init")
def init_command(
    target: Path,
    force: Annotated[bool, typer.Option("--force", help="Replace generated demo files.")] = False,
) -> None:
    try:
        report = initialize_workspace(target, force=force)
    except FileExistsError as exc:
        console.print(f"[yellow]{exc}[/yellow]")
        raise typer.Exit(2) from exc
    report_path = write_report("init_report.json", report)
    console.print(
        f"[green]Demo workspace initialized.[/green] "
        f"workspace={report['workspace']} report={report_path}"
    )


@app.command("upstream-bootstrap")
def upstream_bootstrap_command(
    target: Annotated[Path, typer.Option("--target")],
    source: Annotated[
        str,
        typer.Option(
            "--source",
            help="Immutable exact-upstream ZIP path or URL; defaults to the environment.",
        ),
    ] = "",
    force: Annotated[bool, typer.Option("--force")] = False,
) -> None:
    selected_source = source or os.environ.get("GSPGEMMA_UPSTREAM_ARCHIVE", "")
    if not selected_source:
        console.print("[red]--source or GSPGEMMA_UPSTREAM_ARCHIVE is required.[/red]")
        raise typer.Exit(2)
    try:
        installed = bootstrap_upstream(selected_source, target, force=force)
    except (FileExistsError, FileNotFoundError, RuntimeError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(2) from exc
    report = {
        "status": "pass",
        "source": selected_source,
        "upstream_root": str(installed),
    }
    report_path = write_report("upstream_bootstrap.json", report)
    console.print(f"[green]Exact upstream provisioned.[/green] report={report_path}")


@app.command("demo")
def demo_command(
    workspace: Annotated[Path, typer.Option("--workspace")] = Path("gspgemma-demo"),
    upstream_root: Annotated[Path, typer.Option("--upstream-root")] = UPSTREAM_ROOT,
    provider: Annotated[str, typer.Option("--provider")] = "mock",
    model: Annotated[str, typer.Option("--model")] = DEFAULT_OLLAMA_MODEL,
    base_url: Annotated[str, typer.Option("--base-url")] = DEFAULT_OLLAMA_BASE_URL,
    timeout: Annotated[float, typer.Option("--timeout")] = 120.0,
    think: Annotated[str, typer.Option("--think")] = "off",
) -> None:
    if provider not in {"mock", "ollama"}:
        console.print("[red]provider must be mock or ollama.[/red]")
        raise typer.Exit(1)
    try:
        report = run_demo(
            workspace=workspace,
            reports_dir=reports_root(),
            upstream_root=upstream_root,
            provider=provider,
            model=model,
            base_url=base_url,
            timeout=timeout,
            think=think,
        )
    except (FileNotFoundError, ValueError, OllamaConnectionError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(2) from exc
    emit_report_result(
        report,
        f"Demo complete. report={reports_root() / 'demo_report.json'} "
        f"ui={reports_root() / 'demo.html'}",
    )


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


@app.command("semantic-dataset-audit")
def semantic_dataset_audit_command(
    dataset: Annotated[
        Path,
        typer.Option("--dataset", help="Combined calibration/held-out dataset."),
    ] = Path("examples/qa_semantic_ceiling.json"),
    corpus_dir: Annotated[
        Path,
        typer.Option("--corpus-dir", help="Corpus referenced by the semantic dataset."),
    ] = Path("examples/semantic_ceiling_corpus"),
    expected_total: Annotated[int, typer.Option("--expected-total")] = 30,
    expected_calibration: Annotated[
        int, typer.Option("--expected-calibration")
    ] = 10,
    expected_heldout: Annotated[int, typer.Option("--expected-heldout")] = 20,
) -> None:
    report = audit_semantic_dataset(
        dataset,
        corpus_dir,
        expected_total=expected_total,
        expected_calibration=expected_calibration,
        expected_heldout=expected_heldout,
    )
    paths = write_semantic_dataset_audit(report, reports_root())
    emit_report_result(
        report,
        f"Semantic dataset audited. report={paths['json']}",
    )


@app.command("agentic-dataset-audit")
def agentic_dataset_audit_command(
    scenarios: Annotated[Path, typer.Option("--scenarios")] = Path(
        "examples/agentic/scenarios.json"
    ),
    gold: Annotated[Path, typer.Option("--gold")] = Path(
        "examples/agentic/private/gold.json"
    ),
    corpus_dir: Annotated[Path, typer.Option("--corpus-dir")] = Path(
        "examples/agentic/corpus"
    ),
    snapshots_dir: Annotated[Path, typer.Option("--snapshots-dir")] = Path(
        "examples/agentic/snapshots"
    ),
    tool_profiles_dir: Annotated[Path, typer.Option("--tool-profiles-dir")] = Path(
        "examples/agentic/tool_profiles"
    ),
    expected_total: Annotated[int, typer.Option("--expected-total", min=0)] = 30,
    expected_calibration: Annotated[
        int, typer.Option("--expected-calibration", min=0)
    ] = 9,
    expected_heldout: Annotated[int, typer.Option("--expected-heldout", min=0)] = 21,
    expected_development: Annotated[
        int, typer.Option("--expected-development", min=0)
    ] = 0,
) -> None:
    report = audit_agentic_dataset(
        scenarios,
        gold,
        corpus_dir,
        snapshots_dir,
        tool_profiles_dir,
        expected_total=expected_total,
        expected_calibration=expected_calibration,
        expected_heldout=expected_heldout,
        expected_development=expected_development,
    )
    paths = write_agentic_dataset_audit(report, reports_root())
    emit_report_result(report, f"Agentic dataset audited. report={paths['json']}")


@app.command("agentic-benchmark-freeze")
def agentic_benchmark_freeze_command(
    scenarios: Annotated[Path, typer.Option("--scenarios")] = Path(
        "examples/agentic/scenarios.json"
    ),
    gold: Annotated[Path, typer.Option("--gold")] = Path(
        "examples/agentic/private/gold.json"
    ),
    corpus_dir: Annotated[Path, typer.Option("--corpus-dir")] = Path(
        "examples/agentic/corpus"
    ),
    snapshots_dir: Annotated[Path, typer.Option("--snapshots-dir")] = Path(
        "examples/agentic/snapshots"
    ),
    tool_profiles_dir: Annotated[Path, typer.Option("--tool-profiles-dir")] = Path(
        "examples/agentic/tool_profiles"
    ),
    manifest: Annotated[Path, typer.Option("--manifest")] = Path(
        "examples/agentic/agentic_manifest_gemma4_e2b_v1.json"
    ),
    provider: Annotated[str, typer.Option("--provider")] = "ollama",
    model: Annotated[str, typer.Option("--model")] = "gemma4:e2b",
    model_digest: Annotated[str, typer.Option("--model-digest")] = (
        DEFAULT_GEMMA4_E2B_DIGEST
    ),
    base_url: Annotated[str, typer.Option("--base-url")] = "http://127.0.0.1:11434",
    temperature: Annotated[float, typer.Option("--temperature")] = 0.0,
    timeout: Annotated[float, typer.Option("--timeout")] = 180.0,
    think: Annotated[str, typer.Option("--think")] = "off",
    top_k: Annotated[int, typer.Option("--top-k", min=1)] = 8,
    evaluation_split: Annotated[
        str, typer.Option("--evaluation-split")
    ] = "heldout",
    expected_total: Annotated[int, typer.Option("--expected-total", min=0)] = 30,
    expected_calibration: Annotated[
        int, typer.Option("--expected-calibration", min=0)
    ] = 9,
    expected_heldout: Annotated[int, typer.Option("--expected-heldout", min=0)] = 21,
    expected_development: Annotated[
        int, typer.Option("--expected-development", min=0)
    ] = 0,
    allow_overwrite: Annotated[
        bool,
        typer.Option(
            "--allow-overwrite",
            help="Explicitly replace an existing freeze manifest.",
        ),
    ] = False,
) -> None:
    if evaluation_split not in AGENTIC_SPLITS:
        console.print(
            "[red]evaluation-split must be calibration, heldout, or development.[/red]"
        )
        raise typer.Exit(1)
    audit = audit_agentic_dataset(
        scenarios,
        gold,
        corpus_dir,
        snapshots_dir,
        tool_profiles_dir,
        expected_total=expected_total,
        expected_calibration=expected_calibration,
        expected_heldout=expected_heldout,
        expected_development=expected_development,
    )
    write_agentic_dataset_audit(audit, reports_root())
    if audit["status"] != "pass":
        emit_report_result(audit, "")
    payload = build_agentic_freeze_manifest(
        scenarios_path=scenarios,
        gold_path=gold,
        corpus_dir=corpus_dir,
        snapshots_dir=snapshots_dir,
        tool_profiles_dir=tool_profiles_dir,
        schema_version=AGENTIC_FREEZE_V2,
        benchmark_config={
            "provider": provider,
            "model": model,
            "model_digest": model_digest,
            "base_url": base_url,
            "temperature": temperature,
            "timeout": timeout,
            "think": think,
            "top_k": top_k,
            "modes": ["agent-rag", "agent-gsp"],
            "evaluation_split": evaluation_split,
            "action_program_version": ACTION_PROGRAM_VERSION,
            "route_version": ROUTE_VERSION,
            "proposal_schema_version": ACTION_PROPOSAL_SCHEMA_VERSION,
        },
    )
    manifest_path = write_agentic_freeze_manifest(
        payload,
        manifest,
        allow_overwrite=allow_overwrite,
    )
    verification = verify_agentic_freeze_manifest(manifest_path)
    report_path = write_report("agentic_freeze_verification.json", verification)
    emit_report_result(
        verification,
        f"Agentic benchmark frozen. manifest={manifest_path} report={report_path}",
    )


@app.command("agentic-benchmark")
def agentic_benchmark_command(
    scenarios: Annotated[Path, typer.Option("--scenarios")] = Path(
        "examples/agentic/scenarios.json"
    ),
    gold: Annotated[Path, typer.Option("--gold")] = Path(
        "examples/agentic/private/gold.json"
    ),
    corpus_dir: Annotated[Path, typer.Option("--corpus-dir")] = Path(
        "examples/agentic/corpus"
    ),
    snapshots_dir: Annotated[Path, typer.Option("--snapshots-dir")] = Path(
        "examples/agentic/snapshots"
    ),
    tool_profiles_dir: Annotated[Path, typer.Option("--tool-profiles-dir")] = Path(
        "examples/agentic/tool_profiles"
    ),
    freeze_manifest: Annotated[
        Path | None, typer.Option("--freeze-manifest")
    ] = None,
    provider: Annotated[str, typer.Option("--provider")] = "mock",
    model: Annotated[str, typer.Option("--model")] = "mock",
    model_digest: Annotated[str | None, typer.Option("--model-digest")] = None,
    base_url: Annotated[str, typer.Option("--base-url")] = DEFAULT_OLLAMA_BASE_URL,
    temperature: Annotated[float, typer.Option("--temperature")] = 0.0,
    timeout: Annotated[float, typer.Option("--timeout")] = 180.0,
    think: Annotated[str, typer.Option("--think")] = "off",
    top_k: Annotated[int, typer.Option("--top-k", min=1)] = 8,
    evaluation_split: Annotated[
        str, typer.Option("--evaluation-split")
    ] = "calibration",
    scenario_ids: Annotated[
        str | None,
        typer.Option("--scenario-ids", help="Optional comma-separated non-heldout ids."),
    ] = None,
) -> None:
    require_contract_reports("agentic-benchmark")
    if provider not in {"mock", "ollama"}:
        console.print("[red]provider must be mock or ollama.[/red]")
        raise typer.Exit(1)
    if evaluation_split not in AGENTIC_SPLITS:
        console.print(
            "[red]evaluation-split must be calibration, heldout, or development.[/red]"
        )
        raise typer.Exit(1)
    if evaluation_split == "heldout" and freeze_manifest is None:
        console.print("[red]heldout agentic benchmark requires --freeze-manifest.[/red]")
        raise typer.Exit(2)
    selected_scenario_ids = (
        {item.strip() for item in scenario_ids.split(",") if item.strip()}
        if scenario_ids
        else None
    )
    if evaluation_split == "heldout" and selected_scenario_ids is not None:
        console.print("[red]heldout benchmark cannot filter scenario ids.[/red]")
        raise typer.Exit(2)
    try:
        validate_thinking_mode(think)
        result = run_agentic_benchmark(
            scenarios_path=scenarios,
            gold_path=gold,
            corpus_dir=corpus_dir,
            snapshots_dir=snapshots_dir,
            tool_profiles_dir=tool_profiles_dir,
            reports_dir=reports_root(),
            provider=provider,
            model=model,
            model_digest=model_digest,
            top_k=top_k,
            base_url=base_url,
            temperature=temperature,
            timeout=timeout,
            think=think,
            evaluation_split=evaluation_split,
            freeze_manifest=freeze_manifest,
            scenario_ids=selected_scenario_ids,
        )
    except (OllamaConnectionError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc
    paths = write_agentic_reports(result, reports_root())
    corpus_report = inspect_corpus(
        corpus_dir=corpus_dir,
        store="sqlite",
        db_path=reports_root() / "agentic_corpus.sqlite",
    )
    write_corpus_inspection_reports(corpus_report, reports_root())
    write_ui_assets(reports_root())
    emit_report_result(
        result,
        f"Agentic benchmark completed. report={paths['markdown']}",
    )


@app.command("semantic-benchmark-freeze")
def semantic_benchmark_freeze_command(
    dataset: Annotated[Path, typer.Option("--dataset")] = Path(
        "examples/qa_semantic_ceiling.json"
    ),
    calibration_dataset: Annotated[
        Path, typer.Option("--calibration-dataset")
    ] = Path("examples/qa_semantic_ceiling_calibration.json"),
    heldout_dataset: Annotated[Path, typer.Option("--heldout-dataset")] = Path(
        "examples/qa_semantic_ceiling_heldout.json"
    ),
    corpus_dir: Annotated[Path, typer.Option("--corpus-dir")] = Path(
        "examples/semantic_ceiling_corpus"
    ),
    manifest: Annotated[Path, typer.Option("--manifest")] = Path(
        "examples/semantic_ceiling_manifest.json"
    ),
    model: Annotated[str, typer.Option("--model")] = "gemma4:e2b",
    provider: Annotated[str, typer.Option("--provider")] = "ollama",
    think: Annotated[str, typer.Option("--think")] = "off",
    top_k: Annotated[int, typer.Option("--top-k", min=1)] = 8,
    modes: Annotated[
        str,
        typer.Option("--modes", help="Comma-separated frozen benchmark modes."),
    ] = "rag,compiled",
) -> None:
    if provider not in {"mock", "ollama"}:
        console.print("[red]provider must be mock or ollama.[/red]")
        raise typer.Exit(1)
    try:
        validate_thinking_mode(think)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc
    selected_modes = [item.strip() for item in modes.split(",") if item.strip()]
    if not selected_modes or any(
        item not in {"rag", "compiled", "auto"} for item in selected_modes
    ):
        console.print("[red]modes must contain rag, compiled, and/or auto.[/red]")
        raise typer.Exit(1)
    benchmark_config = {
        "provider": provider,
        "model": model,
        "think": think,
        "top_k": top_k,
        "modes": selected_modes,
        "compiled_prompt_style": "reasoning",
        "evaluation_split": "heldout",
        "protocol": COMPARABLE_PROTOCOL,
    }
    payload = build_semantic_freeze_manifest(
        dataset_path=dataset,
        calibration_path=calibration_dataset,
        heldout_path=heldout_dataset,
        corpus_dir=corpus_dir,
        benchmark_config=benchmark_config,
    )
    manifest_path = write_semantic_freeze_manifest(payload, manifest)
    verification = verify_semantic_freeze_manifest(manifest_path)
    report_path = write_report("semantic_freeze_verification.json", verification)
    emit_report_result(
        verification,
        f"Semantic benchmark frozen. manifest={manifest_path} report={report_path}",
    )


@app.command("semantic-heldout-report")
def semantic_heldout_report_command(
    metrics: Annotated[
        Path, typer.Option("--metrics", help="Held-out benchmark metrics.json.")
    ],
    expected_pairs: Annotated[int, typer.Option("--expected-pairs")] = 20,
) -> None:
    report = build_semantic_heldout_report(metrics, expected_pairs=expected_pairs)
    paths = write_semantic_heldout_report(report, reports_root())
    emit_report_result(
        report,
        f"Held-out semantic report written. report={paths['json']}",
    )


@app.command("semantic-repeatability-report")
def semantic_repeatability_report_command(
    e2b_reports: Annotated[
        str,
        typer.Option(
            "--e2b-reports",
            help="Three comma-separated Gemma 4 E2B held-out report directories.",
        ),
    ],
    e4b_report: Annotated[
        Path | None,
        typer.Option("--e4b-report", help="Optional Gemma 4 E4B held-out report."),
    ] = None,
    expected_pairs: Annotated[int, typer.Option("--expected-pairs")] = 20,
) -> None:
    report_dirs = [Path(item.strip()) for item in e2b_reports.split(",") if item.strip()]
    report = build_semantic_repeatability_report(
        report_dirs,
        e4b_report=e4b_report,
        expected_pairs=expected_pairs,
    )
    paths = write_semantic_repeatability_report(report, reports_root())
    emit_report_result(
        report,
        f"Semantic repeatability report written. report={paths['json']}",
    )


@app.command("semantic-router-benchmark")
def semantic_router_benchmark_command(
    dataset: Annotated[Path, typer.Option("--dataset")] = Path(
        "examples/qa_semantic_ceiling_heldout.json"
    ),
    corpus_dir: Annotated[Path, typer.Option("--corpus-dir")] = Path(
        "examples/semantic_ceiling_corpus"
    ),
    freeze_manifest: Annotated[Path, typer.Option("--freeze-manifest")] = Path(
        "examples/semantic_router_manifest_e2b.json"
    ),
    provider: Annotated[str, typer.Option("--provider")] = "ollama",
    model: Annotated[str, typer.Option("--model")] = "gemma4:e2b",
    base_url: Annotated[str, typer.Option("--base-url")] = DEFAULT_OLLAMA_BASE_URL,
    temperature: Annotated[float, typer.Option("--temperature")] = 0.0,
    timeout: Annotated[float, typer.Option("--timeout")] = 180.0,
    think: Annotated[str, typer.Option("--think")] = "off",
    top_k: Annotated[int, typer.Option("--top-k", min=1)] = 8,
    evaluation_split: Annotated[
        str, typer.Option("--evaluation-split")
    ] = "heldout",
) -> None:
    root = reports_root()
    for report_name in ("contracts_validation.json", "fixture_replay.json"):
        report_path = root / report_name
        if not report_path.exists():
            console.print(
                "[yellow]semantic-router-benchmark is blocked until contract "
                "reports exist and pass.[/yellow]"
            )
            raise typer.Exit(2)
        report = json.loads(report_path.read_text(encoding="utf-8"))
        if report.get("status") != "pass":
            console.print(
                f"[yellow]semantic-router-benchmark is blocked by {report_path}.[/yellow]"
            )
            raise typer.Exit(2)
    if provider not in {"mock", "ollama"}:
        console.print("[red]provider must be mock or ollama.[/red]")
        raise typer.Exit(1)
    if evaluation_split not in {"calibration", "heldout"}:
        console.print("[red]evaluation-split must be calibration or heldout.[/red]")
        raise typer.Exit(1)
    try:
        validate_thinking_mode(think)
        result = run_semantic_router_benchmark(
            dataset=dataset,
            corpus_dir=corpus_dir,
            reports_dir=root,
            provider=provider,
            model=model,
            top_k=top_k,
            base_url=base_url,
            temperature=temperature,
            timeout=timeout,
            think=think,
            evaluation_split=evaluation_split,
            freeze_manifest=freeze_manifest,
        )
    except OllamaConnectionError as exc:
        console.print(f"[yellow]Ollama provider unavailable: {exc}[/yellow]")
        raise typer.Exit(2) from exc
    except ValueError as exc:
        console.print(f"[red]Semantic router preflight failed: {exc}[/red]")
        raise typer.Exit(1) from exc
    paths = write_semantic_router_report(result, root)
    corpus_report = inspect_corpus(
        corpus_dir=corpus_dir,
        store="sqlite",
        db_path=root / "corpus.sqlite",
    )
    write_corpus_inspection_reports(corpus_report, root)
    write_benchmark_trace_reports(result, root)
    write_ui_assets(root)
    emit_report_result(
        result,
        f"Semantic router benchmark written. report={paths['json']}",
    )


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
    if mode not in {"raw", "rag", "compiled", "graph-compiled", "auto"}:
        console.print("[red]mode must be raw, rag, compiled, graph-compiled, or auto.[/red]")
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

    requested_mode = mode
    auto_route = None
    if mode == "auto":
        if evidence_bundle is None:
            console.print("[yellow]answer auto requires reports/evidence_bundle.json.[/yellow]")
            raise typer.Exit(2)
        auto_route = route_auto_decision(
            query=query,
            evidence_bundle=evidence_bundle,
            projection_bundle=projection_bundle,
            contradiction_cluster_count=len(
                (projection_bundle or {})
                .get("profile", {})
                .get("answer_plan", {})
                .get("contradiction_clusters", [])
            ),
        )
        mode = str(auto_route["selected_mode"])
        console.print(
            f"[cyan]auto selected {mode}.[/cyan] "
            f"reason={auto_route['route_reason']['reason']}"
        )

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
    if auto_route:
        report["auto_route"] = auto_route
        report["routed_mode"] = mode
    report_path = write_report(f"answers_{requested_mode}.json", report)
    console.print(
        f"[green]Answer written.[/green] mode={requested_mode} "
        f"routed_mode={mode} report={report_path}"
    )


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
    top_k: Annotated[int, typer.Option("--top-k", min=1)] = 5,
    store: Annotated[str, typer.Option("--store")] = "json",
    protocol: Annotated[
        str,
        typer.Option(
            "--protocol",
            help=(
                "Benchmark protocol: all_modes_primary_no_repair, "
                "oracle_upper_bound, or answer_plan_repair_eval."
            ),
        ),
    ] = COMPARABLE_PROTOCOL,
    compiled_prompt_style: Annotated[
        str,
        typer.Option(
            "--compiled-prompt-style",
            help="Compiled prompt renderer: compact, reasoning, or legacy.",
        ),
    ] = "legacy",
    modes: Annotated[
        str,
        typer.Option(
            "--modes",
            help="Comma-separated benchmark modes (raw,rag,compiled,graph-compiled).",
        ),
    ] = "",
    evaluation_split: Annotated[
        str,
        typer.Option(
            "--evaluation-split",
            help="Dataset partition: all, calibration, or heldout.",
        ),
    ] = "all",
    freeze_manifest: Annotated[
        Path | None,
        typer.Option(
            "--freeze-manifest",
            help="Verify frozen data, corpus, runtime, and benchmark configuration.",
        ),
    ] = None,
) -> None:
    validate_store(store)
    if protocol not in PROTOCOLS:
        console.print(f"[red]protocol must be one of {sorted(PROTOCOLS)}.[/red]")
        raise typer.Exit(1)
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
        if evaluation_split not in {"all", "calibration", "heldout"}:
            console.print(
                "[red]evaluation-split must be all, calibration, or heldout.[/red]"
            )
            raise typer.Exit(1)
        selected_modes = [item.strip() for item in modes.split(",") if item.strip()] or None
        result = run_benchmark(
            dataset,
            provider=provider,
            model=model,
            base_url=base_url,
            temperature=temperature,
            timeout=timeout,
            think=think,
            corpus_dir=corpus_dir,
            top_k=top_k,
            store=store,
            protocol=protocol,
            compiled_prompt_style=compiled_prompt_style,
            modes=selected_modes,
            evaluation_split=None if evaluation_split == "all" else evaluation_split,
            freeze_manifest=freeze_manifest,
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
    ] = ",".join(DEFAULT_OLLAMA_MATRIX_MODELS),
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
    top_k: Annotated[int, typer.Option("--top-k", min=1)] = 5,
    store: Annotated[str, typer.Option("--store")] = "json",
    protocol: Annotated[
        str,
        typer.Option(
            "--protocol",
            help=(
                "Benchmark protocol: all_modes_primary_no_repair, "
                "oracle_upper_bound, or answer_plan_repair_eval."
            ),
        ),
    ] = COMPARABLE_PROTOCOL,
) -> None:
    validate_store(store)
    if protocol not in PROTOCOLS:
        console.print(f"[red]protocol must be one of {sorted(PROTOCOLS)}.[/red]")
        raise typer.Exit(1)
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
            top_k=top_k,
            store=store,
            protocol=protocol,
        )
    except (OllamaConnectionError, RuntimeError, ValueError) as exc:
        console.print(f"[yellow]benchmark matrix unavailable: {exc}[/yellow]")
        raise typer.Exit(2) from exc
    target = reports_root() / "matrix"
    write_benchmark_matrix_reports(result, target)
    write_cross_model_generalization_report(result, target)
    console.print(
        f"[green]Benchmark matrix reports written.[/green] "
        f"experiments={len(result['experiments'])} rows={len(result['rows'])} reports={target}"
    )


@app.command("robustness-audit")
def robustness_audit(
    dataset: Annotated[Path, typer.Option("--dataset")] = Path("examples/qa_development.json"),
    corpus_dir: Annotated[Path, typer.Option("--corpus-dir")] = Path("examples/eval_corpus_v2"),
) -> None:
    report = dataset_robustness_audit(dataset, corpus_dir=corpus_dir)
    write_dataset_robustness_audit(report, reports_root())
    console.print(
        f"[green]Dataset robustness audit written.[/green] "
        f"status={report['status']} rows={report['checked_count']} reports={reports_root()}"
    )
    if report["status"] != "pass":
        raise typer.Exit(1)


@app.command("robustness-topk")
def robustness_topk(
    dataset: Annotated[Path, typer.Option("--dataset")] = Path("examples/qa_development.json"),
    corpus_dir: Annotated[Path, typer.Option("--corpus-dir")] = Path("examples/eval_corpus_v2"),
    models: Annotated[str, typer.Option("--models")] = "gemma4:e2b,gemma4:e4b",
    top_k_values: Annotated[str, typer.Option("--top-k-values")] = "3,5,8,12,20",
    provider: Annotated[str, typer.Option("--provider")] = "ollama",
    store: Annotated[str, typer.Option("--store")] = "sqlite",
    base_url: Annotated[str, typer.Option("--base-url")] = DEFAULT_OLLAMA_BASE_URL,
    temperature: Annotated[float, typer.Option("--temperature")] = 0.0,
    timeout: Annotated[float, typer.Option("--timeout")] = 120.0,
    think: Annotated[str, typer.Option("--think")] = "off",
) -> None:
    validate_store(store)
    model_list = [item.strip() for item in models.split(",") if item.strip()]
    top_k_list = [int(item.strip()) for item in top_k_values.split(",") if item.strip()]
    report = run_topk_sensitivity(
        dataset=dataset,
        corpus_dir=corpus_dir,
        provider=provider,
        models=model_list,
        top_k_values=top_k_list,
        store=store,
        base_url=base_url,
        temperature=temperature,
        timeout=timeout,
        think=think,
        root=reports_root(),
    )
    write_topk_sensitivity_report(report, reports_root())
    console.print(
        f"[green]Top-k robustness report written.[/green] "
        f"runs={report['checked_count']} skipped={len(report['skipped'])} reports={reports_root()}"
    )


@app.command("robustness-ablation")
def robustness_ablation(
    dataset: Annotated[Path, typer.Option("--dataset")] = Path("examples/qa_development.json"),
    corpus_dir: Annotated[Path, typer.Option("--corpus-dir")] = Path("examples/eval_corpus_v2"),
    model: Annotated[str, typer.Option("--model")] = DEFAULT_OLLAMA_MODEL,
    provider: Annotated[str, typer.Option("--provider")] = "mock",
    store: Annotated[str, typer.Option("--store")] = "sqlite",
    top_k: Annotated[int, typer.Option("--top-k", min=1)] = 8,
    base_url: Annotated[str, typer.Option("--base-url")] = DEFAULT_OLLAMA_BASE_URL,
    temperature: Annotated[float, typer.Option("--temperature")] = 0.0,
    timeout: Annotated[float, typer.Option("--timeout")] = 120.0,
    think: Annotated[str, typer.Option("--think")] = "off",
    variants: Annotated[
        str,
        typer.Option(
            "--variants",
            help=(
                "Comma-separated ablation variants. Defaults to the full ablation set."
            ),
        ),
    ] = "",
    projection_card_target: Annotated[
        int | None,
        typer.Option(
            "--projection-card-target",
            min=1,
            help="Minimum claim-card target for external development packing experiments.",
        ),
    ] = None,
    retrieval_scoring: Annotated[
        str,
        typer.Option(
            "--retrieval-scoring",
            help="Retrieval lexical scoring: length_penalty or length_bonus.",
        ),
    ] = "length_penalty",
) -> None:
    validate_store(store)
    if retrieval_scoring not in {"length_penalty", "length_bonus"}:
        raise typer.BadParameter("retrieval-scoring must be length_penalty or length_bonus")
    variant_list = [item.strip() for item in variants.split(",") if item.strip()] or None
    report = run_compiled_ablation(
        dataset=dataset,
        corpus_dir=corpus_dir,
        provider=provider,
        model=model,
        store=store,
        top_k=top_k,
        base_url=base_url,
        temperature=temperature,
        timeout=timeout,
        think=think,
        variants=variant_list,
        projection_card_target=projection_card_target,
        retrieval_scoring=retrieval_scoring,
    )
    write_ablation_report(report, reports_root())
    console.print(
        f"[green]Compiled ablation report written.[/green] "
        f"rows={report['checked_count']} reports={reports_root()}"
    )


@app.command("robustness-stats")
def robustness_stats(
    reports: Annotated[str, typer.Option("--reports")],
) -> None:
    report_dirs = [Path(item.strip()) for item in reports.split(",") if item.strip()]
    report = statistical_robustness_report(report_dirs)
    write_statistical_robustness_report(report, reports_root())
    console.print(
        f"[green]Statistical robustness report written.[/green] "
        f"reports={report['checked_count']} output={reports_root()}"
    )


@app.command("robustness-v4-audit")
def robustness_v4_audit(
    dataset: Annotated[Path, typer.Option("--dataset")] = Path("examples/qa_development.json"),
    reports: Annotated[
        str,
        typer.Option("--reports", help="Comma-separated current v4 report directories."),
    ] = "reports-development-e2b-v4,reports-development-e4b-v4",
    baseline_reports: Annotated[
        str,
        typer.Option(
            "--baseline-reports",
            help="Comma-separated baseline report directories for delta compression.",
        ),
    ] = "reports-development-e2b-v3,reports-development-e4b-v3",
) -> None:
    current = [Path(item.strip()) for item in reports.split(",") if item.strip()]
    baselines = [Path(item.strip()) for item in baseline_reports.split(",") if item.strip()]
    report = development_v4_interpretation_audit(
        dataset=dataset,
        current_reports=current,
        baseline_reports=baselines,
    )
    write_development_v4_interpretation_audit(report, reports_root())
    console.print(
        f"[green]Development v4 interpretation audit written.[/green] "
        f"reports={report['checked_count']} output={reports_root()}"
    )


@app.command("robustness-cross-model")
def robustness_cross_model(
    dataset: Annotated[Path, typer.Option("--dataset")] = Path("examples/qa_development.json"),
    corpus_dir: Annotated[Path, typer.Option("--corpus-dir")] = Path("examples/eval_corpus_v2"),
    models: Annotated[str, typer.Option("--models")] = "qwen3:4b,llama3.2:3b,phi4-mini:latest",
    provider: Annotated[str, typer.Option("--provider")] = "ollama",
    store: Annotated[str, typer.Option("--store")] = "sqlite",
    top_k: Annotated[int, typer.Option("--top-k", min=1)] = 8,
    base_url: Annotated[str, typer.Option("--base-url")] = DEFAULT_OLLAMA_BASE_URL,
    temperature: Annotated[float, typer.Option("--temperature")] = 0.0,
    timeout: Annotated[float, typer.Option("--timeout")] = 300.0,
    think: Annotated[str, typer.Option("--think")] = "off",
    skip_missing_models: Annotated[bool, typer.Option("--skip-missing-models")] = True,
    max_questions: Annotated[int | None, typer.Option("--max-questions", min=1)] = None,
) -> None:
    validate_store(store)
    model_list = [item.strip() for item in models.split(",") if item.strip()]
    report = run_cross_model_pairwise(
        dataset=dataset,
        corpus_dir=corpus_dir,
        models=model_list,
        provider=provider,
        store=store,
        top_k=top_k,
        base_url=base_url,
        temperature=temperature,
        timeout=timeout,
        think=think,
        skip_missing_models=skip_missing_models,
        max_questions=max_questions,
    )
    write_cross_model_pairwise_report(report, reports_root())
    console.print(
        f"[green]Cross-model pairwise report written.[/green] "
        f"experiments={len(report['experiments'])} rows={report['checked_count']} "
        f"failures={report['failed_count']} reports={reports_root()}"
    )
    if report["status"] != "pass":
        raise typer.Exit(1)


@app.command("robustness-cross-model-summary")
def robustness_cross_model_summary(
    reports: Annotated[
        str,
        typer.Option("--reports", help="Comma-separated cross-model pairwise report directories."),
    ],
) -> None:
    report_dirs = [Path(item.strip()) for item in reports.split(",") if item.strip()]
    report = cross_model_pairwise_summary(report_dirs)
    write_cross_model_pairwise_summary(report, reports_root())
    console.print(
        f"[green]Cross-model pairwise summary written.[/green] "
        f"entries={report['checked_count']} failures={report['failed_count']} "
        f"reports={reports_root()}"
    )
    if report["status"] != "pass":
        raise typer.Exit(1)


@app.command("robustness-external-corpus-audit")
def robustness_external_corpus_audit(
    reports: Annotated[
        str,
        typer.Option("--reports", help="Comma-separated external corpus pairwise reports."),
    ],
) -> None:
    report_dirs = [Path(item.strip()) for item in reports.split(",") if item.strip()]
    report = external_corpus_failure_audit(report_dirs)
    write_external_corpus_failure_audit(report, reports_root())
    console.print(
        f"[green]External corpus failure audit written.[/green] "
        f"corpora={report['checked_count']} failures={report['failed_count']} "
        f"reports={reports_root()}"
    )
    if report["status"] != "pass":
        raise typer.Exit(1)


@app.command("human-eval-pack")
def human_eval_pack(
    source_report: Annotated[Path, typer.Option("--source-report")],
    sample_size: Annotated[int, typer.Option("--sample-size", min=1)] = 30,
) -> None:
    report = build_human_eval_pack(
        source_report=source_report,
        sample_size=sample_size,
        root=reports_root(),
    )
    console.print(
        f"[green]Human blind evaluation pack written.[/green] "
        f"pairs={report['checked_count']} reports={reports_root()}"
    )


@app.command("expected-claims-review-pack")
def expected_claims_review_pack(
    dataset: Annotated[Path, typer.Option("--dataset")] = Path("examples/qa_development.json"),
    corpus_dir: Annotated[Path, typer.Option("--corpus-dir")] = Path(
        "examples/eval_corpus_v2"
    ),
    sample_size: Annotated[int, typer.Option("--sample-size", min=1)] = 15,
) -> None:
    report = build_expected_claims_review_pack(
        dataset=dataset,
        corpus_dir=corpus_dir,
        sample_size=sample_size,
        root=reports_root(),
    )
    console.print(
        f"[green]Expected claims second-review pack written.[/green] "
        f"items={report['checked_count']} reports={reports_root()}"
    )


@app.command("spanish-lexicon-audit")
def spanish_lexicon_audit() -> None:
    report = spanish_version_lexicon_audit()
    write_spanish_version_lexicon_audit(report, reports_root())
    console.print(
        f"[green]Spanish lexicon audit written.[/green] "
        f"status={report['status']} reports={reports_root()}"
    )
    if report["status"] != "pass":
        raise typer.Exit(1)


@app.command("spanish-development-robustness")
def spanish_development_robustness(
    dataset: Annotated[Path, typer.Option("--dataset")] = Path("examples/qa_development_es.json"),
    corpus_dir: Annotated[Path, typer.Option("--corpus-dir")] = Path("examples/eval_corpus_v2_es"),
    provider: Annotated[str, typer.Option("--provider")] = "mock",
    model: Annotated[str, typer.Option("--model")] = DEFAULT_OLLAMA_MODEL,
    store: Annotated[str, typer.Option("--store")] = "sqlite",
    top_k: Annotated[int, typer.Option("--top-k", min=1)] = 8,
    base_url: Annotated[str, typer.Option("--base-url")] = DEFAULT_OLLAMA_BASE_URL,
    temperature: Annotated[float, typer.Option("--temperature")] = 0.0,
    timeout: Annotated[float, typer.Option("--timeout")] = 120.0,
    think: Annotated[str, typer.Option("--think")] = "off",
    modes: Annotated[
        str,
        typer.Option(
            "--modes",
            help=(
                "Comma-separated modes for Spanish robustness. "
                "Use rag,compiled for the current comparable claim."
            ),
        ),
    ] = "rag,compiled",
) -> None:
    validate_store(store)
    selected_modes = [item.strip() for item in modes.split(",") if item.strip()]
    valid_modes = {"raw", "rag", "compiled", "graph-compiled"}
    invalid_modes = [item for item in selected_modes if item not in valid_modes]
    if invalid_modes:
        console.print(f"[red]invalid modes: {invalid_modes}[/red]")
        raise typer.Exit(1)
    lexicon_report = spanish_version_lexicon_audit()
    write_spanish_version_lexicon_audit(lexicon_report, reports_root())
    if lexicon_report["status"] != "pass":
        console.print("[red]Spanish development blocked by lexicon audit failure.[/red]")
        raise typer.Exit(1)
    result = run_benchmark(
        dataset,
        provider=provider,
        model=model,
        base_url=base_url,
        temperature=temperature,
        timeout=timeout,
        think=think,
        corpus_dir=corpus_dir,
        top_k=top_k,
        store=store,
        protocol=COMPARABLE_PROTOCOL,
        modes=selected_modes,
    )
    write_benchmark_reports(result, reports_root())
    write_spanish_development_robustness_report(result, reports_root())
    write_ui_assets(reports_root())
    console.print(
        f"[green]Spanish development robustness report written.[/green] "
        f"rows={result['checked_count']} reports={reports_root()}"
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
