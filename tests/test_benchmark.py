from __future__ import annotations

import json

import pytest
from typer.testing import CliRunner

from gspgemma.cli import app
from gspgemma.evaluation.benchmark import (
    COMPARABLE_PROTOCOL,
    ORACLE_PROTOCOL,
    REPAIR_EVAL_PROTOCOL,
    answer_with_provider,
    build_model_repair_prompt,
    build_prompt,
    build_repair_attempt,
    claim_support_rate,
    claim_supported_by_text,
    direct_answer_rate,
    finalize_compiled_answer,
    load_dataset,
    prompt_workload_score,
    run_benchmark,
    run_benchmark_matrix,
    small_model_efficiency_score,
    stage_compiled_final_candidate,
    verify_answer_units,
    write_preflight_report,
)
from gspgemma.evaluation.robustness import (
    DEVELOPMENT_TYPE_TARGETS,
    EXACT_DISTRIBUTION_TOTAL,
)
from gspgemma.evaluation.semantic_dataset import (
    build_semantic_freeze_manifest,
    write_semantic_freeze_manifest,
)
from gspgemma.paths import PROJECT_ROOT

runner = CliRunner()


def write_development_subset(tmp_path, *, limit: int = 20):
    rows = json.loads(
        (PROJECT_ROOT / "examples" / "qa_development.json").read_text(encoding="utf-8")
    )
    target = tmp_path / "qa_development_subset.json"
    target.write_text(json.dumps(rows[:limit], indent=2) + "\n", encoding="utf-8")
    return target


def test_load_dataset_filters_a_frozen_evaluation_split(tmp_path) -> None:
    dataset = tmp_path / "split_dataset.json"
    dataset.write_text(
        json.dumps(
            [
                {
                    "id": "cal-01",
                    "query": "What must pass before benchmark execution?",
                    "evaluation_split": "calibration",
                },
                {
                    "id": "held-01",
                    "query": "What must pass before benchmark execution?",
                    "evaluation_split": "heldout",
                },
            ]
        ),
        encoding="utf-8",
    )

    rows = load_dataset(dataset, evaluation_split="heldout")

    assert [row["id"] for row in rows] == ["held-01"]


def test_load_dataset_rejects_missing_or_unknown_requested_split(tmp_path) -> None:
    dataset = tmp_path / "invalid_split_dataset.json"
    dataset.write_text(
        json.dumps(
            [
                {"id": "missing", "query": "No split"},
                {
                    "id": "unknown",
                    "query": "Unknown split",
                    "evaluation_split": "training",
                },
            ]
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="evaluation_split"):
        load_dataset(dataset, evaluation_split="heldout")


def test_run_benchmark_persists_selected_evaluation_split(tmp_path) -> None:
    dataset = tmp_path / "split_benchmark.json"
    dataset.write_text(
        json.dumps(
            [
                {
                    "id": "cal-01",
                    "query": "What is required?",
                    "category": "development",
                    "difficulty": "medium",
                    "evaluation_split": "calibration",
                    "expected_claims": ["fixture replay is required"],
                },
                {
                    "id": "held-01",
                    "query": "What blocks benchmark execution?",
                    "category": "development",
                    "difficulty": "hard",
                    "evaluation_split": "heldout",
                    "expected_claims": ["failed fixture replay blocks benchmark"],
                },
            ]
        ),
        encoding="utf-8",
    )

    result = run_benchmark(
        dataset,
        provider="mock",
        modes=["rag", "compiled"],
        top_k=3,
        evaluation_split="heldout",
    )

    assert result["evaluation_split"] == "heldout"
    assert result["dataset_question_count"] == 1
    assert {row["question_id"] for row in result["rows"]} == {"held-01"}
    assert all(row["evaluation_split"] == "heldout" for row in result["rows"])


def test_run_benchmark_rejects_drift_from_freeze_manifest(tmp_path) -> None:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "policy.md").write_text(
        "Fixture replay must pass before benchmark execution.", encoding="utf-8"
    )
    dataset = tmp_path / "dataset.json"
    rows = [
        {
            "id": "held-01",
            "query": "What must pass before benchmark execution?",
            "category": "development",
            "difficulty": "medium",
            "evaluation_split": "heldout",
            "expected_claims": ["fixture replay must pass"],
        }
    ]
    dataset.write_text(json.dumps(rows), encoding="utf-8")
    manifest = build_semantic_freeze_manifest(
        dataset_path=dataset,
        calibration_path=dataset,
        heldout_path=dataset,
        corpus_dir=corpus,
        runtime_files=[PROJECT_ROOT / "src/gspgemma/evaluation/benchmark.py"],
        benchmark_config={
            "provider": "mock",
            "model": "gemma4:e2b",
            "think": "off",
            "top_k": 3,
            "modes": ["rag", "compiled"],
            "compiled_prompt_style": "legacy",
            "evaluation_split": "heldout",
            "protocol": COMPARABLE_PROTOCOL,
        },
    )
    manifest_path = write_semantic_freeze_manifest(
        manifest, tmp_path / "manifest.json"
    )

    result = run_benchmark(
        dataset,
        corpus_dir=corpus,
        provider="mock",
        modes=["rag", "compiled"],
        top_k=3,
        evaluation_split="heldout",
        freeze_manifest=manifest_path,
    )

    assert result["freeze_verification"]["status"] == "pass"

    dataset.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    with pytest.raises(ValueError, match="Frozen benchmark verification failed"):
        run_benchmark(
            dataset,
            corpus_dir=corpus,
            provider="mock",
            modes=["rag", "compiled"],
            top_k=3,
            evaluation_split="heldout",
            freeze_manifest=manifest_path,
        )


def test_benchmark_cli_filters_heldout_rows(tmp_path) -> None:
    dataset = tmp_path / "cli_split_benchmark.json"
    dataset.write_text(
        json.dumps(
            [
                {
                    "id": "cal-01",
                    "query": "What must pass before benchmark execution?",
                    "evaluation_split": "calibration",
                },
                {
                    "id": "held-01",
                    "query": "What must pass before benchmark execution?",
                    "evaluation_split": "heldout",
                },
            ]
        ),
        encoding="utf-8",
    )
    runner.invoke(app, ["--reports-dir", str(tmp_path), "validate-contracts"])
    runner.invoke(app, ["--reports-dir", str(tmp_path), "fixture-replay"])

    result = runner.invoke(
        app,
        [
            "--reports-dir",
            str(tmp_path),
            "benchmark",
            "--dataset",
            str(dataset),
            "--provider",
            "mock",
            "--modes",
            "rag,compiled",
            "--evaluation-split",
            "heldout",
        ],
    )

    assert result.exit_code == 0, result.output
    metrics = json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["evaluation_split"] == "heldout"
    assert metrics["dataset_question_count"] == 1
    assert {row["question_id"] for row in metrics["rows"]} == {"held-01"}


