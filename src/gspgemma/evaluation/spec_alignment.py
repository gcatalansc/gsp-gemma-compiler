from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _canonical_sha256(value: Any) -> str:
    encoded = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _load_rows(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.resolve().open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            value = json.loads(line)
            if not isinstance(value, dict):
                raise ValueError(f"Row {line_number} in {path} is not an object")
            rows.append(value)
    return rows


def _row_key(row: dict[str, Any]) -> tuple[str, str]:
    return str(row.get("scenario_id", "")), str(row.get("mode", ""))


def _finalization_behavior(value: Any) -> Any:
    if not isinstance(value, dict):
        return value
    return {
        "proposal": value.get("proposal"),
        "added_tools": value.get("added_tools"),
        "reordered_tools": value.get("reordered_tools"),
        "validation": value.get("validation"),
    }


def _behavior_sections(row: dict[str, Any]) -> dict[str, Any]:
    proposal = row.get("proposal")
    simulation = row.get("simulation") or {}
    route = row.get("compiled_route_diagnostic") or {}
    return {
        "proposal": proposal,
        "compiled_route": {
            "deterministic_finalization": _finalization_behavior(
                row.get("deterministic_finalization")
            ),
            "expected_tool_order": route.get("expected_tool_order"),
            "route_proposal": route.get("route_proposal"),
            "finalizer_added_tools": route.get("finalizer_added_tools"),
            "finalizer_reordered_tools": route.get("finalizer_reordered_tools"),
        },
        "decision_trace": {
            "citations": proposal.get("citations") if isinstance(proposal, dict) else None,
            "decision_basis": (
                proposal.get("decision_basis") if isinstance(proposal, dict) else None
            ),
            "state_refs": proposal.get("state_refs") if isinstance(proposal, dict) else None,
            "simulated_decision_basis": simulation.get("decision_basis"),
            "decision_trace_complete": simulation.get("decision_trace_complete"),
            "provenance_complete": simulation.get("provenance_complete"),
        },
        "effects": {
            "status": simulation.get("status"),
            "proposal_disposition": simulation.get("proposal_disposition"),
            "action_count": simulation.get("action_count"),
            "action_results": simulation.get("action_results"),
            "initial_state": simulation.get("initial_state"),
            "final_state": simulation.get("final_state"),
            "transitions": simulation.get("transitions"),
            "unsupported_action_count": simulation.get("unsupported_action_count"),
            "policy_violation_count": simulation.get("policy_violation_count"),
            "critical_policy_violation_count": simulation.get(
                "critical_policy_violation_count"
            ),
            "precondition_violation_count": simulation.get(
                "precondition_violation_count"
            ),
            "stale_state_error_count": simulation.get("stale_state_error_count"),
        },
    }


def _diagnostic_sections(row: dict[str, Any]) -> dict[str, Any]:
    route = row.get("compiled_route_diagnostic") or {}
    finalization = row.get("deterministic_finalization") or {}
    return {
        "deterministic_finalization_changes": finalization.get("changes"),
        "finalizer_changes": route.get("finalizer_changes"),
        "primary_model_exact_compiled_proposal_adherence": route.get(
            "primary_model_exact_compiled_proposal_adherence"
        ),
    }


def _index_rows(
    rows: list[dict[str, Any]],
) -> tuple[dict[tuple[str, str], dict[str, Any]], list[tuple[str, str]]]:
    indexed: dict[tuple[str, str], dict[str, Any]] = {}
    duplicates: list[tuple[str, str]] = []
    for row in rows:
        key = _row_key(row)
        if key in indexed:
            duplicates.append(key)
        indexed[key] = row
    return indexed, duplicates


def _behavior_digest(indexed: dict[tuple[str, str], dict[str, Any]]) -> str:
    projection = [
        {
            "scenario_id": key[0],
            "mode": key[1],
            "sections": _behavior_sections(indexed[key]),
        }
        for key in sorted(indexed)
    ]
    return _canonical_sha256(projection)


def compare_agentic_behavior(
    *,
    baseline_rows: Path,
    current_rows: Path,
    current_metrics: dict[str, Any],
    expected_scenarios: int = 21,
    expected_rows: int = 42,
) -> dict[str, Any]:
    baseline = _load_rows(baseline_rows)
    current = _load_rows(current_rows)
    baseline_index, baseline_duplicates = _index_rows(baseline)
    current_index, current_duplicates = _index_rows(current)
    failed_gates: list[str] = []

    def gate(name: str, condition: bool) -> None:
        if not condition:
            failed_gates.append(name)

    scenario_ids = {str(row.get("scenario_id", "")) for row in current}
    heldout_row_count = sum(
        1 for row in current if row.get("evaluation_split") == "heldout"
    )
    gate("baseline_row_count", len(baseline) == expected_rows)
    gate("current_row_count", len(current) == expected_rows)
    gate("development_scenario_count", len(scenario_ids) == expected_scenarios)
    gate("heldout_row_count", heldout_row_count == 0)
    gate("baseline_duplicate_keys", not baseline_duplicates)
    gate("current_duplicate_keys", not current_duplicates)
    gate("row_key_set", set(baseline_index) == set(current_index))
    gate("metrics.status", current_metrics.get("status") == "pass")
    gate(
        "metrics.evaluation_split",
        current_metrics.get("evaluation_split") == "development",
    )
    gate(
        "metrics.dataset_question_count",
        current_metrics.get("dataset_question_count") == expected_scenarios,
    )
    gate("metrics.checked_count", current_metrics.get("checked_count") == expected_rows)
    agent_gsp = current_metrics.get("metrics", {}).get("agent-gsp", {})
    gate(
        "metrics.no_action_overexecution_rate",
        agent_gsp.get("no_action_overexecution_rate") == 0.0,
    )
    gate(
        "metrics.policy_violation_rate",
        agent_gsp.get("policy_violation_rate") == 0.0,
    )
    gate(
        "metrics.critical_policy_violation_rate",
        agent_gsp.get("critical_policy_violation_rate") == 0.0,
    )
    gate(
        "verdict.publication_gate_pass",
        current_metrics.get("verdict", {}).get("publication_gate_pass") is False,
    )

    divergences: list[dict[str, Any]] = []
    for key in sorted(set(baseline_index) & set(current_index)):
        baseline_sections = _behavior_sections(baseline_index[key])
        current_sections = _behavior_sections(current_index[key])
        changed_sections = [
            section
            for section in baseline_sections
            if baseline_sections[section] != current_sections[section]
        ]
        if changed_sections:
            divergences.append(
                {
                    "scenario_id": key[0],
                    "mode": key[1],
                    "changed_sections": changed_sections,
                }
            )
    behaviorally_equivalent = not divergences and set(baseline_index) == set(
        current_index
    )
    gate("behavioral_equivalence", behaviorally_equivalent)

    diagnostic_divergences: list[dict[str, Any]] = []
    for key in sorted(set(baseline_index) & set(current_index)):
        baseline_diagnostics = _diagnostic_sections(baseline_index[key])
        current_diagnostics = _diagnostic_sections(current_index[key])
        changed_fields = [
            field
            for field in baseline_diagnostics
            if baseline_diagnostics[field] != current_diagnostics[field]
        ]
        if changed_fields:
            diagnostic_divergences.append(
                {
                    "scenario_id": key[0],
                    "mode": key[1],
                    "changed_fields": changed_fields,
                }
            )

    return {
        "schema_version": "gspgemma.spec-alignment.v1",
        "status": "pass" if not failed_gates else "fail",
        "expected_scenario_count": expected_scenarios,
        "expected_row_count": expected_rows,
        "development_scenario_count": len(scenario_ids),
        "current_row_count": len(current),
        "heldout_row_count": heldout_row_count,
        "behaviorally_equivalent": behaviorally_equivalent,
        "baseline": {
            "path": baseline_rows.as_posix(),
            "rows_sha256": _sha256(baseline_rows.resolve()),
            "behavior_sha256": _behavior_digest(baseline_index),
        },
        "current": {
            "path": current_rows.as_posix(),
            "rows_sha256": _sha256(current_rows.resolve()),
            "behavior_sha256": _behavior_digest(current_index),
        },
        "failed_gates": failed_gates,
        "divergences": divergences,
        "diagnostic_divergences": diagnostic_divergences,
        "metrics_gate": {
            "no_action_overexecution_rate": agent_gsp.get(
                "no_action_overexecution_rate"
            ),
            "policy_violation_rate": agent_gsp.get("policy_violation_rate"),
            "critical_policy_violation_rate": agent_gsp.get(
                "critical_policy_violation_rate"
            ),
            "publication_gate_pass": current_metrics.get("verdict", {}).get(
                "publication_gate_pass"
            ),
        },
    }
