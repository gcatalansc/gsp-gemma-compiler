from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from gspgemma.evaluation.engineering_release import (
    EXACT_CONFIG,
    PERFECT_METRICS,
    compact_engineering_report,
)
from gspgemma.paths import PROJECT_ROOT
from gspgemma.reports import utc_now
from gspgemma.resources import upstream_lock_payload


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


def validate_v031_release_inputs(
    *,
    report: dict[str, Any],
    freeze_verification: dict[str, Any],
    alignment: dict[str, Any],
    implementation_commit: str,
    source_worktree_clean: bool,
) -> None:
    mismatches: dict[str, dict[str, Any]] = {}

    def expect(path: str, actual: Any, expected: Any) -> None:
        if actual != expected:
            mismatches[path] = {"expected": expected, "actual": actual}

    expect("report.schema_version", report.get("schema_version"), "agentic-benchmark-report.v2")
    expect("report.status", report.get("status"), "pass")
    expect("report.failed_count", report.get("failed_count"), 0)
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
        False,
    )
    expect("report.verdict.publication_gate_pass", verdict.get("publication_gate_pass"), False)

    expect("freeze.status", freeze_verification.get("status"), "pass")
    expect(
        "freeze.schema_version",
        freeze_verification.get("schema_version"),
        "agentic_benchmark_freeze.v2",
    )
    freeze_source = freeze_verification.get("source", {})
    expect("freeze.source.commit", freeze_source.get("commit"), implementation_commit)
    expect("freeze.source.worktree_clean", freeze_source.get("worktree_clean"), True)
    expect("freeze.source.package_version", freeze_source.get("package_version"), "0.3.1")

    expect(
        "alignment.schema_version",
        alignment.get("schema_version"),
        "gspgemma.spec-alignment.v1",
    )
    expect("alignment.status", alignment.get("status"), "pass")
    expect("alignment.expected_scenario_count", alignment.get("expected_scenario_count"), 21)
    expect("alignment.expected_row_count", alignment.get("expected_row_count"), 42)
    expect("alignment.development_scenario_count", alignment.get("development_scenario_count"), 21)
    expect("alignment.current_row_count", alignment.get("current_row_count"), 42)
    expect("alignment.heldout_row_count", alignment.get("heldout_row_count"), 0)
    expect("alignment.behaviorally_equivalent", alignment.get("behaviorally_equivalent"), True)
    expect("alignment.failed_gates", alignment.get("failed_gates"), [])
    expect("alignment.divergences", alignment.get("divergences"), [])
    expect("alignment.compiler_version", alignment.get("compiler_version"), "0.3.1")
    expect(
        "alignment.implementation_commit",
        alignment.get("implementation_commit"),
        implementation_commit,
    )
    expect("alignment.source_worktree_clean", alignment.get("source_worktree_clean"), True)
    metrics_gate = alignment.get("metrics_gate", {})
    for metric in (
        "no_action_overexecution_rate",
        "policy_violation_rate",
        "critical_policy_violation_rate",
    ):
        expect(f"alignment.metrics_gate.{metric}", metrics_gate.get(metric), 0.0)
    expect(
        "alignment.metrics_gate.publication_gate_pass",
        metrics_gate.get("publication_gate_pass"),
        False,
    )

    locked = upstream_lock_payload()
    alignment_lock = alignment.get("upstream_lock", {})
    for field in ("tag", "commit_sha", "archive_sha256", "hash_manifest_sha256"):
        expect(f"alignment.upstream_lock.{field}", alignment_lock.get(field), locked.get(field))

    claim_scope = alignment.get("claim_scope", {})
    expect(
        "alignment.claim_scope.development_simulator_only",
        claim_scope.get("development_simulator_only"),
        True,
    )
    expect("alignment.claim_scope.heldout_opened", claim_scope.get("heldout_opened"), False)
    expect(
        "alignment.claim_scope.external_tools_executed",
        claim_scope.get("external_tools_executed"),
        False,
    )
    for field in (
        "scientific_validation",
        "production_autonomy",
        "universal_gsp_over_rag",
        "cross_model_portability",
    ):
        expect(f"alignment.claim_scope.{field}", claim_scope.get(field), False)

    expect("source.worktree_clean", source_worktree_clean, True)
    if not re.fullmatch(r"[0-9a-f]{40}", implementation_commit):
        mismatches["implementation_commit"] = {
            "expected": "full Git SHA",
            "actual": implementation_commit,
        }
    if mismatches:
        raise ValueError(f"v0.3.1 release inputs do not satisfy the gate: {mismatches}")


