from __future__ import annotations

import json
from pathlib import Path

from gspgemma.evaluation.semantic_repeatability import (
    build_semantic_repeatability_report,
    write_semantic_repeatability_report,
)


def _row(question_id: str, mode: str, content: float, run: int) -> dict:
    return {
        "question_id": question_id,
        "evaluation_split": "heldout",
        "mode": mode,
        "protocol": "all_modes_primary_no_repair",
        "uses_gold": False,
        "development_type": "multi_stage_plan",
        "quality_score": content,
        "quality_content": content,
        "expected_claim_support_rate": content,
        "claim_support_rate": content,
        "unsupported_claim_rate": 1.0 - content,
        "quality_per_1k_input_tokens": content * 10,
        "input_token_count": 100.0 if mode == "compiled" else 200.0,
        "prompt_token_count": 120.0 if mode == "compiled" else 220.0,
        "output_token_count": 30.0,
        "pipeline_latency_ms": 500.0 if mode == "compiled" else 700.0,
        "model_output_hash": f"{question_id}-{mode}-{run}",
    }


def _write_run(root: Path, model: str, run: int, compiled_delta: float = 0.2) -> Path:
    root.mkdir(parents=True)
    rows = []
    for index in range(1, 4):
        rows.extend(
            [
                _row(f"held-{index}", "rag", 0.5, run),
                _row(f"held-{index}", "compiled", 0.5 + compiled_delta, run),
            ]
        )
    (root / "metrics.json").write_text(
        json.dumps(
            {
                "status": "pass",
                "evaluation_split": "heldout",
                "provider": "ollama",
                "model": model,
                "think": "off",
                "compiled_prompt_style": "reasoning",
                "freeze_verification": {
                    "status": "pass",
                    "manifest_sha256": "same-freeze",
                },
                "rows": rows,
            }
        ),
        encoding="utf-8",
    )
    return root


def test_repeatability_uses_question_level_hierarchical_bootstrap(tmp_path) -> None:
    e2b = [
        _write_run(tmp_path / f"e2b-{run}", "gemma4:e2b", run)
        for run in range(1, 4)
    ]
    e4b = _write_run(tmp_path / "e4b", "gemma4:e4b", 1, compiled_delta=0.1)

    report = build_semantic_repeatability_report(
        e2b,
        e4b_report=e4b,
        expected_pairs=3,
    )

    assert report["status"] == "pass"
    assert report["e2b"]["run_count"] == 3
    assert report["e2b"]["question_mean_metrics"]["quality_content"]["ci_low"] > 0
    assert (
        report["e2b"]["single_run_predictive_metrics"]["quality_content"]["ci_low"]
        > 0
    )
    assert report["e2b"]["question_mean_metrics"]["quality_content"]["question_count"] == 3
    assert report["e2b"]["run_variation"]["quality_content"]["range"] == 0.0
    assert report["e4b"]["model"] == "gemma4:e4b"
    assert report["verdict"]["repeatability_gate_pass"] is True
    assert report["verdict"]["future_single_run_signal"] == "positive"


def test_repeatability_rejects_mixed_freezes_or_wrong_model(tmp_path) -> None:
    e2b = [
        _write_run(tmp_path / f"e2b-{run}", "gemma4:e2b", run)
        for run in range(1, 4)
    ]
    metrics = json.loads((e2b[2] / "metrics.json").read_text(encoding="utf-8"))
    metrics["model"] = "qwen3:4b"
    metrics["freeze_verification"]["manifest_sha256"] = "different-freeze"
    (e2b[2] / "metrics.json").write_text(json.dumps(metrics), encoding="utf-8")

    report = build_semantic_repeatability_report(e2b, expected_pairs=3)

    assert report["status"] == "fail"
    codes = {item["code"] for item in report["failures"]}
    assert {"unexpected_e2b_model", "mixed_freeze_manifests"} <= codes
    assert report["verdict"]["repeatability_gate_pass"] is False


def test_repeatability_report_writes_json_and_markdown(tmp_path) -> None:
    e2b = [
        _write_run(tmp_path / f"e2b-{run}", "gemma4:e2b", run)
        for run in range(1, 4)
    ]
    report = build_semantic_repeatability_report(e2b, expected_pairs=3)

    paths = write_semantic_repeatability_report(report, tmp_path / "reports")

    assert paths["json"].exists()
    markdown = paths["markdown"].read_text(encoding="utf-8")
    assert "Semantic Repeatability" in markdown
    assert "bootstrap jerarquico" in markdown
    assert "quality_content" in markdown
