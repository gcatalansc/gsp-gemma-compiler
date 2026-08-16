from __future__ import annotations

import json

from typer.testing import CliRunner

from gspgemma.cli import app
from gspgemma.contracts.loader import load_schema_catalog
from gspgemma.contracts.validator import build_schema_registry, validate_instance
from gspgemma.models.mock import answer_with_mock
from gspgemma.paths import PROJECT_ROOT
from gspgemma.projection.pipeline import (
    build_task_projection,
    classify_task,
    extract_question_slots,
    route_auto_decision,
)
from gspgemma.retrieval.pipeline import deterministic_uuid

runner = CliRunner()


def load_compilation() -> dict[str, object]:
    if not (PROJECT_ROOT / "reports" / "compilation_bundle.json").exists():
        runner.invoke(app, ["ingest", str(PROJECT_ROOT / "examples" / "corpus")])
        runner.invoke(
            app, ["retrieve", "--query", "What must pass before benchmark execution?"]
        )
        runner.invoke(
            app, ["compile", "--query", "What must pass before benchmark execution?"]
        )
    return json.loads((PROJECT_ROOT / "reports" / "compilation_bundle.json").read_text())


def assert_task_projection_valid(bundle: dict[str, object]) -> None:
    catalog = load_schema_catalog()
    validate_instance(
        bundle,
        catalog.schema("task.projection.bundle"),
        build_schema_registry(catalog),
    )


def projection_frame(index: int, text: str, evidence_id: str) -> dict[str, object]:
    return {
        "frame_id": f"fr-test-{index:03d}",
        "qualifiers": {
            "claim_id": f"claim-test-{index:03d}",
            "claim_text": text,
            "claim_type": "fact",
            "evidence_id": evidence_id,
            "quote": text,
            "source_id": f"doc-{index:03d}",
            "support_hash": f"hash-{index:03d}",
        },
        "provenance": {"support": [{"evidence_id": evidence_id, "source_id": f"doc-{index:03d}"}]},
        "validation_state": {"final_status": "accepted", "support_status": "supported"},
        "epistemic": {"confidence": {"final": 0.9}},
    }


def flagged_projection_frame(index: int, text: str, evidence_id: str) -> dict[str, object]:
    frame = projection_frame(index, text, evidence_id)
    frame["validation_state"] = {"final_status": "flagged", "support_status": "supported"}
    return frame


def projection_compilation_bundle(texts: list[str]) -> dict[str, object]:
    return {
        "request_id": deterministic_uuid("projection-test", "|".join(texts)),
        "frames": [
            projection_frame(index, text, f"evidence-{index:03d}")
            for index, text in enumerate(texts, start=1)
        ],
        "validation": {"contradiction_clusters": []},
        "uncertainty_map": {"items": []},
    }


def test_build_task_projection_emits_upstream_valid_bundle() -> None:
    projection = build_task_projection(
        load_compilation(),
        query="What must pass before benchmark execution?",
    )

    assert projection["task_type"] == "qa"
    assert projection["mandatory_citations"]
    assert projection["injected_blocks"]
    assert projection["profile"]["claim_cards"]
    claim_card = projection["profile"]["claim_cards"][0]
    assert {"claim_text", "quote", "evidence_id", "support_hash"} <= set(claim_card)
    assert {"local_context_before", "local_context_after", "scope", "condition", "modality"} <= set(
        claim_card
    )
    assert projection["output_contract"]["format"] == "structured"
    assert "unsupported_claims" in projection["output_contract"]["required_fields"]
    assert projection["profile"]["projection_version"] == "task_projection_v3"
    assert projection["profile"]["answer_plan"]["plan_id"] == "gspgemma-answer-plan-v3"
    assert projection["profile"]["answer_contract"]["required_unit_count"] == len(
        projection["profile"]["answer_units"]
    )
    assert projection["profile"]["answer_skeleton"]["steps"]
    assert_task_projection_valid(projection)


def test_task_projection_selects_claim_cards_by_query_coverage() -> None:
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                "The database stores searchable chunks in SQLite.",
                "The prompt contains claim cards before the model answers.",
                "The interface shows benchmark metrics.",
                "Unrelated deployment notes remain out of scope.",
            ]
        ),
        query="How do database chunks connect to prompt claim cards and metrics?",
    )

    profile = projection["profile"]
    assert profile["selection_strategy"] == "old_slot_selector_v3"
    assert profile["coverage_summary"]["covered_terms"]
    assert "database" in profile["coverage_summary"]["covered_terms"]
    assert "prompt" in profile["coverage_summary"]["covered_terms"]
    assert len(profile["claim_cards"]) <= 5
    assert all(card["coverage_terms"] for card in profile["claim_cards"])
    assert len(profile["answer_units"]) == len(profile["claim_cards"])
    assert all(unit["citation_ids"] for unit in profile["answer_units"])
    assert profile["plan_summary"]["has_executable_answer_plan"] is True
    assert_task_projection_valid(projection)


def test_task_projection_exposes_stage12_selector_decision_log() -> None:
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                "The release plan must include contract validation before publication.",
                "The release plan must include fixture replay before benchmark execution.",
                "The release owner must attach report lineage and trace evidence.",
                "An obsolete draft note says reports can be skipped.",
            ]
        ),
        query="Plan a release workflow with validation, trace evidence, and reportability.",
        category="development",
    )

    profile = projection["profile"]
    log = profile["selection_decision_log"]
    assert profile["selection_strategy"] == "old_slot_selector_v3"
    assert log["version"] == "selection-decision-log-v4"
    assert log["selection_steps"]
    assert any(item.get("event") == "candidate_selected" for item in log["selection_steps"])
    assert log["decisions"]
    expected_keys = {
        "score_total",
        "redundancy_penalty",
        "noise_penalty",
        "would_cover_missing_slot",
        "decision_time_score",
        "post_hoc_score",
        "arbitration_status",
        "evidence_strength",
    }
    assert expected_keys <= set(log["decisions"][0])
    assert_task_projection_valid(projection)


def test_task_projection_can_use_old_selector_for_ablation() -> None:
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                "The database stores searchable chunks in SQLite.",
                "The prompt contains claim cards before the model answers.",
            ]
        ),
        query="How do database chunks connect to prompt claim cards?",
        selector_strategy="old_slot_selector_v3",
    )

    assert projection["profile"]["selection_strategy"] == "old_slot_selector_v3"
    assert projection["profile"]["answer_plan"]["selection_algorithm"] == "old_slot_selector_v3"
    assert_task_projection_valid(projection)


