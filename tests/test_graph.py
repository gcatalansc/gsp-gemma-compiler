from __future__ import annotations

import json

from typer.testing import CliRunner

from gspgemma.cli import app
from gspgemma.graph.pipeline import build_graph_index, graph_retrieve
from gspgemma.paths import PROJECT_ROOT

runner = CliRunner()


def test_graph_build_creates_provenance_backed_nodes_and_edges(tmp_path) -> None:
    payload = build_graph_index(
        PROJECT_ROOT / "examples" / "portfolio_corpus",
        db_path=tmp_path / "corpus.sqlite",
    )

    assert payload["status"] == "pass"
    assert payload["node_count"] > 0
    assert payload["edge_count"] > 0
    assert all(node["provenance"]["support"] for node in payload["nodes"])
    assert all(edge["provenance"]["support"] for edge in payload["edges"])
    assert all(node["support_hash"] for node in payload["nodes"])
    assert all(edge["support_hash"] for edge in payload["edges"])


def test_graph_retrieve_returns_compact_supported_paths(tmp_path) -> None:
    db_path = tmp_path / "corpus.sqlite"
    build_graph_index(PROJECT_ROOT / "examples" / "eval_corpus_v2", db_path=db_path)

    report = graph_retrieve(
        "Which artifacts prove benchmark numbers came from validated GSP packets?",
        db_path=db_path,
        token_budget=220,
    )

    assert report["status"] == "pass"
    assert report["token_estimate"] <= 220
    assert report["claim_nodes"]
    assert report["path_cards"]
    assert all(path["support_hash"] for path in report["path_cards"])


def test_graph_cli_writes_reports_and_graph_compiled_answer(tmp_path) -> None:
    result = runner.invoke(
        app,
        [
            "--reports-dir",
            str(tmp_path),
            "graph-build",
            str(PROJECT_ROOT / "examples" / "portfolio_corpus"),
        ],
    )
    assert result.exit_code == 0, result.output

    query = "What must every compiled frame include?"
    for command in [
        ["retrieve", "--query", query, "--store", "sqlite"],
        ["compile", "--query", query],
        ["project", "--query", query],
        ["graph-retrieve", "--query", query],
        ["answer", "--mode", "graph-compiled", "--query", query, "--provider", "mock"],
    ]:
        result = runner.invoke(app, ["--reports-dir", str(tmp_path), *command])
        assert result.exit_code == 0, f"{command}: {result.output}"

    graph_report = json.loads((tmp_path / "graph_retrieval.json").read_text(encoding="utf-8"))
    answer = json.loads((tmp_path / "answers_graph-compiled.json").read_text(encoding="utf-8"))

    assert (tmp_path / "graph_index.json").exists()
    assert (tmp_path / "graph_index.md").exists()
    assert graph_report["path_cards"]
    assert answer["mode"] == "graph-compiled"
    assert answer["citations"]

