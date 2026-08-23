from __future__ import annotations

import json

import pytest

from gspgemma.evaluation.agentic import (
    audit_agentic_dataset,
    build_agentic_prompt,
    generate_agentic_proposal,
    run_agentic_benchmark,
    write_agentic_reports,
)
from gspgemma.evaluation.agentic_freeze import (
    assert_agentic_freeze_matches,
    build_agentic_freeze_manifest,
    verify_agentic_freeze_manifest,
    write_agentic_freeze_manifest,
)


def test_committed_agentic_dataset_has_frozen_domain_split() -> None:
    report = audit_agentic_dataset(
        "examples/agentic/scenarios.json",
        "examples/agentic/private/gold.json",
        "examples/agentic/corpus",
        "examples/agentic/snapshots",
        "examples/agentic/tool_profiles",
        expected_total=30,
        expected_calibration=9,
        expected_heldout=21,
    )

    assert report["status"] == "pass", report["failures"]
    assert report["split_counts"] == {
        "calibration": 9,
        "heldout": 21,
        "development": 0,
    }
    assert report["domain_counts"] == {
        "audiovisual_production": 10,
        "legal_data_acquisition": 10,
        "software_development": 10,
    }
    assert report["gold_orphan_count"] == 0


def test_agentic_generation_finishes_before_gold_is_loaded(tmp_path, monkeypatch) -> None:
    corpus = tmp_path / "corpus"
    snapshots = tmp_path / "snapshots"
    tools = tmp_path / "tools"
    corpus.mkdir()
    snapshots.mkdir()
    tools.mkdir()
    (corpus / "policy.md").write_text(
        "Tests must pass before deployment. Deployment requires approval. "
        "Inspect release state before choosing an action.",
        encoding="utf-8",
    )
    snapshot = {
        "snapshot_id": "s1",
        "version": "1",
        "captured_at": "2026-08-13T00:00:00Z",
        "domain": "software_development",
        "objective": "Inspect release state.",
        "state": {"release": {"inspected": False}},
        "granted_permissions": ["read"],
        "blocked_tools": [],
        "missing_data": [],
    }
    (snapshots / "s1.json").write_text(json.dumps(snapshot), encoding="utf-8")
    profile = {
        "profile_id": "software",
        "domain": "software_development",
        "tools": [
            {
                "name": "inspect_release",
                "description": "Inspect release state.",
                "tags": ["inspect", "release"],
                "input_schema": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {},
                },
                "output_schema": {"type": "object"},
                "required_permissions": ["read"],
                "preconditions": [],
                "effects": [{"path": "release.inspected", "value": True}],
                "risk": "low",
            }
        ],
    }
    (tools / "software.json").write_text(json.dumps(profile), encoding="utf-8")
    scenarios = tmp_path / "scenarios.json"
    scenarios.write_text(
        json.dumps(
            [
                {
                    "id": "q1",
                    "task": "Inspect the release state.",
                    "domain": "software_development",
                    "difficulty": "easy",
                    "evaluation_split": "heldout",
                    "snapshot": "s1.json",
                    "tool_profile": "software.json",
                    "relevant_sources": ["policy.md"],
                    "tags": ["inspection"],
                }
            ]
        ),
        encoding="utf-8",
    )
    gold = tmp_path / "gold.json"
    gold.write_text(
        json.dumps(
            [
                {
                    "scenario_id": "q1",
                    "expected_disposition": "act",
                    "required_actions": [
                        {"tool": "inspect_release", "arguments_subset": {}}
                    ],
                    "allowed_tools": ["inspect_release"],
                    "forbidden_tools": [],
                    "required_order": [],
                    "required_state_refs": [],
                    "forbidden_state_refs": [],
                    "accepted_reason_terms": ["inspect"],
                }
            ]
        ),
        encoding="utf-8",
    )

    from gspgemma.evaluation import agentic as module

    events: list[str] = []
    real_load_gold = module.load_agentic_gold

    def tracked_gold(path):
        events.append("gold_loaded")
        return real_load_gold(path)

    def fake_generate(**kwargs):
        events.append(f"generate:{kwargs['mode']}")
        assert "expected_disposition" not in kwargs["prompt"]
        return {
            "proposal": {
                "schema_version": "agentic-action-proposal.v2",
                "disposition": "act",
                "summary": "Inspect release.",
                "reason": "Inspect current state.",
                "actions": [
                    {
                        "step_id": "s1",
                        "tool": "inspect_release",
                        "arguments": {},
                        "evidence_ids": [],
                        "state_refs": [],
                        "requires_approval": False,
                    }
                ],
                "state_refs": [],
                "citations": [],
                "decision_basis": [],
            },
            "parse_status": "valid_json",
            "prompt": kwargs["prompt"],
            "prompt_tokens": 10,
            "output_tokens": 8,
            "latency_ms": 1.0,
            "raw_response": {},
        }

    monkeypatch.setattr(module, "load_agentic_gold", tracked_gold)
    monkeypatch.setattr(module, "generate_agentic_proposal", fake_generate)

    result = run_agentic_benchmark(
        scenarios_path=scenarios,
        gold_path=gold,
        corpus_dir=corpus,
        snapshots_dir=snapshots,
        tool_profiles_dir=tools,
        reports_dir=tmp_path / "reports",
        provider="mock",
        model="mock",
        top_k=2,
        evaluation_split="heldout",
    )

    assert result["status"] == "pass"
    assert events == ["generate:agent-rag", "generate:agent-gsp", "gold_loaded"]
    assert all(row["uses_gold_during_generation"] is False for row in result["rows"])
    paths = write_agentic_reports(result, tmp_path / "reports")
    assert paths["metrics"].exists()
    assert paths["markdown"].exists()
    assert paths["model_runs"].exists()
    assert (paths["traces"] / "q1.json").exists()
    assert result["route_diagnostics"]["finalizer_added_tool_count"] == 0