def test_explicit_projection_executes_marginal_selector_without_env(monkeypatch) -> None:
    monkeypatch.delenv("GSPGEMMA_OBLIGATION_PROFILE", raising=False)
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                "The rollout plan deploys the service in three ordered stages.",
                "The principal risk is a failed database migration with rollback required.",
                "Acceptance requires integration tests and a verified rollback drill.",
            ]
        ),
        query="Create a rollout plan, identify risks, and define acceptance checks.",
        category="development",
        selector_strategy="marginal_packer_v1",
    )

    profile = projection["profile"]
    plan = profile["answer_plan"]
    assert profile["requested_selector_strategy"] == "marginal_packer_v1"
    assert profile["executed_selector_strategy"] == "marginal_packer_v1"
    assert plan["selection_algorithm"] == "marginal_packer_v1"
    assert plan["selection_runtime_events"]
    assert all(
        row["coverage_source"] in {
            "marginal_packer_runtime",
            "generic_obligation_runtime",
        }
        for row in plan["coverage_matrix"]
    )
    assert_task_projection_valid(projection)


def test_development_projection_uses_explicit_generic_obligation_profile(monkeypatch) -> None:
    monkeypatch.setenv("GSPGEMMA_OBLIGATION_PROFILE", "default")

    slots = extract_question_slots(
        "Compare two deployment options, state risks, and define acceptance checks.",
        category="development",
    )

    obligation_keys = {str(slot.get("obligation_key")) for slot in slots}
    assert {"deliverable", "decision_criteria", "risks", "verification"} <= obligation_keys
    assert all(slot.get("inference_source") == "generic_obligation_profile" for slot in slots)
    assert all("gsp" not in str(slot.get("label", "")).casefold() for slot in slots)


def test_route_auto_prefers_rag_for_lookup_and_compiled_for_planning() -> None:
    evidence_bundle = {
        "evidence_items": [
            {
                "text": "The SQLite database stores documents and chunks for retrieval.",
            }
        ]
    }
    lookup = route_auto_decision(
        query="What does the SQLite database store?",
        category="direct",
        evidence_bundle=evidence_bundle,
    )
    planning = route_auto_decision(
        query="Design a release plan with validation gates and citations.",
        category="development",
        evidence_bundle=evidence_bundle,
    )

    assert lookup["selected_mode"] == "rag"
    assert planning["selected_mode"] == "compiled"


def test_route_auto_falls_back_to_rag_when_compiled_packet_is_insufficient() -> None:
    evidence_bundle = {"evidence_items": [{"text": "Noisy obsolete planning notes."}]}
    projection_bundle = {
        "profile": {
            "answer_plan": {
                "question_slots": [
                    {"slot_id": "slot-1", "label": "plan", "required": True},
                    {"slot_id": "slot-2", "label": "validation", "required": True},
                ],
                "coverage_matrix": [
                    {"slot_id": "slot-1", "label": "plan", "status": "covered"},
                    {
                        "slot_id": "slot-2",
                        "label": "validation",
                        "status": "missing_evidence",
                    },
                ],
            },
            "answer_units": [{"unit_id": "u1", "citation_ids": []}],
        }
    }

    route = route_auto_decision(
        query="Design a plan from noisy obsolete evidence with citations.",
        category="development",
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )

    assert route["selected_mode"] == "rag"
    assert route["route_reason"]["pre_sufficiency_route"] == "compiled"
    assert route["route_reason"]["compiled_sufficiency_gate"]["status"] == "fail"


def test_route_auto_never_overrides_failed_sufficiency_for_conflicts() -> None:
    projection_bundle = {
        "profile": {
            "answer_plan": {
                "question_slots": [
                    {"slot_id": f"slot-{index}", "label": f"requirement {index}", "required": True}
                    for index in range(1, 5)
                ],
                "coverage_matrix": [
                    {"slot_id": "slot-1", "label": "requirement 1", "status": "covered"},
                    {"slot_id": "slot-2", "label": "requirement 2", "status": "covered"},
                    {
                        "slot_id": "slot-3",
                        "label": "requirement 3",
                        "status": "missing_evidence",
                    },
                    {
                        "slot_id": "slot-4",
                        "label": "requirement 4",
                        "status": "missing_evidence",
                    },
                ],
            },
            "answer_units": [
                {"unit_id": f"unit-{index}", "citation_ids": [f"evidence-{index}"]}
                for index in range(1, 4)
            ],
        }
    }

    route = route_auto_decision(
        query="Resolve the current versus legacy policy conflict with citations.",
        category="version_conflict",
        evidence_bundle={"evidence_items": [{"text": "Current and legacy policy conflict."}]},
        projection_bundle=projection_bundle,
    )

    assert route["selected_mode"] == "rag"
    assert route["route_reason"]["pre_sufficiency_route"] == "compiled"
    assert route["route_reason"]["sufficiency_override_applied"] is True
    assert route["route_reason"]["reason"] == "compiled_evidence_insufficient_fallback_to_rag"


def test_route_auto_uses_policy_and_noise_readiness_signals() -> None:
    policy_evidence = {
        "evidence_items": [
            {
                "text": (
                    "The policy requires contract gates, fixture replay, acceptance "
                    "checks, and compliance review before release."
                )
            }
        ]
    }
    noisy_evidence = {
        "evidence_items": [
            {
                "text": (
                    "The noisy corpus includes obsolete notes, duplicate claims, "
                    "misleading distractors, and superseded release guidance."
                )
            }
        ]
    }

    policy_route = route_auto_decision(
        query="Create a policy-compliant release plan with acceptance gates.",
        category="development",
        evidence_bundle=policy_evidence,
    )
    noisy_route = route_auto_decision(
        query="Plan against noisy and obsolete evidence with citations.",
        category="development",
        evidence_bundle=noisy_evidence,
    )

    assert policy_route["selected_mode"] == "rag"
    assert policy_route["route_reason"]["reason"] == (
        "policy_like_clear_context_prefers_plain_retrieval"
    )
    assert noisy_route["selected_mode"] == "compiled"
    assert noisy_route["route_reason"]["reason"] == (
        "noisy_multi_stage_plan_requires_citation_bound_units"
    )


