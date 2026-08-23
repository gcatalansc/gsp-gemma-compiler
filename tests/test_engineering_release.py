from __future__ import annotations

from copy import deepcopy

import pytest

from gspgemma.evaluation.engineering_release import validate_engineering_inputs
from gspgemma.models.ollama import DEFAULT_GEMMA4_E2B_DIGEST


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
            "engineering_release_gate_pass": True,
            "publication_gate_pass": False,
        },
    }


def _freeze(commit: str = "a" * 40, *, clean: bool = True) -> dict:
    return {
        "status": "pass",
        "schema_version": "agentic_benchmark_freeze.v2",
        "source": {
            "commit": commit,
            "branch": "main",
            "worktree_clean": clean,
            "package_version": "0.3.0",
        },
    }


def test_engineering_release_validation_requires_exact_gate_and_source() -> None:
    commit = "a" * 40

    validate_engineering_inputs(
        report=_report(),
        freeze_verification=_freeze(commit),
        implementation_commit=commit,
        source_worktree_clean=True,
    )

    wrong_digest = deepcopy(_report())
    wrong_digest["model_digest"] = "b" * 64
    with pytest.raises(ValueError, match="model_digest"):
        validate_engineering_inputs(
            report=wrong_digest,
            freeze_verification=_freeze(commit),
            implementation_commit=commit,
            source_worktree_clean=True,
        )

    with pytest.raises(ValueError, match="worktree_clean"):
        validate_engineering_inputs(
            report=_report(),
            freeze_verification=_freeze(commit, clean=False),
            implementation_commit=commit,
            source_worktree_clean=True,
        )
