from __future__ import annotations

import json

from typer.testing import CliRunner

from gspgemma.cli import app

runner = CliRunner()


def test_inspect_corpus_writes_auditable_json_and_html(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("GSPGEMMA_REPORTS_DIR", str(tmp_path))

    result = runner.invoke(
        app,
        [
            "inspect-corpus",
            "--corpus-dir",
            "examples/eval_corpus_v2",
            "--store",
            "sqlite",
        ],
    )

    assert result.exit_code == 0, result.output
    report = json.loads((tmp_path / "corpus_inspection.json").read_text(encoding="utf-8"))
    html = (tmp_path / "corpus_inspection.html").read_text(encoding="utf-8")

    assert report["status"] == "pass"
    assert report["store"] == "sqlite"
    assert report["document_count"] >= 16
    assert report["chunk_count"] >= 80
    assert report["documents"]
    assert report["chunks"]
    assert "Stored Documents" in html
    assert "Stored Chunks" in html
    assert report["chunks"][0]["chunk_id"] in html


def test_trace_writes_query_prompts_answers_bundles_and_html(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("GSPGEMMA_REPORTS_DIR", str(tmp_path))
    query = (
        "How does a reviewer connect stored chunks, retrieved evidence, "
        "and final model prompts?"
    )

    result = runner.invoke(
        app,
        [
            "trace",
            "--query",
            query,
            "--corpus-dir",
            "examples/eval_corpus_v2",
            "--store",
            "sqlite",
            "--provider",
            "mock",
        ],
    )

    assert result.exit_code == 0, result.output
    trace = json.loads((tmp_path / "trace.json").read_text(encoding="utf-8"))
    html = (tmp_path / "trace.html").read_text(encoding="utf-8")

    assert trace["status"] == "pass"
    assert trace["query"] == query
    assert trace["retrieval"]["evidence_items"]
    assert "evidence_bundle" in trace["bundles"]
    assert "compilation_bundle" in trace["bundles"]
    assert "task_projection_bundle" in trace["bundles"]
    assert "graph_retrieval" in trace["bundles"]
    assert "graph_task_projection_bundle" in trace["bundles"]

    modes = {mode_trace["mode"]: mode_trace for mode_trace in trace["mode_traces"]}
    assert set(modes) == {"raw", "rag", "compiled", "graph-compiled"}
    for mode_trace in modes.values():
        assert "Final Prompt Sent To Provider" in html
        assert mode_trace["answer"]["text"]
        assert "citation_validity" in mode_trace["metrics"]
    assert "Return strict JSON" in modes["rag"]["prompt"]
    assert "Return strict JSON" not in modes["compiled"]["prompt"]
    assert "REQUIRED_UNITS" in modes["compiled"]["prompt"]
    assert modes["compiled"]["input_context"]["kind"] == "task_projection_bundle"
    assert modes["graph-compiled"]["input_context"]["kind"] == "graph_task_packet"
    assert trace["bundles"]["graph_retrieval"]["path_cards"]


def test_benchmark_writes_navigable_trace_index(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("GSPGEMMA_REPORTS_DIR", str(tmp_path))
    traces_dir = tmp_path / "benchmark_traces"
    traces_dir.mkdir()
    (traces_dir / "stale.html").write_text("old", encoding="utf-8")

    for command in [
        ["validate-contracts"],
        ["fixture-replay"],
        [
            "benchmark",
            "--dataset",
            "examples/qa_gold_v2.json",
            "--corpus-dir",
            "examples/eval_corpus_v2",
            "--store",
            "sqlite",
            "--provider",
            "mock",
        ],
    ]:
        result = runner.invoke(app, command)
        assert result.exit_code == 0, f"{command}: {result.output}"

    index_html = (tmp_path / "index.html").read_text(encoding="utf-8")
    trace_files = sorted(traces_dir.glob("*.html"))

    assert trace_files
    assert not (traces_dir / "stale.html").exists()
    assert "Question Traces" in index_html
    assert "Interactive Trace Explorer UI" in index_html
    assert "corpus_inspection.html" in index_html
    assert "Prompt" in trace_files[0].read_text(encoding="utf-8")