def test_run_benchmark_compares_all_modes() -> None:
    result = run_benchmark(PROJECT_ROOT / "examples" / "qa_gold.json", provider="mock")
    dataset = json.loads((PROJECT_ROOT / "examples" / "qa_gold.json").read_text(encoding="utf-8"))

    assert result["modes"] == ["raw", "rag", "compiled", "graph-compiled"]
    assert len(result["rows"]) == len(dataset) * 4
    assert {row["mode"] for row in result["rows"]} == {
        "raw",
        "rag",
        "compiled",
        "graph-compiled",
    }
    assert all(row["input_token_count"] > 0 for row in result["rows"])
    assert all(row["prompt_token_count"] > 0 for row in result["rows"])
    assert all(row["output_token_count"] > 0 for row in result["rows"])
    assert all(
        row["total_model_token_count"]
        == row["prompt_token_count"] + row["output_token_count"]
        for row in result["rows"]
    )
    assert all(row["pipeline_latency_ms"] >= row["generation_latency_ms"] for row in result["rows"])
    assert all("pipeline_timings_ms" in row for row in result["rows"])
    assert all("citation_id_validity" in row for row in result["rows"])
    assert all("claim_support_rate" in row for row in result["rows"])
    assert all("deterministic_support_audit" in row for row in result["rows"])
    assert all(
        row["deterministic_support_audit"]["unsupported_rate"]
        == row["unsupported_claim_rate"]
        for row in result["rows"]
    )
    assert all("supported_claims_per_100_input_tokens" in row for row in result["rows"])
    assert all("small_model_efficiency_score" in row for row in result["rows"])
    assert all("semantic_support_similarity" in row for row in result["rows"])
    assert all("quality_score" in row for row in result["rows"])
    assert all("quality_per_1k_total_model_tokens" in row for row in result["rows"])
    assert all("quality_content" in row for row in result["rows"])
    assert all("certainty_score" in row for row in result["rows"])
    assert all("complexity_score" in row for row in result["rows"])
    assert all("answer_unit_coverage_rate" in row for row in result["rows"])
    assert all("path_coverage" in row for row in result["rows"])
    assert all("complexity_profile" in row for row in result["rows"])
    assert all(row["complexity_profile"]["complexity_bucket"] for row in result["rows"])
    assert all("route_reason" in row for row in result["rows"])
    assert "answer_unit_coverage_rate" in result["metrics"]["compiled"]
    assert result["metrics"]["graph-compiled"]["graph_edge_support_rate"] >= 0.0
    assert result["metrics"]["compiled"]["citation_validity"] > result["metrics"]["raw"][
        "citation_validity"
    ]
    assert result["metrics"]["compiled"]["context_compression_ratio"] > result["metrics"]["raw"][
        "context_compression_ratio"
    ]
    assert any(row["contradiction_cluster_count"] > 0 for row in result["rows"])
    assert result["protocol"] == COMPARABLE_PROTOCOL
    assert all(row["protocol"] == COMPARABLE_PROTOCOL for row in result["rows"])
    assert all(row["uses_gold"] is False for row in result["rows"])
    assert all(
        row["aggregate_eligibility"]["comparable_aggregate_eligible"] is True
        for row in result["rows"]
    )


def test_expected_claims_not_passed_to_comparable_projection() -> None:
    result = run_benchmark(
        PROJECT_ROOT / "examples" / "qa_gold.json",
        provider="mock",
        protocol=COMPARABLE_PROTOCOL,
    )

    compiled_rows = [row for row in result["rows"] if row["mode"] == "compiled"]

    assert compiled_rows
    assert any(row["expected_claims"] for row in compiled_rows)
    assert all(
        not row["coverage_summary"].get("expected_terms")
        for row in compiled_rows
    )
    assert all(
        not row["coverage_summary"].get("covered_expected_terms")
        for row in compiled_rows
    )


def test_oracle_upper_bound_uses_gold_and_is_not_aggregate_eligible() -> None:
    result = run_benchmark(
        PROJECT_ROOT / "examples" / "qa_gold.json",
        provider="mock",
        protocol=ORACLE_PROTOCOL,
    )

    compiled_rows = [row for row in result["rows"] if row["mode"] == "compiled"]

    assert result["protocol"] == ORACLE_PROTOCOL
    assert all(row["uses_gold"] is True for row in result["rows"])
    assert all(
        row["aggregate_eligibility"]["comparable_aggregate_eligible"] is False
        for row in result["rows"]
    )
    assert any(
        row["coverage_summary"].get("expected_terms")
        for row in compiled_rows
    )
    assert result["metrics"]["compiled"]["quality_score"] == 0.0


def test_answer_plan_repair_eval_is_non_primary_protocol() -> None:
    result = run_benchmark(
        PROJECT_ROOT / "examples" / "qa_gold.json",
        provider="mock",
        protocol=REPAIR_EVAL_PROTOCOL,
    )

    assert result["protocol"] == REPAIR_EVAL_PROTOCOL
    assert result["uses_gold"] is False
    assert all(row["uses_gold"] is False for row in result["rows"])
    assert all(
        row["aggregate_eligibility"]["comparable_aggregate_eligible"] is False
        for row in result["rows"]
    )
    assert all(
        row["aggregate_eligibility"]["repair_eval_only"] is True
        for row in result["rows"]
    )
    assert result["metrics"]["compiled"]["quality_score"] == 0.0
    assert result["diagnostic_metrics"]["compiled"]["quality_score"] > 0.0


