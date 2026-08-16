from __future__ import annotations

import json

from gspgemma.evaluation.semantic_dataset import (
    build_semantic_freeze_manifest,
    write_semantic_freeze_manifest,
)
from gspgemma.evaluation.semantic_router import (
    apply_pre_generation_utility_gate,
    run_semantic_router_benchmark,
    write_semantic_router_report,
)


def _question(question_id: str, query: str) -> dict:
    return {
        "id": question_id,
        "query": query,
        "category": "development",
        "development_type": "implementation_planning",
        "difficulty": "medium",
        "evaluation_split": "heldout",
        "expected_claims": ["release requires validation"],
        "relevant_sources": ["source.md"],
    }


def test_utility_gate_falls_back_when_compilation_does_not_reduce_context() -> None:
    route = {
        "selected_mode": "compiled",
        "route_label": "compiled_recommended",
        "route_reason": {"compiled_sufficiency_gate": {"status": "pass"}},
    }

    result = apply_pre_generation_utility_gate(
        route,
        model="gemma4:e2b",
        rag_input_tokens=100,
        compiled_input_tokens=120,
        compilation_cost_ms=40.0,
    )

    assert result["selected_mode"] == "rag"
    assert result["utility"]["status"] == "fail"
    assert result["utility"]["reason"] == "compiled_context_not_smaller"


def test_router_benchmark_decides_before_generation_and_generates_selected_mode(
    tmp_path, monkeypatch
) -> None:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "source.md").write_text(
        "# Release\nThe release requires validation and a recorded approval.",
        encoding="utf-8",
    )
    dataset = tmp_path / "dataset.json"
    heldout = tmp_path / "heldout.json"
    questions = [
        _question("q-rag", "Summarize the release validation."),
        _question("q-compiled", "Plan the release validation."),
    ]
    dataset.write_text(json.dumps(questions), encoding="utf-8")
    heldout.write_text(json.dumps(questions), encoding="utf-8")
    calibration = tmp_path / "calibration.json"
    calibration.write_text("[]", encoding="utf-8")
    manifest = tmp_path / "manifest.json"
    write_semantic_freeze_manifest(
        build_semantic_freeze_manifest(
            dataset_path=dataset,
            calibration_path=calibration,
            heldout_path=heldout,
            corpus_dir=corpus,
            benchmark_config={
                "provider": "mock",
                "model": "mock",
                "think": "off",
                "top_k": 2,
                "modes": ["rag", "auto"],
                "compiled_prompt_style": "reasoning",
                "evaluation_split": "heldout",
                "protocol": "all_modes_primary_no_repair",
            },
        ),
        manifest,
    )

    events: list[str] = []

    def fake_route(**kwargs):
        events.append(f"route:{kwargs['query']}")
        selected = "compiled" if "Plan" in kwargs["query"] else "rag"
        return {
            "selected_mode": selected,
            "route_label": f"{selected}_recommended",
            "route_reason": {
                "reason": "test_route",
                "compiled_sufficiency_gate": {"status": "pass"},
            },
        }

    from gspgemma.evaluation import semantic_router as router_module

    real_answer = router_module.answer_with_provider

    def tracked_answer(**kwargs):
        events.append(f"answer:{kwargs['query']}:{kwargs['mode']}")
        return real_answer(**kwargs)

    monkeypatch.setattr(router_module, "route_auto_decision", fake_route)
    monkeypatch.setattr(router_module, "answer_with_provider", tracked_answer)
    monkeypatch.setattr(
        router_module,
        "mode_input_token_count",
        lambda *, mode, **_: 100 if mode == "rag" else 20,
    )

    result = run_semantic_router_benchmark(
        dataset=heldout,
        corpus_dir=corpus,
        reports_dir=tmp_path / "reports",
        provider="mock",
        model="mock",
        top_k=2,
        evaluation_split="heldout",
        freeze_manifest=manifest,
    )

    assert result["status"] == "pass"
    assert result["checked_count"] == 4
    auto_rows = [row for row in result["rows"] if row["mode"] == "auto"]
    assert {row["router_selected_mode"] for row in auto_rows} == {"rag", "compiled"}
    assert all(row["routing_decided_before_generation"] for row in auto_rows)
    assert all(row["uses_gold"] is False for row in auto_rows)
    assert events.index("route:Summarize the release validation.") < events.index(
        "answer:Summarize the release validation.:rag"
    )
    assert events.count("answer:Summarize the release validation.:rag") == 1
    assert events.count("answer:Plan the release validation.:rag") == 1
    assert events.count("answer:Plan the release validation.:compiled") == 1
    assert result["route_summary"]["selected_mode_counts"] == {"compiled": 1, "rag": 1}
    assert set(result["metrics"]) == {"rag", "auto"}
    assert result["metrics"]["auto"]["input_token_count"] >= 0


def test_router_report_writes_metrics_and_interpretation(tmp_path, monkeypatch) -> None:
    result = {
        "status": "pass",
        "generated_at": "2026-01-01T00:00:00Z",
        "provider": "mock",
        "model": "mock",
        "checked_count": 2,
        "failed_count": 0,
        "failures": [],
        "metrics": {"rag": {"quality_content": 0.5}, "auto": {"quality_content": 0.6}},
        "paired_metrics": {
            "quality_content": {"mean": 0.1, "ci_low": 0.01, "ci_high": 0.2},
            "unsupported_claim_rate": {"mean": 0.0, "ci_low": 0.0, "ci_high": 0.0},
            "pipeline_latency_ms": {"mean": 10.0, "ci_low": 5.0, "ci_high": 15.0},
        },
        "route_summary": {
            "selected_mode_counts": {"compiled": 1, "rag": 0},
            "mean_compilation_cost_ms": 25.0,
        },
        "verdict": {
            "operational_gate_pass": True,
            "content_quality_signal": "positive",
            "public_router_claim_ready": True,
        },
        "rows": [],
    }

    paths = write_semantic_router_report(result, tmp_path)

    assert paths["json"].exists()
    assert paths["metrics"].exists()
    markdown = paths["markdown"].read_text(encoding="utf-8")
    assert "Semantic Adaptive Router" in markdown
    assert "decide antes de generar" in markdown
