from __future__ import annotations

import json

from typer.main import get_command
from typer.testing import CliRunner

from gspgemma.cli import app

runner = CliRunner()


def test_cli_help_responds() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "GSP-Gemma compiler slice CLI" in result.output


def test_agentic_cli_commands_are_registered() -> None:
    for command in (
        "agentic-dataset-audit",
        "agentic-benchmark-freeze",
        "agentic-benchmark",
    ):
        result = runner.invoke(app, [command, "--help"])
        assert result.exit_code == 0, result.output


def test_agentic_freeze_cli_exposes_development_run_controls() -> None:
    root = get_command(app)
    freeze = root.commands["agentic-benchmark-freeze"]
    freeze_options = {
        option
        for parameter in freeze.params
        for option in getattr(parameter, "opts", ())
    }

    assert {
        "--evaluation-split",
        "--expected-development",
        "--allow-overwrite",
        "--model-digest",
        "--base-url",
        "--temperature",
        "--timeout",
    } <= freeze_options

    benchmark = root.commands["agentic-benchmark"]
    benchmark_options = {
        option
        for parameter in benchmark.params
        for option in getattr(parameter, "opts", ())
    }
    assert "--model-digest" in benchmark_options


def test_global_reports_dir_option_writes_reports_to_target(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("GSPGEMMA_REPORTS_DIR", str(tmp_path / "env-reports"))
    reports_dir = tmp_path / "cli-reports"

    result = runner.invoke(
        app,
        [
            "--reports-dir",
            str(reports_dir),
            "validate-contracts",
        ],
    )

    assert result.exit_code == 0
    assert (reports_dir / "contracts_validation.json").exists()
    assert not (tmp_path / "env-reports" / "contracts_validation.json").exists()


def test_semantic_dataset_audit_command_writes_frozen_split_report(tmp_path) -> None:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    source = corpus / "evidence.md"
    source.write_text(
        "First supported claim. Second supported claim. Third supported claim. "
        "Fourth supported claim. Fifth supported claim.",
        encoding="utf-8",
    )
    rows = []
    for index, split in enumerate(("calibration", "heldout"), start=1):
        rows.append(
            {
                "id": f"row-{index}",
                "query": f"How should supported operation {index} be planned?",
                "category": "development",
                "development_type": "multi_stage_plan",
                "difficulty": "hard",
                "evaluation_split": split,
                "relevant_sources": [source.name],
                "expected_claims": [
                    "first supported claim",
                    "second supported claim",
                    "third supported claim",
                    "fourth supported claim",
                    "fifth supported claim",
                ],
            }
        )
    dataset = tmp_path / "dataset.json"
    dataset.write_text(json.dumps(rows), encoding="utf-8")
    reports = tmp_path / "reports"

    result = runner.invoke(
        app,
        [
            "--reports-dir",
            str(reports),
            "semantic-dataset-audit",
            "--dataset",
            str(dataset),
            "--corpus-dir",
            str(corpus),
            "--expected-total",
            "2",
            "--expected-calibration",
            "1",
            "--expected-heldout",
            "1",
        ],
    )

    assert result.exit_code == 0, result.output
    assert (reports / "semantic_dataset_audit.json").exists()
    assert (reports / "REPORT_SEMANTIC_DATASET_AUDIT.md").exists()


def test_semantic_benchmark_freeze_command_writes_verified_manifest(tmp_path) -> None:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "source.md").write_text("Frozen source.", encoding="utf-8")
    dataset = tmp_path / "dataset.json"
    calibration = tmp_path / "calibration.json"
    heldout = tmp_path / "heldout.json"
    dataset.write_text("[]", encoding="utf-8")
    calibration.write_text("[]", encoding="utf-8")
    heldout.write_text("[]", encoding="utf-8")
    manifest = tmp_path / "manifest.json"
    reports = tmp_path / "reports"

    result = runner.invoke(
        app,
        [
            "--reports-dir",
            str(reports),
            "semantic-benchmark-freeze",
            "--dataset",
            str(dataset),
            "--calibration-dataset",
            str(calibration),
            "--heldout-dataset",
            str(heldout),
            "--corpus-dir",
            str(corpus),
            "--manifest",
            str(manifest),
            "--model",
            "gemma4:e4b",
            "--modes",
            "rag,auto",
        ],
    )

    assert result.exit_code == 0, result.output
    assert manifest.exists()
    verification = json.loads(
        (reports / "semantic_freeze_verification.json").read_text(encoding="utf-8")
    )
    assert verification["status"] == "pass"
    assert verification["benchmark_config"]["model"] == "gemma4:e4b"
    assert verification["benchmark_config"]["modes"] == ["rag", "auto"]


def test_semantic_router_benchmark_command_writes_auditable_outputs(tmp_path) -> None:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "source.md").write_text(
        "# Release\nThe release requires validation, recorded approval, and citations.",
        encoding="utf-8",
    )
    question = {
        "id": "router-q01",
        "query": "Plan the release validation with citations.",
        "category": "development",
        "development_type": "implementation_planning",
        "difficulty": "medium",
        "evaluation_split": "heldout",
        "expected_claims": ["release requires validation"],
        "relevant_sources": ["source.md"],
    }
    dataset = tmp_path / "dataset.json"
    calibration = tmp_path / "calibration.json"
    dataset.write_text(json.dumps([question]), encoding="utf-8")
    calibration.write_text("[]", encoding="utf-8")
    manifest = tmp_path / "router-manifest.json"
    reports = tmp_path / "reports"
    reports.mkdir()
    for name in ("contracts_validation.json", "fixture_replay.json"):
        (reports / name).write_text('{"status":"pass"}', encoding="utf-8")

    freeze = runner.invoke(
        app,
        [
            "--reports-dir",
            str(reports),
            "semantic-benchmark-freeze",
            "--dataset",
            str(dataset),
            "--calibration-dataset",
            str(calibration),
            "--heldout-dataset",
            str(dataset),
            "--corpus-dir",
            str(corpus),
            "--manifest",
            str(manifest),
            "--model",
            "mock",
            "--provider",
            "mock",
            "--top-k",
            "2",
            "--modes",
            "rag,auto",
        ],
    )
    assert freeze.exit_code == 0, freeze.output

    result = runner.invoke(
        app,
        [
            "--reports-dir",
            str(reports),
            "semantic-router-benchmark",
            "--dataset",
            str(dataset),
            "--corpus-dir",
            str(corpus),
            "--freeze-manifest",
            str(manifest),
            "--provider",
            "mock",
            "--model",
            "mock",
            "--top-k",
            "2",
        ],
    )

    assert result.exit_code == 0, result.output
    payload = json.loads(
        (reports / "semantic_router_benchmark.json").read_text(encoding="utf-8")
    )
    assert payload["verdict"]["operational_gate_pass"] is True
    assert payload["route_summary"]["all_decisions_pre_generation"] is True
    assert (reports / "benchmark_traces" / "router-q01.json").exists()
    assert (reports / "ui" / "index.html").exists()
