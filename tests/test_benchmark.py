from __future__ import annotations

import json

from typer.testing import CliRunner

from gspgemma.cli import app
from gspgemma.evaluation.benchmark import (
    claim_support_rate,
    prompt_workload_score,
    run_benchmark,
    run_benchmark_matrix,
    small_model_efficiency_score,
)
from gspgemma.paths import PROJECT_ROOT

runner = CliRunner()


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
    assert all("citation_id_validity" in row for row in result["rows"])
    assert all("claim_support_rate" in row for row in result["rows"])
    assert all("supported_claims_per_100_input_tokens" in row for row in result["rows"])
    assert all("small_model_efficiency_score" in row for row in result["rows"])
    assert all("semantic_support_similarity" in row for row in result["rows"])
    assert all("quality_score" in row for row in result["rows"])
    assert all("certainty_score" in row for row in result["rows"])
    assert all("complexity_score" in row for row in result["rows"])
    assert all("path_coverage" in row for row in result["rows"])
    assert result["metrics"]["graph-compiled"]["graph_edge_support_rate"] >= 0.0
    assert result["metrics"]["compiled"]["citation_validity"] > result["metrics"]["raw"][
        "citation_validity"
    ]
    assert result["metrics"]["compiled"]["context_compression_ratio"] > result["metrics"]["raw"][
        "context_compression_ratio"
    ]
    assert any(row["contradiction_cluster_count"] > 0 for row in result["rows"])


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
        "question_id,category,difficulty,mode"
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
        ],
    )

    assert result.exit_code == 0, result.output
    matrix_root = tmp_path / "matrix"
    metrics = json.loads((matrix_root / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["experiments"]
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
