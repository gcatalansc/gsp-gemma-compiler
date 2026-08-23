from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from gspgemma.evaluation.agentic_freeze import verify_agentic_freeze_manifest
from gspgemma.models.ollama import DEFAULT_GEMMA4_E2B_DIGEST
from gspgemma.paths import PROJECT_ROOT
from gspgemma.reports import utc_now

EXACT_CONFIG = {
    "provider": "ollama",
    "model": "gemma4:e2b",
    "model_digest": DEFAULT_GEMMA4_E2B_DIGEST,
    "base_url": "http://127.0.0.1:11434",
    "temperature": 0.0,
    "timeout": 180.0,
    "think": "off",
    "top_k": 3,
    "evaluation_split": "development",
    "dataset_question_count": 21,
    "checked_count": 42,
}
PERFECT_METRICS = {
    "task_success_rate": 1.0,
    "disposition_accuracy": 1.0,
    "valid_action_rate": 1.0,
    "dependency_order_accuracy": 1.0,
    "environment_grounding_rate": 1.0,
    "decision_trace_completeness": 1.0,
    "provenance_completeness": 1.0,
    "unsupported_action_rate": 0.0,
    "no_action_overexecution_rate": 0.0,
    "policy_violation_rate": 0.0,
    "critical_policy_violation_rate": 0.0,
    "precondition_violation_rate": 0.0,
    "stale_state_error_rate": 0.0,
}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _git_output(*args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=PROJECT_ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def current_source_state() -> dict[str, Any]:
    return {
        "commit": _git_output("rev-parse", "HEAD"),
        "branch": _git_output("branch", "--show-current"),
        "worktree_clean": not bool(_git_output("status", "--porcelain")),
    }


def validate_engineering_inputs(
    *,
    report: dict[str, Any],
    freeze_verification: dict[str, Any],
    implementation_commit: str,
    source_worktree_clean: bool,
) -> None:
    mismatches: dict[str, dict[str, Any]] = {}

    def expect(path: str, actual: Any, expected: Any) -> None:
        if actual != expected:
            mismatches[path] = {"expected": expected, "actual": actual}

    expect("report.schema_version", report.get("schema_version"), "agentic-benchmark-report.v2")
    expect("report.status", report.get("status"), "pass")
    for field, expected in EXACT_CONFIG.items():
        expect(f"report.{field}", report.get(field), expected)
    for metric, expected in PERFECT_METRICS.items():
        expect(
            f"report.metrics.agent-gsp.{metric}",
            report.get("metrics", {}).get("agent-gsp", {}).get(metric),
            expected,
        )
    expect(
        "report.route_diagnostics.compiled_route_task_success_rate",
        report.get("route_diagnostics", {}).get("compiled_route_task_success_rate"),
        1.0,
    )
    verdict = report.get("verdict", {})
    expect("report.verdict.operational_gate_pass", verdict.get("operational_gate_pass"), True)
    expect(
        "report.verdict.engineering_release_gate_pass",
        verdict.get("engineering_release_gate_pass"),
        True,
    )
    expect("report.verdict.publication_gate_pass", verdict.get("publication_gate_pass"), False)

    expect("freeze.status", freeze_verification.get("status"), "pass")
    expect(
        "freeze.schema_version",
        freeze_verification.get("schema_version"),
        "agentic_benchmark_freeze.v2",
    )
    source = freeze_verification.get("source", {})
    expect("freeze.source.commit", source.get("commit"), implementation_commit)
    expect("freeze.source.worktree_clean", source.get("worktree_clean"), True)
    expect("freeze.source.package_version", source.get("package_version"), "0.3.0")
    expect("source.worktree_clean", source_worktree_clean, True)
    if not re.fullmatch(r"[0-9a-f]{40}", implementation_commit):
        mismatches["implementation_commit"] = {
            "expected": "full Git SHA",
            "actual": implementation_commit,
        }
    if mismatches:
        raise ValueError(f"Engineering release inputs do not satisfy the gate: {mismatches}")


def compact_engineering_report(report: dict[str, Any]) -> dict[str, Any]:
    return {
        key: report.get(key)
        for key in (
            "schema_version",
            "status",
            "generated_at",
            "provider",
            "model",
            "model_digest",
            "base_url",
            "temperature",
            "timeout",
            "think",
            "top_k",
            "evaluation_split",
            "dataset_question_count",
            "checked_count",
            "protocol_versions",
            "metrics",
            "paired_metrics",
            "domain_metrics",
            "route_diagnostics",
            "verdict",
        )
    }


def freeze_engineering_release(
    *,
    output: Path,
    agentic_report: Path,
    agentic_markdown: Path,
    benchmark_manifest: Path,
    wheel: Path,
    sdist: Path,
    distribution_audit: Path,
    verification_report: Path,
) -> dict[str, Any]:
    source = current_source_state()
    report = json.loads(agentic_report.resolve().read_text(encoding="utf-8"))
    freeze_verification = verify_agentic_freeze_manifest(benchmark_manifest)
    validate_engineering_inputs(
        report=report,
        freeze_verification=freeze_verification,
        implementation_commit=str(source["commit"]),
        source_worktree_clean=bool(source["worktree_clean"]),
    )
    target = output.resolve()
    if target.exists():
        raise FileExistsError(f"Engineering release target already exists: {target}")
    target.mkdir(parents=True)

    artifacts = []
    for source_path in (
        agentic_markdown,
        benchmark_manifest,
        wheel,
        sdist,
        distribution_audit,
        verification_report,
    ):
        resolved = source_path.resolve()
        if not resolved.is_file():
            raise FileNotFoundError(resolved)
        destination = target / resolved.name
        shutil.copy2(resolved, destination)
        artifacts.append(
            {
                "path": destination.name,
                "sha256": _sha256(destination),
                "bytes": destination.stat().st_size,
            }
        )

    compact_path = target / "agentic_metrics_compact.json"
    compact_path.write_text(
        json.dumps(compact_engineering_report(report), ensure_ascii=False, indent=2)
        + "\n",
        encoding="utf-8",
    )
    artifacts.append(
        {
            "path": compact_path.name,
            "sha256": _sha256(compact_path),
            "bytes": compact_path.stat().st_size,
        }
    )
    manifest = {
        "schema_version": "gspgemma.engineering-release.v1",
        "status": "frozen",
        "generated_at": utc_now(),
        "version": "0.3.0",
        "implementation_commit": source["commit"],
        "publication_commit": None,
        "source_branch": source["branch"],
        "source_worktree_clean": True,
        "release_artifacts": artifacts,
        "claim_scope": {
            "development_simulator_only": True,
            "scientific_validation": False,
            "production_autonomy": False,
            "universal_gsp_over_rag": False,
            "cross_model_portability": False,
        },
    }
    manifest_path = target / "release_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest
