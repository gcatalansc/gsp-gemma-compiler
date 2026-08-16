from __future__ import annotations

import json

from gspgemma.contracts.loader import load_schema_catalog
from gspgemma.contracts.validator import build_schema_registry, validate_instance
from gspgemma.evaluation.benchmark import (
    build_prompt,
    claim_support_rate,
    expected_claim_evidence_availability_rate,
    expected_claim_stage_details,
    expected_claim_support_rate,
    resolve_reasoning_citation_aliases,
    run_benchmark,
)
from gspgemma.ingest.pipeline import build_corpus_index
from gspgemma.paths import PROJECT_ROOT
from gspgemma.projection.pipeline import (
    build_task_projection,
    compiled_sufficiency_gate,
    route_auto_decision,
)
from gspgemma.retrieval.pipeline import deterministic_uuid
from gspgemma.retrieval.sqlite_store import (
    build_sqlite_store,
    retrieve_evidence_sqlite,
    retrieve_reasoning_packet,
)
from gspgemma.semantic.pipeline import (
    build_semantic_index,
    infer_reasoning_contract,
    proposition_semantic_roles,
)


def projection_compilation_bundle(texts: list[str]) -> dict[str, object]:
    frames = []
    for index, text in enumerate(texts, start=1):
        evidence_id = f"evidence-{index:03d}"
        frames.append(
            {
                "frame_id": f"fr-semantic-{index:03d}",
                "qualifiers": {
                    "claim_id": f"claim-semantic-{index:03d}",
                    "claim_text": text,
                    "claim_type": "fact",
                    "evidence_id": evidence_id,
                    "quote": text,
                    "source_id": f"doc-{index:03d}",
                    "support_hash": f"hash-{index:03d}",
                },
                "provenance": {
                    "support": [
                        {"evidence_id": evidence_id, "source_id": f"doc-{index:03d}"}
                    ]
                },
                "validation_state": {
                    "final_status": "accepted",
                    "support_status": "supported",
                },
                "epistemic": {"confidence": {"final": 0.9}},
            }
        )
    return {
        "request_id": deterministic_uuid("semantic-projection-test", "|".join(texts)),
        "frames": frames,
        "validation": {"contradiction_clusters": []},
        "uncertainty_map": {"items": []},
    }


def semantic_fixture_index() -> dict[str, object]:
    return {
        "schema_version": "gspgemma.corpus-index.v1",
        "generated_at": "2026-08-11T00:00:00Z",
        "corpus_dir": "file:///semantic-fixture",
        "documents": [
            {
                "doc_id": "doc-current",
                "source_uri": "file:///current.md",
                "relative_path": "current.md",
                "title": "Current policy",
                "sha256": "a" * 64,
                "chunk_count": 1,
            },
            {
                "doc_id": "doc-legacy",
                "source_uri": "file:///legacy.md",
                "relative_path": "legacy.md",
                "title": "Legacy policy",
                "sha256": "b" * 64,
                "chunk_count": 1,
            },
            {
                "doc_id": "doc-noise",
                "source_uri": "file:///noise.md",
                "relative_path": "noise.md",
                "title": "Unrelated note",
                "sha256": "c" * 64,
                "chunk_count": 1,
            },
        ],
        "chunks": [
            {
                "chunk_id": "chunk-current",
                "doc_id": "doc-current",
                "source_uri": "file:///current.md",
                "title": "Current policy",
                "section_path": ["Release"],
                "modality": "text",
                "span_start": 0,
                "span_end": 142,
                "text": (
                    "Current policy requires fixture replay before benchmark publication. "
                    "It supersedes the legacy shortcut after the 2026 review."
                ),
            },
            {
                "chunk_id": "chunk-legacy",
                "doc_id": "doc-legacy",
                "source_uri": "file:///legacy.md",
                "title": "Legacy policy",
                "section_path": ["Historical release"],
                "modality": "text",
                "span_start": 0,
                "span_end": 86,
                "text": "Legacy policy allowed benchmark publication when fixture replay failed.",
            },
            {
                "chunk_id": "chunk-noise",
                "doc_id": "doc-noise",
                "source_uri": "file:///noise.md",
                "title": "Unrelated note",
                "section_path": ["Colors"],
                "modality": "text",
                "span_start": 0,
                "span_end": 54,
                "text": "The dashboard color palette uses neutral gray controls.",
            },
        ],
    }