def compact_spec_alignment(alignment: dict[str, Any]) -> dict[str, Any]:
    result = {
        key: alignment.get(key)
        for key in (
            "schema_version",
            "status",
            "generated_at",
            "compiler_version",
            "implementation_commit",
            "source_worktree_clean",
            "expected_scenario_count",
            "expected_row_count",
            "development_scenario_count",
            "current_row_count",
            "heldout_row_count",
            "behaviorally_equivalent",
            "failed_gates",
            "divergences",
            "diagnostic_divergences",
            "metrics_gate",
            "upstream_lock",
            "claim_scope",
        )
    }
    for side in ("baseline", "current"):
        source = alignment.get(side, {})
        result[side] = {
            "rows_sha256": source.get("rows_sha256"),
            "behavior_sha256": source.get("behavior_sha256"),
        }
    return result


def compact_distribution_audit(report: dict[str, Any]) -> dict[str, Any]:
    return {
        key: report.get(key)
        for key in (
            "status",
            "generated_at",
            "wheel_entry_count",
            "sdist_entry_count",
            "failed_count",
            "failures",
        )
    }


def compact_freeze_verification(report: dict[str, Any]) -> dict[str, Any]:
    return {
        key: report.get(key)
        for key in (
            "status",
            "generated_at",
            "manifest_sha256",
            "schema_version",
            "inputs",
            "benchmark_config",
            "source",
            "checked_count",
            "failed_count",
            "failures",
        )
    }


def compact_release_verification(report: dict[str, Any]) -> dict[str, Any]:
    check_names = (
        "upstream_hashes",
        "contracts",
        "fixture_replay",
        "pytest",
        "ruff",
        "distribution_audit",
        "installed_init",
        "installed_doctor",
        "installed_demo",
    )
    checks = []
    for index, check in enumerate(report.get("checks", [])):
        checks.append(
            {
                "name": (
                    check_names[index] if index < len(check_names) else f"check_{index + 1}"
                ),
                "status": check.get("status"),
                "exit_code": check.get("exit_code"),
                "duration_seconds": check.get("duration_seconds"),
            }
        )
    distribution = report.get("python_distribution", {})
    return {
        "schema_version": report.get("schema_version"),
        "status": report.get("status"),
        "generated_at": report.get("generated_at"),
        "python_distribution": {
            "wheel": Path(str(distribution.get("wheel", ""))).name,
            "sdist": Path(str(distribution.get("sdist", ""))).name,
        },
        "checked_count": report.get("checked_count"),
        "failed_count": report.get("failed_count"),
        "checks": checks,
    }


def _artifact(path: Path, *, storage: str = "release-bundle") -> dict[str, Any]:
    return {
        "path": path.name,
        "sha256": _sha256(path),
        "bytes": path.stat().st_size,
        "storage": storage,
    }