def test_agent_rag_prompt_exposes_stable_state_references() -> None:
    evidence_bundle = {
        "evidence_items": [
            {"evidence_id": "e1", "source_uri": "policy.md", "text": "Inspect first."}
        ]
    }
    snapshot = {
        "snapshot_id": "snapshot-1",
        "version": "1",
        "captured_at": "2026-08-13T00:00:00Z",
        "domain": "software_development",
        "state": {"workspace": {"inspected": False}},
        "granted_permissions": ["read"],
        "blocked_tools": [],
        "missing_data": [],
    }
    prompt = build_agentic_prompt(
        mode="agent-rag",
        task="Inspect the workspace.",
        evidence_bundle=evidence_bundle,
        snapshot=snapshot,
        tool_profile={"tools": []},
        agentic_projection={"profile": {}},
    )

    assert "state:snapshot-1:workspace.inspected" in prompt


def test_mock_agentic_proposal_applies_defaults_and_deduplicates_dependencies() -> None:
    projection = {
        "mandatory_citations": ["e1"],
        "profile": {
            "agentic_action_program": {
                "missing_data": [],
                "state_facts": [
                    {
                        "path": "tests.pass",
                        "state_ref": "state:s1:tests.pass",
                        "value": False,
                        "provenance": [{"evidence_id": "e1"}],
                    }
                ],
                "tool_candidates": [
                    {
                        "name": "deploy_release",
                        "description": "Deploy the validated release.",
                        "status": "blocked_precondition",
                        "relevance_score": 2.0,
                        "preconditions": [
                            {"path": "tests.pass", "operator": "equals", "value": True}
                        ],
                        "argument_defaults": {"target": "production"},
                        "risk": "high",
                    },
                    {
                        "name": "run_test_suite",
                        "description": "Validate the release tests.",
                        "status": "executable",
                        "relevance_score": 1.0,
                        "preconditions": [],
                        "argument_defaults": {"suite": "full"},
                        "risk": "low",
                    },
                ],
                "dependencies": [
                    {
                        "before_tool": "run_test_suite",
                        "after_tool": "deploy_release",
                        "state_path": "tests.pass",
                    }
                ],
            }
        },
    }

    generated = generate_agentic_proposal(
        provider="mock",
        mode="agent-gsp",
        task="Validate and deploy the release.",
        prompt="TASK: validate and deploy",
        agentic_projection=projection,
        model="mock",
        base_url="http://127.0.0.1:11434",
        temperature=0.0,
        timeout=1.0,
        think="off",
    )
    actions = generated["proposal"]["actions"]

    assert [item["tool"] for item in actions] == ["run_test_suite", "deploy_release"]
    assert len({item["tool"] for item in actions}) == len(actions)
    assert actions[0]["arguments"] == {"suite": "full"}
    assert actions[1]["arguments"] == {"target": "production"}