def evidence_bundle_for_semantic_fixture() -> dict[str, object]:
    return {
        "evidence_items": [
            {
                "evidence_id": "ev-current",
                "chunk_id": "chunk-current",
                "doc_id": "doc-current",
                "text": (
                    "Current policy requires fixture replay before benchmark publication. "
                    "It supersedes the legacy shortcut after the 2026 review."
                ),
            },
            {
                "evidence_id": "ev-legacy",
                "chunk_id": "chunk-legacy",
                "doc_id": "doc-legacy",
                "text": "Legacy policy allowed benchmark publication when fixture replay failed.",
            },
        ]
    }


def test_semantic_index_builds_context_rich_propositions_and_version_relations() -> None:
    semantic = build_semantic_index(semantic_fixture_index())

    assert len(semantic["propositions"]) == 4
    assert all(item["provenance"]["chunk_id"] for item in semantic["propositions"])
    assert all(item["quote"] and item["text"] for item in semantic["propositions"])
    statuses = {item["status"] for item in semantic["propositions"]}
    assert {"current", "legacy"} <= statuses
    relation_types = {item["relation_type"] for item in semantic["relations"]}
    assert "version_contrast" in relation_types
    assert "supersedes" in relation_types


def test_semantic_index_inherits_document_version_authority() -> None:
    index = build_corpus_index(PROJECT_ROOT / "examples" / "semantic_ceiling_corpus")

    semantic = build_semantic_index(index)

    status_by_text = {
        str(item["text"]): str(item["status"])
        for item in semantic["propositions"]
    }
    assert status_by_text[
        "A failed fixture replay blocks publication even when the canary is healthy."
    ] == "current"
    assert status_by_text[
        "It used a ten percent canary for fifteen minutes and did not require a "
        "recorded rollback drill."
    ] == "legacy"
    assert status_by_text[
        "The draft also suggests closing an incident after one healthy sample."
    ] == "draft"


def test_semantic_index_emits_typed_causal_and_sequence_relations() -> None:
    index = semantic_fixture_index()
    index["documents"] = [index["documents"][0]]
    index["chunks"] = [
        {
            **index["chunks"][0],
            "text": (
                "The operator retried before preserving logs. "
                "This delayed diagnosis. "
                "First freeze traffic promotion. "
                "Then capture controller logs."
            ),
        }
    ]

    semantic = build_semantic_index(index)

    relation_types = {item["relation_type"] for item in semantic["relations"]}
    assert "causes" in relation_types
    assert "precedes" in relation_types
    proposition_text = {
        item["proposition_id"]: item["text"] for item in semantic["propositions"]
    }
    typed_edges = {
        (
            proposition_text[item["source_id"]],
            item["relation_type"],
            proposition_text[item["target_id"]],
        )
        for item in semantic["relations"]
        if item["relation_type"] in {"causes", "precedes"}
    }
    assert (
        "The operator retried before preserving logs.",
        "causes",
        "This delayed diagnosis.",
    ) in typed_edges
    assert (
        "First freeze traffic promotion.",
        "precedes",
        "Then capture controller logs.",
    ) in typed_edges


