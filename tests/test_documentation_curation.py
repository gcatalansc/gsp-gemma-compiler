from __future__ import annotations

import re

from gspgemma.paths import PROJECT_ROOT, reports_root

DOCS_ROOT = PROJECT_ROOT / "docs"
CURRENT_DOCS = {
    "README.md",
    "USER_GUIDE_ES.md",
    "GSP_TECHNICAL_SPECIFICATION_V0_2.md",
    "CURRENT_RESULTS.md",
    "METRICS_REFERENCE.md",
    "REPRODUCIBILITY.md",
    "RELEASE_NOTES_V0_2.md",
    "RELEASE_NOTES_V0_3.md",
    "RELEASE_NOTES_V0_3_1.md",
    "GOVERNANCE_AND_AUTHORITY.md",
    "00_GSP_NON_DEGRADATION_CONTRACT.md",
    "10_OPERATIONAL_PRECEDENCE.md",
}


def test_docs_surface_contains_only_current_documents() -> None:
    direct_markdown = {path.name for path in DOCS_ROOT.glob("*.md")}

    assert direct_markdown == CURRENT_DOCS
    assert len(direct_markdown) <= 12


def test_technical_specification_covers_the_complete_implemented_pipeline() -> None:
    specification = (
        DOCS_ROOT / "GSP_TECHNICAL_SPECIFICATION_V0_2.md"
    ).read_text(encoding="utf-8")
    required_sections = [
        "## 1. Autoridad, Versión Y Alcance",
        "## 2. Tesis Y Frontera Post-RAG",
        "## 3. Arquitectura E2E Y Estados",
        "## 4. Contratos Exactos",
        "## 5. Ingesta Y Sidecar Semántico",
        "## 6. Retrieval SQLite FTS5",
        "## 7. EvidenceBundle",
        "## 8. Extracción Determinista",
        "## 9. Compilación Canónica",
        "## 10. Provenance, Incertidumbre Y Contradicciones",
        "## 11. Contrato De Razonamiento Y Obligaciones",
        "## 12. Selector Marginal Y Registro De Decisiones",
        "## 13. TaskProjectionBundle, Suficiencia Y Router",
        "## 14. Prompt, Modelo Y Fallback",
        "## 15. Verificación Posterior Y Finalización",
        "## 16. Persistencia, Reportes Y Observabilidad",
        "## 17. Ruta Agéntica Experimental",
        "## 18. Determinismo Y Complejidad",
        "## 19. Errores, Fail-Closed Y Seguridad",
        "## 20. API, CLI Y Configuración",
        "## 21. Matriz Código, Contrato Y Prueba",
        "## 22. Límites Y Afirmaciones Prohibidas",
    ]
    for section in required_sections:
        assert section in specification
    for artifact in (
        "EvidenceBundle",
        "CandidateBundle",
        "CompilationBundle",
        "ValidationReport",
        "UncertaintyMap",
        "TaskProjectionBundle",
    ):
        assert artifact in specification
    assert "expected_claims" in specification
    assert "selection_decision_log" in specification
    assert "src/gspgemma/projection/pipeline.py" in specification


def test_readme_exposes_four_primary_routes() -> None:
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")

    for route in ("Probar", "Integrar", "Entender", "Auditar"):
        assert route in readme
    for target in (
        "docs/USER_GUIDE_ES.md",
        "docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md",
        "docs/CURRENT_RESULTS.md",
        "docs/REPRODUCIBILITY.md",
    ):
        assert target in readme


def test_archived_markdown_is_explicitly_historical() -> None:
    archived = [
        path for path in (DOCS_ROOT / "archive").rglob("*.md") if path.name != "README.md"
    ]

    assert archived
    for path in archived:
        opening = path.read_text(encoding="utf-8")[:500]
        assert "DOCUMENTO HISTÓRICO" in opening, path


