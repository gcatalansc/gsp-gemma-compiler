from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from gspgemma.paths import PROJECT_ROOT, resolve_project_path

VALID_SPLITS = {"calibration", "heldout"}
REQUIRED_FIELDS = {
    "id",
    "query",
    "category",
    "development_type",
    "difficulty",
    "evaluation_split",
    "expected_claims",
    "relevant_sources",
}
def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _tokens(value: str) -> set[str]:
    return {
        token
        for token in re.findall(r"[a-z0-9]+", value.casefold())
        if len(token) > 2
    }


def _overlap(left: str, right: str) -> float:
    left_tokens = _tokens(left)
    if not left_tokens:
        return 0.0
    return len(left_tokens & _tokens(right)) / len(left_tokens)


def _failure(code: str, message: str, row_id: str | None = None) -> dict[str, str]:
    payload = {"code": code, "message": message}
    if row_id is not None:
        payload["row_id"] = row_id
    return payload


def audit_semantic_dataset(
    dataset_path: Path | str,
    corpus_dir: Path | str,
    *,
    expected_total: int,
    expected_calibration: int,
    expected_heldout: int,
) -> dict[str, Any]:
    dataset = resolve_project_path(dataset_path)
    corpus = resolve_project_path(corpus_dir)
    data = json.loads(dataset.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("Semantic benchmark dataset must be a JSON list.")

    corpus_paths = sorted(path for path in corpus.rglob("*") if path.is_file())
    corpus_by_name = {
        path.relative_to(corpus).as_posix(): path for path in corpus_paths
    }
    failures: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    ids: list[str] = []
    normalized_queries: list[str] = []
    split_counts: Counter[str] = Counter()
    expected_claim_counts: list[int] = []
    source_counts: list[int] = []

    for index, raw_row in enumerate(data):
        if not isinstance(raw_row, dict):
            failures.append(
                _failure("invalid_row", f"Row {index + 1} must be an object.")
            )
            continue
        row_id = str(raw_row.get("id", f"row-{index + 1}"))
        missing_fields = sorted(REQUIRED_FIELDS - set(raw_row))
        if missing_fields:
            failures.append(
                _failure(
                    "missing_required_fields",
                    f"Missing fields: {missing_fields}.",
                    row_id,
                )
            )
        ids.append(row_id)
        query = " ".join(str(raw_row.get("query", "")).casefold().split())
        normalized_queries.append(query)
        split = str(raw_row.get("evaluation_split", ""))
        split_counts[split] += 1
        if split not in VALID_SPLITS:
            failures.append(
                _failure(
                    "invalid_evaluation_split",
                    f"Unsupported evaluation_split={split!r}.",
                    row_id,
                )
            )

        claims = raw_row.get("expected_claims", [])
        claim_count = len(claims) if isinstance(claims, list) else 0
        expected_claim_counts.append(claim_count)
        if claim_count < 5:
            failures.append(
                _failure(
                    "insufficient_expected_claims",
                    f"Expected at least 5 claims, found {claim_count}.",
                    row_id,
                )
            )

        sources = raw_row.get("relevant_sources", [])
        if not isinstance(sources, list):
            sources = []
        source_counts.append(len(sources))
        source_texts: list[str] = []
        for source_name in sources:
            normalized_source = Path(str(source_name)).as_posix()
            source_path = corpus_by_name.get(normalized_source)
            if source_path is None:
                failures.append(
                    _failure(
                        "missing_relevant_source",
                        f"Relevant source does not exist: {normalized_source}.",
                        row_id,
                    )
                )
                continue
            source_texts.append(source_path.read_text(encoding="utf-8"))
        joined_sources = "\n".join(source_texts)
        for claim in claims if isinstance(claims, list) else []:
            if joined_sources and _overlap(str(claim), joined_sources) < 0.35:
                warnings.append(
                    _failure(
                        "weak_lexical_claim_support",
                        f"Inspect expected claim support: {claim}",
                        row_id,
                    )
                )

    duplicate_ids = {value for value, count in Counter(ids).items() if count > 1}
    for row_id in sorted(duplicate_ids):
        failures.append(_failure("duplicate_id", f"Duplicate id: {row_id}.", row_id))
    duplicate_queries = {
        value for value, count in Counter(normalized_queries).items() if value and count > 1
    }
    for query in sorted(duplicate_queries):
        failures.append(_failure("duplicate_query", f"Duplicate query: {query}."))

    for left_index, left in enumerate(normalized_queries):
        for right_index in range(left_index + 1, len(normalized_queries)):
            right = normalized_queries[right_index]
            if left == right or not left or not right:
                continue
            if min(_overlap(left, right), _overlap(right, left)) >= 0.75:
                warnings.append(
                    _failure(
                        "high_query_similarity",
                        (
                            f"Questions {ids[left_index]} and {ids[right_index]} "
                            "have high lexical similarity."
                        ),
                    )
                )

    expected_counts = {
        "total": expected_total,
        "calibration": expected_calibration,
        "heldout": expected_heldout,
    }
    actual_counts = {
        "total": len(data),
        "calibration": split_counts.get("calibration", 0),
        "heldout": split_counts.get("heldout", 0),
    }
    for key, expected in expected_counts.items():
        if actual_counts[key] != expected:
            failures.append(
                _failure(
                    "split_count_mismatch",
                    f"{key}: expected {expected}, found {actual_counts[key]}.",
                )
            )

    corpus_files = [
        {
            "path": path.relative_to(corpus).as_posix(),
            "sha256": _sha256(path),
            "bytes": path.stat().st_size,
        }
        for path in corpus_paths
    ]
    return {
        "status": "pass" if not failures else "fail",
        "generated_at": datetime.now(UTC).isoformat(),
        "dataset": str(dataset),
        "corpus_dir": str(corpus),
        "dataset_sha256": _sha256(dataset),
        "dataset_question_count": len(data),
        "split_counts": {
            "calibration": actual_counts["calibration"],
            "heldout": actual_counts["heldout"],
        },
        "expected_split_counts": {
            "calibration": expected_calibration,
            "heldout": expected_heldout,
        },
        "expected_claim_count": {
            "total": sum(expected_claim_counts),
            "minimum": min(expected_claim_counts, default=0),
            "maximum": max(expected_claim_counts, default=0),
            "mean": (
                round(sum(expected_claim_counts) / len(expected_claim_counts), 3)
                if expected_claim_counts
                else 0.0
            ),
        },
        "relevant_source_count": {
            "minimum": min(source_counts, default=0),
            "maximum": max(source_counts, default=0),
            "mean": (
                round(sum(source_counts) / len(source_counts), 3)
                if source_counts
                else 0.0
            ),
        },
        "corpus_files": corpus_files,
        "checked_count": len(data),
        "failed_count": len(failures),
        "failures": failures,
        "warning_count": len(warnings),
        "warnings": warnings,
    }


def write_semantic_dataset_audit(
    report: dict[str, Any],
    root: Path | str,
) -> dict[str, Path]:
    target_root = resolve_project_path(root)
    target_root.mkdir(parents=True, exist_ok=True)
    json_path = target_root / "semantic_dataset_audit.json"
    markdown_path = target_root / "REPORT_SEMANTIC_DATASET_AUDIT.md"
    json_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    lines = [
        "# Semantic Dataset Audit",
        "",
        f"- Status: {report['status']}",
        f"- Questions: {report['dataset_question_count']}",
        f"- Calibration: {report['split_counts']['calibration']}",
        f"- Held-out: {report['split_counts']['heldout']}",
        f"- Dataset SHA256: {report['dataset_sha256']}",
        f"- Failures: {report['failed_count']}",
        f"- Warnings: {report['warning_count']}",
        "",
        "## Dataset Coverage",
        "",
        "| dimension | value |",
        "| --- | ---: |",
        f"| expected claims total | {report['expected_claim_count']['total']} |",
        f"| expected claims mean | {report['expected_claim_count']['mean']} |",
        f"| corpus files | {len(report['corpus_files'])} |",
        "",
        "## Failures",
        "",
    ]
    if report["failures"]:
        for failure in report["failures"]:
            lines.append(
                f"- {failure['code']} {failure.get('row_id', '')}: "
                f"{failure['message']}"
            )
    else:
        lines.append("- None.")
    lines.extend(["", "## Warnings", ""])
    if report["warnings"]:
        for warning in report["warnings"]:
            lines.append(
                f"- {warning['code']} {warning.get('row_id', '')}: "
                f"{warning['message']}"
            )
    else:
        lines.append("- None.")
    markdown_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"json": json_path, "markdown": markdown_path}


