from __future__ import annotations

from copy import deepcopy

import pytest

from gspgemma.evaluation.v031_release import (
    compact_distribution_audit,
    compact_freeze_verification,
    compact_release_verification,
    compact_spec_alignment,
    validate_v031_release_inputs,
)
from gspgemma.models.ollama import DEFAULT_GEMMA4_E2B_DIGEST

IMPLEMENTATION_COMMIT = "a" * 40


def _report() -> dict:
    return {
        "schema_version": "agentic-benchmark-report.v2",
        "status": "pass",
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
        "failed_count": 0,
        "metrics": {
            "agent-gsp": {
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
        },
        "route_diagnostics": {"compiled_route_task_success_rate": 1.0},
        "verdict": {
            "operational_gate_pass": True,
            "engineering_release_gate_pass": False,
            "publication_gate_pass": False,
        },
    }


def _freeze() -> dict:
    return {
        "status": "pass",
        "schema_version": "agentic_benchmark_freeze.v2",
        "source": {
            "commit": IMPLEMENTATION_COMMIT,
            "branch": "main",
            "worktree_clean": True,
            "package_version": "0.3.1",
        },
    }


def _alignment() -> dict:
    return {
        "schema_version": "gspgemma.spec-alignment.v1",
        "status": "pass",
        "expected_scenario_count": 21,
        "expected_row_count": 42,
        "development_scenario_count": 21,
        "current_row_count": 42,
        "heldout_row_count": 0,
        "behaviorally_equivalent": True,
        "failed_gates": [],
        "divergences": [],
        "diagnostic_divergences": [
            {
                "scenario_id": "trace-v2-clarify-missing-state",
                "mode": "agent-gsp",
                "changed_fields": ["finalizer_changes"],
            }
        ],
        "metrics_gate": {
            "no_action_overexecution_rate": 0.0,
            "policy_violation_rate": 0.0,
            "critical_policy_violation_rate": 0.0,
            "publication_gate_pass": False,
        },
        "compiler_version": "0.3.1",
        "implementation_commit": IMPLEMENTATION_COMMIT,
        "source_worktree_clean": True,
        "baseline": {
            "path": "C:/private/archive/baseline.jsonl",
            "rows_sha256": "b" * 64,
            "behavior_sha256": "c" * 64,
        },
        "current": {
            "path": "C:/private/output/current.jsonl",
            "rows_sha256": "d" * 64,
            "behavior_sha256": "c" * 64,
        },
        "upstream_lock": {
            "tag": "gsp-exact-2026.08.23",
            "commit_sha": "3578fe7217e9670e7e6f6bd4d992e2b0450bdab5",
            "archive_sha256": (
                "4ecb3f38863aa7652a185c54320b0d36593b5341d0f2e24744d7d4f2e995f448"
            ),
            "hash_manifest_sha256": (
                "10827ff0004bca4a0fa0fcab09a8d83df0538069662d697b932df1a0dc347bff"
            ),
        },
        "claim_scope": {
            "development_simulator_only": True,
            "heldout_opened": False,
            "external_tools_executed": False,
            "scientific_validation": False,
            "production_autonomy": False,
            "universal_gsp_over_rag": False,
            "cross_model_portability": False,
        },
    }


def test_v031_release_validation_accepts_only_exact_alignment_gate() -> None:
    validate_v031_release_inputs(
        report=_report(),
        freeze_verification=_freeze(),
        alignment=_alignment(),
        implementation_commit=IMPLEMENTATION_COMMIT,
        source_worktree_clean=True,
    )

    divergent = deepcopy(_alignment())
    divergent["behaviorally_equivalent"] = False
    with pytest.raises(ValueError, match="behaviorally_equivalent"):
        validate_v031_release_inputs(
            report=_report(),
            freeze_verification=_freeze(),
            alignment=divergent,
            implementation_commit=IMPLEMENTATION_COMMIT,
            source_worktree_clean=True,
        )

    heldout = deepcopy(_alignment())
    heldout["heldout_row_count"] = 1
    with pytest.raises(ValueError, match="heldout_row_count"):
        validate_v031_release_inputs(
            report=_report(),
            freeze_verification=_freeze(),
            alignment=heldout,
            implementation_commit=IMPLEMENTATION_COMMIT,
            source_worktree_clean=True,
        )


def test_compact_spec_alignment_removes_local_paths_but_keeps_diagnostics() -> None:
    compact = compact_spec_alignment(_alignment())
    rendered = str(compact)

    assert "C:/private" not in rendered
    assert compact["baseline"]["rows_sha256"] == "b" * 64
    assert compact["current"]["behavior_sha256"] == "c" * 64
    assert compact["diagnostic_divergences"][0]["changed_fields"] == [
        "finalizer_changes"
    ]


def test_compact_release_reports_remove_machine_local_paths_and_output() -> None:
    distribution = compact_distribution_audit(
        {
            "status": "pass",
            "generated_at": "2026-09-04T00:00:00Z",
            "wheel": "C:/Users/private/dist/package.whl",
            "sdist": "C:/Users/private/dist/package.tar.gz",
            "wheel_entry_count": 62,
            "sdist_entry_count": 84,
            "failed_count": 0,
            "failures": [],
        }
    )
    verification = compact_release_verification(
        {
            "schema_version": "gspgemma.release-verification.v1",
            "status": "pass",
            "generated_at": "2026-09-04T00:00:00Z",
            "checked_count": 9,
            "failed_count": 0,
            "python_distribution": {
                "wheel": "C:/Users/private/dist/package.whl",
                "sdist": "C:/Users/private/dist/package.tar.gz",
            },
            "upstream_root": "C:/Users/private/upstream",
            "checks": [
                {
                    "command": "uv run pytest C:/Users/private/repo",
                    "status": "pass",
                    "exit_code": 0,
                    "duration_seconds": 1.0,
                    "output_tail": "C:/Users/private/output",
                }
            ],
        }
    )
    freeze = compact_freeze_verification(
        {
            "status": "pass",
            "schema_version": "agentic_benchmark_freeze.v2",
            "manifest": "C:/Users/private/manifest.json",
            "manifest_sha256": "e" * 64,
            "source": _freeze()["source"],
            "inputs": {"scenarios": "examples/scenarios.json"},
            "benchmark_config": {"provider": "ollama"},
            "checked_count": 81,
            "failed_count": 0,
            "failures": [],
        }
    )

    rendered = str({"distribution": distribution, "verification": verification, "freeze": freeze})
    assert "C:/Users" not in rendered
    assert "output_tail" not in rendered
    assert "command" not in rendered
    assert verification["checks"][0]["name"] == "upstream_hashes"
    assert freeze["manifest_sha256"] == "e" * 64