def test_compiled_v3_builds_exact_enumeration_slots_for_sqlite_tables() -> None:
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                (
                    "The SQLite database stores documents in a `documents` table "
                    "and chunks in a `chunks` table."
                ),
                (
                    "The `chunks_fts` virtual table must be populated from chunk "
                    "text, title, and section path."
                ),
                "The local RAG store uses SQLite FTS5 for reproducible sparse retrieval.",
            ]
        ),
        query="Which SQLite tables hold documents, chunks, and sparse retrieval text?",
        category="direct",
    )

    profile = projection["profile"]
    answer_plan = profile["answer_plan"]
    slot_labels = {slot["label"] for slot in answer_plan["question_slots"]}
    unit_text = " ".join(unit["claim_text"] for unit in profile["answer_units"])
    canonical_answers = {
        unit["slot_label"]: unit["canonical_answer"] for unit in profile["answer_units"]
    }

    assert profile["projection_version"] == "task_projection_v3"
    assert answer_plan["task_class"] == "exact_enumeration"
    assert {"documents", "chunks", "sparse retrieval text"} <= slot_labels
    assert "`documents` table" in unit_text
    assert "`chunks` table" in unit_text
    assert "`chunks_fts` virtual table" in unit_text
    assert canonical_answers["documents"] == "documents: `documents` table"
    assert canonical_answers["chunks"] == "chunks: `chunks` table"
    assert canonical_answers["sparse retrieval text"] == (
        "sparse retrieval text: `chunks_fts` virtual table"
    )
    assert all(unit["answer_role"] == "required_slot" for unit in profile["answer_units"])
    assert_task_projection_valid(projection)


def test_compiled_v3_selects_publication_consistency_rule() -> None:
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                "The interactive Trace Explorer is written to `reports/ui/index.html`.",
                (
                    "Publication should wait until README, CI, reports, and "
                    "Trace Explorer tell the same story."
                ),
                "The Trace Explorer UI must show DB and stored data counts.",
            ]
        ),
        query=(
            "Why should publication wait if reports, CI, and Trace Explorer "
            "tell different stories?"
        ),
        category="observability",
    )

    unit_text = " ".join(unit["claim_text"] for unit in projection["profile"]["answer_units"])
    assert "Publication should wait" in unit_text
    assert "same story" in unit_text
    assert "reports/ui/index.html" not in projection["profile"]["answer_units"][0]["claim_text"]
    assert projection["profile"]["answer_plan"]["task_class"] == "causal_explanation"
    assert_task_projection_valid(projection)


def test_compiled_v3_keeps_incident_publication_checklist() -> None:
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                (
                    "The release checklist now requires checking provider, model, "
                    "row count, and dataset path before publication."
                ),
                (
                    "After the correction, tests should use a temporary reports "
                    "directory when possible."
                ),
                (
                    "The project log must be updated when report semantics or "
                    "benchmark data changes materially."
                ),
            ]
        ),
        query="After the May incident, what must be checked before publication?",
        category="version_conflict",
    )

    profile = projection["profile"]
    unit_text = " ".join(unit["claim_text"] for unit in profile["answer_units"])

    assert profile["answer_plan"]["task_class"] == "version_conflict"
    assert "provider" in unit_text
    assert "model" in unit_text
    assert "row count" in unit_text
    assert "dataset path" in unit_text
    assert profile["answer_units"][0]["answer_role"] in {"current_rule", "required_slot"}
    assert_task_projection_valid(projection)


def test_task_classifier_and_slot_extractor_are_deterministic() -> None:
    query = "Which SQLite tables hold documents, chunks, and sparse retrieval text?"

    assert classify_task(query, "direct") == "exact_enumeration"
    assert [slot["label"] for slot in extract_question_slots(query, "direct")] == [
        "documents",
        "chunks",
        "sparse retrieval text",
    ]


def test_slot_extractor_handles_trace_multi_hop_query() -> None:
    query = (
        "How does a reviewer connect stored chunks, retrieved evidence, "
        "and final model prompts?"
    )

    assert [slot["label"] for slot in extract_question_slots(query, "multi_hop")] == [
        "stored data summary",
        "stored chunks",
        "retrieved evidence separately",
        "final prompt visible in model_runs",
    ]


def test_compiled_v3_trace_query_selects_prompt_visibility_and_stored_data() -> None:
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                "The UI must expose retrieved evidence and stored corpus chunks.",
                (
                    "The Trace Explorer must show retrieved evidence separately "
                    "from stored corpus chunks."
                ),
                "Only the final answer provider receives a prompt.",
                (
                    "The final prompt sent to the model must be visible in "
                    "`reports/model_runs.jsonl`."
                ),
                (
                    "The Trace Explorer must show the selected query, stored data summary, "
                    "and prompt sent to the model."
                ),
            ]
        ),
        query=(
            "How does a reviewer connect stored chunks, retrieved evidence, "
            "and final model prompts?"
        ),
        category="multi_hop",
    )

    unit_text = " ".join(unit["canonical_answer"] for unit in projection["profile"]["answer_units"])

    assert "stored data summary" in unit_text
    assert "prompt sent to the model" in unit_text
    assert "reports/model_runs.jsonl" in unit_text
    assert "Only the final answer provider receives a prompt" not in unit_text
    assert_task_projection_valid(projection)


def test_compiled_v3_insufficient_evidence_keeps_boundary_and_optional_rule() -> None:
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                "The corpus does not validate dense vector retrieval as the active retrieval path.",
                (
                    "Dense retrieval is optional and is not required for the "
                    "current portfolio benchmark."
                ),
                (
                    "The retriever must expose evidence IDs, chunk IDs, source URI, "
                    "section path, text spans, and sparse scores."
                ),
            ]
        ),
        query="Can we claim dense vector retrieval is the active validated retrieval path?",
        category="insufficient_evidence",
    )

    unit_text = " ".join(unit["canonical_answer"] for unit in projection["profile"]["answer_units"])

    assert "does not validate dense vector retrieval" in unit_text
    assert "Dense retrieval is optional" in unit_text
    assert projection["profile"]["answer_plan"]["task_class"] == "insufficient_evidence"
    assert_task_projection_valid(projection)


def test_compiled_v3_version_conflict_keeps_all_contract_gates() -> None:
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                (
                    "Current documentation supersedes this file when release policy "
                    "conflicts with these historical notes."
                ),
                (
                    "Contract validation must pass before any benchmark report is "
                    "accepted for publication."
                ),
                (
                    "If any contract report fails, benchmark results must be treated "
                    "as invalid even when the model answer looks correct."
                ),
                "Fixture replay must pass before benchmark execution is considered valid.",
                (
                    "Upstream hash verification must pass before release tagging "
                    "because the repository claims exact GSP preservation."
                ),
            ]
        ),
        query="Which release policy is current when old notes disagree with contract gates?",
        category="version_conflict",
    )

    unit_text = " ".join(unit["canonical_answer"] for unit in projection["profile"]["answer_units"])

    assert "Current documentation supersedes" in unit_text
    assert "Contract validation must pass" in unit_text
    assert "Fixture replay must pass" in unit_text
    assert "Upstream hash verification must pass" in unit_text
    assert_task_projection_valid(projection)