def test_reasoning_contract_and_fact_roles_are_generic_not_domain_gold() -> None:
    contract = infer_reasoning_contract(
        "Why did the incident take longer to diagnose, and which engineering fixes "
        "address the failure rather than merely changing the dashboard?"
    )

    assert "diagnosis" in contract["task_intents"]
    assert {row["role"] for row in contract["required_evidence_roles"]} >= {
        "cause",
        "corrective_action",
        "verification",
    }
    assert "expected_claims" not in json.dumps(contract, sort_keys=True)
    assert {"cause", "failure"} <= proposition_semantic_roles(
        "The operator retried before preserving logs, which delayed diagnosis."
    )
    assert {"corrective_action", "verification"} <= proposition_semantic_roles(
        "The team must add an idempotency test and validate the current schema."
    )
    assert "presentation_only" in proposition_semantic_roles(
        "The dashboard uses amber for a paused canary and green for completion."
    )

    version_contract = infer_reasoning_contract(
        "The weekend draft says one sample is enough. What should the engineer do, "
        "and why should the draft not control the decision?"
    )
    assert version_contract["task_intents"] == ["version_resolution"]

    audit_contract = infer_reasoning_contract(
        "Prepare an audit checklist from the incident review and identify gaps."
    )
    assert audit_contract["task_intents"] == ["audit"]
    assert "evidence_inventory" in {
        row["role"] for row in audit_contract["required_evidence_roles"]
    }

    comparison = infer_reasoning_contract(
        "Compare the available routes. Which mode is appropriate for factual QA and "
        "which for planning?"
    )
    assert comparison["task_intents"] == ["comparison"]
    assert {row["role"] for row in comparison["required_evidence_roles"]} >= {
        "comparison_option",
        "decision_criterion",
    }

    scope = infer_reasoning_contract(
        "Decide what belongs in the MVP and what must stay out."
    )
    assert scope["task_intents"] == ["scope_decision"]
    assert {row["role"] for row in scope["required_evidence_roles"]} >= {
        "scope_inclusion",
        "scope_exclusion",
    }

    explanation = infer_reasoning_contract(
        "Explain the contribution to a recruiter without overstating it; keep the caveats visible."
    )
    assert explanation["task_intents"] == ["bounded_explanation"]
    assert {row["role"] for row in explanation["required_evidence_roles"]} >= {
        "capability",
        "limitation",
        "evidence",
    }

    triage = infer_reasoning_contract(
        "A benchmark fails publication review. What should be checked first and why?"
    )
    assert triage["task_intents"] == ["triage"]

    failure_analysis = infer_reasoning_contract(
        "Diagnose the most likely failure modes and the evidence that reveals them."
    )
    assert failure_analysis["task_intents"] == ["failure_analysis"]
    assert {row["role"] for row in failure_analysis["required_evidence_roles"]} >= {
        "failure",
        "limitation",
        "evidence",
    }

    filtering = infer_reasoning_contract(
        "Which obsolete or misleading claims must be rejected before the answer can be trusted?"
    )
    assert filtering["task_intents"] == ["evidence_filtering"]
    assert {row["role"] for row in filtering["required_evidence_roles"]} >= {
        "limitation",
        "verification",
        "evidence",
    }

    sufficiency = infer_reasoning_contract(
        "Does this corpus prove production readiness? Give a conservative answer and "
        "make missing evidence explicit."
    )
    assert sufficiency["task_intents"] == ["evidence_sufficiency"]

    assert infer_reasoning_contract(
        "What should the answer refuse to claim when the docs only describe a local demo?"
    )["task_intents"] == ["evidence_sufficiency"]
    assert infer_reasoning_contract(
        "Which constraints and non-goals define what belongs in this slice?"
    )["task_intents"] == ["scope_decision"]
    assert infer_reasoning_contract(
        "Rank the cleanup work needed before release."
    )["task_intents"] == ["prioritization"]
    simple_priority_roles = {
        row["role"]
        for row in infer_reasoning_contract(
            "Rank the cleanup work needed before release."
        )["required_evidence_roles"]
    }
    assert "dependency" not in simple_priority_roles
    ordered_priority_roles = {
        row["role"]
        for row in infer_reasoning_contract(
            "Prioritize the smallest set of fixes and order them by dependency."
        )["required_evidence_roles"]
    }
    assert {"cause", "dependency"} <= ordered_priority_roles
    assert infer_reasoning_contract(
        "Reproduce the workflow from indexing through report inspection."
    )["task_intents"] == ["sequence"]


