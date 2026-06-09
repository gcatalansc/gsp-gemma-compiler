from __future__ import annotations

import json

from typer.testing import CliRunner

from gspgemma.cli import app
from gspgemma.compiler.pipeline import compile_evidence
from gspgemma.contracts.loader import load_schema_catalog
from gspgemma.contracts.validator import build_schema_registry, validate_instance
from gspgemma.paths import PROJECT_ROOT
from gspgemma.retrieval.pipeline import deterministic_uuid

runner = CliRunner()


def evidence_bundle(texts: list[str]) -> dict[str, object]:
    items = []
    for index, text in enumerate(texts, start=1):
        evidence_id = deterministic_uuid("test:evidence", text)
        items.append(
            {
                "evidence_id": evidence_id,
                "doc_id": "doc-test",
                "chunk_id": f"chunk-{index:03d}",
                "source_uri": "file://test/policy.md",
                "title": "Policy",
                "section_path": ["Policy"],
                "modality": "text",
                "span_start": 0,
                "span_end": len(text),
                "text": text,
                "metadata": {"language": "en", "trust_tier": "high", "version": "1"},
                "scores": {"sparse": 1.0, "fusion": 1.0, "trust": 1.0},
                "retrieval_path": {
                    "channels": ["lexical"],
                    "matched_subqueries": ["benchmark execution"],
                },
                "flags": {"low_trust": False, "likely_injected": False},
            }
        )
    return {
        "request_id": deterministic_uuid("test:request", "|".join(texts)),
        "normalized_query": "benchmark execution",
        "rewritten_queries": ["benchmark execution"],
        "subqueries": ["benchmark execution"],
        "route_taken": ["lexical"],
        "retrieval_confidence": 1.0,
        "evidence_sufficiency": "sufficient",
        "conflicts_present": False,
        "evidence_items": items,
        "debug": {"corrective_rounds_used": 0},
    }


def assert_upstream_valid(name: str, payload: dict[str, object]) -> None:
    catalog = load_schema_catalog()
    validate_instance(payload, catalog.schema(name), build_schema_registry(catalog))


def test_compile_evidence_emits_valid_candidate_and_compilation_bundles() -> None:
    result = compile_evidence(
        evidence_bundle(["Contract validation must pass before benchmark execution."])
    )

    candidate = result["candidate_bundle"]
    compilation = result["compilation_bundle"]
    assert candidate["candidate_frames"]
    assert compilation["frames"]
    frame = compilation["frames"][0]
    assert frame["frame_type"] == "requirement"
    assert frame["predicate_id"] == "requires"
    assert frame["qualifiers"]["claim_text"]
    assert frame["qualifiers"]["quote"]
    assert frame["qualifiers"]["support_hash"]
    assert frame["provenance"]["support"]
    assert frame["validation_state"]["final_status"] == "accepted"

    assert_upstream_valid("candidate.bundle", candidate)
    assert_upstream_valid("compilation.bundle", compilation)
    assert_upstream_valid("validation.report", result["validation_report"])
    assert_upstream_valid("uncertainty.map", result["uncertainty_map"])


def test_compile_evidence_surfaces_basic_contradictions() -> None:
    result = compile_evidence(
        evidence_bundle(
            [
                "Benchmark execution must proceed after contract validation.",
                "Benchmark execution must not proceed after contract validation.",
            ]
        )
    )

    compilation = result["compilation_bundle"]
    assert compilation["validation"]["status"] == "partial"
    assert compilation["validation"]["contradiction_clusters"]
    assert any(
        frame["validation_state"]["contradiction_status"] == "local_conflict"
        for frame in compilation["frames"]
    )
    assert result["uncertainty_map"]["items"]
    assert_upstream_valid("compilation.bundle", compilation)


def test_compile_evidence_supports_spanish_modal_requirements() -> None:
    result = compile_evidence(
        evidence_bundle(
            [
                "La validación de contratos debe pasar antes del benchmark.",
                "El repositorio no debe implementar ejecución de trading MT5 en el MVP.",
            ]
        )
    )

    compilation = result["compilation_bundle"]
    assert len(compilation["frames"]) == 2
    assert {frame["polarity"] for frame in compilation["frames"]} == {
        "positive",
        "negative",
    }
    assert all(frame["provenance"]["support"] for frame in compilation["frames"])
    assert_upstream_valid("compilation.bundle", compilation)


def test_compile_evidence_extracts_spanish_operational_claims() -> None:
    result = compile_evidence(
        evidence_bundle(
            [
                "La base de datos se almacena en reports/corpus.sqlite.",
                "La interfaz muestra la consulta, la evidencia y el prompt final.",
                "MCP queda diferido hasta una fase posterior.",
                "El compilador no puede producir frames sin provenance.",
            ]
        )
    )

    compilation = result["compilation_bundle"]
    claim_texts = [frame["qualifiers"]["claim_text"] for frame in compilation["frames"]]

    assert len(compilation["frames"]) == 4
    assert any("reports/corpus.sqlite" in text for text in claim_texts)
    assert any("interfaz muestra" in text for text in claim_texts)
    assert any(
        frame["qualifiers"]["claim_type"] == "version_policy"
        for frame in compilation["frames"]
    )
    assert any(frame["polarity"] == "negative" for frame in compilation["frames"])
    assert all(frame["provenance"]["support"] for frame in compilation["frames"])
    assert_upstream_valid("compilation.bundle", compilation)


def test_compile_evidence_extracts_declarative_claim_cards() -> None:
    result = compile_evidence(evidence_bundle(["The current default local model is gemma2:2b."]))

    compilation = result["compilation_bundle"]
    frame = compilation["frames"][0]

    assert frame["frame_type"] == "claim"
    assert frame["qualifiers"]["claim_type"] == "model_config"
    assert frame["qualifiers"]["claim_text"] == "The current default local model is gemma2:2b"
    assert frame["qualifiers"]["evidence_id"]
    assert frame["qualifiers"]["support_hash"]
    assert_upstream_valid("compilation.bundle", compilation)


def test_compile_cli_writes_all_phase_3_reports() -> None:
    runner.invoke(app, ["ingest", str(PROJECT_ROOT / "examples" / "corpus")])
    runner.invoke(
        app, ["retrieve", "--query", "What must pass before benchmark execution?"]
    )

    result = runner.invoke(
        app, ["compile", "--query", "What must pass before benchmark execution?"]
    )

    assert result.exit_code == 0
    for filename, schema_name in [
        ("candidate_bundle.json", "candidate.bundle"),
        ("compilation_bundle.json", "compilation.bundle"),
        ("validation_report.json", "validation.report"),
        ("uncertainty_map.json", "uncertainty.map"),
    ]:
        payload = json.loads((PROJECT_ROOT / "reports" / filename).read_text(encoding="utf-8"))
        assert_upstream_valid(schema_name, payload)