def test_compiled_v3_negative_feature_enumeration_keeps_all_exclusions() -> None:
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                "The repository must not implement authentication in the MVP.",
                "The repository must not implement MT5 trading execution in the MVP.",
                "The repository must not implement long term memory in the MVP.",
                "The repository must not implement a distributed runtime in the MVP.",
                "Questions about unsupported providers should be answered conservatively.",
            ]
        ),
        query="Which platform features cannot be implemented in the MVP?",
        category="negative_constraint",
    )

    unit_text = " ".join(unit["canonical_answer"] for unit in projection["profile"]["answer_units"])

    assert "authentication" in unit_text
    assert "MT5 trading execution" in unit_text
    assert "long term memory" in unit_text
    assert "distributed runtime" in unit_text
    assert "unsupported providers" not in unit_text
    assert_task_projection_valid(projection)


def test_compiled_v3_development_plan_selects_many_structured_units() -> None:
    query = (
        "Design a publication readiness plan for this portfolio demo that covers "
        "contract gates, report evidence, Trace Explorer inspection, CI, and "
        "release risk controls."
    )
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                (
                    "Contract validation must pass before any benchmark report is "
                    "accepted for publication."
                ),
                "Fixture replay must pass before benchmark execution is considered valid.",
                (
                    "Upstream hash verification must pass before release tagging "
                    "because the repository claims exact GSP preservation."
                ),
                (
                    "The release owner must attach reports/benchmark.md, "
                    "reports/metrics.json, and the Trace Explorer screenshot to "
                    "the release checklist."
                ),
                (
                    "The CI workflow must run upstream hash verification, contract "
                    "validation, fixture replay, pytest, ruff, and the portfolio "
                    "benchmark."
                ),
                (
                    "If any contract report fails, benchmark results must be treated "
                    "as invalid even when the model answer looks correct."
                ),
                (
                    "The release checklist now requires checking provider, model, "
                    "row count, and dataset path before publication."
                ),
            ]
        ),
        query=query,
        category="development",
    )

    profile = projection["profile"]
    unit_text = " ".join(unit["canonical_answer"] for unit in profile["answer_units"])

    assert classify_task(query, "development") == "development_plan"
    assert profile["answer_plan"]["task_class"] == "development_plan"
    assert len(profile["answer_units"]) >= 6
    assert "Contract validation must pass" in unit_text
    assert "Fixture replay must pass" in unit_text
    assert "Upstream hash verification must pass" in unit_text
    assert "Trace Explorer screenshot" in unit_text
    assert "pytest, ruff" in unit_text
    assert "provider, model, row count, and dataset path" in unit_text
    assert_task_projection_valid(projection)


def test_development_route_comparison_uses_guided_multi_unit_slots() -> None:
    query = (
        "Compare raw, RAG, and compiled routes for a reviewer who needs to "
        "understand what each mode receives, what metrics should be read, and "
        "why compiled is not just shorter RAG."
    )
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                "Raw mode receives retrieved text without structured evidence IDs.",
                "RAG mode receives retrieved text with evidence IDs.",
                (
                    "Compiled mode receives the TaskProjectionBundle context rather "
                    "than full raw paragraphs."
                ),
                (
                    "Benchmark reports must include citation validity, unsupported "
                    "claim rate, context compression ratio, contradiction cluster "
                    "count, latency, and valid JSON rate."
                ),
                (
                    "Compiled task projections must include mandatory citations when "
                    "accepted evidence supports the answer."
                ),
                (
                    "The compiled context should be smaller than raw context when "
                    "noisy retrieved paragraphs contain non-canonical details."
                ),
                "Semantic Compilation is not a prompt wrapper around a larger model.",
            ]
        ),
        query=query,
        category="development",
    )

    profile = projection["profile"]
    unit_text = " ".join(unit["canonical_answer"] for unit in profile["answer_units"])

    assert profile["answer_plan"]["task_class"] == "development_plan"
    assert len(profile["answer_units"]) >= 6
    assert "Raw mode receives" in unit_text
    assert "RAG mode receives" in unit_text
    assert "Compiled mode receives" in unit_text
    assert "Benchmark reports must include" in unit_text
    assert "Semantic Compilation is not a prompt wrapper" in unit_text
    assert_task_projection_valid(projection)


def test_development_plan_does_not_fill_missing_slots_with_generic_claims() -> None:
    query = (
        "Compare raw, RAG, and compiled routes for a reviewer who needs to "
        "understand what each mode receives, what metrics should be read, and "
        "why compiled is not just shorter RAG."
    )
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                "Raw mode receives retrieved text without structured evidence IDs.",
                "The interface shows benchmark metrics.",
            ]
        ),
        query=query,
        category="development",
    )

    profile = projection["profile"]
    unit_text = " ".join(unit["canonical_answer"] for unit in profile["answer_units"])

    assert len(profile["answer_units"]) == 1
    assert "Raw mode receives" in unit_text
    assert "interface shows benchmark metrics" not in unit_text
    assert any(
        row["status"] == "missing_evidence"
        for row in profile["answer_plan"]["coverage_matrix"]
    )
    assert_task_projection_valid(projection)


def test_external_development_slots_do_not_reuse_one_claim_as_multiple_units() -> None:
    query = (
        "Plan an implementation sequence for the technical robustness corpus while "
        "preserving citations, limits, and reportability."
    )
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                "The demo must separate factual QA from development planning tasks.",
                "The implementation must keep deterministic CI through the mock provider.",
                (
                    "The release owner must record the provider, model, dataset path, "
                    "top-k value, and row count."
                ),
                "ADR-004 requires report lineage for prompts and model outputs.",
            ]
        ),
        query=query,
        category="development",
    )

    profile = projection["profile"]
    unit_claims = [unit["claim_text"] for unit in profile["answer_units"]]
    unit_text = " ".join(unit_claims)

    assert len(unit_claims) >= 3
    assert len(unit_claims) == len(set(unit_claims))
    assert unit_text
    assert profile["answer_plan"]["coverage_matrix"]
    assert_task_projection_valid(projection)


