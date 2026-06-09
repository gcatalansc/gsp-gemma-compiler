from __future__ import annotations

import json

from typer.testing import CliRunner

from gspgemma.cli import app
from gspgemma.contracts.loader import load_schema_catalog
from gspgemma.contracts.validator import build_schema_registry, validate_instance
from gspgemma.models.mock import answer_with_mock
from gspgemma.paths import PROJECT_ROOT
from gspgemma.projection.pipeline import build_task_projection

runner = CliRunner()


def load_compilation() -> dict[str, object]:
    if not (PROJECT_ROOT / "reports" / "compilation_bundle.json").exists():
        runner.invoke(app, ["ingest", str(PROJECT_ROOT / "examples" / "corpus")])
        runner.invoke(
            app, ["retrieve", "--query", "What must pass before benchmark execution?"]
        )
        runner.invoke(
            app, ["compile", "--query", "What must pass before benchmark execution?"]
        )
    return json.loads((PROJECT_ROOT / "reports" / "compilation_bundle.json").read_text())


def assert_task_projection_valid(bundle: dict[str, object]) -> None:
    catalog = load_schema_catalog()
    validate_instance(
        bundle,
        catalog.schema("task.projection.bundle"),
        build_schema_registry(catalog),
    )


def test_build_task_projection_emits_upstream_valid_bundle() -> None:
    projection = build_task_projection(
        load_compilation(),
        query="What must pass before benchmark execution?",
    )

    assert projection["task_type"] == "qa"
    assert projection["mandatory_citations"]
    assert projection["injected_blocks"]
    assert projection["profile"]["claim_cards"]
    claim_card = projection["profile"]["claim_cards"][0]
    assert {"claim_text", "quote", "evidence_id", "support_hash"} <= set(claim_card)
    assert projection["output_contract"]["format"] == "verdict_with_evidence"
    assert "unsupported_claims" in projection["output_contract"]["required_fields"]
    assert_task_projection_valid(projection)


def test_mock_provider_answers_compiled_mode_with_citations() -> None:
    projection = build_task_projection(
        load_compilation(),
        query="What must pass before benchmark execution?",
    )

    answer = answer_with_mock(
        mode="compiled",
        query="What must pass before benchmark execution?",
        projection_bundle=projection,
    )

    assert answer["mode"] == "compiled"
    assert answer["provider"] == "mock"
    assert answer["citations"] == projection["mandatory_citations"]
    assert projection["mandatory_citations"][0] in answer["answer"]


def test_project_and_answer_cli_write_reports() -> None:
    runner.invoke(app, ["ingest", str(PROJECT_ROOT / "examples" / "corpus")])
    runner.invoke(
        app, ["retrieve", "--query", "What must pass before benchmark execution?"]
    )
    runner.invoke(
        app, ["compile", "--query", "What must pass before benchmark execution?"]
    )

    project_result = runner.invoke(
        app, ["project", "--query", "What must pass before benchmark execution?"]
    )
    assert project_result.exit_code == 0
    projection = json.loads(
        (PROJECT_ROOT / "reports" / "task_projection_bundle.json").read_text(encoding="utf-8")
    )
    assert_task_projection_valid(projection)

    for mode in ["raw", "rag", "compiled"]:
        result = runner.invoke(
            app,
            [
                "answer",
                "--mode",
                mode,
                "--provider",
                "mock",
                "--query",
                "What must pass before benchmark execution?",
            ],
        )
        assert result.exit_code == 0
        report = json.loads(
            (PROJECT_ROOT / "reports" / f"answers_{mode}.json").read_text(encoding="utf-8")
        )
        assert report["mode"] == mode
        assert report["provider"] == "mock"
        assert report["answer"]


def test_answer_cli_ollama_fails_clearly_when_server_is_unreachable(tmp_path) -> None:
    runner.invoke(
        app,
        ["--reports-dir", str(tmp_path), "ingest", str(PROJECT_ROOT / "examples" / "corpus")],
    )
    runner.invoke(
        app,
        [
            "--reports-dir",
            str(tmp_path),
            "retrieve",
            "--query",
            "What must pass before benchmark execution?",
        ],
    )

    result = runner.invoke(
        app,
        [
            "--reports-dir",
            str(tmp_path),
            "answer",
            "--mode",
            "rag",
            "--provider",
            "ollama",
            "--model",
            "gemma2:2b",
            "--base-url",
            "http://127.0.0.1:9",
            "--query",
            "What must pass before benchmark execution?",
        ],
    )

    assert result.exit_code == 2
    assert "Ollama provider unavailable" in result.output
