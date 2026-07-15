from __future__ import annotations

import hashlib
import json
from typing import Any

from gspgemma.projection.pipeline import classify_task, normalized_tokens
from gspgemma.retrieval.pipeline import deterministic_uuid

SCHEMA_VERSION = "gspgemma-compiled-query-v1"
PROVIDER_STATUS_READY = "ready"
PROVIDER_STATUS_PARTIAL = "partial"
PROVIDER_STATUS_NOT_SUPPORTED = "not_supported"


def stable_hash(payload: Any) -> str:
    return hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()


def lower_text(*values: Any) -> str:
    return " ".join(str(value or "") for value in values).casefold()


def provider_required_flags(
    *,
    query: str,
    category: str,
    task_class: str,
    projection_bundle: dict[str, Any],
) -> dict[str, bool]:
    profile = projection_bundle.get("profile", {})
    plan_text = lower_text(profile.get("answer_plan", {}), profile.get("answer_units", []))
    text = lower_text(query, category, task_class, plan_text)
    return {
        "retrieval_provider": True,
        "claim_provider": True,
        "contract_provider": True,
        "provenance_provider": True,
        "report_provider": any(
            marker in text
            for marker in ["report", "reporte", "metrics", "metricas", "ui", "trace explorer"]
        ),
        "metric_provider": any(
            marker in text
            for marker in ["metric", "metrica", "benchmark", "quality", "support", "unsupported"]
        ),
        "limitation_provider": any(
            marker in text
            for marker in [
                "limit",
                "scope",
                "insufficient",
                "unsupported",
                "excluded",
                "must not",
                "no debe",
                "excluir",
            ]
        ),
        "contradiction_provider": (
            category in {"contradiction", "version_conflict"}
            or task_class in {"contradiction", "version_conflict"}
            or any(marker in text for marker in ["contradiction", "conflict", "version", "legacy"])
        ),
    }


def provider_status(
    *,
    name: str,
    required: bool,
    evidence_count: int,
    selected_claim_count: int,
    answer_unit_count: int,
    citation_count: int,
    contradiction_cluster_count: int,
    projection_bundle: dict[str, Any],
) -> tuple[str, str]:
    if not required:
        return PROVIDER_STATUS_READY, "provider_not_required_for_query"
    if name == "retrieval_provider":
        return (
            (PROVIDER_STATUS_READY, "retrieved_evidence_available")
            if evidence_count
            else (PROVIDER_STATUS_NOT_SUPPORTED, "no_retrieved_evidence")
        )
    if name == "claim_provider":
        return (
            (PROVIDER_STATUS_READY, "selected_claim_cards_available")
            if selected_claim_count
            else (PROVIDER_STATUS_NOT_SUPPORTED, "no_selected_claim_cards")
        )
    if name == "contract_provider":
        if answer_unit_count:
            return PROVIDER_STATUS_READY, "answer_units_available"
        return PROVIDER_STATUS_NOT_SUPPORTED, "no_answer_units_available"
    if name == "provenance_provider":
        if citation_count and selected_claim_count:
            return PROVIDER_STATUS_READY, "claim_to_evidence_bindings_available"
        if selected_claim_count:
            return PROVIDER_STATUS_PARTIAL, "claim_cards_missing_citation_bindings"
        return PROVIDER_STATUS_NOT_SUPPORTED, "no_claim_cards_to_bind"
    if name == "contradiction_provider":
        if contradiction_cluster_count:
            return PROVIDER_STATUS_READY, "contradiction_clusters_available"
        return PROVIDER_STATUS_PARTIAL, "contradiction_requested_but_no_clusters_found"
    profile_text = lower_text(projection_bundle.get("profile", {}))
    provider_markers = {
        "report_provider": ["report", "metrics.json", "benchmark.md", "trace explorer", "ui"],
        "metric_provider": ["metric", "quality", "support", "unsupported", "latency"],
        "limitation_provider": ["limit", "scope", "must not", "excluded", "insufficient"],
    }
    markers = provider_markers.get(name, [])
    if any(marker in profile_text for marker in markers):
        return PROVIDER_STATUS_READY, "provider_surface_present_in_compiled_plan"
    return PROVIDER_STATUS_PARTIAL, "provider_requested_but_surface_is_sparse"