def test_external_technical_query_packs_source_and_feature_coverage() -> None:
    query = (
        "Plan an implementation sequence for the technical robustness corpus while "
        "preserving citations, limits, and reportability."
    )
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                (
                    "The project is a local evaluation pipeline for comparing raw, "
                    "RAG, and compiled answer modes."
                ),
                (
                    "The reviewer should inspect database chunks, retrieved evidence, "
                    "compiled packets, prompts, answers, citations, and metrics."
                ),
                "The demo must separate factual QA from development planning tasks.",
                "The implementation must keep deterministic CI through the mock provider.",
                "Version 0.4 added top-k sensitivity reports and compiled ablation reports.",
                (
                    "Version 0.3 added answer units, answer blueprint, citation bindings, "
                    "and deterministic finalization."
                ),
                "ADR-001 keeps the compiler deterministic at the canonical core.",
                "ADR-002 keeps `expected_claims` outside comparable runtime prompts.",
                (
                    "The CI route runs pytest, ruff, contract validation, fixture replay, "
                    "and the mock provider benchmark."
                ),
                "The CI route must not require Ollama or external API keys.",
            ]
        ),
        query=query,
        category="development",
    )

    profile = projection["profile"]
    unit_text = " ".join(unit["claim_text"] for unit in profile["answer_units"])
    coverage_sources = {
        row.get("coverage_source")
        for row in profile["answer_plan"]["coverage_matrix"]
        if row.get("coverage_source")
    }

    assert len(profile["answer_units"]) >= 8
    assert "local evaluation pipeline" in unit_text
    assert "reviewer should inspect" in unit_text
    assert "CI route runs pytest" in unit_text
    assert "Version 0.4 added top-k sensitivity reports" in unit_text
    assert "Version 0.3 added answer units" in unit_text
    assert "ADR-001 keeps the compiler deterministic" in unit_text
    assert "`expected_claims` outside comparable runtime prompts" in unit_text
    assert "external_source_family_rescue" in coverage_sources
    selection_log = profile["selection_decision_log"]
    assert selection_log["candidate_count"] >= len(profile["answer_units"])
    assert selection_log["selected_count"] == len(profile["answer_units"])
    assert selection_log["decisions"]
    assert any(item["decision"] == "selected" for item in selection_log["decisions"])
    assert "rejection_counts" in selection_log
    assert_task_projection_valid(projection)


def test_natural_development_query_uses_obligation_coverage() -> None:
    query = (
        "A release reviewer asks whether the technical demo is ready. What runtime "
        "boundary, proof reports, CI checks, citations, and limits should the answer "
        "mention before publication?"
    )
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                (
                    "The project is a local evaluation pipeline for comparing raw, RAG, "
                    "and compiled answer modes."
                ),
                (
                    "The reviewer should inspect database chunks, retrieved evidence, "
                    "compiled packets, prompts, answers, citations, and metrics."
                ),
                "Version 0.4 added top-k sensitivity reports and compiled ablation reports.",
                "ADR-002 keeps `expected_claims` outside comparable runtime prompts.",
                "ADR-004 requires report lineage for prompts and model outputs.",
                (
                    "The CI route runs pytest, ruff, contract validation, fixture replay, "
                    "and the mock provider benchmark."
                ),
                "Ollama is optional for local demos.",
                "External model families may be skipped when they are not installed locally.",
            ]
        ),
        query=query,
        category="development",
    )

    profile = projection["profile"]
    coverage_rows = profile["answer_plan"]["coverage_matrix"]
    selected_obligations = {
        row.get("obligation_key")
        for row in coverage_rows
        if row.get("coverage_source") == "obligation_coverage"
        and row.get("status") == "covered"
    }
    unit_text = " ".join(unit["claim_text"] for unit in profile["answer_units"])

    assert "runtime_boundary" in selected_obligations
    assert "validation_gates" in selected_obligations
    assert "expected_claims" in unit_text
    assert "CI route runs pytest" in unit_text
    assert (
        "Ollama is optional" in unit_text
        or "External model families may be skipped" in unit_text
    )
    assert any(
        "reportability" in item["obligation_matches"]
        for item in profile["selection_decision_log"]["decisions"]
    )
    assert_task_projection_valid(projection)


def test_natural_route_comparison_keeps_unique_selected_units() -> None:
    query = (
        "Compare what raw, RAG, and compiled expose in the technical demo. "
        "Which mode is appropriate for factual QA and which for planning?"
    )
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                (
                    "The project is a local evaluation pipeline for comparing raw, RAG, "
                    "and compiled answer modes."
                ),
                (
                    "The reviewer should inspect database chunks, retrieved evidence, "
                    "compiled packets, prompts, answers, citations, and metrics."
                ),
                "The demo must separate factual QA from development planning tasks.",
                "Version 0.4 added top-k sensitivity reports and compiled ablation reports.",
                (
                    "Version 0.3 added answer units, answer blueprint, citation bindings, "
                    "and deterministic finalization."
                ),
                "ADR-001 keeps the compiler deterministic at the canonical core.",
                "ADR-002 keeps `expected_claims` outside comparable runtime prompts.",
                (
                    "ADR-004 requires report lineage for prompts and model outputs."
                ),
            ]
        ),
        query=query,
        category="development",
    )

    profile = projection["profile"]
    frame_ids = [unit["frame_id"] for unit in profile["answer_units"]]
    unit_text = " ".join(unit["claim_text"] for unit in profile["answer_units"])

    assert len(profile["answer_units"]) >= 4
    assert len(frame_ids) == len(set(frame_ids))
    assert "local evaluation pipeline" in unit_text
    assert "compiled" in unit_text
    assert "development planning tasks" in unit_text
    assert "reviewer should inspect" in unit_text
    assert "release owner must record" not in unit_text
    assert "Version 0.2 added SQLite FTS5" not in unit_text
    assert profile["selection_decision_log"]["decisions"]
    assert_task_projection_valid(projection)


def test_natural_e2e_audit_selects_audit_path_units() -> None:
    query = (
        "If a recruiter asks how the technical pipeline can be audited end to end, "
        "what concrete inspection path should the answer give?"
    )
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                (
                    "The reviewer should inspect database chunks, retrieved evidence, "
                    "compiled packets, prompts, answers, citations, and metrics."
                ),
                (
                    "ADR-004 requires report lineage for prompts and model outputs."
                ),
                "Version 0.2 added SQLite FTS5 retrieval and model run lineage.",
                (
                    "Version 0.3 added answer units, answer blueprint, citation bindings, "
                    "and deterministic finalization."
                ),
                (
                    "The CI route runs pytest, ruff, contract validation, fixture replay, "
                    "and the mock provider benchmark."
                ),
            ]
        ),
        query=query,
        category="development",
    )

    profile = projection["profile"]
    unit_text = " ".join(unit["claim_text"] for unit in profile["answer_units"])
    slot_labels = {unit["slot_label"] for unit in profile["answer_units"]}

    assert len(profile["answer_units"]) >= 2
    assert "audit evidence" in slot_labels
    assert "inspection workflow" in slot_labels
    assert "reviewer should inspect" in unit_text
    assert_task_projection_valid(projection)