def test_role_aware_packet_recovers_causes_and_fixes_from_same_rag_chunks(tmp_path) -> None:
    index = build_corpus_index(PROJECT_ROOT / "examples" / "semantic_ceiling_corpus")
    db_path = tmp_path / "semantic-ceiling.sqlite3"
    build_sqlite_store(index, db_path)
    query = (
        "Why did the migration incident take longer to diagnose, and which engineering "
        "fixes directly address the failure rather than merely changing the dashboard?"
    )
    evidence_bundle = retrieve_evidence_sqlite(query, db_path=db_path, top_k=8)
    packet = retrieve_reasoning_packet(
        query,
        db_path=db_path,
        evidence_bundle=evidence_bundle,
    )

    selected_text = " ".join(str(fact["text"]).casefold() for fact in packet["facts"])
    assert "delayed diagnosis by forty minutes" in selected_text
    assert "idempotency check" in selected_text
    assert "add an idempotency test" in selected_text
    assert "dashboard uses amber" not in selected_text
    assert packet["reasoning_contract"]["role_coverage_rate"] == 1.0
    role_bindings = packet["reasoning_contract"]["role_fact_bindings"]
    assert len(role_bindings["cause"]) == 2
    assert len(role_bindings["corrective_action"]) == 1
    bound_facts = {
        fact["citation_alias"]: fact["text"] for fact in packet["facts"]
    }
    assert "add an idempotency test" in bound_facts[
        role_bindings["corrective_action"][0]
    ].casefold()
    assert {fact["chunk_id"] for fact in packet["facts"]} <= {
        item["chunk_id"] for item in evidence_bundle["evidence_items"]
    }
    projection = build_task_projection(
        projection_compilation_bundle([str(fact["text"]) for fact in packet["facts"]]),
        query=query,
        category="development",
        reasoning_packet=packet,
    )
    prompt = build_prompt(
        mode="compiled",
        query=query,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection,
        compiled_prompt_style="reasoning",
    )
    assert "ROLE_FACT_BINDINGS:" in prompt
    assert "- corrective_action: [E1]" in prompt
    route = route_auto_decision(
        query=query,
        category="development",
        evidence_bundle=evidence_bundle,
        projection_bundle=projection,
    )
    assert route["selected_mode"] == "compiled"
    assert route["route_reason"]["reason"] == "reasoning_contract_high_cognitive_task"


def test_prioritization_packet_prefers_direct_actions_over_lexical_side_topics(
    tmp_path,
) -> None:
    index = build_corpus_index(PROJECT_ROOT / "examples" / "semantic_ceiling_corpus")
    db_path = tmp_path / "prioritization.sqlite3"
    build_sqlite_store(index, db_path)
    query = (
        "Prioritize the smallest set of fixes that would prevent a repeat of release 7.8 "
        "while preserving customer data. Order them by dependency and include acceptance "
        "checks."
    )
    evidence_bundle = retrieve_evidence_sqlite(query, db_path=db_path, top_k=8)
    packet = retrieve_reasoning_packet(
        query,
        db_path=db_path,
        evidence_bundle=evidence_bundle,
    )

    selected_text = " ".join(str(fact["text"]).casefold() for fact in packet["facts"])
    assert "priority zero is to enforce evidence preservation" in selected_text
    assert "priority one adds migration idempotency tests" in selected_text
    assert "communications involving retained customer data" not in selected_text
    assert packet["reasoning_contract"]["role_coverage_rate"] == 1.0