def build_provider_plan(
    *,
    query: str,
    category: str,
    projection_bundle: dict[str, Any],
    evidence_bundle: dict[str, Any],
    compilation_bundle: dict[str, Any] | None,
) -> dict[str, Any]:
    profile = projection_bundle.get("profile", {})
    answer_plan = profile.get("answer_plan", {})
    task_class = str(answer_plan.get("task_class") or classify_task(query, category))
    claim_cards = profile.get("claim_cards", [])
    answer_units = profile.get("answer_units", [])
    mandatory_citations = projection_bundle.get("mandatory_citations", [])
    contradiction_cluster_count = len(
        (compilation_bundle or {}).get("validation", {}).get("contradiction_clusters", [])
    )
    required = provider_required_flags(
        query=query,
        category=category,
        task_class=task_class,
        projection_bundle=projection_bundle,
    )
    providers = []
    for name, is_required in required.items():
        status, reason = provider_status(
            name=name,
            required=is_required,
            evidence_count=len(evidence_bundle.get("evidence_items", [])),
            selected_claim_count=len(claim_cards),
            answer_unit_count=len(answer_units),
            citation_count=len(mandatory_citations),
            contradiction_cluster_count=contradiction_cluster_count,
            projection_bundle=projection_bundle,
        )
        providers.append(
            {
                "provider_id": name,
                "required": is_required,
                "status": status,
                "reason": reason,
                "capability_level": "compiled_query_v1",
            }
        )
    required_providers = [provider for provider in providers if provider["required"]]
    blocking = [
        provider
        for provider in required_providers
        if provider["status"] == PROVIDER_STATUS_NOT_SUPPORTED
    ]
    partial = [
        provider for provider in required_providers if provider["status"] == PROVIDER_STATUS_PARTIAL
    ]
    if blocking:
        global_status = PROVIDER_STATUS_NOT_SUPPORTED
    elif partial:
        global_status = PROVIDER_STATUS_PARTIAL
    else:
        global_status = PROVIDER_STATUS_READY
    return {
        "schema_version": SCHEMA_VERSION,
        "plan_id": deterministic_uuid(
            "gspgemma:compiled-provider-plan",
            stable_hash({"query": query, "providers": providers}),
        ),
        "task_class": task_class,
        "global_status": global_status,
        "providers": providers,
        "required_provider_count": len(required_providers),
        "ready_required_provider_count": sum(
            1 for provider in required_providers if provider["status"] == PROVIDER_STATUS_READY
        ),
        "partial_required_provider_count": len(partial),
        "blocking_provider_count": len(blocking),
    }


def build_compiled_query_envelope(
    *,
    question: dict[str, Any],
    mode: str,
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
    provider_plan: dict[str, Any],
) -> dict[str, Any]:
    query = str(question.get("query", ""))
    category = str(question.get("category", "uncategorized"))
    profile = projection_bundle.get("profile", {})
    task_class = str(
        profile.get("answer_plan", {}).get("task_class") or classify_task(query, category)
    )
    query_terms = sorted(normalized_tokens(query))
    return {
        "schema_version": SCHEMA_VERSION,
        "envelope_id": deterministic_uuid(
            "gspgemma:compiled-query-envelope",
            stable_hash({"question_id": question.get("id"), "mode": mode, "query": query}),
        ),
        "question_id": question.get("id"),
        "mode": mode,
        "query_hash": stable_hash({"query": query}),
        "query_terms": query_terms,
        "category": category,
        "development_type": str(question.get("development_type", "not_applicable")),
        "difficulty": str(question.get("difficulty", "unspecified")),
        "task_class": task_class,
        "runtime_gold_visible": False,
        "gold_claims_available_to_runtime": False,
        "retrieved_evidence_count": len(evidence_bundle.get("evidence_items", [])),
        "selected_claim_count": len(profile.get("claim_cards", [])),
        "answer_unit_count": len(profile.get("answer_units", [])),
        "provider_plan_id": provider_plan["plan_id"],
        "global_status": provider_plan["global_status"],
    }


def unit_by_slot(projection_bundle: dict[str, Any]) -> dict[str, dict[str, Any]]:
    units = projection_bundle.get("profile", {}).get("answer_units", [])
    return {str(unit.get("slot_id", "")): unit for unit in units if unit.get("slot_id")}


def selected_claim_ids(projection_bundle: dict[str, Any]) -> set[str]:
    return {
        str(card.get("claim_id", ""))
        for card in projection_bundle.get("profile", {}).get("claim_cards", [])
        if card.get("claim_id")
    }