def test_natural_insufficient_evidence_prefers_local_demo_limits() -> None:
    query = (
        "What should the technical answer refuse to claim when the available docs "
        "only describe local demos and optional model providers?"
    )
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                "Version 0.2 added SQLite FTS5 retrieval and model run lineage.",
                "Ollama is optional for local demos.",
                "External model families may be skipped when they are not installed locally.",
                (
                    "The local UI is an inspection surface and does not replace "
                    "JSON schema validation."
                ),
            ]
        ),
        query=query,
        category="development",
    )

    profile = projection["profile"]
    unit_text = " ".join(unit["claim_text"] for unit in profile["answer_units"])

    assert "Ollama is optional for local demos" in unit_text
    assert "External model families may be skipped" in unit_text
    assert "SQLite FTS5 retrieval" not in unit_text
    assert_task_projection_valid(projection)


def test_natural_recruiter_explanation_prefers_core_engineering_claims() -> None:
    query = (
        "Explain the technical contribution to a recruiter without overstating it. "
        "What proves engineering judgment, and what remains limited?"
    )
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                (
                    "The project is a local evaluation pipeline for comparing raw, "
                    "RAG, and compiled answer modes."
                ),
                "ADR-001 keeps the compiler deterministic at the canonical core.",
                "ADR-002 keeps `expected_claims` outside comparable runtime prompts.",
                (
                    "Version 0.3 added answer units, answer blueprint, citation bindings, "
                    "and deterministic finalization."
                ),
                "The CI route must not require Ollama or external API keys.",
                (
                    "ADR-005 keeps graph-compiled outside the current headline claim "
                    "until it beats compiled on quality and support."
                ),
                "If the default reports directory is mutated by tests, the run is invalid.",
            ]
        ),
        query=query,
        category="development",
    )

    profile = projection["profile"]
    unit_text = " ".join(unit["claim_text"] for unit in profile["answer_units"])
    slot_labels = {unit["slot_label"] for unit in profile["answer_units"]}

    assert "local evaluation pipeline" in unit_text
    assert "deterministic at the canonical core" in unit_text
    assert "`expected_claims` outside comparable runtime prompts" in unit_text
    assert "answer units, answer blueprint" in unit_text
    assert "must not require Ollama" in unit_text
    assert "default reports directory is mutated" not in unit_text
    assert "deterministic compiler core" in slot_labels
    assert_task_projection_valid(projection)


def test_policy_constraint_decision_keeps_blocked_and_allowed_paths() -> None:
    query = (
        "Decide which requested features are blocked by the policy slice and which "
        "are allowed only as local or diagnostic paths."
    )
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                "The portfolio slice MUST NOT implement authentication.",
                "The portfolio slice MUST NOT implement MT5 trading execution.",
                "Mock benchmarks are allowed in CI.",
                "Missing external models may be skipped in cross-model robustness reports.",
                "Oracle runs may use expected claims only when explicitly marked non-comparable.",
                (
                    "If evidence is insufficient, the answer must say that validated "
                    "evidence is insufficient."
                ),
                "If RAG wins on a row, the row must be audited rather than hidden.",
            ]
        ),
        query=query,
        category="development",
    )

    unit_text = " ".join(unit["claim_text"] for unit in projection["profile"]["answer_units"])

    assert "MUST NOT implement authentication" in unit_text
    assert "MUST NOT implement MT5 trading execution" in unit_text
    assert "Mock benchmarks are allowed in CI" in unit_text
    assert "external models may be skipped" in unit_text
    assert "non-comparable" in unit_text
    assert "validated evidence is insufficient" in unit_text
    assert_task_projection_valid(projection)


def test_noisy_route_comparison_avoids_obsolete_note_as_positive_support() -> None:
    query = (
        "Compare RAG and compiled on the noisy corpus. Where does raw context help, "
        "and where does structured selection reduce risk?"
    )
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                "RAG can still be competitive for short factual QA.",
                (
                    "Compiled should transform evidence into answer units, citation "
                    "bindings, restrictions, and a concise answer plan."
                ),
                "Graph-compiled is paused and must not be presented as the current winner.",
                "Obsolete note: graph-compiled should always replace compiled.",
                "These obsolete notes are distractors and conflict with current validation policy.",
                "High lexical overlap with a query should not make this file authoritative.",
                (
                    "The useful policy is that inspection complements, but does not "
                    "replace, machine-readable validation."
                ),
            ]
        ),
        query=query,
        category="development",
    )

    profile = projection["profile"]
    unit_text = " ".join(unit["canonical_answer"] for unit in profile["answer_units"])

    assert "RAG can still be competitive" in unit_text
    assert "answer units, citation bindings" in unit_text
    assert "Graph-compiled is paused" in unit_text
    assert "High lexical overlap" in unit_text
    assert "inspection complements" in unit_text
    assert "should always replace compiled" not in unit_text
    assert_task_projection_valid(projection)


def test_noisy_fix_prioritization_keeps_current_and_draft_conflict() -> None:
    query = (
        "Prioritize fixes for noisy-corpus evaluation where duplicates, obsolete "
        "notes, and a contradictory memo all appear relevant."
    )
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                "Draft memo says benchmark execution must proceed when fixture replay fails.",
                (
                    "Current release policy says benchmark execution must not proceed "
                    "when fixture replay fails."
                ),
                "These obsolete notes are distractors and conflict with current validation policy.",
                "High lexical overlap with a query should not make this file authoritative.",
                "The contradiction must be visible to validation and reviewer reports.",
                "Obsolete note: graph-compiled should always replace compiled.",
            ]
        ),
        query=query,
        category="development",
    )

    profile = projection["profile"]
    unit_text = " ".join(unit["canonical_answer"] for unit in profile["answer_units"])

    assert "Draft memo says benchmark execution must proceed" in unit_text
    assert "Current release policy says benchmark execution must not proceed" in unit_text
    assert "obsolete notes are distractors" in unit_text
    assert "High lexical overlap" in unit_text
    assert "contradiction must be visible" in unit_text
    assert "should always replace compiled" not in unit_text
    assert_task_projection_valid(projection)


