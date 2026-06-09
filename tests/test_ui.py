from __future__ import annotations

import json

from typer.testing import CliRunner

from gspgemma.cli import app
from gspgemma.ui import load_ui_data, write_ui_assets

runner = CliRunner()


def seed_reports(root) -> None:
    (root / "benchmark_traces").mkdir(parents=True)
    (root / "metrics.json").write_text(
        json.dumps(
            {
                "provider": "mock",
                "model": "mock",
                "checked_count": 3,
                "metrics": {
                    "raw": {"citation_validity": 0.0},
                    "rag": {"citation_validity": 1.0},
                    "compiled": {"citation_validity": 1.0},
                },
            }
        ),
        encoding="utf-8",
    )
    (root / "corpus_inspection.json").write_text(
        json.dumps(
            {
                "document_count": 1,
                "chunk_count": 1,
                "chunks": [{"chunk_id": "c1", "doc_id": "d1", "text": "stored chunk"}],
            }
        ),
        encoding="utf-8",
    )
    (root / "trace.json").write_text(
        json.dumps(
            {
                "query": "What is traced?",
                "provider": "mock",
                "model": "mock",
                "retrieval": {"evidence_items": [{"evidence_id": "e1", "text": "evidence"}]},
                "mode_traces": [],
            }
        ),
        encoding="utf-8",
    )
    (root / "benchmark_traces" / "q1.json").write_text(
        json.dumps(
            {
                "question_id": "q1",
                "query": "What is traced?",
                "provider": "mock",
                "model": "mock",
                "rows": [
                    {
                        "mode": "raw",
                        "category": "direct",
                        "difficulty": "easy",
                        "prompt": "raw prompt",
                        "answer": "raw answer",
                        "citations": [],
                        "claim_cards": [],
                        "coverage_summary": {},
                        "unsupported_claims": [],
                        "citation_validity": 0.0,
                        "citation_id_validity": 0.0,
                        "claim_support_rate": 0.0,
                        "unsupported_claim_rate": 1.0,
                        "abstention_rate": 0.0,
                        "input_token_count": 10,
                        "context_compression_ratio": 1.0,
                        "supported_claims_per_100_input_tokens": 0.0,
                        "answer_quality_per_input_token": 0.0,
                        "noise_filtering_gain": 0.0,
                        "prompt_workload_score": 1.0,
                        "direct_answer_rate": 0.0,
                        "small_model_efficiency_score": 0.0,
                        "semantic_support_similarity": 0.0,
                        "quality_score": 0.0,
                        "certainty_score": 0.0,
                        "complexity_score": 1.0,
                        "expected_claim_coverage": 0.0,
                        "expected_claim_support_rate": 0.0,
                        "extra_claim_rate": 0.0,
                        "abstention_correctness": 1.0,
                        "thinking_enabled_rate": 0.0,
                        "thinking_tokens_estimate": 0.0,
                        "thinking_overhead_ratio": 0.0,
                        "thinking_quality_gain": 0.0,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )


def seed_spanish_reports(root) -> None:
    seed_reports(root)
    (root / "trace.json").write_text(
        json.dumps(
            {
                "query": "¿Qué se traza?",
                "provider": "mock",
                "model": "mock",
                "retrieval": {"evidence_items": [{"evidence_id": "e1", "text": "evidencia"}]},
                "mode_traces": [],
            }
        ),
        encoding="utf-8",
    )
    (root / "benchmark_traces" / "q1.json").write_text(
        json.dumps(
            {
                "question_id": "q1-es",
                "query": "¿Qué se traza?",
                "provider": "mock",
                "model": "mock",
                "rows": [
                    {
                        "mode": "compiled",
                        "category": "observability",
                        "difficulty": "easy",
                        "prompt": "prompt en español",
                        "answer": "respuesta en español",
                        "citations": [],
                        "claim_cards": [{"claim_text": "claim en español", "evidence_id": "e1"}],
                        "coverage_summary": {"covered_terms": ["claim"]},
                        "unsupported_claims": [],
                        "citation_validity": 1.0,
                        "citation_id_validity": 1.0,
                        "claim_support_rate": 1.0,
                        "unsupported_claim_rate": 0.0,
                        "abstention_rate": 0.0,
                        "input_token_count": 10,
                        "context_compression_ratio": 2.0,
                        "supported_claims_per_100_input_tokens": 10.0,
                        "answer_quality_per_input_token": 0.1,
                        "noise_filtering_gain": 0.5,
                        "prompt_workload_score": 0.4,
                        "direct_answer_rate": 1.0,
                        "small_model_efficiency_score": 0.9,
                        "semantic_support_similarity": 0.0,
                        "quality_score": 0.9,
                        "certainty_score": 0.9,
                        "complexity_score": 1.0,
                        "expected_claim_coverage": 1.0,
                        "expected_claim_support_rate": 1.0,
                        "extra_claim_rate": 0.0,
                        "abstention_correctness": 1.0,
                        "thinking_enabled_rate": 0.0,
                        "thinking_tokens_estimate": 0.0,
                        "thinking_overhead_ratio": 0.0,
                        "thinking_quality_gain": 0.0,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )


def test_write_ui_assets_embeds_reports(tmp_path) -> None:
    seed_reports(tmp_path)

    target = write_ui_assets(tmp_path)
    html = target.read_text(encoding="utf-8")
    data = load_ui_data(tmp_path)

    assert target == tmp_path / "ui" / "index.html"
    assert "GSP-Gemma Trace Explorer" in html
    assert "Prompt Sent To Model" in html
    assert "DB / Stored Data" in html
    assert "Selected benchmark question" in html
    assert "category:" in html
    assert "claim_cards" in html
    assert "coverage_summary" in html
    assert "small_model_efficiency_score" in html
    assert "prompt_workload_score" in html
    assert "quality_score" in html
    assert "certainty_score" in html
    assert "categoryFilter" in html
    assert "difficultyFilter" in html
    assert "thinkingFilter" in html
    assert "stored chunk" in html
    assert data["benchmark_traces"][0]["question_id"] == "q1"


def test_write_ui_assets_embeds_spanish_variant(tmp_path) -> None:
    reports = tmp_path / "reports"
    reports_es = tmp_path / "reports-es"
    seed_reports(reports)
    seed_spanish_reports(reports_es)

    target = write_ui_assets(reports)
    html = target.read_text(encoding="utf-8")
    data = load_ui_data(reports)

    assert "variantSelect" in html
    assert "Español" in html
    assert "Consulta" in html
    assert "BD / Datos Almacenados" in html
    assert "Prompt Enviado Al Modelo" in html
    assert len(data["variants"]) == 2
    assert data["variants"][1]["locale"] == "es"
    assert data["variants"][1]["benchmark_traces"][0]["query"] == "¿Qué se traza?"


def test_ui_cli_build_only_writes_index(tmp_path) -> None:
    seed_reports(tmp_path)

    result = runner.invoke(app, ["ui", "--reports", str(tmp_path), "--build-only"])

    assert result.exit_code == 0, result.output
    assert (tmp_path / "ui" / "index.html").exists()
    assert "Trace Explorer UI written" in result.output