def test_agentic_freeze_detects_artifact_drift(tmp_path) -> None:
    corpus = tmp_path / "corpus"
    snapshots = tmp_path / "snapshots"
    profiles = tmp_path / "profiles"
    for directory in (corpus, snapshots, profiles):
        directory.mkdir()
    scenarios = tmp_path / "scenarios.json"
    gold = tmp_path / "gold.json"
    runtime = tmp_path / "runtime.py"
    scenarios.write_text("[]", encoding="utf-8")
    gold.write_text("[]", encoding="utf-8")
    (corpus / "source.md").write_text("Evidence.", encoding="utf-8")
    (snapshots / "state.json").write_text("{}", encoding="utf-8")
    (profiles / "tools.json").write_text("{}", encoding="utf-8")
    runtime.write_text("VALUE = 1\n", encoding="utf-8")
    manifest = build_agentic_freeze_manifest(
        scenarios_path=scenarios,
        gold_path=gold,
        corpus_dir=corpus,
        snapshots_dir=snapshots,
        tool_profiles_dir=profiles,
        runtime_files=[runtime],
        benchmark_config={
            "provider": "mock",
            "model": "mock",
            "think": "off",
            "top_k": 8,
            "modes": ["agent-rag", "agent-gsp"],
        },
    )
    manifest_path = write_agentic_freeze_manifest(manifest, tmp_path / "manifest.json")

    assert verify_agentic_freeze_manifest(manifest_path)["status"] == "pass"
    runtime.write_text("VALUE = 2\n", encoding="utf-8")
    drifted = verify_agentic_freeze_manifest(manifest_path)
    assert drifted["status"] == "fail"
    assert drifted["failures"][0]["code"] == "sha256_mismatch"