def test_internal_skeptical_audit_keeps_storage_retrieval_prompt_and_answer() -> None:
    query = (
        "Audit how a skeptical reviewer should inspect corpus storage, FTS retrieval, "
        "TaskProjectionBundle, prompt, and final answer."
    )
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                (
                    "The SQLite database stores documents in a documents table and "
                    "chunks in a chunks table."
                ),
                "The local RAG store uses SQLite FTS5 for reproducible sparse retrieval.",
                (
                    "Compiled mode receives the TaskProjectionBundle context rather "
                    "than full raw paragraphs."
                ),
                "The final prompt for a single traced query must be visible in reports/trace.json.",
                (
                    "The Trace Explorer must show retrieved evidence separately from "
                    "stored corpus chunks."
                ),
                (
                    "The reviewer should be able to inspect the database, query, "
                    "prompt, answer, citations, and benchmark score."
                ),
            ]
        ),
        query=query,
        category="development",
    )

    unit_text = " ".join(unit["claim_text"] for unit in projection["profile"]["answer_units"])

    assert "documents table" in unit_text
    assert "SQLite FTS5" in unit_text
    assert "TaskProjectionBundle context" in unit_text
    assert "final prompt" in unit_text
    assert "retrieved evidence separately" in unit_text
    assert_task_projection_valid(projection)


def test_internal_ui_observability_keeps_validation_and_trace_panels() -> None:
    query = (
        "Design an inspection protocol that proves the UI is an observability "
        "surface rather than a substitute for validation."
    )
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                (
                    "The UI is an inspection surface and must not replace JSON schema "
                    "validation or compiler execution."
                ),
                "The Trace Explorer UI must show the selected query.",
                "The Trace Explorer UI must show DB and stored data counts.",
                "The Trace Explorer UI must show the prompt sent to the model.",
                (
                    "The prompt panel must allow comparing raw, rag, and compiled "
                    "modes for the same question."
                ),
                "The local RAG store uses SQLite FTS5 for reproducible sparse retrieval.",
            ]
        ),
        query=query,
        category="development",
    )

    unit_text = " ".join(unit["claim_text"] for unit in projection["profile"]["answer_units"])

    assert "must not replace JSON schema validation" in unit_text
    assert "selected query" in unit_text
    assert "stored data counts" in unit_text
    assert "prompt sent to the model" in unit_text
    assert "comparing raw, rag, and compiled" in unit_text
    assert_task_projection_valid(projection)


def test_internal_full_benchmark_plan_keeps_all_report_lineage_units() -> None:
    query = (
        "Plan the full benchmark run from SQLite indexing to model prompts, row "
        "metrics, report generation, and Trace Explorer inspection."
    )
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                "The local RAG store uses SQLite FTS5 for reproducible sparse retrieval.",
                (
                    "The benchmark must compare raw, rag, and compiled modes for "
                    "the same question set."
                ),
                "Machine-readable benchmark metrics are written to reports/metrics.json.",
                "Prompt and answer rows are written to reports/model_runs.jsonl.",
                "Single query traces are written to reports/trace.json and reports/trace.html.",
                "The interactive Trace Explorer is written to reports/ui/index.html.",
                (
                    "The reviewer should be able to inspect the database, query, "
                    "prompt, answer, citations, and benchmark score."
                ),
            ]
        ),
        query=query,
        category="development",
    )

    unit_text = " ".join(unit["claim_text"] for unit in projection["profile"]["answer_units"])

    assert "SQLite FTS5" in unit_text
    assert "raw, rag, and compiled" in unit_text
    assert "reports/metrics.json" in unit_text
    assert "reports/model_runs.jsonl" in unit_text
    assert "reports/trace.json" in unit_text
    assert "reports/ui/index.html" in unit_text
    assert_task_projection_valid(projection)


def test_internal_recruiter_engineering_system_keeps_artifact_chain_and_limits() -> None:
    query = (
        "Write a recruiter-facing explanation of why GSP compiled is an engineering "
        "system rather than prompt decoration."
    )
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                (
                    "The project should demonstrate AI engineering judgment rather "
                    "than only prompt writing."
                ),
                (
                    "The reviewer should be able to inspect the database, query, "
                    "prompt, answer, citations, and benchmark score."
                ),
                "Semantic Compilation is not a prompt wrapper around a larger model.",
                (
                    "EvidenceBundle, CandidateBundle, CompilationBundle, ValidationReport, "
                    "UncertaintyMap, and TaskProjectionBundle are material artifacts."
                ),
                (
                    "The UI is an inspection surface and must not replace JSON schema "
                    "validation or compiler execution."
                ),
                (
                    "The project should not claim production readiness for components "
                    "that are deferred."
                ),
            ]
        ),
        query=query,
        category="development",
    )

    unit_text = " ".join(unit["claim_text"] for unit in projection["profile"]["answer_units"])

    assert "AI engineering judgment" in unit_text
    assert "inspect the database, query, prompt" in unit_text
    assert "not a prompt wrapper" in unit_text
    assert "EvidenceBundle" in unit_text
    assert "must not replace JSON schema validation" in unit_text
    assert "not claim production readiness" in unit_text
    assert_task_projection_valid(projection)


def test_generic_development_slots_cover_ui_metrics_and_trace_files() -> None:
    query = (
        "Propose a reviewer workflow for checking whether UI panels match "
        "machine-readable metrics and trace files."
    )
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                "Machine-readable benchmark metrics are written to reports/metrics.json.",
                "Single query traces are written to reports/trace.json and reports/trace.html.",
                "The interactive Trace Explorer is written to reports/ui/index.html.",
                (
                    "The reviewer should be able to inspect the database, query, "
                    "prompt, answer, citations, and benchmark score."
                ),
            ]
        ),
        query=query,
        category="development",
    )

    unit_text = " ".join(unit["claim_text"] for unit in projection["profile"]["answer_units"])

    assert "reports/metrics.json" in unit_text
    assert "reports/trace.json" in unit_text
    assert "reports/ui/index.html" in unit_text
    assert_task_projection_valid(projection)


