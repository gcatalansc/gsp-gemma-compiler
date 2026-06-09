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
                        "citation_validity": 0.0,
                        "unsupported_claim_rate": 1.0,
                        "input_token_count": 10,
                        "context_compression_ratio": 1.0,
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
    assert "stored chunk" in html
    assert data["benchmark_traces"][0]["question_id"] == "q1"


def test_ui_cli_build_only_writes_index(tmp_path) -> None:
    seed_reports(tmp_path)

    result = runner.invoke(app, ["ui", "--reports", str(tmp_path), "--build-only"])

    assert result.exit_code == 0, result.output
    assert (tmp_path / "ui" / "index.html").exists()
    assert "Trace Explorer UI written" in result.output