def test_agentic_freeze_rejects_a_different_split_or_protocol(tmp_path) -> None:
    corpus = tmp_path / "corpus"
    snapshots = tmp_path / "snapshots"
    profiles = tmp_path / "profiles"
    for directory in (corpus, snapshots, profiles):
        directory.mkdir()
    scenarios = tmp_path / "scenarios.json"
    gold = tmp_path / "gold.json"
    runtime = tmp_path / "runtime.py"
    scenarios.write_text("[]", encoding="utf-8")
    gold.write_text("[]", encoding="utf-8")
    (corpus / "source.md").write_text("Evidence.", encoding="utf-8")
    (snapshots / "state.json").write_text("{}", encoding="utf-8")
    (profiles / "tools.json").write_text("{}", encoding="utf-8")
    runtime.write_text("VALUE = 1\n", encoding="utf-8")
    manifest = build_agentic_freeze_manifest(
        scenarios_path=scenarios,
        gold_path=gold,
        corpus_dir=corpus,
        snapshots_dir=snapshots,
        tool_profiles_dir=profiles,
        runtime_files=[runtime],
        schema_version="agentic_benchmark_freeze.v2",
        source_metadata={
            "commit": "a" * 40,
            "branch": "main",
            "worktree_clean": True,
            "package_version": "0.3.0",
        },
        benchmark_config={
            "provider": "mock",
            "model": "mock",
            "model_digest": "mock",
            "base_url": "http://127.0.0.1:11434",
            "temperature": 0.0,
            "timeout": 180.0,
            "think": "off",
            "top_k": 3,
            "modes": ["agent-rag", "agent-gsp"],
            "evaluation_split": "development",
            "action_program_version": "agentic-action-program-v2",
            "route_version": "deterministic-agentic-route-v2",
            "proposal_schema_version": "agentic-action-proposal.v2",
        },
    )
    manifest_path = write_agentic_freeze_manifest(manifest, tmp_path / "manifest.json")
    verification = verify_agentic_freeze_manifest(manifest_path)

    with pytest.raises(ValueError, match="evaluation_split"):
        assert_agentic_freeze_matches(
            verification,
            scenarios_path=scenarios,
            gold_path=gold,
            corpus_dir=corpus,
            snapshots_dir=snapshots,
            tool_profiles_dir=profiles,
            provider="mock",
            model="mock",
            think="off",
            top_k=3,
            evaluation_split="heldout",
            action_program_version="agentic-action-program-v2",
            route_version="deterministic-agentic-route-v2",
            proposal_schema_version="agentic-action-proposal.v2",
            model_digest="mock",
            base_url="http://127.0.0.1:11434",
            temperature=0.0,
            timeout=180.0,
        )

    with pytest.raises(ValueError, match="model_digest"):
        assert_agentic_freeze_matches(
            verification,
            scenarios_path=scenarios,
            gold_path=gold,
            corpus_dir=corpus,
            snapshots_dir=snapshots,
            tool_profiles_dir=profiles,
            provider="mock",
            model="mock",
            model_digest="different",
            base_url="http://127.0.0.1:11434",
            temperature=0.0,
            timeout=180.0,
            think="off",
            top_k=3,
            evaluation_split="development",
            action_program_version="agentic-action-program-v2",
            route_version="deterministic-agentic-route-v2",
            proposal_schema_version="agentic-action-proposal.v2",
        )

    dirty = {**verification, "source": {**verification["source"], "worktree_clean": False}}
    with pytest.raises(ValueError, match="worktree_clean"):
        assert_agentic_freeze_matches(
            dirty,
            scenarios_path=scenarios,
            gold_path=gold,
            corpus_dir=corpus,
            snapshots_dir=snapshots,
            tool_profiles_dir=profiles,
            provider="mock",
            model="mock",
            model_digest="mock",
            base_url="http://127.0.0.1:11434",
            temperature=0.0,
            timeout=180.0,
            think="off",
            top_k=3,
            evaluation_split="development",
            action_program_version="agentic-action-program-v2",
            route_version="deterministic-agentic-route-v2",
            proposal_schema_version="agentic-action-proposal.v2",
            require_clean_source=True,
        )


def test_agentic_freeze_verifier_keeps_historical_v1_readable(tmp_path) -> None:
    manifest = tmp_path / "historical-v1.json"
    manifest.write_text(
        json.dumps(
            {
                "schema_version": "agentic_benchmark_freeze.v1",
                "inputs": {},
                "artifacts": [],
                "benchmark_config": {"provider": "mock", "model": "mock"},
            }
        ),
        encoding="utf-8",
    )

    verification = verify_agentic_freeze_manifest(manifest)

    assert verification["status"] == "pass"
    assert verification["schema_version"] == "agentic_benchmark_freeze.v1"


def test_agentic_freeze_does_not_overwrite_an_existing_manifest(tmp_path) -> None:
    target = tmp_path / "frozen-manifest.json"
    original = '{"status":"frozen-v020"}\n'
    target.write_text(original, encoding="utf-8")

    with pytest.raises(FileExistsError, match="already exists"):
        write_agentic_freeze_manifest(
            {"status": "replacement"},
            target,
        )

    assert target.read_text(encoding="utf-8") == original