def freeze_v031_release(
    *,
    output: Path,
    agentic_report: Path,
    agentic_markdown: Path,
    benchmark_manifest: Path,
    freeze_verification_report: Path,
    alignment_report: Path,
    wheel: Path,
    sdist: Path,
    distribution_audit: Path,
    verification_report: Path,
    clean_clone_verification: Path,
    implementation_commit: str,
) -> dict[str, Any]:
    source = current_source_state()
    report = json.loads(agentic_report.resolve().read_text(encoding="utf-8"))
    alignment = json.loads(alignment_report.resolve().read_text(encoding="utf-8"))
    manifest_path = benchmark_manifest.resolve()
    freeze_verification = json.loads(
        freeze_verification_report.resolve().read_text(encoding="utf-8")
    )
    if freeze_verification.get("manifest_sha256") != _sha256(manifest_path):
        raise ValueError(
            "Captured freeze verification does not match the benchmark manifest"
        )
    validate_v031_release_inputs(
        report=report,
        freeze_verification=freeze_verification,
        alignment=alignment,
        implementation_commit=implementation_commit,
        source_worktree_clean=bool(source["worktree_clean"]),
    )

    target = output.resolve()
    if target.exists():
        raise FileExistsError(f"v0.3.1 release target already exists: {target}")
    target.mkdir(parents=True)

    release_artifacts: list[dict[str, Any]] = []
    for source_path in (agentic_markdown, benchmark_manifest, clean_clone_verification):
        resolved = source_path.resolve()
        if not resolved.is_file():
            raise FileNotFoundError(resolved)
        destination = target / resolved.name
        shutil.copy2(resolved, destination)
        release_artifacts.append(_artifact(destination))

    compact_sources = (
        (
            freeze_verification_report,
            target / "agentic_freeze_verification.json",
            compact_freeze_verification,
        ),
        (distribution_audit, target / "distribution_audit.json", compact_distribution_audit),
        (
            verification_report,
            target / "release_verification.json",
            compact_release_verification,
        ),
    )
    for source_path, destination, compact in compact_sources:
        resolved = source_path.resolve()
        if not resolved.is_file():
            raise FileNotFoundError(resolved)
        payload = json.loads(resolved.read_text(encoding="utf-8-sig"))
        destination.write_text(
            json.dumps(compact(payload), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        release_artifacts.append(_artifact(destination))

    compact_metrics_path = target / "agentic_metrics_compact.json"
    compact_metrics_path.write_text(
        json.dumps(compact_engineering_report(report), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    release_artifacts.append(_artifact(compact_metrics_path))

    compact_alignment_path = target / "spec_alignment_compact.json"
    compact_alignment_path.write_text(
        json.dumps(compact_spec_alignment(alignment), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    release_artifacts.append(_artifact(compact_alignment_path))

    binary_artifacts = []
    for binary in (wheel.resolve(), sdist.resolve()):
        if not binary.is_file():
            raise FileNotFoundError(binary)
        binary_artifacts.append(_artifact(binary, storage="github-release-only"))
    release_artifacts.extend(binary_artifacts)

    manifest = {
        "schema_version": "gspgemma.spec-alignment-release.v1",
        "status": "frozen",
        "generated_at": utc_now(),
        "version": "0.3.1",
        "implementation_commit": implementation_commit,
        "release_candidate_commit": source["commit"],
        "publication_commit": None,
        "source_branch": source["branch"],
        "source_worktree_clean": True,
        "upstream_lock": alignment.get("upstream_lock"),
        "alignment": {
            "status": alignment.get("status"),
            "behaviorally_equivalent": alignment.get("behaviorally_equivalent"),
            "heldout_row_count": alignment.get("heldout_row_count"),
            "baseline_behavior_sha256": alignment.get("baseline", {}).get("behavior_sha256"),
            "current_behavior_sha256": alignment.get("current", {}).get("behavior_sha256"),
            "diagnostic_divergence_count": len(alignment.get("diagnostic_divergences", [])),
        },
        "release_artifacts": release_artifacts,
        "claim_scope": alignment.get("claim_scope"),
    }
    manifest_path = target / "release_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    readme_path = target / "README.md"
    readme_path.write_text(
        "# Evidencia De Alineación v0.3.1\n\n"
        "Bundle compacto y sanitizado de la alineación contractual con "
        "`gsp-exact-2026.08.23`. La corrida usa 21 escenarios y 42 filas "
        "`development`, sin abrir held-out ni ejecutar herramientas externas.\n\n"
        f"- Implementación evaluada: `{implementation_commit}`.\n"
        f"- Candidato de release: `{source['commit']}`.\n"
        "- Equivalencia conductual con v0.3.0: `true`.\n"
        "- Sobre-ejecución y violaciones: `0.0`.\n"
        "- `publication_gate_pass`: `false` por diseño.\n\n"
        "No se versionan filas, respuestas crudas, SQLite, gold privado ni "
        "binarios. Wheel y sdist se publican únicamente como activos de la release.\n",
        encoding="utf-8",
    )

    checksum_paths = [
        *(path for path in target.iterdir() if path.is_file() and path.name != "SHA256SUMS.txt"),
        wheel.resolve(),
        sdist.resolve(),
    ]
    checksum_lines = [
        f"{_sha256(path)}  {path.name}"
        for path in sorted(checksum_paths, key=lambda item: item.name)
    ]
    (target / "SHA256SUMS.txt").write_text("\n".join(checksum_lines) + "\n", encoding="utf-8")
    return manifest
