from __future__ import annotations

import json
from pathlib import Path

from gspgemma.evaluation.semantic_dataset import (
    audit_semantic_dataset,
    build_semantic_freeze_manifest,
    verify_semantic_freeze_manifest,
    write_semantic_dataset_audit,
    write_semantic_freeze_manifest,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _row(
    row_id: str,
    split: str,
    query: str,
    source: str,
) -> dict[str, object]:
    return {
        "id": row_id,
        "query": query,
        "category": "development",
        "development_type": "multi_stage_plan",
        "difficulty": "hard",
        "evaluation_split": split,
        "relevant_sources": [source],
        "expected_claims": [
            "first supported claim",
            "second supported claim",
            "third supported claim",
            "fourth supported claim",
            "fifth supported claim",
        ],
    }


def test_semantic_dataset_audit_accepts_frozen_split(tmp_path) -> None:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    source = corpus / "evidence.md"
    source.write_text(
        "First supported claim. Second supported claim. Third supported claim. "
        "Fourth supported claim. Fifth supported claim.",
        encoding="utf-8",
    )
    dataset = tmp_path / "dataset.json"
    dataset.write_text(
        json.dumps(
            [
                _row(
                    "cal-01",
                    "calibration",
                    "How should the release sequence be planned?",
                    source.name,
                ),
                _row(
                    "held-01",
                    "heldout",
                    "Which evidence establishes operational readiness?",
                    source.name,
                ),
            ]
        ),
        encoding="utf-8",
    )

    report = audit_semantic_dataset(
        dataset,
        corpus,
        expected_total=2,
        expected_calibration=1,
        expected_heldout=1,
    )

    assert report["status"] == "pass"
    assert report["split_counts"] == {"calibration": 1, "heldout": 1}
    assert report["failed_count"] == 0
    assert report["dataset_sha256"]
    assert report["corpus_files"][0]["sha256"]


def test_semantic_dataset_audit_rejects_duplicates_and_missing_sources(tmp_path) -> None:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    dataset = tmp_path / "dataset.json"
    rows = [
        _row("duplicate", "calibration", "Repeated natural question", "missing.md"),
        _row("duplicate", "heldout", "Repeated natural question", "missing.md"),
    ]
    rows[1]["expected_claims"] = ["too few"]
    dataset.write_text(json.dumps(rows), encoding="utf-8")

    report = audit_semantic_dataset(
        dataset,
        corpus,
        expected_total=2,
        expected_calibration=1,
        expected_heldout=1,
    )

    assert report["status"] == "fail"
    failure_codes = {failure["code"] for failure in report["failures"]}
    assert {
        "duplicate_id",
        "duplicate_query",
        "insufficient_expected_claims",
        "missing_relevant_source",
    } <= failure_codes


def test_semantic_dataset_audit_writes_json_and_markdown(tmp_path) -> None:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    source = corpus / "evidence.md"
    source.write_text(
        "First supported claim. Second supported claim. Third supported claim. "
        "Fourth supported claim. Fifth supported claim.",
        encoding="utf-8",
    )
    dataset = tmp_path / "dataset.json"
    dataset.write_text(
        json.dumps(
            [
                _row("cal-01", "calibration", "Plan a safe release sequence", source.name),
                _row("held-01", "heldout", "Audit the available release proof", source.name),
            ]
        ),
        encoding="utf-8",
    )
    report = audit_semantic_dataset(
        dataset,
        corpus,
        expected_total=2,
        expected_calibration=1,
        expected_heldout=1,
    )

    paths = write_semantic_dataset_audit(report, tmp_path / "reports")

    assert paths["json"].exists()
    assert paths["markdown"].exists()
    assert "Semantic Dataset Audit" in paths["markdown"].read_text(encoding="utf-8")


def test_committed_semantic_ceiling_dataset_is_frozen_and_balanced() -> None:
    examples = PROJECT_ROOT / "examples"
    combined = json.loads(
        (examples / "qa_semantic_ceiling.json").read_text(encoding="utf-8")
    )
    calibration = json.loads(
        (examples / "qa_semantic_ceiling_calibration.json").read_text(
            encoding="utf-8"
        )
    )
    heldout = json.loads(
        (examples / "qa_semantic_ceiling_heldout.json").read_text(encoding="utf-8")
    )
    corpus = examples / "semantic_ceiling_corpus"

    assert len(combined) == 30
    assert len(calibration) == 10
    assert len(heldout) == 20
    assert combined == [*calibration, *heldout]
    assert {row["evaluation_split"] for row in calibration} == {"calibration"}
    assert {row["evaluation_split"] for row in heldout} == {"heldout"}
    assert len({row["id"] for row in combined}) == 30
    assert len({row["query"].casefold() for row in combined}) == 30
    assert all(len(row["expected_claims"]) >= 5 for row in combined)
    assert all(len(row["relevant_sources"]) >= 2 for row in combined)
    assert all(
        (corpus / source).is_file()
        for row in combined
        for source in row["relevant_sources"]
    )


def test_semantic_freeze_manifest_detects_artifact_drift(tmp_path) -> None:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    source = corpus / "source.md"
    source.write_text("frozen evidence", encoding="utf-8")
    dataset = tmp_path / "dataset.json"
    calibration = tmp_path / "calibration.json"
    heldout = tmp_path / "heldout.json"
    runtime = tmp_path / "runtime.py"
    for path, content in (
        (dataset, "[]"),
        (calibration, "[]"),
        (heldout, "[]"),
        (runtime, "PROMPT = 'frozen'"),
    ):
        path.write_text(content, encoding="utf-8")
    manifest = build_semantic_freeze_manifest(
        dataset_path=dataset,
        calibration_path=calibration,
        heldout_path=heldout,
        corpus_dir=corpus,
        runtime_files=[runtime],
        benchmark_config={"evaluation_split": "heldout", "top_k": 8},
    )
    manifest_path = tmp_path / "manifest.json"
    write_semantic_freeze_manifest(manifest, manifest_path)

    assert verify_semantic_freeze_manifest(manifest_path)["status"] == "pass"

    source.write_text("changed evidence", encoding="utf-8")
    verification = verify_semantic_freeze_manifest(manifest_path)

    assert verification["status"] == "fail"
    assert verification["failed_count"] == 1
    assert verification["failures"][0]["code"] == "sha256_mismatch"