def result_row_for_unit(
    *,
    envelope_id: str,
    parent_row_id: str,
    unit: dict[str, Any],
    status: str,
    reason: str,
) -> dict[str, Any]:
    citation_ids = [str(item) for item in unit.get("citation_ids", []) if item]
    return {
        "schema_version": SCHEMA_VERSION,
        "parent_row_id": parent_row_id,
        "envelope_id": envelope_id,
        "result_row_id": deterministic_uuid(
            "gspgemma:compiled-result-row",
            stable_hash({"parent": parent_row_id, "unit": unit.get("unit_id"), "status": status}),
        ),
        "status": status,
        "reason": reason,
        "slot_id": unit.get("slot_id"),
        "slot_label": unit.get("slot_label"),
        "answer_role": unit.get("answer_role"),
        "claim_id": unit.get("claim_id"),
        "claim_text": unit.get("claim_text") or unit.get("canonical_answer"),
        "canonical_answer": unit.get("canonical_answer"),
        "evidence_id": citation_ids[0] if citation_ids else None,
        "citation_ids": citation_ids,
        "quote": unit.get("quote"),
        "local_context_before": unit.get("local_context_before"),
        "local_context_after": unit.get("local_context_after"),
        "scope": unit.get("scope"),
        "condition": unit.get("condition"),
        "provider_id": "claim_provider",
        "citation_required": True,
        "authority": "compiled_projection",
    }


def result_row_for_missing_slot(
    *,
    envelope_id: str,
    parent_row_id: str,
    coverage: dict[str, Any],
) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "parent_row_id": parent_row_id,
        "envelope_id": envelope_id,
        "result_row_id": deterministic_uuid(
            "gspgemma:compiled-result-row",
            stable_hash({"parent": parent_row_id, "slot": coverage.get("slot_id")}),
        ),
        "status": "missing_evidence",
        "reason": "required_slot_has_no_selected_supported_claim",
        "slot_id": coverage.get("slot_id"),
        "slot_label": coverage.get("slot_label") or coverage.get("label"),
        "answer_role": "required_slot",
        "claim_id": None,
        "claim_text": None,
        "canonical_answer": None,
        "evidence_id": None,
        "citation_ids": [],
        "quote": None,
        "local_context_before": None,
        "local_context_after": None,
        "scope": None,
        "condition": None,
        "provider_id": "claim_provider",
        "citation_required": False,
        "authority": "compiled_projection",
    }


def result_row_for_unselected_frame(
    *,
    envelope_id: str,
    parent_row_id: str,
    frame: dict[str, Any],
) -> dict[str, Any]:
    qualifiers = frame.get("qualifiers", {})
    evidence_id = qualifiers.get("evidence_id")
    return {
        "schema_version": SCHEMA_VERSION,
        "parent_row_id": parent_row_id,
        "envelope_id": envelope_id,
        "result_row_id": deterministic_uuid(
            "gspgemma:compiled-result-row",
            stable_hash({"parent": parent_row_id, "frame": frame.get("frame_id")}),
        ),
        "status": "available_not_selected",
        "reason": "candidate_frame_not_selected_by_answer_plan",
        "slot_id": None,
        "slot_label": None,
        "answer_role": "candidate_context",
        "claim_id": qualifiers.get("claim_id"),
        "claim_text": qualifiers.get("claim_text") or qualifiers.get("surface_text"),
        "canonical_answer": None,
        "evidence_id": evidence_id,
        "citation_ids": [evidence_id] if evidence_id else [],
        "quote": qualifiers.get("quote"),
        "local_context_before": qualifiers.get("local_context_before"),
        "local_context_after": qualifiers.get("local_context_after"),
        "scope": qualifiers.get("scope"),
        "condition": qualifiers.get("condition"),
        "provider_id": "claim_provider",
        "citation_required": False,
        "authority": "compiled_candidate_frame",
    }


