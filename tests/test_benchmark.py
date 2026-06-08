from __future__ import annotations

import json

from typer.testing import CliRunner

from gspgemma.cli import app
from gspgemma.evaluation.benchmark import run_benchmark
from gspgemma.paths import PROJECT_ROOT

runner = CliRunner()


def test_run_benchmark_compares_all_modes() -> None:
    result = run_benchmark(PROJECT_ROOT / "examples" / "qa_gold.json", provider="mock")
    dataset = json.loads((PROJECT_ROOT / "examples" / "qa_gold.json").read_text(encoding="utf-8"))

    assert result["modes"] == ["raw", "rag", "compiled"]
    assert len(result["rows"]) == len(dataset) * 3
    assert {row["mode"] for row in result["rows"]} == {"raw", "rag", "compiled"}
    assert all(row["input_token_count"] > 0 for row in result["rows"])
    assert result["metrics"]["compiled"]["citation_validity"] > result["metrics"]["raw"][
        "citation_validity"
    ]
    assert result["metrics"]["compiled"]["context_compression_ratio"] > result["metrics"]["raw"][
        "context_compression_ratio"
    ]
    assert any(row["contradiction_cluster_count"] > 0 for row in result["rows"])


def test_benchmark_cli_writes_reports() -> None:
    result = runner.invoke(
        app,
        [
            "benchmark",
            "--dataset",
            str(PROJECT_ROOT / "examples" / "qa_gold.json"),
            "--provider",
            "mock",
        ],
    )

    assert result.exit_code == 0
    metrics = json.loads((PROJECT_ROOT / "reports" / "metrics.json").read_text(encoding="utf-8"))
    assert set(metrics["metrics"]) == {"raw", "rag", "compiled"}
    assert (PROJECT_ROOT / "reports" / "comparison.csv").read_text(encoding="utf-8").startswith(
        "question_id,mode"
    )
    markdown = (PROJECT_ROOT / "reports" / "benchmark.md").read_text(encoding="utf-8")
    assert "# GSP-Gemma Benchmark" in markdown
    assert "| compiled |" in markdown
    assert "contradictions" in markdown