def test_reasoning_sufficiency_gate_rejects_missing_required_roles() -> None:
    projection = {
        "profile": {
            "reasoning_packet": {
                "reasoning_contract": {
                    "task_intents": ["diagnosis"],
                    "required_evidence_roles": [
                        {"role": "cause", "required": True},
                        {"role": "corrective_action", "required": True},
                    ],
                    "covered_required_roles": ["corrective_action"],
                    "missing_required_roles": ["cause"],
                    "role_coverage_rate": 0.5,
                    "abstention_recommended": False,
                },
                "facts": [{"evidence_id": "evidence-001"}],
                "selection": {"selected_count": 1},
            },
            "answer_plan": {"question_slots": [], "coverage_matrix": []},
            "answer_units": [],
        }
    }

    gate = compiled_sufficiency_gate(projection)

    assert gate["status"] == "fail"
    assert gate["reason"] == "reasoning_role_coverage_below_threshold"
    assert gate["missing_reasoning_roles"] == ["cause"]


def test_auto_router_prefers_rag_for_high_overlap_comparison() -> None:
    query = "Compare raw and RAG modes for factual lookup."
    projection = {
        "profile": {
            "reasoning_packet": {
                "reasoning_contract": {
                    "task_intents": ["comparison"],
                    "required_evidence_roles": [
                        {"role": "comparison_option", "required": True},
                    ],
                    "covered_required_roles": ["comparison_option"],
                    "missing_required_roles": [],
                    "role_coverage_rate": 1.0,
                    "query_concepts": ["compare", "raw", "rag", "mode", "factual", "lookup"],
                    "covered_query_concepts": ["raw", "rag", "mode", "factual", "lookup"],
                    "missing_query_concepts": ["compare"],
                    "abstention_recommended": False,
                },
                "facts": [{"evidence_id": "evidence-001"}],
            },
            "answer_plan": {"question_slots": [], "coverage_matrix": []},
            "answer_units": [],
        }
    }
    route = route_auto_decision(
        query=query,
        category="development",
        evidence_bundle={
            "evidence_items": [
                {"text": "Compare raw and RAG modes for factual lookup tasks."}
            ]
        },
        projection_bundle=projection,
    )

    assert route["selected_mode"] == "rag"
    assert route["route_reason"]["reason"] == (
        "high_lexical_overlap_structural_task_prefers_plain_retrieval"
    )


def test_auto_router_prefers_rag_for_bounded_recruiter_explanation() -> None:
    projection = {
        "profile": {
            "reasoning_packet": {
                "reasoning_contract": {
                    "task_intents": ["bounded_explanation"],
                    "required_evidence_roles": [
                        {"role": "capability", "required": True},
                    ],
                    "covered_required_roles": ["capability"],
                    "missing_required_roles": [],
                    "role_coverage_rate": 1.0,
                    "query_concepts": ["recruiter"],
                    "covered_query_concepts": ["recruiter"],
                },
                "facts": [{"evidence_id": "evidence-001"}],
            },
            "answer_plan": {"question_slots": [], "coverage_matrix": []},
            "answer_units": [],
        }
    }
    route = route_auto_decision(
        query="Explain the result to a recruiter while keeping caveats visible.",
        category="development",
        evidence_bundle={"evidence_items": [{"text": "The result has documented caveats."}]},
        projection_bundle=projection,
    )

    assert route["selected_mode"] == "rag"
    assert route["route_reason"]["reason"] == "narrative_explanation_prefers_plain_retrieval"


def test_bounded_evidence_packet_selects_direct_absence_fact(tmp_path) -> None:
    index = build_corpus_index(PROJECT_ROOT / "examples" / "semantic_ceiling_corpus")
    db_path = tmp_path / "bounded-evidence.sqlite3"
    build_sqlite_store(index, db_path)
    query = (
        "Does the available evidence prove that this release process can recover across "
        "regions? Answer conservatively and identify additional validation needed."
    )
    evidence_bundle = retrieve_evidence_sqlite(query, db_path=db_path, top_k=8)
    packet = retrieve_reasoning_packet(
        query,
        db_path=db_path,
        evidence_bundle=evidence_bundle,
    )

    boundary_facts = [
        fact
        for fact in packet["facts"]
        if "evidence_boundary" in fact.get("semantic_roles", [])
    ]
    assert any(
        "does not establish" in str(fact["text"]).casefold()
        and any(
            scope in str(fact["text"]).casefold()
            for scope in ["multi-region", "cross-region"]
        )
        for fact in boundary_facts
    )
    assert packet["reasoning_contract"]["response_policy"] == "bounded_abstention"
    assert packet["reasoning_contract"]["abstention_recommended"] is False


