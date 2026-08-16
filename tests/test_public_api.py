from __future__ import annotations

import json
from pathlib import Path

import pytest

from gspgemma import CompilationResult, GSPCompiler
from gspgemma.contracts.validator import ContractValidationError
from gspgemma.retrieval.pipeline import deterministic_uuid


def evidence_bundle(text: str) -> dict[str, object]:
    evidence_id = deterministic_uuid("test:public-api:evidence", text)
    return {
        "request_id": deterministic_uuid("test:public-api:request", text),
        "normalized_query": "release validation",
        "rewritten_queries": ["release validation"],
        "subqueries": ["release validation"],
        "route_taken": ["lexical"],
        "retrieval_confidence": 1.0,
        "evidence_sufficiency": "sufficient",
        "conflicts_present": False,
        "evidence_items": [
            {
                "evidence_id": evidence_id,
                "doc_id": "doc-public-api",
                "chunk_id": "chunk-001",
                "source_uri": "file://test/release.md",
                "title": "Release",
                "section_path": ["Release"],
                "modality": "text",
                "span_start": 0,
                "span_end": len(text),
                "text": text,
                "metadata": {"language": "en", "trust_tier": "high", "version": "1"},
                "scores": {"sparse": 1.0, "fusion": 1.0, "trust": 1.0},
                "retrieval_path": {
                    "channels": ["lexical"],
                    "matched_subqueries": ["release validation"],
                },
                "flags": {"low_trust": False, "likely_injected": False},
            }
        ],
        "debug": {"corrective_rounds_used": 0},
    }


def test_public_compiler_returns_exact_validated_artifacts() -> None:
    compiler = GSPCompiler()

    result = compiler.compile_bundle(
        query="What must pass before publishing the release?",
        evidence_bundle=evidence_bundle(
            "Contract validation must pass before publishing the release."
        ),
    )

    assert isinstance(result, CompilationResult)
    assert result.compilation_bundle["frames"]
    assert result.compilation_bundle["frames"][0]["provenance"]["support"]
    assert result.task_projection_bundle["mandatory_citations"]
    assert result.validation["status"] == "pass"
    assert set(result.validation["contracts_checked"]) == {
        "evidence.bundle",
        "candidate.bundle",
        "compilation.bundle",
        "validation.report",
        "uncertainty.map",
        "task.projection.bundle",
    }
    assert "expected_claims" not in json.dumps(result.as_dict())


def test_public_compiler_rejects_non_upstream_evidence_bundle() -> None:
    compiler = GSPCompiler()

    with pytest.raises(ContractValidationError):
        compiler.compile_bundle(
            query="What must pass?",
            evidence_bundle={"evidence_items": []},
        )


def test_public_run_corpus_writes_auditable_mock_trace(tmp_path: Path) -> None:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "release.md").write_text(
        "# Release\n\nContract validation must pass before publishing the release.\n",
        encoding="utf-8",
    )

    result = GSPCompiler().run_corpus(
        query="What must pass before publishing the release?",
        corpus_dir=corpus,
        output_dir=tmp_path / "run",
        provider="mock",
        top_k=3,
    )

    assert result.answer["answer"]
    assert result.prompt
    assert result.compilation.validation["status"] == "pass"
    report = json.loads((tmp_path / "run" / "gsp_run.json").read_text(encoding="utf-8"))
    assert report["query"] == "What must pass before publishing the release?"
    assert report["provider"] == "mock"
    assert report["artifacts"]["task_projection_bundle"]["mandatory_citations"]

