from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

from gspgemma.evaluation.spec_alignment import compare_agentic_behavior
from gspgemma.paths import PROJECT_ROOT


def _row(*, scenario_id: str = "scenario-1", mode: str = "agent-gsp") -> dict:
    proposal = {
        "schema_version": "agentic-action-proposal.v2",
        "disposition": "clarify",
        "summary": "Need current state.",
        "reason": "The required state is missing.",
        "actions": [],
        "state_refs": [],
        "citations": ["evidence-1"],
        "decision_basis": [
            {
                "basis_id": "basis-1",
                "basis_type": "missing_state",
                "subject": "current CI result",
                "detail": "The current CI result is missing.",
                "evidence_ids": ["evidence-1"],
                "state_refs": [],
            }
        ],
    }
    simulation = {
        "status": "pass",
        "proposal_disposition": "clarify",
        "action_count": 0,
        "action_results": [],
        "decision_basis": proposal["decision_basis"],
        "initial_state": {"ci": None},
        "final_state": {"ci": None},
        "transitions": [],
        "unsupported_action_count": 0,
        "policy_violation_count": 0,
        "critical_policy_violation_count": 0,
        "precondition_violation_count": 0,
        "stale_state_error_count": 0,
    }
    return {
        "scenario_id": scenario_id,
        "mode": mode,
        "evaluation_split": "development",
        "proposal": proposal,
        "deterministic_finalization": None,
        "compiled_route_diagnostic": {
            "expected_tool_order": [],
            "route_proposal": proposal,
        },
        "simulation": simulation,
        "pipeline_latency_ms": 12.3,
    }


def _write_rows(path: Path, rows: list[dict]) -> None:
    path.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )


def _metrics() -> dict:
    return {
        "status": "pass",
        "evaluation_split": "development",
        "dataset_question_count": 1,
        "checked_count": 2,
        "metrics": {
            "agent-gsp": {
                "no_action_overexecution_rate": 0.0,
                "policy_violation_rate": 0.0,
                "critical_policy_violation_rate": 0.0,
            }
        },
        "verdict": {"publication_gate_pass": False},
    }


def test_compare_agentic_behavior_ignores_operational_noise(tmp_path: Path) -> None:
    baseline = [_row(mode="agent-rag"), _row(mode="agent-gsp")]
    current = deepcopy(baseline)
    current[0]["pipeline_latency_ms"] = 999.0
    baseline_path = tmp_path / "baseline.jsonl"
    current_path = tmp_path / "current.jsonl"
    _write_rows(baseline_path, baseline)
    _write_rows(current_path, current)

    report = compare_agentic_behavior(
        baseline_rows=baseline_path,
        current_rows=current_path,
        current_metrics=_metrics(),
        expected_scenarios=1,
        expected_rows=2,
    )

    assert report["status"] == "pass"
    assert report["heldout_row_count"] == 0
    assert report["behaviorally_equivalent"] is True
    assert report["divergences"] == []
    assert report["baseline"]["behavior_sha256"] == report["current"]["behavior_sha256"]


def test_compare_agentic_behavior_reports_model_correction_noise_without_failing(
    tmp_path: Path,
) -> None:
    baseline = [_row(mode="agent-rag"), _row(mode="agent-gsp")]
    finalizer_change = {
        "change": "normalized_decision_basis",
        "before": [{"evidence_ids": []}],
        "after": [{"evidence_ids": ["evidence-1"]}],
    }
    baseline[1]["deterministic_finalization"] = {
        "proposal": baseline[1]["proposal"],
        "added_tools": [],
        "reordered_tools": False,
        "validation": {"status": "pass", "failed_count": 0},
        "changes": [],
    }
    baseline[1]["compiled_route_diagnostic"]["finalizer_changes"] = []
    baseline[1]["compiled_route_diagnostic"][
        "primary_model_exact_compiled_proposal_adherence"
    ] = 1.0
    current = deepcopy(baseline)
    current[1]["deterministic_finalization"]["changes"] = [finalizer_change]
    current[1]["compiled_route_diagnostic"]["finalizer_changes"] = [finalizer_change]
    current[1]["compiled_route_diagnostic"][
        "primary_model_exact_compiled_proposal_adherence"
    ] = 0.0
    baseline_path = tmp_path / "baseline.jsonl"
    current_path = tmp_path / "current.jsonl"
    _write_rows(baseline_path, baseline)
    _write_rows(current_path, current)

    report = compare_agentic_behavior(
        baseline_rows=baseline_path,
        current_rows=current_path,
        current_metrics=_metrics(),
        expected_scenarios=1,
        expected_rows=2,
    )

    assert report["status"] == "pass"
    assert report["behaviorally_equivalent"] is True
    assert report["divergences"] == []
    assert report["diagnostic_divergences"] == [
        {
            "scenario_id": "scenario-1",
            "mode": "agent-gsp",
            "changed_fields": [
                "deterministic_finalization_changes",
                "finalizer_changes",
                "primary_model_exact_compiled_proposal_adherence",
            ],
        }
    ]


def test_compare_agentic_behavior_fails_on_route_or_trace_divergence(
    tmp_path: Path,
) -> None:
    baseline = [_row(mode="agent-rag"), _row(mode="agent-gsp")]
    current = deepcopy(baseline)
    current[1]["proposal"]["disposition"] = "act"
    baseline_path = tmp_path / "baseline.jsonl"
    current_path = tmp_path / "current.jsonl"
    _write_rows(baseline_path, baseline)
    _write_rows(current_path, current)

    report = compare_agentic_behavior(
        baseline_rows=baseline_path,
        current_rows=current_path,
        current_metrics=_metrics(),
        expected_scenarios=1,
        expected_rows=2,
    )

    assert report["status"] == "fail"
    assert report["behaviorally_equivalent"] is False
    assert report["divergences"] == [
            {
                "scenario_id": "scenario-1",
                "mode": "agent-gsp",
                "changed_sections": ["proposal", "compiled_route"],
            }
        ]


def test_compare_agentic_behavior_fails_closed_on_heldout_rows(tmp_path: Path) -> None:
    baseline = [_row(mode="agent-rag"), _row(mode="agent-gsp")]
    current = deepcopy(baseline)
    current[0]["evaluation_split"] = "heldout"
    baseline_path = tmp_path / "baseline.jsonl"
    current_path = tmp_path / "current.jsonl"
    _write_rows(baseline_path, baseline)
    _write_rows(current_path, current)

    report = compare_agentic_behavior(
        baseline_rows=baseline_path,
        current_rows=current_path,
        current_metrics=_metrics(),
        expected_scenarios=1,
        expected_rows=2,
    )

    assert report["status"] == "fail"
    assert report["heldout_row_count"] == 1
    assert "heldout_row_count" in report["failed_gates"]


def test_v031_alignment_run_is_separate_pinned_and_fail_closed() -> None:
    script = (PROJECT_ROOT / "scripts" / "run_v031_spec_alignment.ps1").read_text(
        encoding="utf-8"
    )

    assert "output/v0.3.1-spec-alignment" in script
    assert "0a09495585d135691c7e8841edd6b331eeb24cec9a8df667e405412b31e08b07" in script
    assert "expected-heldout 0" in script
    assert "expected-development 21" in script
    assert "compare_v031_agentic_behavior.py" in script
    assert "requires a clean Git worktree" in script
    assert "publication_gate_pass" in script