def _portable_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()
    except ValueError:
        return str(path.resolve())


def _artifact_record(path: Path, role: str) -> dict[str, Any]:
    return {
        "role": role,
        "path": _portable_path(path),
        "sha256": _sha256(path),
        "bytes": path.stat().st_size,
    }


def build_semantic_freeze_manifest(
    *,
    dataset_path: Path | str,
    calibration_path: Path | str,
    heldout_path: Path | str,
    corpus_dir: Path | str,
    runtime_files: list[Path | str] | tuple[Path | str, ...] | None = None,
    benchmark_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    dataset = resolve_project_path(dataset_path)
    calibration = resolve_project_path(calibration_path)
    heldout = resolve_project_path(heldout_path)
    corpus = resolve_project_path(corpus_dir)
    selected_runtime_files = (
        list(runtime_files)
        if runtime_files is not None
        else [
            *sorted((PROJECT_ROOT / "src" / "gspgemma").rglob("*.py")),
            *sorted((PROJECT_ROOT / "config" / "obligations").glob("*.yaml")),
            PROJECT_ROOT / "pyproject.toml",
            PROJECT_ROOT / "uv.lock",
        ]
    )
    artifacts = [
        _artifact_record(dataset, "combined_dataset"),
        _artifact_record(calibration, "calibration_dataset"),
        _artifact_record(heldout, "heldout_dataset"),
    ]
    artifacts.extend(
        _artifact_record(path, "corpus")
        for path in sorted(item for item in corpus.rglob("*") if item.is_file())
    )
    artifacts.extend(
        _artifact_record(resolve_project_path(path), "runtime")
        for path in selected_runtime_files
    )
    return {
        "schema_version": "semantic_benchmark_freeze.v1",
        "created_at": datetime.now(UTC).isoformat(),
        "status": "frozen",
        "inputs": {
            "dataset": _portable_path(dataset),
            "calibration_dataset": _portable_path(calibration),
            "heldout_dataset": _portable_path(heldout),
            "corpus_dir": _portable_path(corpus),
        },
        "artifact_count": len(artifacts),
        "artifacts": artifacts,
        "benchmark_config": dict(benchmark_config or {}),
    }


def write_semantic_freeze_manifest(
    manifest: dict[str, Any],
    output_path: Path | str,
) -> Path:
    target = resolve_project_path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return target


def verify_semantic_freeze_manifest(manifest_path: Path | str) -> dict[str, Any]:
    target = resolve_project_path(manifest_path)
    manifest = json.loads(target.read_text(encoding="utf-8"))
    failures: list[dict[str, str]] = []
    checked_count = 0
    for artifact in manifest.get("artifacts", []):
        checked_count += 1
        artifact_path = resolve_project_path(artifact["path"])
        if not artifact_path.is_file():
            failures.append(
                {
                    "code": "missing_artifact",
                    "path": str(artifact_path),
                    "error": "Frozen artifact is missing.",
                }
            )
            continue
        actual_sha256 = _sha256(artifact_path)
        if actual_sha256 != artifact.get("sha256"):
            failures.append(
                {
                    "code": "sha256_mismatch",
                    "path": str(artifact_path),
                    "expected": str(artifact.get("sha256", "")),
                    "actual": actual_sha256,
                    "error": "Frozen artifact changed after manifest creation.",
                }
            )
    return {
        "status": "pass" if not failures else "fail",
        "generated_at": datetime.now(UTC).isoformat(),
        "manifest": str(target),
        "manifest_sha256": _sha256(target),
        "schema_version": manifest.get("schema_version"),
        "inputs": manifest.get("inputs", {}),
        "benchmark_config": manifest.get("benchmark_config", {}),
        "checked_count": checked_count,
        "failed_count": len(failures),
        "failures": failures,
    }
