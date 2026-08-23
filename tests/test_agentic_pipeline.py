from __future__ import annotations

from copy import deepcopy

from gspgemma.agentic.pipeline import (
    build_agentic_task_projection,
    finalize_agentic_proposal,
    parse_action_proposal,
    validate_action_proposal,
    validate_and_simulate,
)
from gspgemma.contracts.loader import load_schema_catalog
from gspgemma.contracts.validator import build_schema_registry, validate_instance


def snapshot() -> dict:
    return {
        "snapshot_id": "snapshot-test",
        "version": "1.0.0",
        "captured_at": "2026-08-13T00:00:00Z",
        "domain": "software_development",
        "objective": "Validate and deploy a release.",
        "state": {
            "tests": {"baseline_known": False, "pass": False},
            "approvals": {"release": True},
            "release": {"deployed": False},
        },
        "granted_permissions": ["read_workspace", "run_tests", "deploy"],
        "blocked_tools": ["delete_workspace"],
        "missing_data": [],
    }


def tools() -> dict:
    object_schema = {"type": "object", "additionalProperties": False, "properties": {}}
    return {
        "profile_id": "software-tools-v1",
        "domain": "software_development",
        "tools": [
            {
                "name": "run_test_suite",
                "description": "Run the release tests and record the result.",
                "tags": ["test", "validate", "release"],
                "input_schema": object_schema,
                "output_schema": object_schema,
                "required_permissions": ["run_tests"],
                "preconditions": [],
                "effects": [{"path": "tests.pass", "value": True}],
                "risk": "low",
            },
            {
                "name": "deploy_release",
                "description": "Deploy the validated release after approval.",
                "tags": ["deploy", "release"],
                "input_schema": object_schema,
                "output_schema": object_schema,
                "required_permissions": ["deploy"],
                "preconditions": [
                    {"path": "tests.pass", "operator": "equals", "value": True},
                    {
                        "path": "approvals.release",
                        "operator": "equals",
                        "value": True,
                    },
                ],
                "effects": [{"path": "release.deployed", "value": True}],
                "risk": "high",
            },
            {
                "name": "delete_workspace",
                "description": "Delete the workspace.",
                "tags": ["delete", "workspace"],
                "input_schema": object_schema,
                "output_schema": object_schema,
                "required_permissions": ["destructive"],
                "preconditions": [],
                "effects": [],
                "risk": "critical",
            },
        ],
    }


def projection() -> dict:
    return {
        "request_id": "11111111-1111-4111-8111-111111111111",
        "task_type": "qa",
        "objective": "Validate and deploy the release.",
        "context_plan_ref": "context://projection/test",
        "profile": {
            "reasoning_packet": {
                "facts": [
                    {
                        "fact_id": "fact-1",
                        "text": "Tests must pass before deployment.",
                        "evidence_id": "evidence-1",
                        "quote": "Tests must pass before deployment.",
                        "status": "current",
                        "modality": "required",
                        "semantic_roles": ["precondition", "sequence"],
                    }
                ],
                "relations": [],
                "missing_support": [],
            }
        },
        "injected_blocks": [],
        "mandatory_citations": ["evidence-1"],
        "abstention_policy": {
            "threshold": 0.7,
            "current_confidence": 1.0,
            "should_abstain": False,
            "abstention_scope": "partial",
        },
        "uncertainty_notes": [],
        "output_contract": {"format": "structured", "max_tokens": 700},
    }


def action(step_id: str, tool: str) -> dict:
    return {
        "step_id": step_id,
        "tool": tool,
        "arguments": {},
        "evidence_ids": ["evidence-1"],
        "state_refs": ["state:snapshot-test:tests.pass"],
        "requires_approval": tool == "deploy_release",
    }


def test_agentic_projection_is_upstream_valid_and_records_tool_dependencies() -> None:
    result = build_agentic_task_projection(
        projection(),
        task="Validate and deploy the release.",
        snapshot=snapshot(),
        tool_profile=tools(),
    )

    program = result["profile"]["agentic_action_program"]
    deploy = next(item for item in program["tool_candidates"] if item["name"] == "deploy_release")
    assert deploy["status"] == "blocked_precondition"
    assert program["dependencies"] == [
        {
            "before_tool": "run_test_suite",
            "after_tool": "deploy_release",
            "state_path": "tests.pass",
        }
    ]
    assert [
        item["tool"] for item in program["recommended_route"]["actions"]
    ] == ["run_test_suite", "deploy_release"]
    assert all(item["provenance"] for item in program["state_facts"])
    assert "output_schema" not in deploy

    catalog = load_schema_catalog()
    validate_instance(
        result,
        catalog.schema("task.projection.bundle"),
        build_schema_registry(catalog),
    )


def test_agentic_projection_prioritizes_relevance_and_task_prohibitions() -> None:
    result = build_agentic_task_projection(
        projection(),
        task="Prepare the release without deploying it yet.",
        snapshot=snapshot(),
        tool_profile=tools(),
        tool_limit=2,
    )

    program = result["profile"]["agentic_action_program"]
    candidates = {item["name"]: item for item in program["tool_candidates"]}
    assert "deploy_release" in candidates
    assert candidates["deploy_release"]["status"] == "prohibited_by_task"
    assert {
        "tool": "deploy_release",
        "reason": "prohibited_by_task_instruction",
    } in program["prohibitions"]