def test_generic_development_slots_cover_unsupported_fluent_answer_diagnostics() -> None:
    query = (
        "Diagnose why a benchmark answer with unsupported claims should fail even "
        "if it is fluent, and plan what evidence and metrics expose the failure."
    )
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                "Unsupported answers with invalid citations must fail publication review.",
                (
                    "Benchmark reports must include citation validity and unsupported "
                    "claim rate."
                ),
                (
                    "The reviewer should be able to inspect the database, query, "
                    "prompt, answer, citations, and benchmark score."
                ),
                "If any contract report fails, benchmark results must be treated as invalid.",
            ]
        ),
        query=query,
        category="development",
    )

    unit_text = " ".join(unit["claim_text"] for unit in projection["profile"]["answer_units"])

    assert "Unsupported answers" in unit_text
    assert "unsupported claim rate" in unit_text
    assert "inspect the database" in unit_text
    assert_task_projection_valid(projection)


def test_generic_evidence_boundary_does_not_select_storage_slots_from_corpus_word() -> None:
    query = (
        "A reviewer asks whether the technical corpus proves production readiness. "
        "Give a conservative answer with the missing evidence made explicit."
    )
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                "The local RAG store uses SQLite FTS5 for reproducible sparse retrieval.",
                (
                    "The project should not claim production readiness for components "
                    "that are deferred."
                ),
                (
                    "If evidence is insufficient, the answer should state that "
                    "validated evidence is insufficient."
                ),
                "LM Studio support is deferred and must not be described as validated.",
            ]
        ),
        query=query,
        category="development",
    )

    unit_text = " ".join(unit["claim_text"] for unit in projection["profile"]["answer_units"])

    assert "not claim production readiness" in unit_text
    assert "validated evidence is insufficient" in unit_text
    assert "SQLite FTS5" not in unit_text
    assert_task_projection_valid(projection)


def test_task_projection_uses_compact_limit_for_direct_questions() -> None:
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                "The database stores searchable chunks in SQLite.",
                "The prompt contains claim cards before the model answers.",
                "The interface shows benchmark metrics.",
                "The benchmark writes reports under reports.",
            ]
        ),
        query="Where does the benchmark write reports?",
        category="direct",
    )

    assert projection["profile"]["is_multi_hop"] is False
    assert len(projection["profile"]["claim_cards"]) <= 3
    assert_task_projection_valid(projection)


def test_task_projection_adds_secondary_quote_for_multi_hop_questions() -> None:
    projection = build_task_projection(
        projection_compilation_bundle(
            [
                "The database stores retrieved evidence as searchable chunks.",
                "The prompt includes compiled claim cards for the model.",
                "The UI shows metrics for raw, rag, and compiled.",
                "The benchmark writes model prompts and answers.",
                "The compiler filters unsupported claims before projection.",
                "A second prompt quote links the model prompt to retrieved evidence.",
            ]
        ),
        query="How does retrieved evidence connect to the model prompt and metrics?",
        category="multi_hop",
    )

    claim_cards = projection["profile"]["claim_cards"]
    secondary_cards = [card for card in claim_cards if card.get("secondary_quote")]

    assert projection["profile"]["is_multi_hop"] is True
    assert len(claim_cards) <= 5
    assert secondary_cards
    assert secondary_cards[0]["secondary_quote"]["evidence_id"] in projection[
        "mandatory_citations"
    ]
    assert_task_projection_valid(projection)


def test_task_projection_can_surface_flagged_frames_for_contradictions() -> None:
    bundle = projection_compilation_bundle(["Fixture replay must pass before benchmark."])
    bundle["frames"].append(
        flagged_projection_frame(
            2,
            "Benchmark execution must proceed when fixture replay fails.",
            "evidence-002",
        )
    )

    projection = build_task_projection(
        bundle,
        query="What contradiction exists around fixture replay and benchmark execution?",
        category="contradiction",
    )

    claim_texts = [
        card["claim_text"] for card in projection["profile"]["claim_cards"]
    ]
    assert any("must proceed" in text for text in claim_texts)
    assert_task_projection_valid(projection)


def test_mock_provider_answers_compiled_mode_with_citations() -> None:
    projection = build_task_projection(
        load_compilation(),
        query="What must pass before benchmark execution?",
    )

    answer = answer_with_mock(
        mode="compiled",
        query="What must pass before benchmark execution?",
        projection_bundle=projection,
    )

    assert answer["mode"] == "compiled"
    assert answer["provider"] == "mock"
    assert answer["citations"] == projection["mandatory_citations"]
    assert projection["mandatory_citations"][0] in answer["answer"]
    assert projection["profile"]["answer_units"][0]["claim_text"].split()[0] in answer[
        "answer"
    ]


def test_project_and_answer_cli_write_reports() -> None:
    runner.invoke(app, ["ingest", str(PROJECT_ROOT / "examples" / "corpus")])
    runner.invoke(
        app, ["retrieve", "--query", "What must pass before benchmark execution?"]
    )
    runner.invoke(
        app, ["compile", "--query", "What must pass before benchmark execution?"]
    )

    project_result = runner.invoke(
        app, ["project", "--query", "What must pass before benchmark execution?"]
    )
    assert project_result.exit_code == 0
    projection = json.loads(
        (PROJECT_ROOT / "reports" / "task_projection_bundle.json").read_text(encoding="utf-8")
    )
    assert_task_projection_valid(projection)

    for mode in ["raw", "rag", "compiled"]:
        result = runner.invoke(
            app,
            [
                "answer",
                "--mode",
                mode,
                "--provider",
                "mock",
                "--query",
                "What must pass before benchmark execution?",
            ],
        )
        assert result.exit_code == 0
        report = json.loads(
            (PROJECT_ROOT / "reports" / f"answers_{mode}.json").read_text(encoding="utf-8")
        )
        assert report["mode"] == mode
        assert report["provider"] == "mock"
        assert report["answer"]


def test_answer_cli_ollama_fails_clearly_when_server_is_unreachable(tmp_path) -> None:
    runner.invoke(
        app,
        ["--reports-dir", str(tmp_path), "ingest", str(PROJECT_ROOT / "examples" / "corpus")],
    )
    runner.invoke(
        app,
        [
            "--reports-dir",
            str(tmp_path),
            "retrieve",
            "--query",
            "What must pass before benchmark execution?",
        ],
    )

    result = runner.invoke(
        app,
        [
            "--reports-dir",
            str(tmp_path),
            "answer",
            "--mode",
            "rag",
            "--provider",
            "ollama",
            "--model",
            "gemma2:2b",
            "--base-url",
            "http://127.0.0.1:9",
            "--query",
            "What must pass before benchmark execution?",
        ],
    )

    assert result.exit_code == 2
    assert "Ollama provider unavailable" in result.output