def test_answer_plan_repair_eval_generates_candidate_without_mutating_primary(
    monkeypatch,
) -> None:
    def incomplete_answer(**kwargs):
        return {
            "mode": kwargs["mode"],
            "provider": "mock",
            "model": "mock",
            "query": kwargs["query"],
            "answer": "Incomplete primary answer.",
            "citations": [],
            "unsupported_claims": [],
            "parse_status": "valid_json",
            "latency_ms": 0.0,
            "thinking_enabled": False,
            "thinking": "",
            "thinking_tokens_estimate": 0,
            "thinking_latency_ms": 0.0,
            "prompt_eval_count": None,
            "eval_count": None,
            "raw_provider_response": {},
            "prompt": "fake primary prompt",
        }

    monkeypatch.setattr(
        "gspgemma.evaluation.benchmark.answer_with_provider",
        incomplete_answer,
    )

    result = run_benchmark(
        PROJECT_ROOT / "examples" / "qa_gold.json",
        provider="mock",
        protocol=REPAIR_EVAL_PROTOCOL,
    )
    compiled_rows = [row for row in result["rows"] if row["mode"] == "compiled"]

    assert compiled_rows
    assert any(
        row["model_repair_attempt"]["status"] == "candidate_generated"
        for row in compiled_rows
    )
    repaired = next(
        row
        for row in compiled_rows
        if row["model_repair_attempt"]["status"] == "candidate_generated"
    )
    assert repaired["answer"] == "Incomplete primary answer."
    assert repaired["model_repair_attempt"]["applied_to_primary"] is False
    assert repaired["model_repair_attempt"]["candidate_answer"]["answer"] != repaired["answer"]
    assert repaired["model_repair_run_rate"] == 1.0
    assert repaired["model_repair_candidate_unit_coverage_rate"] >= repaired[
        "answer_unit_coverage_rate"
    ]
    assert result["metrics"]["compiled"]["model_repair_run_rate"] == 0.0
    assert result["diagnostic_metrics"]["compiled"]["model_repair_run_rate"] > 0.0


def test_non_gemma_compiled_prompt_fallback_retries_when_citations_missing(
    monkeypatch,
) -> None:
    calls: list[str] = []

    class FakeOllamaProvider:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

        def generate(self, *, mode: str, query: str, prompt: str):
            calls.append(prompt)
            if len(calls) == 1:
                return {
                    "mode": mode,
                    "provider": "ollama",
                    "model": self.kwargs["model"],
                    "query": query,
                    "answer": "The answer omitted citations.",
                    "citations": [],
                    "unsupported_claims": [],
                    "parse_status": "structured_text",
                    "latency_ms": 1.0,
                    "thinking_enabled": False,
                    "thinking": "",
                    "thinking_tokens_estimate": 0,
                    "thinking_latency_ms": 0.0,
                    "prompt_eval_count": 10,
                    "eval_count": 5,
                    "raw_provider_response": {"response": "The answer omitted citations."},
                    "prompt_sent_to_provider": prompt,
                }
            return {
                "mode": mode,
                "provider": "ollama",
                "model": self.kwargs["model"],
                "query": query,
                "answer": "The fallback answer cites evidence. [e1]",
                "citations": ["e1"],
                "unsupported_claims": [],
                "parse_status": "structured_text",
                "latency_ms": 1.0,
                "thinking_enabled": False,
                "thinking": "",
                "thinking_tokens_estimate": 0,
                "thinking_latency_ms": 0.0,
                "prompt_eval_count": 12,
                "eval_count": 6,
                "raw_provider_response": {"response": "The fallback answer cites evidence. [e1]"},
                "prompt_sent_to_provider": prompt,
            }

    monkeypatch.setattr("gspgemma.evaluation.benchmark.OllamaProvider", FakeOllamaProvider)
    projection_bundle = {
        "profile": {
            "answer_plan": {
                "task_class": "development_plan",
                "answer_shape": "ordered_units",
                "question_slots": [],
            },
            "answer_units": [
                {
                    "unit_id": "unit-001",
                    "answer_role": "plan_step",
                    "slot_label": "fallback",
                    "canonical_answer": "Fallback must cite evidence",
                    "citation_ids": ["e1"],
                    "required": True,
                }
            ],
            "claim_cards": [
                {
                    "claim_id": "claim-001",
                    "claim_text": "Fallback must cite evidence",
                    "quote": "Fallback must cite evidence.",
                    "evidence_id": "e1",
                }
            ],
        },
        "mandatory_citations": ["e1"],
    }

    answer = answer_with_provider(
        provider="ollama",
        mode="compiled",
        query="What should fallback do?",
        evidence_bundle={"evidence_items": []},
        projection_bundle=projection_bundle,
        model="qwen3:4b",
        base_url="http://localhost:11434",
        temperature=0.0,
        timeout=1.0,
        think="off",
    )

    assert len(calls) == 2
    assert "ANSWER_BLUEPRINT" in calls[0]
    assert "ANSWER_GUIDE" in calls[1]
    assert "FINAL_ANSWER_START" in calls[1]
    assert "ANSWER_UNITS" not in calls[1]
    assert "ANSWER_BLUEPRINT" not in calls[1]
    assert answer["citations"] == ["e1"]
    assert answer["prompt_fallback_attempt"]["applied_to_primary"] is True
    assert answer["prompt_fallback_attempt"]["reason"] == (
        "compiled_answer_missing_inline_citations"
    )
    assert answer["prompt_fallback_attempt"]["candidate_valid_citation_count"] == 1


def test_non_gemma_compiled_prompt_fallback_sanitizes_visible_thinking(
    monkeypatch,
) -> None:
    calls: list[str] = []

    class FakeOllamaProvider:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

        def generate(self, *, mode: str, query: str, prompt: str):
            calls.append(prompt)
            if len(calls) == 1:
                return {
                    "mode": mode,
                    "provider": "ollama",
                    "model": self.kwargs["model"],
                    "query": query,
                    "answer": "ANSWER_PLAN leaked with [fake_id]",
                    "citations": ["fake_id"],
                    "unsupported_claims": [],
                    "parse_status": "structured_text",
                    "latency_ms": 1.0,
                    "thinking_enabled": False,
                    "thinking": "",
                    "thinking_tokens_estimate": 0,
                    "thinking_latency_ms": 0.0,
                    "prompt_eval_count": 10,
                    "eval_count": 5,
                    "raw_provider_response": {"response": "ANSWER_PLAN leaked with [fake_id]"},
                    "prompt_sent_to_provider": prompt,
                }
            return {
                "mode": mode,
                "provider": "ollama",
                "model": self.kwargs["model"],
                "query": query,
                "answer": (
                    "I will think aloud [fake_id].</think>\n"
                    "FINAL_ANSWER_START\n"
                    "- Use the current policy and cite it. (e1)\n"
                    "FINAL_ANSWER_END\n"
                    "Trailing instruction text."
                ),
                "citations": ["fake_id", "e1"],
                "unsupported_claims": [],
                "parse_status": "structured_text",
                "latency_ms": 1.0,
                "thinking_enabled": False,
                "thinking": "",
                "thinking_tokens_estimate": 0,
                "thinking_latency_ms": 0.0,
                "prompt_eval_count": 12,
                "eval_count": 6,
                "raw_provider_response": {"response": "fallback"},
                "prompt_sent_to_provider": prompt,
            }

    monkeypatch.setattr("gspgemma.evaluation.benchmark.OllamaProvider", FakeOllamaProvider)
    projection_bundle = {
        "profile": {
            "answer_plan": {"task_class": "version_conflict", "question_slots": []},
            "answer_units": [
                {
                    "unit_id": "unit-001",
                    "answer_role": "plan_step",
                    "slot_label": "current policy",
                    "canonical_answer": "Use the current policy and cite it",
                    "citation_ids": ["e1"],
                    "required": True,
                }
            ],
            "claim_cards": [
                {
                    "claim_id": "claim-001",
                    "claim_text": "Use the current policy and cite it",
                    "quote": "Use the current policy and cite it.",
                    "evidence_id": "e1",
                }
            ],
        },
        "mandatory_citations": ["e1"],
    }

    answer = answer_with_provider(
        provider="ollama",
        mode="compiled",
        query="How should the contradiction be resolved?",
        evidence_bundle={"evidence_items": []},
        projection_bundle=projection_bundle,
        model="qwen3:4b",
        base_url="http://localhost:11434",
        temperature=0.0,
        timeout=1.0,
        think="off",
    )

    assert answer["answer"] == "- Use the current policy and cite it. [e1]"
    assert answer["citations"] == ["e1"]
    assert "</think>" not in answer["answer"]
    assert "FINAL_ANSWER" not in answer["answer"]
    assert answer["prompt_fallback_attempt"]["candidate_valid_citation_count"] == 1