def build_compiled_result_rows(
    *,
    envelope_id: str,
    parent_row_id: str,
    projection_bundle: dict[str, Any],
    compilation_bundle: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    profile = projection_bundle.get("profile", {})
    rows = [
        result_row_for_unit(
            envelope_id=envelope_id,
            parent_row_id=parent_row_id,
            unit=unit,
            status="selected",
            reason="selected_answer_unit",
        )
        for unit in profile.get("answer_units", [])
    ]
    units = unit_by_slot(projection_bundle)
    coverage_matrix = profile.get("answer_plan", {}).get("coverage_matrix", [])
    for coverage in coverage_matrix:
        slot_id = str(coverage.get("slot_id", ""))
        if coverage.get("status") != "covered" and slot_id not in units:
            rows.append(
                result_row_for_missing_slot(
                    envelope_id=envelope_id,
                    parent_row_id=parent_row_id,
                    coverage=coverage,
                )
            )
    selected_ids = selected_claim_ids(projection_bundle)
    for frame in (compilation_bundle or {}).get("frames", [])[:40]:
        claim_id = str(frame.get("qualifiers", {}).get("claim_id", ""))
        if claim_id and claim_id not in selected_ids:
            rows.append(
                result_row_for_unselected_frame(
                    envelope_id=envelope_id,
                    parent_row_id=parent_row_id,
                    frame=frame,
                )
            )
    return rows


def build_compiled_answer_plan(
    *,
    envelope: dict[str, Any],
    provider_plan: dict[str, Any],
    result_rows: list[dict[str, Any]],
    projection_bundle: dict[str, Any],
) -> dict[str, Any]:
    selected_rows = [row for row in result_rows if row["status"] == "selected"]
    missing_rows = [row for row in result_rows if row["status"] == "missing_evidence"]
    available_not_selected = [
        row for row in result_rows if row["status"] == "available_not_selected"
    ]
    required = max(1, provider_plan.get("required_provider_count", 0))
    ready = provider_plan.get("ready_required_provider_count", 0)
    status = "complete"
    if provider_plan["global_status"] == PROVIDER_STATUS_NOT_SUPPORTED:
        status = "not_supported"
    elif provider_plan["global_status"] == PROVIDER_STATUS_PARTIAL or missing_rows:
        status = "partial"
    return {
        "schema_version": SCHEMA_VERSION,
        "answer_plan_id": deterministic_uuid(
            "gspgemma:compiled-answer-plan",
            stable_hash({"envelope_id": envelope["envelope_id"], "rows": result_rows}),
        ),
        "envelope_id": envelope["envelope_id"],
        "status": status,
        "provider_coverage_rate": round(float(ready) / required, 6),
        "slot_sufficiency_rate": round(
            len(selected_rows) / max(1, len(selected_rows) + len(missing_rows)),
            6,
        ),
        "selected_unit_count": len(selected_rows),
        "missing_required_slot_count": len(missing_rows),
        "available_not_selected_count": len(available_not_selected),
        "mandatory_citations": projection_bundle.get("mandatory_citations", []),
        "answer_units": projection_bundle.get("profile", {}).get("answer_units", []),
        "missing_units": [
            {
                "slot_id": row.get("slot_id"),
                "slot_label": row.get("slot_label"),
                "reason": row.get("reason"),
            }
            for row in missing_rows
        ],
        "execution_policy": {
            "allow_partial_answer": True,
            "require_citations_for_selected_units": True,
            "do_not_fill_missing_slots_with_generic_claims": True,
            "gold_runtime_blocked": True,
        },
    }


def build_compiled_query_artifacts(
    *,
    question: dict[str, Any],
    mode: str,
    parent_row_id: str,
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
    compiled: dict[str, Any] | None,
) -> dict[str, Any]:
    if mode != "compiled":
        return {}
    compilation_bundle = (compiled or {}).get("compilation_bundle", {})
    provider_plan = build_provider_plan(
        query=str(question.get("query", "")),
        category=str(question.get("category", "uncategorized")),
        projection_bundle=projection_bundle,
        evidence_bundle=evidence_bundle,
        compilation_bundle=compilation_bundle,
    )
    envelope = build_compiled_query_envelope(
        question=question,
        mode=mode,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
        provider_plan=provider_plan,
    )
    result_rows = build_compiled_result_rows(
        envelope_id=envelope["envelope_id"],
        parent_row_id=parent_row_id,
        projection_bundle=projection_bundle,
        compilation_bundle=compilation_bundle,
    )
    answer_plan = build_compiled_answer_plan(
        envelope=envelope,
        provider_plan=provider_plan,
        result_rows=result_rows,
        projection_bundle=projection_bundle,
    )
    return {
        "compiled_query_envelope": envelope,
        "provider_plan": provider_plan,
        "compiled_result_rows": result_rows,
        "compiled_answer_plan": answer_plan,
    }
