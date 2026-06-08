from __future__ import annotations

import json

from typer.testing import CliRunner

from gspgemma.cli import app
from gspgemma.contracts.loader import load_schema_catalog
from gspgemma.contracts.validator import build_schema_registry, validate_instance
from gspgemma.ingest.pipeline import build_corpus_index
from gspgemma.paths import PROJECT_ROOT
from gspgemma.retrieval.pipeline import retrieve_evidence

runner = CliRunner()


def test_build_corpus_index_chunks_markdown_and_text(tmp_path) -> None:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "policy.md").write_text(
        "# Execution Policy\n\n"
        "Contract validation must pass before benchmark execution.\n\n"
        "## Safety\n\n"
        "Fixture replay must pass before retrieval starts.\n",
        encoding="utf-8",
    )
    (corpus / "notes.txt").write_text(
        "Mock providers are allowed for CI.\n\n"
        "Benchmark execution must not run when contracts fail.\n",
        encoding="utf-8",
    )

    index = build_corpus_index(corpus)

    assert index["schema_version"] == "gspgemma.corpus-index.v1"
    assert len(index["documents"]) == 2
    assert len(index["chunks"]) == 4
    safety_chunk = next(chunk for chunk in index["chunks"] if "Fixture replay" in chunk["text"])
    assert safety_chunk["section_path"] == ["Execution Policy", "Safety"]
    assert safety_chunk["source_uri"].startswith("file://")


def test_retrieve_evidence_returns_upstream_valid_bundle(tmp_path) -> None:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "policy.md").write_text(
        "# Execution Policy\n\n"
        "Contract validation must pass before benchmark execution.\n\n"
        "Fixture replay must pass before benchmark execution.\n",
        encoding="utf-8",
    )
    index = build_corpus_index(corpus)

    bundle = retrieve_evidence("What must pass before benchmark execution?", index=index, top_k=2)

    assert bundle["normalized_query"] == "what must pass before benchmark execution?"
    assert bundle["evidence_sufficiency"] == "sufficient"
    assert len(bundle["evidence_items"]) == 2
    assert bundle["evidence_items"][0]["scores"]["sparse"] >= bundle["evidence_items"][1]["scores"][
        "sparse"
    ]

    catalog = load_schema_catalog()
    validate_instance(bundle, catalog.schema("evidence.bundle"), build_schema_registry(catalog))


def test_ingest_and_retrieve_cli_write_reports() -> None:
    corpus = PROJECT_ROOT / "examples" / "corpus"

    ingest_result = runner.invoke(app, ["ingest", str(corpus)])
    assert ingest_result.exit_code == 0
    corpus_report = PROJECT_ROOT / "reports" / "corpus_index.json"
    assert json.loads(corpus_report.read_text(encoding="utf-8"))["chunks"]

    retrieve_result = runner.invoke(
        app, ["retrieve", "--query", "What must pass before benchmark execution?"]
    )
    assert retrieve_result.exit_code == 0
    evidence_report = PROJECT_ROOT / "reports" / "evidence_bundle.json"
    bundle = json.loads(evidence_report.read_text(encoding="utf-8"))
    assert bundle["evidence_items"]

    catalog = load_schema_catalog()
    validate_instance(bundle, catalog.schema("evidence.bundle"), build_schema_registry(catalog))