def test_benchmark_cli_writes_reports(tmp_path) -> None:
    runner.invoke(app, ["--reports-dir", str(tmp_path), "validate-contracts"])
    runner.invoke(app, ["--reports-dir", str(tmp_path), "fixture-replay"])

    result = runner.invoke(
        app,
        [
            "--reports-dir",
            str(tmp_path),
            "benchmark",
            "--dataset",
            str(PROJECT_ROOT / "examples" / "qa_gold.json"),
            "--provider",
            "mock",
        ],
    )

    assert result.exit_code == 0
    metrics = json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8"))
    assert set(metrics["metrics"]) == {"raw", "rag", "compiled", "graph-compiled"}
    assert "metrics_by_category" in metrics
    assert "metrics_by_difficulty" in metrics
    assert "complexity_stress" in metrics
    assert "gsp_scope_overview" in metrics
    assert (tmp_path / "comparison.csv").read_text(encoding="utf-8").startswith(
        "question_id,category,development_type,difficulty,evaluation_split,mode"
    )
    markdown = (tmp_path / "benchmark.md").read_text(encoding="utf-8")
    assert "# GSP-Gemma Benchmark" in markdown
    assert "## Aggregate By Category" in markdown
    assert "## GSP Scope Overview" in markdown
    assert "## Complexity Stress Test" in markdown
    assert "## Aggregate By Difficulty" in markdown
    assert "## Small Model Efficiency" in markdown
    assert "| compiled |" in markdown
    assert "| graph-compiled |" in markdown
    assert "Graph-compiled quality delta vs compiled" in markdown
    assert "contradictions" in markdown
    assert "claim support" in markdown
    assert "semantic support" in markdown
    assert (tmp_path / "REPORT_COMPILED_FAILURE_BREAKDOWN.md").exists()
    assert (tmp_path / "REPORT_COMPILED_LOSS_AUDIT.md").exists()
    assert (tmp_path / "REPORT_COMPILED_SUPERIORITY.md").exists()
    assert (tmp_path / "REPORT_COMPLEXITY_BENCHMARK.md").exists()
    assert (tmp_path / "REPORT_GRAPH_ROUTER.md").exists()
    assert (tmp_path / "REPORT_FORMAT_ABLATION.md").exists()
    assert (tmp_path / "REPORT_GSP_STRESS_BENCHMARK.md").exists()
    assert (tmp_path / "REPORT_VERSION_CONFLICT_AUDIT.md").exists()
    assert (tmp_path / "preflight_report.json").exists()
    assert (tmp_path / "metric_policies_report.json").exists()
    assert (tmp_path / "win_pairing_report.json").exists()
    assert (tmp_path / "gate_inventory_report.json").exists()
    assert (tmp_path / "prompt_lineage_report.json").exists()
    assert (tmp_path / "compiled_query_envelope.json").exists()
    assert (tmp_path / "provider_plan.json").exists()
    assert (tmp_path / "compiled_result_rows.jsonl").exists()
    assert (tmp_path / "compiled_answer_plan.json").exists()
    assert (tmp_path / "REPORT_COMPILED_QUERY_ENGINE.md").exists()
    assert "not_retrieved" in (tmp_path / "REPORT_COMPILED_FAILURE_BREAKDOWN.md").read_text(
        encoding="utf-8"
    )
    assert "claim_card_underinformative" in (
        tmp_path / "REPORT_COMPILED_LOSS_AUDIT.md"
    ).read_text(encoding="utf-8")
    assert "Compiled Superiority Report" in (
        tmp_path / "REPORT_COMPILED_SUPERIORITY.md"
    ).read_text(encoding="utf-8")
    assert "complexity profile" in (tmp_path / "REPORT_COMPLEXITY_BENCHMARK.md").read_text(
        encoding="utf-8"
    )
    preflight = json.loads((tmp_path / "preflight_report.json").read_text(encoding="utf-8"))
    assert preflight["status"] == "pass"
    provider_plan = json.loads((tmp_path / "provider_plan.json").read_text(encoding="utf-8"))
    assert provider_plan["items"]
    assert "runtime_gold_visible" in (
        tmp_path / "compiled_query_envelope.json"
    ).read_text(encoding="utf-8")


