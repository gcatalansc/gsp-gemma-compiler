from __future__ import annotations

import json

from typer.testing import CliRunner

from gspgemma.cli import app
from gspgemma.contracts.loader import load_schema_catalog
from gspgemma.contracts.validator import build_schema_registry, validate_instance
from gspgemma.models.mock import answer_with_mock
from gspgemma.paths import PROJECT_ROOT
from gspgemma.projection.pipeline import build_task_projection
from gspgemma.retrieval.pipeline import deterministic_uuid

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


def projection_frame(index: int, text: str, evidence_id: str) -> dict[str, object]:
    return {
        "frame_id": f"fr-test-{index:03d}",
        "qualifiers": {
            "claim_id": f"claim-test-{index:03d}",
            "claim_text": text,
            "claim_type": "fact",
            "evidence_id": evidence_id,
            "quote": text,
            "source_id": f"doc-{index:03d}",
            "support_hash": f"hash-{index:03d}",
        },
        "provenance": {"support": [{"evidence_id": evidence_id, "source_id": f"doc-{index:03d}"}]},
        "validation_state": {"final_status": "accepted", "support_status": "supported"},
        "epistemic": {"confidence": {"final": 0.9}},
    }


def projection_compilation_bundle(texts: list[str]) -> dict[str, object]:
    return {
        "request_id": deterministic_uuid("projection-test", "|".join(texts)),
        "frames": [
            projection_frame(index, text, f"evidence-{index:03d}")
            for index, text in enumerate(texts, start=1)
        ],
        "validation": {"contradiction_clusters": []},
        "uncertainty_map": {"items": []},
    }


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


def test_task_projection_selects_claim_cards_by_query_coverage() -> None:
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                "The database stores searchable chunks in SQLite.",
                "The prompt contains claim cards before the model answers.",
                "The interface shows benchmark metrics.",
                "Unrelated deployment notes remain out of scope.",
            ]
        ),
        query="How do database chunks connect to prompt claim cards and metrics?",
    )

    profile = projection["profile"]
    assert profile["selection_strategy"] == "coverage"
    assert profile["coverage_summary"]["covered_terms"]
    assert "database" in profile["coverage_summary"]["covered_terms"]
    assert "prompt" in profile["coverage_summary"]["covered_terms"]
    assert len(profile["claim_cards"]) <= 5
    assert all(card["coverage_terms"] for card in profile["claim_cards"])
    assert_task_projection_valid(projection)


def test_task_projection_uses_compact_limit_for_direct_questions() -> None:
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                "The database stores searchable chunks in SQLite.",
                "The prompt contains claim cards before the model answers.",
                "The interface shows benchmark metrics.",
                "The benchmark writes reports under reports.",
            ]
        ),
        query="Where does the benchmark write reports?",
        category="direct",
    )

    assert projection["profile"]["is_multi_hop"] is False
    assert len(projection["profile"]["claim_cards"]) <= 3
    assert_task_projection_valid(projection)


def test_task_projection_adds_secondary_quote_for_multi_hop_questions() -> None:
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                "The database stores retrieved evidence as searchable chunks.",
                "The prompt includes compiled claim cards for the model.",
                "The UI shows metrics for raw, rag, and compiled.",
                "The benchmark writes model prompts and answers.",
                "The compiler filters unsupported claims before projection.",
                "A second prompt quote links the model prompt to retrieved evidence.",
            ]
        ),
        query="How does retrieved evidence connect to the model prompt and metrics?",
        category="multi_hop",
    )

    claim_cards = projection["profile"]["claim_cards"]
    secondary_cards = [card for card in claim_cards if card.get("secondary_quote")]

    assert projection["profile"]["is_multi_hop"] is True
    assert len(claim_cards) <= 5
    assert secondary_cards
    assert secondary_cards[0]["secondary_quote"]["evidence_id"] in projection[
        "mandatory_citations"
    ]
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
