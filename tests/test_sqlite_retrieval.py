from __future__ import annotations

import json

from typer.testing import CliRunner

from gspgemma.cli import app
from gspgemma.contracts.loader import load_schema_catalog
from gspgemma.contracts.validator import build_schema_registry, validate_instance
from gspgemma.ingest.pipeline import build_corpus_index
from gspgemma.retrieval.pipeline import expanded_retrieval_query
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


def test_sqlite_retrieval_expands_simple_plural_query_terms(tmp_path) -> None:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "visibility.md").write_text(
        "# Visibility\n\n"
        "The final prompt sent to the model must be visible in model_runs.jsonl.\n\n"
        "The database stores chunks in SQLite.\n",
        encoding="utf-8",
    )
    index = build_corpus_index(corpus)
    db_path = tmp_path / "corpus.sqlite"
    build_sqlite_store(index, db_path)

    bundle = retrieve_evidence_sqlite(
        "Where are final model prompts visible?",
        db_path=db_path,
        top_k=1,
    )

    assert bundle["evidence_items"]
    assert "final prompt sent to the model" in bundle["evidence_items"][0]["text"]


def test_sqlite_retrieval_supports_length_bonus_scoring(tmp_path) -> None:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "short.md").write_text(
        "# Short\n\nBenchmark report.\n",
        encoding="utf-8",
    )
    (corpus / "long.md").write_text(
        "# Long\n\n"
        "Benchmark report includes metrics, citations, traces, prompt lineage, "
        "contract validation, fixture replay, and detailed review evidence.\n",
        encoding="utf-8",
    )
    index = build_corpus_index(corpus)
    db_path = tmp_path / "corpus.sqlite"
    build_sqlite_store(index, db_path)

    bundle = retrieve_evidence_sqlite(
        "benchmark report metrics citations traces",
        db_path=db_path,
        top_k=1,
        scoring="length_bonus",
    )

    assert "metrics, citations, traces" in bundle["evidence_items"][0]["text"]


def test_sqlite_retrieval_expands_contract_gates_to_named_checks(tmp_path) -> None:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "gates.md").write_text(
        "# Gates\n\n"
        "Contract validation must pass before publication.\n\n"
        "Fixture replay must pass before benchmark execution is considered valid.\n\n"
        "Upstream hash verification must pass before release tagging.\n",
        encoding="utf-8",
    )
    index = build_corpus_index(corpus)
    db_path = tmp_path / "corpus.sqlite"
    build_sqlite_store(index, db_path)

    bundle = retrieve_evidence_sqlite(
        "Which release policy is current when old notes disagree with contract gates?",
        db_path=db_path,
        top_k=3,
    )
    texts = " ".join(item["text"] for item in bundle["evidence_items"])

    assert "contract validation" in texts.casefold()
    assert "fixture replay" in texts.casefold()
    assert "upstream hash verification" in texts.casefold()
    assert "upstream hash verification" in bundle["rewritten_queries"][0]


def test_development_loss_queries_expand_to_missing_evidence_terms() -> None:
    cases = [
        (
            (
                "Build a multi-stage plan for turning raw documents into a trustworthy "
                "compiled answer, including retrieval, schema validation, provenance, "
                "projection, prompt visibility, and reports."
            ),
            [
                "sqlite fts5",
                "provenance",
                "schema validation",
                "model_runs",
                "reports/benchmark.md",
            ],
        ),
        (
            (
                "Compare raw, RAG, and compiled routes for a reviewer who needs to "
                "understand what each mode receives, what metrics should be read, and "
                "why compiled is not just shorter RAG."
            ),
            [
                "raw mode receives",
                "rag mode receives",
                "compiled mode receives",
                "citation validity",
                "semantic compilation",
            ],
        ),
        (
            (
                "Make a constrained MVP decision plan that explains which platform "
                "features must stay out, what local UI is allowed, and how unsupported "
                "providers should be described."
            ),
            [
                "authentication",
                "mt5 trading execution",
                "long term memory",
                "distributed runtime",
                "external connectors",
            ],
        ),
        (
            (
                "Prioritize the next public-demo fixes so README, CI, generated reports, "
                "Trace Explorer, and deferred-scope claims tell the same story."
            ),
            [
                "readme ci reports trace explorer",
                "project log",
                "release checklist",
                "provider model row count dataset path",
            ],
        ),
    ]

    for query, expected_terms in cases:
        expanded = expanded_retrieval_query(query).casefold()
        for term in expected_terms:
            assert term in expanded