def test_benchmark_writes_model_runs_jsonl(tmp_path) -> None:
    runner.invoke(app, ["--reports-dir", str(tmp_path), "validate-contracts"])
    runner.invoke(app, ["--reports-dir", str(tmp_path), "fixture-replay"])

    result = runner.invoke(
        app,
        [
            "--reports-dir",
            str(tmp_path),
            "benchmark",
            "--dataset",
            str(PROJECT_ROOT / "examples" / "qa_gold.json"),
            "--provider",
            "mock",
        ],
    )

    assert result.exit_code == 0
    runs_path = tmp_path / "model_runs.jsonl"
    rows = [
        json.loads(line)
        for line in runs_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert rows
    assert {"question_id", "mode", "provider", "prompt", "answer", "latency_ms"} <= set(
        rows[0]
    )


def test_benchmark_writes_formal_rows_and_model_runs_reports(tmp_path) -> None:
    runner.invoke(app, ["--reports-dir", str(tmp_path), "validate-contracts"])
    runner.invoke(app, ["--reports-dir", str(tmp_path), "fixture-replay"])

    result = runner.invoke(
        app,
        [
            "--reports-dir",
            str(tmp_path),
            "benchmark",
            "--dataset",
            str(PROJECT_ROOT / "examples" / "qa_gold.json"),
            "--provider",
            "mock",
        ],
    )

    assert result.exit_code == 0
    formal_rows = [
        json.loads(line)
        for line in (tmp_path / "benchmark_rows.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    model_runs_report = json.loads((tmp_path / "model_runs.json").read_text(encoding="utf-8"))

    assert formal_rows
    assert model_runs_report["report_id"] == "model_runs_report"
    assert model_runs_report["model_runs"]
    assert {
        "row_id",
        "question_id",
        "mode",
        "protocol",
        "model_run_id",
        "row_payload",
        "prompt_render",
        "model_output_hash",
        "aggregate_eligibility",
        "repair_attempt",
        "model_repair_attempt",
        "post_hoc_evaluation",
    } <= set(formal_rows[0])
    row_payload_json = json.dumps(formal_rows[0]["row_payload"], sort_keys=True)
    assert "expected_claims" not in row_payload_json
    assert "complexity_profile" in formal_rows[0]
    assert "graph_router" in formal_rows[0]
    assert formal_rows[0]["row_payload"]["gold_visible_to_runtime"] is False
    assert formal_rows[0]["aggregate_eligibility"]["comparable_aggregate_eligible"] is True
    assert formal_rows[0]["model_output_hash"].startswith("sha256:")
    compiled_payloads = [
        row["row_payload"]
        for row in formal_rows
        if row["mode"] == "compiled"
    ]
    assert compiled_payloads
    assert compiled_payloads[0]["answer_contract"]["required_unit_count"] == len(
        compiled_payloads[0]["answer_units"]
    )
    assert compiled_payloads[0]["answer_skeleton"]["steps"]
    assert compiled_payloads[0]["post_answer_verification"]["status"] in {
        "pass",
        "fail",
    }
    assert "repair_units" in compiled_payloads[0]
    assert "model_repair_attempt_ref" in compiled_payloads[0]


def test_benchmark_cli_accepts_portfolio_corpus_and_sqlite_store(tmp_path) -> None:
    runner.invoke(app, ["--reports-dir", str(tmp_path), "validate-contracts"])
    runner.invoke(app, ["--reports-dir", str(tmp_path), "fixture-replay"])

    result = runner.invoke(
        app,
        [
            "--reports-dir",
            str(tmp_path),
            "benchmark",
            "--dataset",
            str(PROJECT_ROOT / "examples" / "portfolio_qa_gold.json"),
            "--corpus-dir",
            str(PROJECT_ROOT / "examples" / "portfolio_corpus"),
            "--store",
            "sqlite",
            "--provider",
            "mock",
        ],
    )

    assert result.exit_code == 0
    metrics = json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8"))
    dataset = json.loads(
        (PROJECT_ROOT / "examples" / "portfolio_qa_gold.json").read_text(encoding="utf-8")
    )
    assert metrics["checked_count"] == len(dataset) * 4
    assert (tmp_path / "corpus.sqlite").exists()


def test_benchmark_reports_category_metrics_for_eval_corpus_v2(tmp_path) -> None:
    runner.invoke(app, ["--reports-dir", str(tmp_path), "validate-contracts"])
    runner.invoke(app, ["--reports-dir", str(tmp_path), "fixture-replay"])

    result = runner.invoke(
        app,
        [
            "--reports-dir",
            str(tmp_path),
            "benchmark",
            "--dataset",
            str(PROJECT_ROOT / "examples" / "qa_gold_v2.json"),
            "--corpus-dir",
            str(PROJECT_ROOT / "examples" / "eval_corpus_v2"),
            "--store",
            "sqlite",
            "--provider",
            "mock",
        ],
    )

    assert result.exit_code == 0, result.output
    metrics = json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8"))
    categories = set(metrics["metrics_by_category"])
    assert {
        "direct",
        "multi_hop",
        "contradiction",
        "insufficient_evidence",
        "negative_constraint",
        "version_conflict",
    } <= categories
    assert metrics["checked_count"] >= 72
    depth_report = (tmp_path / "REPORT_QUESTION_DEPTH_AUDIT.md").read_text(
        encoding="utf-8"
    )
    assert "Question Depth Audit" in depth_report
    assert "short_answer" in depth_report
    assert "development ratio" in depth_report


def test_development_benchmark_dataset_has_development_depth(tmp_path) -> None:
    dataset = json.loads(
        (PROJECT_ROOT / "examples" / "qa_development.json").read_text(encoding="utf-8")
    )
    dev_types = {row.get("development_type") for row in dataset}
    counts = {
        development_type: sum(
            1 for row in dataset if row.get("development_type") == development_type
        )
        for development_type in DEVELOPMENT_TYPE_TARGETS
    }

    assert len(dataset) == EXACT_DISTRIBUTION_TOTAL
    assert counts == DEVELOPMENT_TYPE_TARGETS
    assert {
        "implementation_planning",
        "e2e_audit",
        "failure_diagnosis",
        "fix_prioritization",
        "recruiter_explanation",
        "insufficient_evidence",
        "route_comparison",
        "constraint_decision",
        "multi_stage_plan",
        "version_contradiction",
    } <= dev_types
    assert all(len(row.get("expected_claims", [])) >= 5 for row in dataset)
    benchmark_dataset = write_development_subset(tmp_path)

    runner.invoke(app, ["--reports-dir", str(tmp_path), "validate-contracts"])
    runner.invoke(app, ["--reports-dir", str(tmp_path), "fixture-replay"])

    result = runner.invoke(
        app,
        [
            "--reports-dir",
            str(tmp_path),
            "benchmark",
            "--dataset",
            str(benchmark_dataset),
            "--corpus-dir",
            str(PROJECT_ROOT / "examples" / "eval_corpus_v2"),
            "--store",
            "sqlite",
            "--provider",
            "mock",
            "--top-k",
            "8",
        ],
    )

    assert result.exit_code == 0, result.output
    metrics = json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8"))
    assert "development" in metrics["metrics_by_category"]
    depth_report = (tmp_path / "REPORT_QUESTION_DEPTH_AUDIT.md").read_text(
        encoding="utf-8"
    )
    assert "verdict: `development_heavy`" in depth_report
    assert "development ratio: `1.0`" in depth_report
    assert metrics["metrics"]["compiled"]["answer_unit_coverage_rate"] >= 0.6
    compiled_rows = [row for row in metrics["rows"] if row["mode"] == "compiled"]
    assert all(row["model_primary_answer"] for row in compiled_rows)
    assert all(
        row["compiled_finalization"]["applied_to_primary"] is False
        for row in compiled_rows
    )
    assert any(row["system_final_candidate"] for row in compiled_rows)
    signal_audit = (tmp_path / "REPORT_DEVELOPMENT_SIGNAL_AUDIT.md").read_text(
        encoding="utf-8"
    )
    assert "Development Signal Audit" in signal_audit
    assert "bloqueo de fuga de datos esperados/gold" in signal_audit
    assert "runtime comparable: `no gold visible`" in signal_audit
    assert "development_type" in metrics["rows"][0]
    assert "development_type" in (tmp_path / "comparison.csv").read_text(
        encoding="utf-8"
    ).splitlines()[0]
    first_formal_row = json.loads(
        (tmp_path / "benchmark_rows.jsonl").read_text(encoding="utf-8").splitlines()[0]
    )
    assert "development_type" in first_formal_row


def test_development_deep_audit_and_expected_gap_reports_are_written(tmp_path) -> None:
    benchmark_dataset = write_development_subset(tmp_path)
    runner.invoke(app, ["--reports-dir", str(tmp_path), "validate-contracts"])
    runner.invoke(app, ["--reports-dir", str(tmp_path), "fixture-replay"])

    result = runner.invoke(
        app,
        [
            "--reports-dir",
            str(tmp_path),
            "benchmark",
            "--dataset",
            str(benchmark_dataset),
            "--corpus-dir",
            str(PROJECT_ROOT / "examples" / "eval_corpus_v2"),
            "--store",
            "sqlite",
            "--provider",
            "mock",
            "--top-k",
            "8",
        ],
    )

    assert result.exit_code == 0, result.output
    deep_audit = (tmp_path / "REPORT_DEVELOPMENT_SIGNAL_DEEP_AUDIT.md").read_text(
        encoding="utf-8"
    )
    gap_report = (tmp_path / "REPORT_EXPECTED_SUPPORT_GAP_ANALYSIS.md").read_text(
        encoding="utf-8"
    )
    benchmark = (tmp_path / "benchmark.md").read_text(encoding="utf-8")
    superiority = (tmp_path / "REPORT_COMPILED_SUPERIORITY.md").read_text(
        encoding="utf-8"
    )

    assert "Development Signal Deep Audit" in deep_audit
    assert "Model Consistency" in deep_audit
    assert "reduces dependence on model size" in deep_audit
    assert "What This Does Not Prove" in deep_audit
    assert "Critical Rows Where RAG Wins Or Ties" in deep_audit
    assert "development_type" in deep_audit
    assert "Expected Support Gap Analysis" in gap_report
    for reason in [
        "not_retrieved",
        "retrieved_not_extracted",
        "extracted_not_selected",
        "selected_not_answered",
        "answered_not_cited",
        "semantic_paraphrase_missed",
        "granularity_mismatch",
        "planner_coverage_gap",
    ]:
        assert reason in gap_report
    assert "semantic_possible_match" in gap_report
    assert "answer_unit_coverage_rate" in benchmark
    assert "RAG: `N/A`" in benchmark
    assert "development_type" in superiority


def test_development_comparable_runtime_does_not_expose_gold(tmp_path) -> None:
    benchmark_dataset = write_development_subset(tmp_path)
    runner.invoke(app, ["--reports-dir", str(tmp_path), "validate-contracts"])
    runner.invoke(app, ["--reports-dir", str(tmp_path), "fixture-replay"])

    result = runner.invoke(
        app,
        [
            "--reports-dir",
            str(tmp_path),
            "benchmark",
            "--dataset",
            str(benchmark_dataset),
            "--corpus-dir",
            str(PROJECT_ROOT / "examples" / "eval_corpus_v2"),
            "--store",
            "sqlite",
            "--provider",
            "mock",
            "--top-k",
            "8",
        ],
    )

    assert result.exit_code == 0, result.output
    metrics = json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8"))
    compiled_rows = [row for row in metrics["rows"] if row["mode"] == "compiled"]

    assert compiled_rows
    for row in compiled_rows:
        assert row["uses_gold"] is False
        assert row["expected_claims_role"] == "post_hoc_evaluation_only"
        coverage = (
            row.get("bundle_snapshot", {})
            .get("projection_bundle", {})
            .get("profile", {})
            .get("coverage_summary", {})
        )
        assert coverage.get("expected_terms", []) == []
        assert coverage.get("covered_expected_terms", []) == []


def test_benchmark_matrix_runs_mock_experiment_and_writes_reports(tmp_path) -> None:
    runner.invoke(app, ["--reports-dir", str(tmp_path), "validate-contracts"])
    runner.invoke(app, ["--reports-dir", str(tmp_path), "fixture-replay"])

    result = runner.invoke(
        app,
        [
            "--reports-dir",
            str(tmp_path),
            "benchmark-matrix",
            "--dataset",
            str(PROJECT_ROOT / "examples" / "qa_gold.json"),
            "--provider",
            "mock",
            "--models",
            "mock",
            "--thinking-modes",
            "off",
            "--top-k",
            "8",
        ],
    )

    assert result.exit_code == 0, result.output
    matrix_root = tmp_path / "matrix"
    metrics = json.loads((matrix_root / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["experiments"]
    assert metrics["top_k"] == 8
    assert metrics["metrics_by_experiment"]
    assert metrics["rows"][0]["experiment_id"] == "mock__think_off"
    assert "GSP Scope By Experiment" in (matrix_root / "benchmark.md").read_text(
        encoding="utf-8"
    )


def test_run_benchmark_matrix_skips_missing_ollama_model(monkeypatch) -> None:
    monkeypatch.setattr(
        "gspgemma.evaluation.benchmark.list_available_models",
        lambda **kwargs: {"gemma2:2b"},
    )

    result = run_benchmark_matrix(
        PROJECT_ROOT / "examples" / "qa_gold.json",
        provider="ollama",
        models=["gemma4:e2b"],
        thinking_modes=["off", "on"],
        skip_missing_models=True,
    )

    assert result["rows"] == []
    assert result["skipped"][0]["model"] == "gemma4:e2b"


def test_claim_support_rate_requires_cited_supporting_text() -> None:
    evidence_bundle = {
        "evidence_items": [
            {
                "evidence_id": "e1",
                "text": "The current default local model is gemma2:2b.",
            }
        ]
    }
    projection_bundle = {
        "profile": {
            "claim_cards": [
                {
                    "evidence_id": "e1",
                    "claim_text": "The current default local model is gemma2:2b.",
                    "quote": "The current default local model is gemma2:2b.",
                }
            ]
        }
    }

    supported = claim_support_rate(
        mode="compiled",
        answer={
            "answer": "The current default local model is gemma2:2b.",
            "citations": ["e1"],
        },
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )
    unsupported = claim_support_rate(
        mode="compiled",
        answer={
            "answer": "The current default local model is qwen2.5:3b.",
            "citations": ["e1"],
        },
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )

    assert supported == 1.0
    assert unsupported == 0.0


def test_claim_supported_by_text_accepts_distributed_citation_support() -> None:
    claim = (
        "Contract validation, fixture replay, and upstream hash verification "
        "must pass for valid publication."
    )
    supports = [
        "Contract validation must pass before any benchmark report is accepted for publication.",
        "Fixture replay must pass before benchmark execution is considered valid.",
        "Upstream hash verification must pass before release tagging.",
    ]

    assert claim_supported_by_text(claim, supports) is True


def test_direct_answer_rate_accepts_clean_enumeration_lists() -> None:
    answer = (
        "- Authentication cannot be implemented.\n"
        "- MT5 trading execution cannot be implemented.\n"
        "- Long term memory cannot be implemented.\n"
        "- Distributed runtime cannot be implemented."
    )

    assert direct_answer_rate(answer) == 1.0


def test_post_answer_verifier_and_repair_preserve_primary_answer() -> None:
    projection_bundle = {
        "mandatory_citations": ["e1", "e2"],
        "profile": {
            "answer_units": [
                {
                    "unit_id": "unit-001",
                    "required": True,
                    "claim_text": "The compiler validates bundles.",
                    "citation_ids": ["e1"],
                },
                {
                    "unit_id": "unit-002",
                    "required": True,
                    "claim_text": "The UI shows trace evidence.",
                    "citation_ids": ["e2"],
                },
            ]
        },
    }
    primary_answer = {
        "answer": "The compiler validates bundles.",
        "citations": ["e1"],
        "unsupported_claims": [],
    }

    verification = verify_answer_units(
        answer=primary_answer,
        projection_bundle=projection_bundle,
    )
    repair = build_repair_attempt(
        answer=primary_answer,
        projection_bundle=projection_bundle,
        verification=verification,
    )

    assert verification["status"] == "fail"
    assert verification["covered_unit_count"] == 1
    assert verification["uncovered_units"][0]["unit_id"] == "unit-002"
    assert repair["status"] == "candidate_generated"
    assert repair["applied_to_primary"] is False
    assert repair["candidate_answer"]["answer"] != primary_answer["answer"]
    assert "The UI shows trace evidence" in repair["candidate_answer"]["answer"]
    assert primary_answer["answer"] == "The compiler validates bundles."
    assert repair["candidate_unit_coverage_rate"] == 1.0


def test_model_repair_prompt_is_missing_units_only() -> None:
    prompt = build_model_repair_prompt(
        mode="compiled",
        query="Where can I inspect prompts?",
        projection_bundle={
            "mandatory_citations": ["e1", "e2"],
            "profile": {
                "answer_units": [
                    {"unit_id": "unit-001", "claim_text": "already covered"},
                    {"unit_id": "unit-002", "claim_text": "missing claim"},
                ]
            },
        },
        primary_answer={
            "answer": "Already covered.",
            "citations": ["e1"],
            "unsupported_claims": [],
        },
        verification={
            "uncovered_units": [
                {
                    "unit_id": "unit-002",
                    "claim_text": "The final prompt is visible in model_runs.jsonl",
                    "citation_ids": ["e2"],
                }
            ],
            "invalid_citations": [],
        },
    )

    assert "missing_units_only" in prompt
    assert "required_append_sentences" in prompt
    assert "The final prompt is visible in model_runs.jsonl" in prompt
    assert "allowed_answer_units" not in prompt
    assert "already covered" not in prompt


def test_compiled_prompt_uses_single_compact_packet_representation() -> None:
    projection_bundle = {
        "mandatory_citations": ["e1"],
        "injected_blocks": [],
        "uncertainty_notes": [],
        "output_contract": {"required_fields": ["answer", "citations", "unsupported_claims"]},
        "profile": {
            "answer_plan": {
                "task_class": "direct_lookup",
                "answer_shape": "short_answer",
                "question_slots": [{"slot_id": "slot-001", "label": "compiler"}],
            },
            "answer_contract": {"required_unit_count": 1},
            "answer_skeleton": {"steps": []},
            "answer_units": [
                {
                    "unit_id": "unit-001",
                    "order": 1,
                    "claim_text": "The compiler validates selected claim cards",
                    "citation_ids": ["e1"],
                    "required": True,
                }
            ],
            "claim_cards": [
                {
                    "claim_id": "c1",
                    "claim_text": "The compiler validates selected claim cards",
                    "quote": "The compiler validates selected claim cards",
                    "evidence_id": "e1",
                }
            ],
        },
    }

    prompt = build_prompt(
        mode="compiled",
        query="What does the compiler validate?",
        evidence_bundle={"evidence_items": []},
        projection_bundle=projection_bundle,
        compiled_prompt_style="compact",
    )

    assert "COMPILED_PACKET_V1" in prompt
    assert "UNITS:" in prompt
    assert "ANSWER_PLAN" not in prompt
    assert "ANSWER_BLUEPRINT" not in prompt
    assert "REQUIRED_UNITS" not in prompt
    assert "CLAIM_CARDS" not in prompt
    assert "The compiler validates selected claim cards" in prompt
    assert "Return strict JSON ONLY" not in prompt


def test_compiled_finalizer_applies_deterministic_repair_without_gold() -> None:
    projection_bundle = {
        "mandatory_citations": ["e1", "e2"],
        "profile": {
            "answer_units": [
                {
                    "unit_id": "unit-001",
                    "required": True,
                    "claim_text": "The compiler validates bundles",
                    "citation_ids": ["e1"],
                },
                {
                    "unit_id": "unit-002",
                    "required": True,
                    "claim_text": "The UI shows trace evidence",
                    "citation_ids": ["e2"],
                },
            ]
        },
    }
    primary = {
        "answer": "The compiler validates bundles [e1].",
        "citations": ["e1"],
        "unsupported_claims": [],
        "parse_status": "structured_text",
    }

    final = finalize_compiled_answer(answer=primary, projection_bundle=projection_bundle)

    assert final["answer"] != primary["answer"]
    assert "The UI shows trace evidence [e2]." in final["answer"]
    assert final["citations"] == ["e1", "e2"]
    assert final["compiled_finalization"]["applied_to_primary"] is True
    assert final["compiled_finalization"]["source"] == "deterministic_no_gold"


def test_compiled_finalizer_strips_internal_unit_markers() -> None:
    projection_bundle = {
        "mandatory_citations": ["e1"],
        "profile": {
            "answer_units": [
                {
                    "unit_id": "unit-001",
                    "required": True,
                    "claim_text": "Current release policy blocks publication",
                    "citation_ids": ["e1"],
                },
            ]
        },
    }
    primary = {
        "answer": "Current release policy blocks publication [e1]. [UNIT_001]",
        "citations": ["e1", "UNIT_001"],
        "unsupported_claims": [],
        "parse_status": "structured_text",
    }

    final = finalize_compiled_answer(answer=primary, projection_bundle=projection_bundle)

    assert "[UNIT_001]" not in final["answer"]
    assert final["citations"] == ["e1"]
    assert final["compiled_finalization"]["status"] == "not_needed"


def test_preflight_fails_when_finalizer_changed_primary_answer(tmp_path) -> None:
    result = {
        "generated_at": "2026-08-11T00:00:00Z",
        "rows": [
            {
                "mode": "compiled",
                "prompt": "compiled prompt",
                "claim_cards": [{"claim_id": "claim-1"}],
                "route_reason": {"reason": "development"},
                "complexity_profile": {"complexity_bucket": "medium"},
                "uses_gold": False,
                "answer": "System-final answer with appended evidence [e2].",
                "primary_answer_before_finalization": {
                    "answer": "Model-primary answer [e1].",
                    "citations": ["e1"],
                },
                "compiled_finalization": {
                    "status": "applied",
                    "applied_to_primary": True,
                },
                "post_answer_verification": {"primary_answer_preserved": True},
            }
        ],
    }

    path = write_preflight_report(result, tmp_path)
    payload = json.loads(path.read_text(encoding="utf-8"))
    gate = next(item for item in payload["gates"] if item["gate_id"] == "RI-04")

    assert payload["status"] == "fail"
    assert gate["status"] == "fail"


def test_comparable_final_candidate_does_not_replace_model_primary() -> None:
    projection_bundle = {
        "mandatory_citations": ["e1", "e2"],
        "profile": {
            "answer_units": [
                {
                    "unit_id": "unit-001",
                    "required": True,
                    "claim_text": "The compiler validates bundles",
                    "citation_ids": ["e1"],
                },
                {
                    "unit_id": "unit-002",
                    "required": True,
                    "claim_text": "The UI exposes traces",
                    "citation_ids": ["e2"],
                },
            ]
        },
    }
    primary = {
        "answer": "The compiler validates bundles [e1].",
        "citations": ["e1"],
        "unsupported_claims": [],
        "parse_status": "structured_text",
    }

    staged = stage_compiled_final_candidate(
        answer=primary,
        projection_bundle=projection_bundle,
    )

    assert staged["answer"] == primary["answer"]
    assert staged["citations"] == primary["citations"]
    assert staged["model_primary_answer"]["answer"] == primary["answer"]
    assert "The UI exposes traces [e2]." in staged["system_final_candidate"]["answer"]
    assert staged["compiled_finalization"]["applied_to_primary"] is False
    assert staged["compiled_finalization"]["candidate_generated"] is True


def test_efficiency_score_rewards_supported_compressed_structured_outputs() -> None:
    high_workload = prompt_workload_score(
        mode="raw",
        input_tokens=160,
        contradiction_cluster_count=1,
        projection_bundle={"profile": {}},
    )
    low_workload = prompt_workload_score(
        mode="compiled",
        input_tokens=40,
        contradiction_cluster_count=0,
        projection_bundle={"profile": {"claim_cards": [{"claim_text": "supported"}]}},
    )

    raw_score = small_model_efficiency_score(
        support_rate=0.25,
        compression=1.0,
        valid_json=1.0,
        direct_answer=0.0,
        workload=high_workload,
    )
    compiled_score = small_model_efficiency_score(
        support_rate=1.0,
        compression=4.0,
        valid_json=1.0,
        direct_answer=1.0,
        workload=low_workload,
    )

    assert low_workload < high_workload
    assert compiled_score > raw_score


def test_inline_citations_do_not_make_supported_claims_unsupported() -> None:
    evidence_bundle = {
        "evidence_items": [
            {
                "evidence_id": "e1",
                "text": (
                    "Publication should wait until README, CI, reports, "
                    "and Trace Explorer tell the same story."
                ),
            }
        ]
    }
    projection_bundle = {
        "profile": {
            "claim_cards": [
                {
                    "evidence_id": "e1",
                    "claim_text": (
                        "Publication should wait until README, CI, reports, "
                        "and Trace Explorer tell the same story."
                    ),
                    "quote": (
                        "Publication should wait until README, CI, reports, "
                        "and Trace Explorer tell the same story."
                    ),
                }
            ]
        }
    }

    assert (
        claim_support_rate(
            mode="compiled",
            answer={
                "answer": (
                    "Publication should wait until README, CI, reports, "
                    "and Trace Explorer tell the same story [e1]."
                ),
                "citations": ["e1"],
            },
            evidence_bundle=evidence_bundle,
            projection_bundle=projection_bundle,
        )
        == 1.0
    )


def test_compiled_claim_support_uses_canonical_answer_units() -> None:
    evidence_bundle = {
        "evidence_items": [
            {
                "evidence_id": "e1",
                "text": "The SQLite database stores documents in a `documents` table.",
            }
        ]
    }
    projection_bundle = {
        "profile": {
            "claim_cards": [
                {
                    "evidence_id": "e1",
                    "claim_text": (
                        "The SQLite database stores documents in a `documents` table."
                    ),
                    "quote": "The SQLite database stores documents in a `documents` table.",
                }
            ],
            "answer_units": [
                {
                    "canonical_answer": "documents: `documents` table",
                    "claim_text": (
                        "The SQLite database stores documents in a `documents` table."
                    ),
                    "quote": "The SQLite database stores documents in a `documents` table.",
                    "citation_ids": ["e1"],
                }
            ],
        }
    }

    assert (
        claim_support_rate(
            mode="compiled",
            answer={
                "answer": "Documents are held in the `documents` table [e1].",
                "citations": ["e1"],
            },
            evidence_bundle=evidence_bundle,
            projection_bundle=projection_bundle,
        )
        == 1.0
    )
