from __future__ import annotations

import json

from typer.testing import CliRunner

from gspgemma.cli import app
from gspgemma.compiler.pipeline import compile_evidence
from gspgemma.contracts.loader import load_schema_catalog
from gspgemma.contracts.validator import build_schema_registry, validate_instance
from gspgemma.paths import PROJECT_ROOT, reports_root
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


def test_compile_evidence_surfaces_version_marker_conflicts() -> None:
    result = compile_evidence(
        evidence_bundle(
            [
                "Current retention policy supersedes legacy retention notes.",
                "Legacy retention notes require archive deletion.",
            ]
        )
    )

    compilation = result["compilation_bundle"]
    clusters = compilation["validation"]["contradiction_clusters"]

    assert compilation["validation"]["status"] == "partial"
    assert any(cluster.get("conflict_type") == "version_conflict" for cluster in clusters)
    version_cluster = next(
        cluster for cluster in clusters if cluster.get("conflict_type") == "version_conflict"
    )
    assert version_cluster["reason"] == "version_marker_conflict_same_entity"
    assert "retention" in version_cluster["canonical_entity"]
    assert version_cluster["left_markers"] or version_cluster["right_markers"]
    assert any(
        frame["validation_state"]["contradiction_status"] == "local_conflict"
        for frame in compilation["frames"]
    )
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


def test_compile_evidence_extracts_should_and_receives_claims() -> None:
    result = compile_evidence(
        evidence_bundle(
            [
                "Publication should wait until README and reports tell the same story.",
                (
                    "Compiled mode receives the TaskProjectionBundle context rather than "
                    "raw paragraphs."
                ),
            ]
        )
    )

    compilation = result["compilation_bundle"]
    claim_texts = [frame["qualifiers"]["claim_text"] for frame in compilation["frames"]]

    assert any("Publication should wait" in text for text in claim_texts)
    assert any("Compiled mode receives" in text for text in claim_texts)
    assert_upstream_valid("compilation.bundle", compilation)


def test_compile_evidence_extracts_development_declarative_verbs() -> None:
    result = compile_evidence(
        evidence_bundle(
            [
                (
                    "Benchmark reports include citation validity, unsupported claim "
                    "rate, context compression ratio, latency, and valid JSON rate."
                ),
                "The retriever exposes evidence IDs, chunk IDs, source URI, and text spans.",
                "The mock provider remains available for deterministic CI.",
                "The benchmark compares raw, rag, and compiled modes.",
            ]
        )
    )

    claim_texts = [
        frame["qualifiers"]["claim_text"]
        for frame in result["compilation_bundle"]["frames"]
    ]

    assert any("Benchmark reports include citation validity" in text for text in claim_texts)
    assert any("retriever exposes evidence IDs" in text for text in claim_texts)
    assert any("mock provider remains available" in text for text in claim_texts)
    assert any("benchmark compares raw" in text for text in claim_texts)
    assert_upstream_valid("compilation.bundle", result["compilation_bundle"])


def test_compile_evidence_extracts_precise_document_patterns() -> None:
    result = compile_evidence(
        evidence_bundle(
            [
                "ADR-001 keeps the compiler deterministic at the canonical core.",
                (
                    "ADR-003 treats ablations as diagnostic and not as replacements "
                    "for the primary compiled mode."
                ),
                "Version 0.4 added top-k sensitivity reports and compiled ablation reports.",
                "The CI route runs pytest, ruff, contract validation, and fixture replay.",
                "Missing external models may be skipped in cross-model robustness reports.",
            ]
        )
    )

    compilation = result["compilation_bundle"]
    claim_texts = [frame["qualifiers"]["claim_text"] for frame in compilation["frames"]]

    assert any("ADR-001 keeps the compiler deterministic" in text for text in claim_texts)
    assert any("ADR-003 treats ablations as diagnostic" in text for text in claim_texts)
    assert any("Version 0.4 added top-k sensitivity reports" in text for text in claim_texts)
    assert any("The CI route runs pytest" in text for text in claim_texts)
    assert any("Missing external models may be skipped" in text for text in claim_texts)
    assert all(frame["provenance"]["support"] for frame in compilation["frames"])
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
        payload = json.loads((reports_root() / filename).read_text(encoding="utf-8"))
        assert_upstream_valid(schema_name, payload)
