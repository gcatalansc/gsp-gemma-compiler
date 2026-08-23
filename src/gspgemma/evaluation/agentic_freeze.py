from __future__ import annotations

import hashlib
import json
import re
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from gspgemma.paths import PROJECT_ROOT, resolve_project_path

AGENTIC_FREEZE_V1 = "agentic_benchmark_freeze.v1"
AGENTIC_FREEZE_V2 = "agentic_benchmark_freeze.v2"
SUPPORTED_AGENTIC_FREEZE_VERSIONS = {AGENTIC_FREEZE_V1, AGENTIC_FREEZE_V2}
V2_BENCHMARK_CONFIG_FIELDS = {
    "provider",
    "model",
    "model_digest",
    "base_url",
    "temperature",
    "timeout",
    "think",
    "top_k",
    "modes",
    "evaluation_split",
    "action_program_version",
    "route_version",
    "proposal_schema_version",
}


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


def _git_output(*args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=PROJECT_ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def _source_metadata() -> dict[str, Any]:
    from gspgemma import __version__

    return {
        "commit": _git_output("rev-parse", "HEAD"),
        "branch": _git_output("branch", "--show-current"),
        "worktree_clean": not bool(_git_output("status", "--porcelain")),
        "package_version": __version__,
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
    schema_version: str = AGENTIC_FREEZE_V1,
    source_metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if schema_version not in SUPPORTED_AGENTIC_FREEZE_VERSIONS:
        raise ValueError(f"Unsupported agentic freeze schema: {schema_version}")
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
    manifest = {
        "schema_version": schema_version,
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
    if schema_version == AGENTIC_FREEZE_V2:
        manifest["source"] = dict(source_metadata or _source_metadata())
    return manifest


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
    schema_version = str(manifest.get("schema_version", ""))
    if schema_version not in SUPPORTED_AGENTIC_FREEZE_VERSIONS:
        failures.append(
            {
                "code": "invalid_schema_version",
                "path": str(target),
                "error": "Manifest is not a supported agentic benchmark freeze.",
            }
        )
    if schema_version == AGENTIC_FREEZE_V2:
        source = manifest.get("source", {})
        commit = str(source.get("commit", ""))
        if not re.fullmatch(r"[0-9a-f]{40}", commit):
            failures.append(
                {
                    "code": "invalid_source_commit",
                    "path": str(target),
                    "error": "V2 manifest source commit must be a full Git SHA.",
                }
            )
        for field in ("branch", "worktree_clean", "package_version"):
            if field not in source:
                failures.append(
                    {
                        "code": "missing_source_metadata",
                        "path": str(target),
                        "error": f"V2 manifest source metadata is missing {field}.",
                    }
                )
        missing_config = sorted(
            V2_BENCHMARK_CONFIG_FIELDS - set(manifest.get("benchmark_config", {}))
        )
        if missing_config:
            failures.append(
                {
                    "code": "incomplete_benchmark_config",
                    "path": str(target),
                    "error": f"V2 manifest config is missing: {missing_config}",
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
        "source": manifest.get("source", {}),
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
    model_digest: str | None = None,
    base_url: str | None = None,
    temperature: float | None = None,
    timeout: float | None = None,
    require_clean_source: bool = False,
    source_commit: str | None = None,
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
        "model_digest": model_digest,
        "base_url": base_url,
        "temperature": temperature,
        "timeout": timeout,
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
    source = verification.get("source", {})
    if require_clean_source and source.get("worktree_clean") is not True:
        mismatches["source.worktree_clean"] = {
            "expected": True,
            "actual": source.get("worktree_clean"),
        }
    if source_commit is not None and source.get("commit") != source_commit:
        mismatches["source.commit"] = {
            "expected": source.get("commit"),
            "actual": source_commit,
        }
    if mismatches:
        raise ValueError(f"Agentic benchmark does not match frozen inputs: {mismatches}")