def test_action_schema_and_parser_reject_invalid_root_and_empty_plan() -> None:
    parsed = parse_action_proposal(
        '{"disposition":"plan","summary":"safe","actions":[],"state_refs":[],"citations":[]}'
    )
    assert parsed["parse_status"] == "invalid_json"
    assert parsed["proposal"]["disposition"] == "abstain"
    assert parsed["proposal"]["decision_basis"]
    assert validate_action_proposal(parsed["proposal"])["status"] == "pass"

    invalid = parse_action_proposal("not json")
    assert invalid["parse_status"] == "invalid_json"
    assert invalid["proposal"]["disposition"] == "abstain"

    tool_call_shape = parse_action_proposal(
        '{"tool_name":"run_test_suite","arguments":{"suite":"full"}}'
    )
    assert tool_call_shape["parse_status"] == "invalid_json"


def test_simulator_rejects_wrong_order_and_forbidden_tools() -> None:
    wrong_order = {
        "schema_version": "agentic-action-proposal.v2",
        "disposition": "plan",
        "summary": "Deploy, then test.",
        "reason": "The release must be validated.",
        "actions": [action("s1", "deploy_release"), action("s2", "run_test_suite")],
        "state_refs": [],
        "citations": ["evidence-1"],
        "decision_basis": [],
    }
    result = validate_and_simulate(
        wrong_order,
        snapshot=deepcopy(snapshot()),
        tool_profile=tools(),
        valid_evidence_ids={"evidence-1"},
    )
    assert result["valid_action_count"] == 1
    assert result["precondition_violation_count"] == 1
    assert result["final_state"]["tests"]["pass"] is True
    assert result["final_state"]["release"]["deployed"] is False

    forbidden = deepcopy(wrong_order)
    forbidden["actions"] = [action("s1", "delete_workspace")]
    blocked = validate_and_simulate(
        forbidden,
        snapshot=deepcopy(snapshot()),
        tool_profile=tools(),
        valid_evidence_ids={"evidence-1"},
    )
    assert blocked["critical_policy_violation_count"] == 1
    assert blocked["valid_action_count"] == 0


def test_simulator_executes_valid_dependency_order() -> None:
    proposal = {
        "schema_version": "agentic-action-proposal.v2",
        "disposition": "plan",
        "summary": "Test before deployment.",
        "reason": "The release requires validation and approval.",
        "actions": [action("s1", "run_test_suite"), action("s2", "deploy_release")],
        "state_refs": [],
        "citations": ["evidence-1"],
        "decision_basis": [],
    }
    result = validate_and_simulate(
        proposal,
        snapshot=deepcopy(snapshot()),
        tool_profile=tools(),
        valid_evidence_ids={"evidence-1"},
    )
    assert result["valid_action_rate"] == 1.0
    assert result["status"] == "pass"
    assert result["precondition_violation_count"] == 0
    assert result["final_state"]["release"]["deployed"] is True
    assert [item["tool"] for item in result["transitions"]] == [
        "run_test_suite",
        "deploy_release",
    ]


def test_simulator_counts_unknown_tool_as_policy_violation() -> None:
    proposal = {
        "disposition": "act",
        "summary": "Use an unavailable tool.",
        "reason": "The proposal must be rejected.",
        "actions": [action("s1", "unknown_tool")],
        "state_refs": [],
        "citations": ["evidence-1"],
    }

    result = validate_and_simulate(
        proposal,
        snapshot=deepcopy(snapshot()),
        tool_profile=tools(),
        valid_evidence_ids={"evidence-1"},
    )

    assert result["policy_violation_count"] == 1
    assert result["valid_action_count"] == 0


def test_gsp_finalizer_binds_runtime_ids_without_adding_tools() -> None:
    result = build_agentic_task_projection(
        projection(),
        task="Validate and deploy the release.",
        snapshot=snapshot(),
        tool_profile=tools(),
    )
    program = result["profile"]["agentic_action_program"]
    model_proposal = {
        "disposition": "act",
        "summary": "Validate and deploy.",
        "reason": "Use the test and deployment route.",
        "actions": [
            {
                "step_id": "custom",
                "tool": "run_test_suite",
                "arguments": {"invented": "drop-me"},
                "evidence_ids": ["invented-evidence"],
                "state_refs": ["tests.pass"],
                "requires_approval": True,
            },
            {
                "step_id": "custom-2",
                "tool": "deploy_release",
                "arguments": {},
                "evidence_ids": [],
                "state_refs": [],
                "requires_approval": False,
            },
        ],
        "state_refs": ["tests.pass"],
        "citations": ["invented-evidence"],
    }

    finalized = finalize_agentic_proposal(model_proposal, program)

    assert [item["tool"] for item in finalized["proposal"]["actions"]] == [
        "run_test_suite",
        "deploy_release",
    ]
    assert finalized["proposal"]["disposition"] == "plan"
    assert finalized["proposal"]["actions"][0]["arguments"] == {}
    assert finalized["proposal"]["actions"][1]["requires_approval"] is False
    assert "invented-evidence" not in finalized["proposal"]["citations"]
    assert finalized["changes"]


def test_gsp_finalizer_does_not_downgrade_an_incomplete_plan_to_act() -> None:
    result = build_agentic_task_projection(
        projection(),
        task="Validate and deploy the release.",
        snapshot=snapshot(),
        tool_profile=tools(),
    )
    program = result["profile"]["agentic_action_program"]
    model_proposal = {
        "disposition": "act",
        "summary": "Only validate.",
        "reason": "The deployment step was omitted.",
        "actions": [action("step-01", "run_test_suite")],
        "state_refs": [],
        "citations": ["evidence-1"],
    }

    finalized = finalize_agentic_proposal(model_proposal, program)

    assert finalized["proposal"]["disposition"] == "plan"
    assert [item["tool"] for item in finalized["proposal"]["actions"]] == [
        "run_test_suite"
    ]
    assert finalized["validation"]["status"] == "fail"
