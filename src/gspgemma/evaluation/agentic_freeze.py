from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from gspgemma.paths import PROJECT_ROOT, resolve_project_path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _portable_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()
    except ValueError:
        return str(path.resolve())


def _artifact(path: Path, role: str) -> dict[str, Any]:
    return {
        "role": role,
        "path": _portable_path(path),
        "sha256": _sha256(path),
        "bytes": path.stat().st_size,
    }


def build_agentic_freeze_manifest(
    *,
    scenarios_path: Path | str,
    gold_path: Path | str,
    corpus_dir: Path | str,
    snapshots_dir: Path | str,
    tool_profiles_dir: Path | str,
    benchmark_config: dict[str, Any],
    runtime_files: list[Path | str] | tuple[Path | str, ...] | None = None,
) -> dict[str, Any]:
    scenarios = resolve_project_path(scenarios_path)
    gold = resolve_project_path(gold_path)
    corpus = resolve_project_path(corpus_dir)
    snapshots = resolve_project_path(snapshots_dir)
    profiles = resolve_project_path(tool_profiles_dir)
    selected_runtime = (
        [resolve_project_path(path) for path in runtime_files]
        if runtime_files is not None
        else [
            *sorted((PROJECT_ROOT / "src" / "gspgemma").rglob("*.py")),
            *sorted((PROJECT_ROOT / "config" / "obligations").glob("*.yaml")),
            PROJECT_ROOT / "pyproject.toml",
            PROJECT_ROOT / "uv.lock",
        ]
    )
    artifacts = [
        _artifact(scenarios, "scenarios"),
        _artifact(gold, "private_gold"),
    ]
    for root, role in (
        (corpus, "corpus"),
        (snapshots, "environment_snapshot"),
        (profiles, "typed_tool_profile"),
    ):
        artifacts.extend(
            _artifact(path, role)
            for path in sorted(item for item in root.rglob("*") if item.is_file())
        )
    artifacts.extend(_artifact(path, "runtime") for path in selected_runtime)
    return {
        "schema_version": "agentic_benchmark_freeze.v1",
        "created_at": datetime.now(UTC).isoformat(),
        "status": "frozen",
        "inputs": {
            "scenarios": _portable_path(scenarios),
            "gold": _portable_path(gold),
            "corpus_dir": _portable_path(corpus),
            "snapshots_dir": _portable_path(snapshots),
            "tool_profiles_dir": _portable_path(profiles),
        },
        "artifact_count": len(artifacts),
        "artifacts": artifacts,
        "benchmark_config": dict(benchmark_config),
    }


def write_agentic_freeze_manifest(
    manifest: dict[str, Any],
    output_path: Path | str,
    *,
    allow_overwrite: bool = False,
) -> Path:
    target = resolve_project_path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and not allow_overwrite:
        raise FileExistsError(
            f"Agentic freeze manifest already exists: {target}. "
            "Choose a separate --manifest path or pass --allow-overwrite explicitly."
        )
    target.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return target


def verify_agentic_freeze_manifest(manifest_path: Path | str) -> dict[str, Any]:
    target = resolve_project_path(manifest_path)
    manifest = json.loads(target.read_text(encoding="utf-8"))
    failures: list[dict[str, str]] = []
    if manifest.get("schema_version") != "agentic_benchmark_freeze.v1":
        failures.append(
            {
                "code": "invalid_schema_version",
                "path": str(target),
                "error": "Manifest is not an agentic benchmark freeze.",
            }
        )
    for artifact in manifest.get("artifacts", []):
        path = resolve_project_path(str(artifact.get("path", "")))
        if not path.is_file():
            failures.append(
                {
                    "code": "missing_artifact",
                    "path": str(path),
                    "error": "Frozen artifact is missing.",
                }
            )
            continue
        actual = _sha256(path)
        if actual != artifact.get("sha256"):
            failures.append(
                {
                    "code": "sha256_mismatch",
                    "path": str(path),
                    "expected": str(artifact.get("sha256", "")),
                    "actual": actual,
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
        "checked_count": len(manifest.get("artifacts", [])),
        "failed_count": len(failures),
        "failures": failures,
    }


def assert_agentic_freeze_matches(
    verification: dict[str, Any],
    *,
    scenarios_path: Path | str,
    gold_path: Path | str,
    corpus_dir: Path | str,
    snapshots_dir: Path | str,
    tool_profiles_dir: Path | str,
    provider: str,
    model: str,
    think: str,
    top_k: int,
    evaluation_split: str | None = None,
    action_program_version: str | None = None,
    route_version: str | None = None,
    proposal_schema_version: str | None = None,
) -> None:
    if verification.get("status") != "pass":
        raise ValueError(f"Agentic freeze verification failed: {verification['failures']}")
    expected_inputs = verification.get("inputs", {})
    actual_inputs = {
        "scenarios": _portable_path(resolve_project_path(scenarios_path)),
        "gold": _portable_path(resolve_project_path(gold_path)),
        "corpus_dir": _portable_path(resolve_project_path(corpus_dir)),
        "snapshots_dir": _portable_path(resolve_project_path(snapshots_dir)),
        "tool_profiles_dir": _portable_path(resolve_project_path(tool_profiles_dir)),
    }
    mismatches = {
        key: {"expected": expected_inputs.get(key), "actual": value}
        for key, value in actual_inputs.items()
        if expected_inputs.get(key) != value
    }
    config = verification.get("benchmark_config", {})
    actual_config = {
        "provider": provider,
        "model": model,
        "think": think,
        "top_k": top_k,
        "modes": ["agent-rag", "agent-gsp"],
        "evaluation_split": evaluation_split,
        "action_program_version": action_program_version,
        "route_version": route_version,
        "proposal_schema_version": proposal_schema_version,
    }
    mismatches.update(
        {
            f"benchmark_config.{key}": {
                "expected": config.get(key),
                "actual": value,
            }
            for key, value in actual_config.items()
            if key in config and config.get(key) != value
        }
    )
    if mismatches:
        raise ValueError(f"Agentic benchmark does not match frozen inputs: {mismatches}")