def test_current_documents_do_not_link_to_legacy_local_spec_path() -> None:
    active_paths = [PROJECT_ROOT / "README.md", *[DOCS_ROOT / name for name in CURRENT_DOCS]]

    for path in active_paths:
        text = path.read_text(encoding="utf-8")
        assert "gsp_gemma_portfolio_slice_fix_04" not in text, path


def test_public_root_and_release_evidence_are_curated() -> None:
    report_directories = {
        path.name
        for path in PROJECT_ROOT.iterdir()
        if path.is_dir() and path.name.startswith("reports")
    }
    allowed_report_directories = {"reports-release"}
    configured_reports = reports_root().resolve()
    if configured_reports.parent == PROJECT_ROOT and configured_reports.name.startswith("reports"):
        allowed_report_directories.add(configured_reports.name)
    assert report_directories <= allowed_report_directories
    assert "reports-release" in report_directories
    release_root = PROJECT_ROOT / "reports-release"
    assert {path.name for path in release_root.iterdir()} <= {"v0.3.0", "v0.3.1"}
    assert "v0.3.0" in {path.name for path in release_root.iterdir()}
    versioned_evidence = release_root / "v0.3.0"
    assert {path.name for path in versioned_evidence.iterdir()} == {
        "README.md",
        "REPORT_AGENTIC_GROUNDING_BENCHMARK.md",
        "SHA256SUMS.txt",
        "agentic_manifest_gemma4_e2b_v2.json",
        "agentic_metrics_compact.json",
        "clean_clone_verification.json",
        "distribution_audit.json",
        "release_manifest.json",
        "release_verification.json",
    }
    assert not any(
        path.suffix in {".gz", ".jsonl", ".sqlite", ".whl"}
        or "gold" in path.name.lower()
        or "raw" in path.name.lower()
        for path in versioned_evidence.iterdir()
    )
    v031_evidence = release_root / "v0.3.1"
    if v031_evidence.exists():
        assert {path.name for path in v031_evidence.iterdir()} == {
            "README.md",
            "REPORT_AGENTIC_GROUNDING_BENCHMARK.md",
            "SHA256SUMS.txt",
            "agentic_manifest_gemma4_e2b_v2.json",
            "agentic_metrics_compact.json",
            "clean_clone_verification.json",
            "distribution_audit.json",
            "agentic_freeze_verification.json",
            "release_manifest.json",
            "release_verification.json",
            "spec_alignment_compact.json",
        }
        assert not any(
            path.suffix in {".gz", ".jsonl", ".sqlite", ".whl"}
            or "gold" in path.name.lower()
            or "raw" in path.name.lower()
            for path in v031_evidence.iterdir()
        )
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    assert "G-GSP-Archive/releases/gsp-gemma-compiler/v0.2.0" in readme
    for obsolete in (
        "BENCHMARK_PIPELINE_REVIEW.md",
        "FILELIST.txt",
        "IMPLEMENTATION_PROGRESS.md",
        "MANIFEST.md",
        "PROJECT_MEMORY.md",
        "LAUNCH_AGENTIC_GOLD_REVIEW.cmd",
        "LAUNCH_AGENTIC_REVIEW.cmd",
        "LAUNCH_EXPECTED_CLAIMS_REVIEW.cmd",
        "LAUNCH_HUMAN_REVIEW.cmd",
    ):
        assert not (PROJECT_ROOT / obsolete).exists()


def test_current_markdown_relative_links_resolve() -> None:
    active_paths = [PROJECT_ROOT / "README.md", *[DOCS_ROOT / name for name in CURRENT_DOCS]]
    pattern = re.compile(r"\[[^\]]+\]\(([^)]+)\)")

    for path in active_paths:
        for raw_target in pattern.findall(path.read_text(encoding="utf-8")):
            target = raw_target.strip().split("#", 1)[0]
            if not target or target.startswith(("http://", "https://", "mailto:")):
                continue
            assert (path.parent / target).resolve().exists(), f"{path}: {raw_target}"
