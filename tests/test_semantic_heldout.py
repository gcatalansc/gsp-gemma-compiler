from __future__ import annotations

import json

from gspgemma.evaluation.semantic_heldout import (
    build_semantic_heldout_report,
    write_semantic_heldout_report,
)


def _row(question_id: str, mode: str, quality: float, content: float) -> dict:
    return {
        "question_id": question_id,
        "evaluation_split": "heldout",
        "mode": mode,
        "protocol": "all_modes_primary_no_repair",
        "uses_gold": False,
        "development_type": "multi_stage_plan",
        "quality_score": quality,
        "quality_content": content,
        "expected_claim_support_rate": quality,
        "claim_support_rate": quality,
        "unsupported_claim_rate": 1.0 - quality,
        "quality_per_1k_input_tokens": quality * 10,
        "input_token_count": 100.0 if mode == "compiled" else 200.0,
        "prompt_token_count": 120.0 if mode == "compiled" else 220.0,
        "output_token_count": 30.0,
        "pipeline_latency_ms": 500.0 if mode == "compiled" else 700.0,
    }


def test_semantic_heldout_report_audits_pairs_and_content_signal(tmp_path) -> None:
    rows = []
    for index in range(1, 4):
        rows.extend(
            [
                _row(f"held-{index}", "rag", 0.60, 0.55),
                _row(f"held-{index}", "compiled", 0.80, 0.75),
            ]
        )
    metrics_path = tmp_path / "metrics.json"
    metrics_path.write_text(
        json.dumps(
            {
                "status": "pass",
                "evaluation_split": "heldout",
                "dataset_question_count": 3,
                "provider": "ollama",
                "model": "gemma4:e2b",
                "freeze_verification": {"status": "pass"},
                "rows": rows,
            }
        ),
        encoding="utf-8",
    )

    report = build_semantic_heldout_report(metrics_path, expected_pairs=3)

    assert report["status"] == "pass"
    assert report["paired_count"] == 3
    assert report["wins_ties_losses"] == {
        "compiled_wins": 3,
        "ties": 0,
        "rag_wins": 0,
    }
    assert report["paired_metrics"]["quality_content"]["ci_low"] > 0
    assert report["verdict"]["content_quality_signal"] == "positive"


def test_semantic_heldout_report_rejects_gold_or_missing_pair(tmp_path) -> None:
    rows = [
        _row("held-1", "rag", 0.6, 0.6),
        _row("held-1", "compiled", 0.7, 0.7),
        _row("held-2", "rag", 0.6, 0.6),
    ]
    rows[0]["uses_gold"] = True
    metrics_path = tmp_path / "metrics.json"
    metrics_path.write_text(
        json.dumps(
            {
                "status": "pass",
                "evaluation_split": "heldout",
                "dataset_question_count": 2,
                "freeze_verification": {"status": "fail"},
                "rows": rows,
            }
        ),
        encoding="utf-8",
    )

    report = build_semantic_heldout_report(metrics_path, expected_pairs=2)

    assert report["status"] == "fail"
    codes = {failure["code"] for failure in report["failures"]}
    assert {"freeze_verification_failed", "gold_runtime_leak", "unpaired_question"} <= codes


def test_semantic_heldout_report_writes_json_and_markdown(tmp_path) -> None:
    metrics_path = tmp_path / "metrics.json"
    metrics_path.write_text(
        json.dumps(
            {
                "status": "pass",
                "evaluation_split": "heldout",
                "dataset_question_count": 1,
                "provider": "ollama",
                "model": "gemma4:e2b",
                "freeze_verification": {"status": "pass"},
                "rows": [
                    _row("held-1", "rag", 0.6, 0.6),
                    _row("held-1", "compiled", 0.8, 0.8),
                ],
            }
        ),
        encoding="utf-8",
    )
    report = build_semantic_heldout_report(metrics_path, expected_pairs=1)

    paths = write_semantic_heldout_report(report, tmp_path / "reports")

    assert paths["json"].exists()
    markdown = paths["markdown"].read_text(encoding="utf-8")
    assert "Held-out Semantic Benchmark" in markdown
    assert "quality_content" in markdown
