from __future__ import annotations

import json

from typer.testing import CliRunner

from gspgemma.cli import app
from gspgemma.contracts.loader import load_schema_catalog
from gspgemma.contracts.validator import build_schema_registry, validate_instance
from gspgemma.ingest.pipeline import build_corpus_index
from gspgemma.retrieval.sqlite_store import build_sqlite_store, retrieve_evidence_sqlite

runner = CliRunner()


def test_sqlite_store_retrieves_upstream_valid_evidence_bundle(tmp_path) -> None:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "policy.md").write_text(
        "# Policy\n\nContract validation must pass before benchmark execution.\n\n"
        "Fixture replay must pass before benchmark execution.\n",
        encoding="utf-8",
    )
    index = build_corpus_index(corpus)
    db_path = tmp_path / "corpus.sqlite"

    build_sqlite_store(index, db_path)
    bundle = retrieve_evidence_sqlite(
        "What must pass before benchmark execution?",
        db_path=db_path,
        top_k=2,
    )

    assert db_path.exists()
    assert len(bundle["evidence_items"]) == 2
    assert bundle["route_taken"] == ["sqlite_fts5"]
    catalog = load_schema_catalog()
    validate_instance(bundle, catalog.schema("evidence.bundle"), build_schema_registry(catalog))


def test_ingest_and_retrieve_cli_support_sqlite_store(tmp_path) -> None:
    reports_dir = tmp_path / "reports"
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "policy.md").write_text(
        "# Policy\n\nContract validation must pass before benchmark execution.\n",
        encoding="utf-8",
    )

    ingest = runner.invoke(
        app,
        [
            "--reports-dir",
            str(reports_dir),
            "ingest",
            str(corpus),
            "--store",
            "sqlite",
        ],
    )
    assert ingest.exit_code == 0
    assert (reports_dir / "corpus.sqlite").exists()

    retrieve = runner.invoke(
        app,
        [
            "--reports-dir",
            str(reports_dir),
            "retrieve",
            "--store",
            "sqlite",
            "--query",
            "What must pass before benchmark execution?",
        ],
    )

    assert retrieve.exit_code == 0
    bundle = json.loads((reports_dir / "evidence_bundle.json").read_text(encoding="utf-8"))
    assert bundle["evidence_items"]