def test_reasoning_packer_uses_adjacent_context_to_preserve_audit_evidence(
    tmp_path,
) -> None:
    index = build_corpus_index(PROJECT_ROOT / "examples" / "semantic_ceiling_corpus")
    db_path = tmp_path / "audit-context.sqlite3"
    build_sqlite_store(index, db_path)
    query = (
        "Prepare an audit checklist for release 7.8. Separate evidence already "
        "described by the incident review from evidence that remains unproven, and "
        "state what a screenshot cannot establish."
    )
    evidence_bundle = retrieve_evidence_sqlite(query, db_path=db_path, top_k=8)

    packet = retrieve_reasoning_packet(
        query,
        db_path=db_path,
        evidence_bundle=evidence_bundle,
    )

    selected_text = " ".join(str(fact["text"]).casefold() for fact in packet["facts"])
    assert "approval ticket, artifact digest, migration identifier" in selected_text
    assert {
        relation["relation_type"] for relation in packet["relations"]
    } <= {
        "causes",
        "contradicts",
        "precedes",
        "requires",
        "supersedes",
        "version_contrast",
    }
    assert "adjacent_context" in packet["selection"]["navigation_relation_types"]
    assert "related_by_entities" not in packet["selection"]["navigation_relation_types"]
    assert packet["selection"]["exposed_relation_types"] == sorted(
        {relation["relation_type"] for relation in packet["relations"]}
    )


def test_sequence_contract_reserves_budget_for_explicit_procedure_path(tmp_path) -> None:
    index = build_corpus_index(PROJECT_ROOT / "examples" / "semantic_ceiling_corpus")
    db_path = tmp_path / "sequence-path.sqlite3"
    build_sqlite_store(index, db_path)
    query = (
        "A migration stalls during canary. Give the safe sequence from halt through "
        "a permitted retry, including the evidence that cannot be lost."
    )
    evidence_bundle = retrieve_evidence_sqlite(query, db_path=db_path, top_k=8)

    packet = retrieve_reasoning_packet(
        query,
        db_path=db_path,
        evidence_bundle=evidence_bundle,
    )

    selected_text = " ".join(str(fact["text"]).casefold() for fact in packet["facts"])
    assert "first freeze traffic promotion" in selected_text
    assert "then capture controller logs" in selected_text
    assert "next restore the previous application image" in selected_text
    assert "finally verify read and write checks" in selected_text
    assert sum(
        relation["relation_type"] == "precedes"
        for relation in packet["relations"]
    ) >= 3
    assert packet["selection"]["reserved_path_type"] == "precedes"


