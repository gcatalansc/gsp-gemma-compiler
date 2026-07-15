from __future__ import annotations

import json

from gspgemma.compiled_query import build_compiled_query_artifacts
from gspgemma.projection.pipeline import build_task_projection
from gspgemma.retrieval.pipeline import deterministic_uuid


def frame(index: int, text: str) -> dict[str, object]:
    evidence_id = f"evidence-{index:03d}"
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
            "local_context_before": "",
            "local_context_after": "",
            "scope": "",
            "condition": "",
        },
        "provenance": {
            "support": [{"evidence_id": evidence_id, "source_id": f"doc-{index:03d}"}]
        },
        "validation_state": {"final_status": "accepted", "support_status": "supported"},
        "epistemic": {"confidence": {"final": 0.9}},
    }


def compilation_bundle(texts: list[str]) -> dict[str, object]:
    return {
        "request_id": deterministic_uuid("compiled-query-test", "|".join(texts)),
        "frames": [frame(index, text) for index, text in enumerate(texts, start=1)],
        "validation": {"contradiction_clusters": []},
        "uncertainty_map": {"items": []},
    }


def evidence_bundle(texts: list[str]) -> dict[str, object]:
    return {
        "request_id": "evidence-test",
        "query": "test",
        "evidence_items": [
            {
                "evidence_id": f"evidence-{index:03d}",
                "doc_id": f"doc-{index:03d}",
                "chunk_id": f"chunk-{index:03d}",
                "source_uri": f"doc-{index:03d}.md",
                "title": f"Doc {index:03d}",
                "text": text,
            }
            for index, text in enumerate(texts, start=1)
        ],
    }


def test_compiled_query_artifacts_do_not_expose_expected_claims() -> None:
    query = (
        "Plan a release audit that covers reports, metrics, citations, and limitations "
        "without using gold claims."
    )
    texts = [
        "The release checklist must include reports/benchmark.md and metrics.json.",
        "The Trace Explorer must expose citations and unsupported claims.",
        "Limitations must be documented when evidence is missing.",
    ]
    compiled = {"compilation_bundle": compilation_bundle(texts)}
    projection = build_task_projection(
        compiled["compilation_bundle"],
        query=query,
        category="development",
        expected_claims=None,
    )
    artifacts = build_compiled_query_artifacts(
        question={
            "id": "dev-test",
            "query": query,
            "category": "development",
            "development_type": "e2e_audit",
            "difficulty": "medium",
            "expected_claims": ["gold must stay post-hoc"],
        },
        mode="compiled",
        parent_row_id="row-test",
        evidence_bundle=evidence_bundle(texts),
        projection_bundle=projection,
        compiled=compiled,
    )

    serialized = json.dumps(artifacts, ensure_ascii=False)
    assert "expected_claims" not in serialized
    assert "gold must stay post-hoc" not in serialized
    assert artifacts["compiled_query_envelope"]["runtime_gold_visible"] is False
    assert artifacts["provider_plan"]["global_status"] in {"ready", "partial"}
    assert artifacts["compiled_answer_plan"]["selected_unit_count"] >= 1


def test_compiled_query_marks_missing_development_slots_as_partial() -> None:
    query = (
        "Compare raw, RAG, and compiled routes for a reviewer who needs to understand "
        "what each mode receives, what metrics should be read, and why compiled is not "
        "just shorter RAG."
    )
    texts = ["Raw mode receives retrieved text without structured evidence IDs."]
    compiled = {"compilation_bundle": compilation_bundle(texts)}
    projection = build_task_projection(
        compiled["compilation_bundle"],
        query=query,
        category="development",
        expected_claims=None,
    )
    artifacts = build_compiled_query_artifacts(
        question={
            "id": "dev-missing",
            "query": query,
            "category": "development",
            "development_type": "route_comparison",
            "difficulty": "hard",
        },
        mode="compiled",
        parent_row_id="row-missing",
        evidence_bundle=evidence_bundle(texts),
        projection_bundle=projection,
        compiled=compiled,
    )

    statuses = {row["status"] for row in artifacts["compiled_result_rows"]}
    assert "selected" in statuses
    assert "missing_evidence" in statuses
    assert artifacts["compiled_answer_plan"]["status"] == "partial"
    assert artifacts["compiled_answer_plan"]["missing_required_slot_count"] >= 1