def test_reasoning_packet_uses_only_rag_eligible_chunks_and_does_not_prewrite_answer(
    tmp_path,
) -> None:
    index = semantic_fixture_index()
    semantic = build_semantic_index(index)
    index.update(
        {
            "semantic_index_version": semantic["version"],
            "propositions": semantic["propositions"],
            "proposition_relations": semantic["relations"],
        }
    )
    db_path = tmp_path / "semantic.sqlite3"
    build_sqlite_store(index, db_path)

    packet = retrieve_reasoning_packet(
        "Which current rule supersedes the legacy publication shortcut and why?",
        db_path=db_path,
        evidence_bundle=evidence_bundle_for_semantic_fixture(),
    )

    assert packet["packet_version"] == "reasoning-evidence-packet-v3"
    assert {fact["evidence_id"] for fact in packet["facts"]} <= {
        "ev-current",
        "ev-legacy",
    }
    assert all(fact["chunk_id"] != "chunk-noise" for fact in packet["facts"])
    assert {fact["status"] for fact in packet["facts"]} >= {"current", "legacy"}
    assert any(row["relation_type"] == "version_contrast" for row in packet["relations"])
    assert {
        row["relation_type"] for row in packet["relations"]
    } <= {
        "causes",
        "contradicts",
        "precedes",
        "requires",
        "supersedes",
        "version_contrast",
    }
    serialized = json.dumps(packet, sort_keys=True)
    assert "expected_claims" not in serialized
    assert "canonical_answer" not in serialized
    assert "answer_blueprint" not in serialized
    assert all(
        row.get("candidate_text") for row in packet["selection"]["decision_log"]
    )

    projection = build_task_projection(
        projection_compilation_bundle([str(fact["text"]) for fact in packet["facts"]]),
        query="Which current rule supersedes the legacy publication shortcut and why?",
        category="version_conflict",
        reasoning_packet=packet,
    )
    details = expected_claim_stage_details(
        mode="compiled",
        answer={
            "answer": "Current policy requires fixture replay before publication.",
            "citations": ["ev-current"],
        },
        expected_claims=["current policy requires fixture replay before publication"],
        evidence_bundle=evidence_bundle_for_semantic_fixture(),
        projection_bundle=projection,
    )
    assert details[0]["extracted"] is True
    assert details[0]["selected"] is True
    assert details[0]["reason"] == "covered_supported"


def test_reasoning_packet_embeds_in_exact_upstream_projection_and_prompt() -> None:
    packet = {
        "packet_version": "reasoning-evidence-packet-v3",
        "objective": "Resolve current and legacy policy.",
        "obligations": [{"obligation_key": "versioning", "label": "resolve versions"}],
        "facts": [
            {
                "fact_id": "prop-current",
                "text": "Current policy requires fixture replay.",
                "quote": "Current policy requires fixture replay.",
                "context_before": "",
                "context_after": "",
                "status": "current",
                "modality": "required",
                "entities": ["policy", "fixture", "replay"],
                "evidence_id": "evidence-001",
                "source_id": "doc-001",
                "chunk_id": "chunk-current",
            }
        ],
        "relations": [],
        "gaps": [],
        "selection": {"algorithm": "role_aware_proposition_path_packer_v3"},
    }
    projection = build_task_projection(
        projection_compilation_bundle(["Current policy requires fixture replay."]),
        query="Resolve current and legacy policy.",
        category="version_conflict",
        reasoning_packet=packet,
    )

    assert projection["profile"]["reasoning_packet"] == packet
    assert "evidence-001" in projection["mandatory_citations"]
    catalog = load_schema_catalog()
    validate_instance(
        projection,
        catalog.schema("task.projection.bundle"),
        build_schema_registry(catalog),
    )

    prompt = build_prompt(
        mode="compiled",
        query="Resolve current and legacy policy.",
        evidence_bundle={"evidence_items": []},
        projection_bundle=projection,
        compiled_prompt_style="reasoning",
    )
    assert "REASONING_EVIDENCE_PACKET_V3" in prompt
    assert "FACTS:" in prompt
    assert "RELATIONS:" in prompt
    assert "MISSING_SUPPORT" in prompt
    assert "GAPS:" not in prompt
    assert "- [E1]" in prompt
    assert "evidence-001" not in prompt
    assert "Every bullet must contain" in prompt
    assert "ANSWER_BLUEPRINT" not in prompt
    assert "canonical_answer" not in prompt


def test_reasoning_citation_aliases_resolve_without_rewriting_content() -> None:
    projection = {
        "profile": {
            "reasoning_packet": {
                "facts": [
                    {
                        "citation_alias": "E1",
                        "evidence_id": "12345678-1234-5678-1234-567812345678",
                    },
                    {
                        "citation_alias": "E2",
                        "evidence_id": "87654321-4321-8765-4321-876543218765",
                    },
                ]
            }
        }
    }
    raw = {
        "answer": "Preserve logs [E1], then verify reads [e2, E1].",
        "citations": ["E1", "e2, E1"],
    }

    resolved = resolve_reasoning_citation_aliases(raw, projection)

    assert resolved["answer"] == (
        "Preserve logs [12345678-1234-5678-1234-567812345678], then verify reads "
        "[87654321-4321-8765-4321-876543218765] "
        "[12345678-1234-5678-1234-567812345678]."
    )
    assert resolved["raw_answer_before_citation_resolution"] == raw["answer"]
    assert resolved["citations"] == [
        "12345678-1234-5678-1234-567812345678",
        "87654321-4321-8765-4321-876543218765",
    ]
    assert resolved["citation_alias_resolution"]["content_changed"] is False


def test_reasoning_prompt_runs_end_to_end_with_same_rag_chunks(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("GSPGEMMA_REPORTS_DIR", str(tmp_path / "reports"))
    dataset = tmp_path / "qa.json"
    dataset.write_text(
        json.dumps(
            [
                {
                    "id": "semantic-e2e-01",
                    "query": "What must pass before benchmark execution?",
                    "category": "development",
                    "difficulty": "medium",
                    "expected_claims": [
                        "contract validation must pass",
                        "fixture replay must pass",
                    ],
                }
            ]
        ),
        encoding="utf-8",
    )

    result = run_benchmark(
        dataset,
        provider="mock",
        corpus_dir=PROJECT_ROOT / "examples" / "corpus",
        store="sqlite",
        modes=["rag", "compiled"],
        compiled_prompt_style="reasoning",
    )

    compiled = next(row for row in result["rows"] if row["mode"] == "compiled")
    rag_chunk_ids = {
        item["chunk_id"]
        for item in compiled["evidence_items"]
        if item.get("chunk_id")
    }
    assert compiled["reasoning_packet"]["facts"]
    assert {
        fact["chunk_id"] for fact in compiled["reasoning_packet"]["facts"]
    } <= rag_chunk_ids
    assert "REASONING_EVIDENCE_PACKET_V3" in compiled["prompt"]
    assert compiled["model_primary_answer"]
    assert compiled["compiled_finalization"]["applied_to_primary"] is False


def test_reasoning_facts_are_valid_support_for_compiled_metrics() -> None:
    evidence_id = "12345678-1234-5678-1234-567812345678"
    evidence_bundle = {
        "evidence_items": [
            {
                "evidence_id": evidence_id,
                "text": "Forward-compatible repair avoids deleting customer records.",
            }
        ]
    }
    projection_bundle = {
        "profile": {
            "claim_cards": [],
            "answer_units": [],
            "reasoning_packet": {
                "facts": [
                    {
                        "text": "Forward-compatible repair avoids deleting customer records.",
                        "quote": "Forward-compatible repair avoids deleting customer records.",
                        "context_before": "",
                        "context_after": "",
                        "evidence_id": evidence_id,
                    }
                ]
            },
        }
    }
    answer = {
        "answer": (
            "Choose forward-compatible repair because it avoids deleting customer records "
            f"[{evidence_id}]."
        ),
        "citations": [evidence_id],
    }

    assert claim_support_rate(
        mode="compiled",
        answer=answer,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    ) == 1.0
    assert expected_claim_support_rate(
        mode="compiled",
        answer=answer,
        expected_claims=["forward-compatible repair avoids deleting customer records"],
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    ) == 1.0

    incomplete_answer = {
        "answer": f"Choose forward-compatible repair [{evidence_id}].",
        "citations": [evidence_id],
    }
    assert expected_claim_evidence_availability_rate(
        mode="compiled",
        answer=incomplete_answer,
        expected_claims=["forward-compatible repair avoids deleting customer records"],
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    ) == 1.0
    assert expected_claim_support_rate(
        mode="compiled",
        answer=incomplete_answer,
        expected_claims=["forward-compatible repair avoids deleting customer records"],
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    ) == 0.0
