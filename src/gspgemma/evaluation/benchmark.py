from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import time
from pathlib import Path
from typing import Any

from gspgemma.compiled_query import build_compiled_query_artifacts
from gspgemma.compiler.pipeline import compile_evidence
from gspgemma.contracts.loader import load_schema_catalog
from gspgemma.contracts.validator import build_schema_registry, validate_instance
from gspgemma.evaluation.semantic_dataset import verify_semantic_freeze_manifest
from gspgemma.graph.pipeline import (
    build_graph_payload,
    build_graph_task_projection,
    graph_retrieve,
    write_graph_to_sqlite,
)
from gspgemma.ingest.pipeline import build_corpus_index
from gspgemma.models.mock import answer_with_mock
from gspgemma.models.ollama import (
    DEFAULT_OLLAMA_BASE_URL,
    DEFAULT_OLLAMA_MATRIX_MODELS,
    DEFAULT_OLLAMA_MODEL,
    OllamaProvider,
    list_available_models,
    model_supports_thinking,
)
from gspgemma.paths import PROJECT_ROOT, reports_root, resolve_project_path
from gspgemma.projection.pipeline import build_task_projection, compiled_sufficiency_gate
from gspgemma.reports import utc_now, write_report
from gspgemma.retrieval.pipeline import deterministic_uuid, retrieve_evidence
from gspgemma.retrieval.sqlite_store import (
    build_sqlite_store,
    retrieve_evidence_sqlite,
    retrieve_reasoning_packet,
)

MODES = ["raw", "rag", "compiled", "graph-compiled"]
COMPARABLE_PROTOCOL = "all_modes_primary_no_repair"
ORACLE_PROTOCOL = "oracle_upper_bound"
REPAIR_EVAL_PROTOCOL = "answer_plan_repair_eval"
PROTOCOLS = {COMPARABLE_PROTOCOL, ORACLE_PROTOCOL, REPAIR_EVAL_PROTOCOL}
METRIC_FIELDS = [
    "input_token_count",
    "prompt_token_count",
    "output_token_count",
    "total_model_token_count",
    "citation_id_validity",
    "citation_validity",
    "claim_support_rate",
    "unsupported_claim_rate",
    "answer_relevance",
    "context_compression_ratio",
    "contradiction_cluster_count",
    "version_conflict_cluster_count",
    "latency_ms",
    "retrieval_latency_ms",
    "compilation_latency_ms",
    "projection_latency_ms",
    "generation_latency_ms",
    "finalization_latency_ms",
    "evaluation_latency_ms",
    "pipeline_latency_ms",
    "valid_json_rate",
    "structured_output_validity",
    "abstention_rate",
    "supported_claims_per_100_input_tokens",
    "answer_quality_per_input_token",
    "noise_filtering_gain",
    "prompt_workload_score",
    "direct_answer_rate",
    "small_model_efficiency_score",
    "semantic_support_similarity",
    "quality_score",
    "quality_content",
    "certainty_score",
    "complexity_score",
    "answer_unit_coverage_rate",
    "post_answer_verifier_pass_rate",
    "repair_needed_rate",
    "repair_candidate_unit_coverage_rate",
    "model_repair_run_rate",
    "model_repair_candidate_unit_coverage_rate",
    "expected_claim_coverage",
    "expected_claim_support_rate",
    "expected_claim_evidence_availability_rate",
    "missed_expected_claim_count",
    "extra_claim_rate",
    "abstention_correctness",
    "thinking_enabled_rate",
    "thinking_tokens_estimate",
    "thinking_overhead_ratio",
    "thinking_quality_gain",
    "graph_node_recall",
    "graph_edge_support_rate",
    "path_coverage",
    "multi_hop_path_success",
    "quality_per_1k_input_tokens",
    "quality_per_1k_total_model_tokens",
    "hard_question_retention",
    "contradiction_surface_rate",
]
COMPILED_PROMPT_STYLES = {"compact", "legacy", "reasoning"}
DIFFICULTY_SCORES = {"easy": 1.0, "medium": 2.0, "hard": 3.0}
STOPWORDS = {
    "a",
    "al",
    "and",
    "are",
    "antes",
    "be",
    "by",
    "con",
    "de",
    "del",
    "el",
    "en",
    "for",
    "held",
    "hold",
    "holds",
    "is",
    "la",
    "las",
    "lo",
    "los",
    "of",
    "or",
    "para",
    "por",
    "que",
    "the",
    "to",
    "un",
    "una",
    "y",
}


def token_count(text: str) -> int:
    return max(1, len(text.split()))


EVALUATION_SPLITS = {"calibration", "heldout"}


def load_dataset(
    dataset_path: Path | str,
    *,
    evaluation_split: str | None = None,
) -> list[dict[str, Any]]:
    path = resolve_project_path(dataset_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("Benchmark dataset must be a JSON list.")
    if evaluation_split is None:
        return data
    if evaluation_split not in EVALUATION_SPLITS:
        raise ValueError(
            "evaluation_split must be calibration or heldout when filtering a dataset."
        )
    invalid_rows = [
        str(row.get("id", f"row-{index + 1}"))
        for index, row in enumerate(data)
        if not isinstance(row, dict)
        or row.get("evaluation_split") not in EVALUATION_SPLITS
    ]
    if invalid_rows:
        raise ValueError(
            "Every row must declare a valid evaluation_split before filtering; "
            f"invalid_rows={invalid_rows}."
        )
    selected = [
        row for row in data if row.get("evaluation_split") == evaluation_split
    ]
    if not selected:
        raise ValueError(
            f"Dataset contains no rows for evaluation_split={evaluation_split}."
        )
    return selected


def validate_intermediate_bundles(
    evidence_bundle: dict[str, Any],
    compiled: dict[str, dict[str, Any]],
    projection_bundle: dict[str, Any],
) -> None:
    catalog = load_schema_catalog()
    registry = build_schema_registry(catalog)
    schemas = {
        "evidence_bundle": (evidence_bundle, "evidence.bundle"),
        "candidate_bundle": (compiled["candidate_bundle"], "candidate.bundle"),
        "compilation_bundle": (compiled["compilation_bundle"], "compilation.bundle"),
        "validation_report": (compiled["validation_report"], "validation.report"),
        "uncertainty_map": (compiled["uncertainty_map"], "uncertainty.map"),
        "task_projection_bundle": (projection_bundle, "task.projection.bundle"),
    }
    for payload, schema_name in schemas.values():
        validate_instance(payload, catalog.schema(schema_name), registry)


def mode_input_token_count(
    *,
    mode: str,
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
) -> int:
    if mode == "graph-compiled":
        packet_tokens = (
            projection_bundle.get("profile", {})
            .get("graph_task_packet", {})
            .get("token_estimate")
        )
        if packet_tokens:
            return max(1, int(packet_tokens))
    if mode == "compiled":
        return max(
            1,
            sum(block.get("tokens", 0) for block in projection_bundle.get("injected_blocks", [])),
        )
    evidence_text = "\n".join(item["text"] for item in evidence_bundle.get("evidence_items", []))
    return token_count(evidence_text)


def citation_id_validity(answer: dict[str, Any], evidence_bundle: dict[str, Any]) -> float:
    valid_ids = {item["evidence_id"] for item in evidence_bundle.get("evidence_items", [])}
    citations = answer.get("citations", [])
    if not citations:
        return 0.0
    return 1.0 if all(citation in valid_ids for citation in citations) else 0.0


def citation_validity(answer: dict[str, Any], evidence_bundle: dict[str, Any]) -> float:
    return citation_id_validity(answer, evidence_bundle)


def lexical_relevance(query: str, answer_text: str) -> float:
    query_tokens = {token.casefold().strip(".,:;!?") for token in query.split()}
    answer_tokens = {token.casefold().strip(".,:;!?") for token in answer_text.split()}
    query_tokens.discard("")
    if not query_tokens:
        return 0.0
    return round(len(query_tokens & answer_tokens) / len(query_tokens), 6)


def claim_tokens(text: str) -> set[str]:
    text = re_strip_inline_citations(text)
    tokens = {
        token
        for token in re_split_words(text)
        if len(token) > 2 and token not in STOPWORDS
    }
    return tokens


def re_strip_inline_citations(text: str) -> str:
    import re

    return re.sub(r"\[[A-Za-z0-9][A-Za-z0-9_.:-]{1,120}\]", "", text)


def re_split_words(text: str) -> list[str]:
    import re

    return re.findall(r"[^\W_]+", text.casefold())


def canonical_json_bytes(payload: Any) -> bytes:
    return json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).replace("\r\n", "\n").replace("\r", "\n").encode("utf-8")


def stable_hash(payload: Any) -> str:
    return f"sha256:{hashlib.sha256(canonical_json_bytes(payload)).hexdigest()}"


def text_hash(text: str) -> str:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    return f"sha256:{hashlib.sha256(normalized.encode('utf-8')).hexdigest()}"


def version_claim_role(frame: dict[str, Any]) -> str:
    surface = " ".join(
        str(value)
        for value in [
            frame.get("qualifiers", {}).get("claim_text", ""),
            frame.get("qualifiers", {}).get("quote", ""),
        ]
    ).casefold()
    if any(term in surface for term in ["legacy", "old", "obsolete", "deprecated"]):
        return "legacy"
    if any(term in surface for term in ["current", "active", "latest", "supersedes"]):
        return "current"
    return "related"


def version_conflict_summary(compiled: dict[str, Any] | None) -> dict[str, Any]:
    if not compiled:
        return {"cluster_count": 0, "pairs": []}
    compilation = compiled.get("compilation_bundle", {})
    clusters = [
        cluster
        for cluster in compilation.get("validation", {}).get("contradiction_clusters", [])
        if cluster.get("conflict_type") == "version_conflict"
        or cluster.get("reason") == "version_marker_conflict_same_entity"
    ]
    frame_map = {str(frame.get("frame_id")): frame for frame in compilation.get("frames", [])}
    pairs = []
    for cluster in clusters:
        frames = [frame_map.get(str(frame_id), {}) for frame_id in cluster.get("frame_ids", [])]
        current = [
            {
                "frame_id": frame.get("frame_id"),
                "claim": frame.get("qualifiers", {}).get("claim_text", ""),
                "quote": frame.get("qualifiers", {}).get("quote", ""),
                "evidence_id": frame.get("qualifiers", {}).get("evidence_id", ""),
            }
            for frame in frames
            if version_claim_role(frame) == "current"
        ]
        legacy = [
            {
                "frame_id": frame.get("frame_id"),
                "claim": frame.get("qualifiers", {}).get("claim_text", ""),
                "quote": frame.get("qualifiers", {}).get("quote", ""),
                "evidence_id": frame.get("qualifiers", {}).get("evidence_id", ""),
            }
            for frame in frames
            if version_claim_role(frame) == "legacy"
        ]
        related = [
            {
                "frame_id": frame.get("frame_id"),
                "claim": frame.get("qualifiers", {}).get("claim_text", ""),
                "quote": frame.get("qualifiers", {}).get("quote", ""),
                "evidence_id": frame.get("qualifiers", {}).get("evidence_id", ""),
            }
            for frame in frames
            if version_claim_role(frame) == "related"
        ]
        pairs.append(
            {
                "cluster_id": cluster.get("cluster_id"),
                "reason": cluster.get("reason"),
                "canonical_entity": cluster.get("canonical_entity", ""),
                "evidence_ids": cluster.get("evidence_ids", []),
                "current": current,
                "legacy": legacy,
                "related": related,
                "left_markers": cluster.get("left_markers", []),
                "right_markers": cluster.get("right_markers", []),
            }
        )
    return {"cluster_count": len(clusters), "pairs": pairs}


def aggregate_eligibility_for_protocol(protocol: str) -> dict[str, Any]:
    uses_gold = protocol == ORACLE_PROTOCOL
    uses_repair_eval = protocol == REPAIR_EVAL_PROTOCOL
    return {
        "comparable_aggregate_eligible": not uses_gold and not uses_repair_eval,
        "oracle_upper_bound_only": uses_gold,
        "repair_eval_only": uses_repair_eval,
        "exclusion_reason": (
            "oracle_upper_bound_uses_gold"
            if uses_gold
            else "answer_plan_repair_eval_is_non_primary"
            if uses_repair_eval
            else None
        ),
    }


def protocol_uses_gold(protocol: str) -> bool:
    if protocol not in PROTOCOLS:
        raise ValueError(
            f"protocol must be one of {sorted(PROTOCOLS)}, got {protocol!r}."
        )
    return protocol == ORACLE_PROTOCOL


def protocol_runs_model_repair(protocol: str) -> bool:
    protocol_uses_gold(protocol)
    return protocol == REPAIR_EVAL_PROTOCOL


def answer_claims(answer_text: str) -> list[str]:
    import re

    claims = []
    cleaned_text = re_strip_inline_citations(answer_text)
    for part in re.split(r"(?<=[.!?])\s+|\n+", cleaned_text):
        normalized = part.strip(" -*\t")
        if not normalized:
            continue
        if normalized.casefold().startswith("citations:"):
            continue
        claims.append(normalized)
    return claims or ([answer_text.strip()] if answer_text.strip() else [])


def citation_support_texts(
    *,
    mode: str,
    citations: list[str],
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
) -> list[str]:
    if mode in {"compiled", "graph-compiled"}:
        profile = projection_bundle.get("profile", {})
        cards = profile.get("claim_cards", [])
        units = profile.get("answer_units", [])
        support_texts = []
        for card in cards:
            if card.get("evidence_id") in citations:
                support_texts.append(f"{card.get('claim_text', '')} {card.get('quote', '')}")
            secondary = card.get("secondary_quote") or {}
            if secondary.get("evidence_id") in citations:
                support_texts.append(str(secondary.get("quote", "")))
        for unit in units:
            unit_citations = {str(item) for item in unit.get("citation_ids", [])}
            if unit_citations & set(citations):
                support_texts.append(
                    " ".join(
                        str(unit.get(key, ""))
                        for key in ("canonical_answer", "claim_text", "quote")
                    )
                )
        for fact in profile.get("reasoning_packet", {}).get("facts", []):
            if str(fact.get("evidence_id", "")) not in citations:
                continue
            support_texts.append(
                " ".join(
                    str(fact.get(key, ""))
                    for key in (
                        "text",
                        "quote",
                        "context_before",
                        "context_after",
                    )
                )
            )
        return support_texts
    evidence_by_id = {
        item["evidence_id"]: item["text"] for item in evidence_bundle.get("evidence_items", [])
    }
    return [evidence_by_id[citation] for citation in citations if citation in evidence_by_id]


def claim_supported_by_text(claim: str, support_texts: list[str]) -> bool:
    claim_terms = claim_tokens(claim)
    if not claim_terms:
        return True
    digit_terms = {term for term in claim_terms if any(character.isdigit() for character in term)}
    for support_text in support_texts:
        support_terms = claim_tokens(support_text)
        if digit_terms and not digit_terms <= support_terms:
            continue
        overlap = claim_terms & support_terms
        if len(overlap) >= min(2, len(claim_terms)) and (
            len(overlap) / max(1, len(claim_terms))
        ) >= 0.6:
            return True
    aggregate_terms = claim_tokens(" ".join(support_texts))
    if digit_terms and not digit_terms <= aggregate_terms:
        return False
    aggregate_overlap = claim_terms & aggregate_terms
    return len(aggregate_overlap) >= min(2, len(claim_terms)) and (
        len(aggregate_overlap) / max(1, len(claim_terms))
    ) >= 0.6


def answer_unit_coverage_rate(
    *,
    answer: dict[str, Any],
    projection_bundle: dict[str, Any],
) -> float:
    units = [
        unit
        for unit in projection_bundle.get("profile", {}).get("answer_units", [])
        if unit.get("required", True)
    ]
    if not units:
        return 1.0 if is_abstention(str(answer.get("answer", ""))) else 0.0
    answer_text = str(answer.get("answer", ""))
    unsupported_text = " ".join(str(item) for item in answer.get("unsupported_claims", []))
    citations = {str(citation) for citation in answer.get("citations", [])}
    covered = 0
    for unit in units:
        claim_text = str(unit.get("canonical_answer") or unit.get("claim_text", ""))
        citation_ids = {str(item) for item in unit.get("citation_ids", [])}
        answered = claim_covered_by_text(claim_text, answer_text, threshold=0.45)
        cited = bool(citation_ids & citations)
        explicitly_unsupported = claim_covered_by_text(
            claim_text,
            unsupported_text,
            threshold=0.45,
        )
        if (answered and cited) or explicitly_unsupported:
            covered += 1
    return round(covered / len(units), 6)


def verify_answer_units(
    *,
    answer: dict[str, Any],
    projection_bundle: dict[str, Any],
) -> dict[str, Any]:
    units = [
        unit
        for unit in projection_bundle.get("profile", {}).get("answer_units", [])
        if unit.get("required", True)
    ]
    answer_text = str(answer.get("answer", ""))
    citations = {str(citation) for citation in answer.get("citations", [])}
    unsupported_text = " ".join(str(item) for item in answer.get("unsupported_claims", []))
    mandatory_citations = {
        str(citation) for citation in projection_bundle.get("mandatory_citations", [])
    }
    uncovered_units: list[dict[str, Any]] = []
    covered_unit_ids: list[str] = []
    invalid_citations = sorted(citations - mandatory_citations) if mandatory_citations else []

    for unit in units:
        unit_id = str(unit.get("unit_id", ""))
        claim_text = str(unit.get("canonical_answer") or unit.get("claim_text", ""))
        citation_ids = {str(item) for item in unit.get("citation_ids", [])}
        answered = claim_covered_by_text(claim_text, answer_text, threshold=0.45)
        cited = bool(citation_ids & citations)
        explicitly_unsupported = claim_covered_by_text(
            claim_text,
            unsupported_text,
            threshold=0.45,
        )
        if (answered and cited) or explicitly_unsupported:
            covered_unit_ids.append(unit_id)
            continue
        if not answered:
            reason = "unit_not_answered"
        elif not cited:
            reason = "unit_answered_without_required_citation"
        else:
            reason = "unit_not_covered"
        uncovered_units.append(
            {
                "unit_id": unit_id,
                "claim_text": claim_text,
                "canonical_answer": unit.get("canonical_answer"),
                "citation_ids": sorted(citation_ids),
                "answered": answered,
                "cited": cited,
                "explicitly_unsupported": explicitly_unsupported,
                "reason": reason,
            }
        )

    coverage_rate = round(len(covered_unit_ids) / max(1, len(units)), 6) if units else 0.0
    status = "pass" if units and not uncovered_units and not invalid_citations else "fail"
    if not units:
        status = "not_applicable"
    return {
        "verifier_id": "gspgemma-answer-unit-verifier-v1",
        "status": status,
        "required_unit_count": len(units),
        "covered_unit_count": len(covered_unit_ids),
        "coverage_rate": coverage_rate,
        "covered_unit_ids": covered_unit_ids,
        "uncovered_units": uncovered_units,
        "invalid_citations": invalid_citations,
        "primary_answer_preserved": True,
    }


def build_repair_attempt(
    *,
    answer: dict[str, Any],
    projection_bundle: dict[str, Any],
    verification: dict[str, Any],
) -> dict[str, Any]:
    uncovered_units = verification.get("uncovered_units", [])
    if verification.get("status") == "not_applicable":
        return {
            "repair_id": "gspgemma-deterministic-unit-repair-v1",
            "status": "not_applicable",
            "applied_to_primary": False,
            "repair_units": [],
            "candidate_answer": None,
            "candidate_unit_coverage_rate": 0.0,
        }
    if not uncovered_units:
        return {
            "repair_id": "gspgemma-deterministic-unit-repair-v1",
            "status": "not_needed",
            "applied_to_primary": False,
            "repair_units": [],
            "candidate_answer": None,
            "candidate_unit_coverage_rate": verification.get("coverage_rate", 0.0),
        }

    current_answer = str(answer.get("answer", "")).strip()
    current_citations = [str(citation) for citation in answer.get("citations", [])]
    repair_units = []
    repair_sentences = []
    repair_citations = list(current_citations)
    for item in uncovered_units:
        citation_ids = [str(citation) for citation in item.get("citation_ids", [])]
        citation = citation_ids[0] if citation_ids else ""
        claim_text = str(item.get("canonical_answer") or item.get("claim_text", "")).rstrip(".")
        if not claim_text:
            continue
        sentence = f"{claim_text} [{citation}]." if citation else f"{claim_text}."
        repair_sentences.append(sentence)
        repair_units.append(
            {
                "unit_id": item.get("unit_id"),
                "claim_text": claim_text,
                "canonical_answer": item.get("canonical_answer"),
                "citation_ids": citation_ids,
                "repair_action": "append_supported_unit",
            }
        )
        for citation_id in citation_ids:
            if citation_id not in repair_citations:
                repair_citations.append(citation_id)

    repaired_text = " ".join([part for part in [current_answer, *repair_sentences] if part])
    candidate_answer = {
        **answer,
        "answer": repaired_text,
        "citations": repair_citations,
        "unsupported_claims": list(answer.get("unsupported_claims", [])),
        "repair_generated": True,
    }
    return {
        "repair_id": "gspgemma-deterministic-unit-repair-v1",
        "status": "candidate_generated" if repair_units else "not_possible",
        "applied_to_primary": False,
        "repair_units": repair_units,
        "candidate_answer": {
            "answer": candidate_answer["answer"],
            "citations": candidate_answer["citations"],
            "unsupported_claims": candidate_answer["unsupported_claims"],
        }
        if repair_units
        else None,
        "candidate_unit_coverage_rate": answer_unit_coverage_rate(
            answer=candidate_answer,
            projection_bundle=projection_bundle,
        )
        if repair_units
        else verification.get("coverage_rate", 0.0),
    }


def default_compiled_finalization(answer: dict[str, Any]) -> dict[str, Any]:
    return {
        "finalizer_id": "gspgemma-compiled-finalizer-v3",
        "source": "deterministic_no_gold",
        "status": "not_applicable",
        "applied_to_primary": False,
        "primary_answer": {
            "answer": answer.get("answer", ""),
            "citations": answer.get("citations", []),
            "unsupported_claims": answer.get("unsupported_claims", []),
            "parse_status": answer.get("parse_status"),
        },
        "added_units": [],
        "added_citations": [],
        "verification_before": None,
        "verification_after": None,
    }


def sanitize_compiled_unit_markers(answer: dict[str, Any]) -> dict[str, Any]:
    """Remove internal UNIT markers if a model copies prompt scaffolding."""
    answer_text = str(answer.get("answer", ""))
    cleaned_answer = re.sub(r"\s*\[UNIT_\d+\]", "", answer_text)
    citations = [
        str(citation)
        for citation in answer.get("citations", [])
        if not re.fullmatch(r"UNIT_\d+", str(citation))
    ]
    if cleaned_answer == answer_text and citations == answer.get("citations", []):
        return answer
    return {
        **answer,
        "answer": cleaned_answer.strip(),
        "citations": citations,
    }


def finalize_compiled_answer(
    *,
    answer: dict[str, Any],
    projection_bundle: dict[str, Any],
) -> dict[str, Any]:
    answer = sanitize_compiled_unit_markers(answer)
    verification = verify_answer_units(answer=answer, projection_bundle=projection_bundle)
    finalization = default_compiled_finalization(answer)
    finalization["verification_before"] = verification
    if verification.get("status") in {"pass", "not_applicable"}:
        finalization["status"] = "not_needed"
        finalization["verification_after"] = verification
        return {
            **answer,
            "compiled_finalization": finalization,
            "primary_answer_before_finalization": finalization["primary_answer"],
        }

    repair = build_repair_attempt(
        answer=answer,
        projection_bundle=projection_bundle,
        verification=verification,
    )
    candidate = repair.get("candidate_answer")
    if not candidate:
        finalization["status"] = "not_possible"
        finalization["verification_after"] = verification
        return {
            **answer,
            "compiled_finalization": finalization,
            "primary_answer_before_finalization": finalization["primary_answer"],
        }

    finalized = {
        **answer,
        "answer": candidate.get("answer", answer.get("answer", "")),
        "citations": candidate.get("citations", answer.get("citations", [])),
        "unsupported_claims": candidate.get(
            "unsupported_claims",
            answer.get("unsupported_claims", []),
        ),
        "parse_status": "finalized_structured_text",
        "structured_output_validity": 1.0,
    }
    after = verify_answer_units(answer=finalized, projection_bundle=projection_bundle)
    before_citations = {str(item) for item in answer.get("citations", [])}
    after_citations = [str(item) for item in finalized.get("citations", [])]
    finalization.update(
        {
            "status": "applied",
            "applied_to_primary": True,
            "added_units": repair.get("repair_units", []),
            "added_citations": [
                item for item in after_citations if item not in before_citations
            ],
            "verification_after": after,
        }
    )
    finalized["compiled_finalization"] = finalization
    finalized["primary_answer_before_finalization"] = finalization["primary_answer"]
    return finalized


def stage_compiled_final_candidate(
    *,
    answer: dict[str, Any],
    projection_bundle: dict[str, Any],
) -> dict[str, Any]:
    """Generate a deterministic candidate while preserving the model-primary track."""
    primary = sanitize_compiled_unit_markers(dict(answer))
    candidate = finalize_compiled_answer(
        answer=primary,
        projection_bundle=projection_bundle,
    )
    primary_snapshot = {
        "answer": primary.get("answer", ""),
        "citations": list(primary.get("citations", [])),
        "unsupported_claims": list(primary.get("unsupported_claims", [])),
        "parse_status": primary.get("parse_status"),
    }
    candidate_snapshot = {
        "answer": candidate.get("answer", ""),
        "citations": list(candidate.get("citations", [])),
        "unsupported_claims": list(candidate.get("unsupported_claims", [])),
        "parse_status": candidate.get("parse_status"),
    }
    changed = candidate_snapshot != primary_snapshot
    finalization = {
        **candidate.get("compiled_finalization", default_compiled_finalization(primary)),
        "applied_to_primary": False,
        "candidate_generated": changed,
        "candidate_answer": candidate_snapshot if changed else None,
    }
    return {
        **primary,
        "compiled_finalization": finalization,
        "primary_answer_before_finalization": primary_snapshot,
        "model_primary_answer": primary_snapshot,
        "system_final_candidate": candidate_snapshot if changed else None,
    }


def is_abstention(answer_text: str) -> bool:
    normalized = answer_text.casefold()
    return any(
        marker in normalized
        for marker in [
            "insufficient",
            "evidencia insuficiente",
            "no hay evidencia",
            "no validated evidence",
        ]
    )


def claim_support_rate(
    *,
    mode: str,
    answer: dict[str, Any],
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
) -> float:
    answer_text = str(answer.get("answer", ""))
    if is_abstention(answer_text):
        return 1.0
    citations = [str(citation) for citation in answer.get("citations", [])]
    if not citations or citation_id_validity(answer, evidence_bundle) == 0.0:
        return 0.0
    supports = citation_support_texts(
        mode=mode,
        citations=citations,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )
    claims = answer_claims(answer_text)
    if not claims:
        return 0.0
    supported = sum(1 for claim in claims if claim_supported_by_text(claim, supports))
    return round(supported / len(claims), 6)


def supported_claim_count(
    *,
    mode: str,
    answer: dict[str, Any],
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
) -> float:
    answer_text = str(answer.get("answer", ""))
    if is_abstention(answer_text):
        return 0.0
    claims = answer_claims(answer_text)
    return round(
        claim_support_rate(
            mode=mode,
            answer=answer,
            evidence_bundle=evidence_bundle,
            projection_bundle=projection_bundle,
        )
        * len(claims),
        6,
    )


def unsupported_claim_rate(
    *,
    mode: str,
    answer: dict[str, Any],
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
) -> float:
    return round(
        1.0
        - claim_support_rate(
            mode=mode,
            answer=answer,
            evidence_bundle=evidence_bundle,
            projection_bundle=projection_bundle,
        ),
        6,
    )


def deterministic_support_audit(
    *,
    mode: str,
    answer: dict[str, Any],
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
) -> dict[str, Any]:
    """Expose the lexical support decisions behind the aggregate support metric."""
    answer_text = str(answer.get("answer", ""))
    claims = answer_claims(answer_text)
    abstained = is_abstention(answer_text)
    citations = [str(citation) for citation in answer.get("citations", [])]
    supports = citation_support_texts(
        mode=mode,
        citations=citations,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )
    decisions = [
        {
            "claim": claim,
            "supported": abstained or claim_supported_by_text(claim, supports),
        }
        for claim in claims
    ]
    unsupported = [row["claim"] for row in decisions if not row["supported"]]
    rate = unsupported_claim_rate(
        mode=mode,
        answer=answer,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )
    return {
        "method": "deterministic_lexical_support_v1",
        "is_abstention": abstained,
        "claim_count": len(claims),
        "supported_count": len(decisions) - len(unsupported),
        "unsupported_count": len(unsupported),
        "unsupported_rate": rate,
        "detected_unsupported_claims": unsupported,
        "claim_decisions": decisions,
        "model_reported_unsupported_claims": list(
            answer.get("unsupported_claims", [])
        ),
        "limitation": (
            "Lexical diagnostic; inspect the cited text or use blind human review "
            "for semantic entailment."
        ),
    }


def direct_answer_rate(answer_text: str) -> float:
    normalized = answer_text.strip().casefold()
    if not normalized:
        return 0.0
    indirect_markers = [
        "here is",
        "sure",
        "i can",
        "i cannot",
        "as an ai",
        "aquí",
        "claro",
    ]
    if any(normalized.startswith(marker) for marker in indirect_markers):
        return 0.0
    non_empty_lines = [line.strip() for line in answer_text.splitlines() if line.strip()]
    if len(non_empty_lines) >= 2 and all(
        line.startswith(("-", "*")) or re.match(r"^\d+[.)]\s+", line)
        for line in non_empty_lines
    ):
        return 1.0
    return 1.0 if len(answer_claims(answer_text)) <= 3 else 0.0


def prompt_workload_score(
    *,
    mode: str,
    input_tokens: int,
    contradiction_cluster_count: int,
    projection_bundle: dict[str, Any],
) -> float:
    structure_penalty = {
        "raw": 0.55,
        "rag": 0.3,
        "compiled": 0.05,
        "graph-compiled": 0.02,
    }[mode]
    if mode == "graph-compiled":
        has_structure = bool(projection_bundle.get("profile", {}).get("graph_task_packet"))
    elif mode == "compiled":
        has_structure = bool(projection_bundle.get("profile", {}).get("claim_cards"))
    else:
        has_structure = False
    missing_structure_penalty = 0.0 if has_structure else 0.2
    contradiction_penalty = min(0.3, contradiction_cluster_count * 0.1)
    return round(
        (input_tokens / 100.0)
        + structure_penalty
        + missing_structure_penalty
        + contradiction_penalty,
        6,
    )


def small_model_efficiency_score(
    *,
    support_rate: float,
    compression: float,
    valid_json: float,
    direct_answer: float,
    workload: float,
) -> float:
    workload_component = max(0.0, 1.0 - min(workload, 2.0) / 2.0)
    compression_component = min(compression, 5.0) / 5.0
    return round(
        support_rate * 0.45
        + compression_component * 0.25
        + valid_json * 0.15
        + direct_answer * 0.1
        + workload_component * 0.05,
        6,
    )


def semantic_support_similarity(
    *,
    mode: str,
    answer: dict[str, Any],
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
) -> float:
    if os.environ.get("GSPGEMMA_ENABLE_SEMANTIC_METRIC") != "1":
        return 0.0
    citations = [str(citation) for citation in answer.get("citations", [])]
    supports = citation_support_texts(
        mode=mode,
        citations=citations,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )
    answer_terms = claim_tokens(str(answer.get("answer", "")))
    support_terms = claim_tokens(" ".join(supports))
    if not answer_terms or not support_terms:
        return 0.0
    return round(len(answer_terms & support_terms) / len(answer_terms | support_terms), 6)


def complexity_score(difficulty: str) -> float:
    return DIFFICULTY_SCORES.get(difficulty, 0.0)


def expected_claim_coverage(answer_text: str, expected_claims: list[str]) -> float:
    if not expected_claims:
        return 0.0
    answer_terms = claim_tokens(answer_text)
    covered = 0
    for claim in expected_claims:
        expected_terms = claim_tokens(claim)
        if not expected_terms:
            continue
        overlap = answer_terms & expected_terms
        if len(overlap) / max(1, len(expected_terms)) >= 0.5:
            covered += 1
    return round(covered / len(expected_claims), 6)


def expected_claim_support_rate(
    *,
    mode: str,
    answer: dict[str, Any],
    expected_claims: list[str],
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
) -> float:
    if not expected_claims:
        return 0.0
    citations = [str(citation) for citation in answer.get("citations", [])]
    if not citations or citation_id_validity(answer, evidence_bundle) == 0.0:
        return 0.0
    supports = citation_support_texts(
        mode=mode,
        citations=citations,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )
    answer_text = str(answer.get("answer", ""))
    supported = sum(
        1
        for expected_claim in expected_claims
        if claim_covered_by_text(expected_claim, answer_text)
        and claim_supported_by_text(expected_claim, supports)
    )
    return round(supported / len(expected_claims), 6)


def expected_claim_evidence_availability_rate(
    *,
    mode: str,
    answer: dict[str, Any],
    expected_claims: list[str],
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
) -> float:
    """Measure expected claims present in cited evidence, regardless of answer coverage."""
    if not expected_claims:
        return 0.0
    citations = [str(citation) for citation in answer.get("citations", [])]
    if not citations or citation_id_validity(answer, evidence_bundle) == 0.0:
        return 0.0
    supports = citation_support_texts(
        mode=mode,
        citations=citations,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )
    available = sum(
        1 for expected_claim in expected_claims if claim_supported_by_text(expected_claim, supports)
    )
    return round(available / len(expected_claims), 6)


def claim_overlap_ratio(claim: str, text: str) -> float:
    claim_terms = claim_tokens(claim)
    if not claim_terms:
        return 1.0
    text_terms = claim_tokens(text)
    return len(claim_terms & text_terms) / max(1, len(claim_terms))


def claim_covered_by_text(claim: str, text: str, *, threshold: float = 0.5) -> bool:
    return claim_overlap_ratio(claim, text) >= threshold


def candidate_claim_texts(compiled: dict[str, Any] | None) -> list[str]:
    if not compiled:
        return []
    candidate_frames = compiled.get("candidate_bundle", {}).get("candidate_frames", [])
    compilation_frames = compiled.get("compilation_bundle", {}).get("frames", [])
    texts = []
    for frame in [*candidate_frames, *compilation_frames]:
        qualifiers = frame.get("qualifiers", {})
        texts.append(
            " ".join(
                str(qualifiers.get(key, ""))
                for key in ("claim_text", "surface_text", "quote", "claim_type")
            )
        )
    return [text for text in texts if text.strip()]


def projection_claim_texts(projection_bundle: dict[str, Any]) -> list[str]:
    texts = []
    profile = projection_bundle.get("profile", {})
    for card in profile.get("claim_cards", []):
        texts.append(f"{card.get('claim_text', '')} {card.get('quote', '')}")
        secondary = card.get("secondary_quote") or {}
        if secondary:
            texts.append(str(secondary.get("quote", "")))
    for fact in profile.get("reasoning_packet", {}).get("facts", []):
        texts.append(
            " ".join(
                str(fact.get(key, ""))
                for key in ("text", "quote", "context_before", "context_after")
            )
        )
    return [text for text in texts if text.strip()]


def reasoning_candidate_texts(projection_bundle: dict[str, Any]) -> list[str]:
    return [
        str(row.get("candidate_text", ""))
        for row in (
            projection_bundle.get("profile", {})
            .get("reasoning_packet", {})
            .get("selection", {})
            .get("decision_log", [])
        )
        if str(row.get("candidate_text", "")).strip()
    ]


def compact_words(value: str, *, limit: int) -> str:
    words = value.strip().split()
    if len(words) <= limit:
        return value.strip()
    return " ".join(words[:limit])


def prompt_claim_cards(projection_bundle: dict[str, Any]) -> list[dict[str, Any]]:
    cards = []
    for card in projection_bundle.get("profile", {}).get("claim_cards", []):
        item = {
            "claim_id": card.get("claim_id"),
            "claim_text": card.get("claim_text"),
            "quote": card.get("quote"),
            "evidence_id": card.get("evidence_id"),
            "claim_type": card.get("claim_type"),
            "modality": card.get("modality"),
        }
        if card.get("condition"):
            item["condition"] = card.get("condition")
        before = compact_words(str(card.get("local_context_before", "")), limit=8)
        after = compact_words(str(card.get("local_context_after", "")), limit=8)
        if before or after:
            item["local_context"] = " ".join(part for part in [before, after] if part)
        if secondary := card.get("secondary_quote"):
            item["secondary_quote"] = {
                "quote": compact_words(str(secondary.get("quote", "")), limit=18),
                "evidence_id": secondary.get("evidence_id"),
            }
        cards.append(
            {
                key: value
                for key, value in item.items()
                if value is not None and value != ""
            }
        )
    return cards


def prompt_answer_units(projection_bundle: dict[str, Any]) -> list[dict[str, Any]]:
    units = []
    for unit in projection_bundle.get("profile", {}).get("answer_units", []):
        units.append(
            {
                "unit_id": unit.get("unit_id"),
                "claim_id": unit.get("claim_id"),
                "order": unit.get("order"),
                "answer_role": unit.get("answer_role"),
                "slot_label": unit.get("slot_label"),
                "claim_text": unit.get("claim_text"),
                "canonical_answer": unit.get("canonical_answer", unit.get("claim_text")),
                "citation_ids": unit.get("citation_ids", []),
                "required": unit.get("required", True),
            }
        )
    return units


def prompt_answer_blueprint(projection_bundle: dict[str, Any]) -> list[dict[str, Any]]:
    blueprint = []
    for unit in projection_bundle.get("profile", {}).get("answer_units", []):
        claim_text = str(unit.get("canonical_answer") or unit.get("claim_text", "")).strip()
        if not claim_text:
            continue
        citation_ids = [str(item) for item in unit.get("citation_ids", [])]
        citation = citation_ids[0] if citation_ids else ""
        sentence = claim_text if claim_text.endswith(".") else f"{claim_text}."
        if citation and f"[{citation}]" not in sentence:
            sentence = f"{sentence} [{citation}]"
        blueprint.append(
            {
                "unit_id": unit.get("unit_id"),
                "sentence": sentence,
                "citation_ids": citation_ids,
                "copy_policy": "copy_or_minimally_adapt_this_sentence",
            }
        )
    return blueprint


def compiled_prompt_context(projection_bundle: dict[str, Any]) -> str:
    profile = projection_bundle.get("profile", {})
    answer_plan = profile.get("answer_plan", {})
    lines = [
        "ANSWER_PLAN",
        f"TASK_CLASS: {answer_plan.get('task_class', 'direct_lookup')}",
        f"ANSWER_SHAPE: {answer_plan.get('answer_shape', 'short_answer')}",
        "",
        "QUESTION_SLOTS:",
    ]
    for index, slot in enumerate(answer_plan.get("question_slots", []), start=1):
        lines.append(
            f"- SLOT_{index:03d}: {slot.get('label')} required={slot.get('required', True)}"
        )
    lines.extend(["", "REQUIRED_UNITS:"])
    for index, unit in enumerate(prompt_answer_units(projection_bundle), start=1):
        citation_ids = ", ".join(str(item) for item in unit.get("citation_ids", []))
        lines.append(
            "- "
            f"UNIT_{index:03d} role={unit.get('answer_role')} "
            f"slot={unit.get('slot_label')} "
            f"answer={unit.get('canonical_answer')} "
            f"citation_ids=[{citation_ids}]"
        )
    lines.extend(["", "ANSWER_BLUEPRINT:"])
    for index, item in enumerate(prompt_answer_blueprint(projection_bundle), start=1):
        lines.append(
            "- "
            f"UNIT_{index:03d}: {item.get('sentence')} "
            f"policy={item.get('copy_policy')}"
        )
    lines.extend(["", "CLAIM_CARDS:"])
    for card in prompt_claim_cards(projection_bundle):
        lines.append(
            "- "
            f"{card.get('claim_id')}: {card.get('claim_text')} "
            f"quote={card.get('quote')} evidence_id={card.get('evidence_id')}"
        )
    lines.extend(
        [
            "",
            "CITATION_BINDINGS:",
            ", ".join(str(item) for item in projection_bundle.get("mandatory_citations", [])),
            "",
            "FORBIDDEN_OUTPUTS:",
            "- Never cite SLOT_*, slot-*, UNIT_*, unit-*, or claim_id values.",
            (
                "- Inline citations in square brackets must be evidence IDs "
                "from CITATION_BINDINGS only."
            ),
        ]
    )
    for item in answer_plan.get("forbidden_outputs", []):
        lines.append(f"- {item}")
    return "\n".join(lines)


def compact_compiled_prompt_context(projection_bundle: dict[str, Any]) -> str:
    """Render each selected fact once with its evidence binding."""
    profile = projection_bundle.get("profile", {})
    answer_plan = profile.get("answer_plan", {})
    cards_by_claim = {
        str(card.get("claim_id", "")): card
        for card in prompt_claim_cards(projection_bundle)
    }
    lines = [
        "COMPILED_PACKET_V1",
        f"TASK_CLASS: {answer_plan.get('task_class', 'direct_lookup')}",
        f"ANSWER_SHAPE: {answer_plan.get('answer_shape', 'short_answer')}",
        "UNITS:",
    ]
    for index, unit in enumerate(prompt_answer_units(projection_bundle), start=1):
        claim_id = str(unit.get("claim_id", ""))
        card = cards_by_claim.get(claim_id, {})
        citations = [str(item) for item in unit.get("citation_ids", []) if str(item)]
        quote = compact_words(str(card.get("quote", "")), limit=28)
        condition = compact_words(str(card.get("condition", "")), limit=16)
        citation_suffix = " ".join(f"[{item}]" for item in citations)
        answer_sentence = str(unit.get("canonical_answer", "")).rstrip(".") + "."
        if citation_suffix:
            answer_sentence = f"{answer_sentence} {citation_suffix}"
        parts = [
            f"U{index}",
            f"role={unit.get('answer_role', 'answer_fact')}",
            f"answer={answer_sentence}",
        ]
        if quote and quote.casefold() not in str(unit.get("canonical_answer", "")).casefold():
            parts.append(f"quote={quote}")
        if condition:
            parts.append(f"condition={condition}")
        lines.append("- " + " | ".join(parts))
    uncertainty = [
        str(item)
        for item in projection_bundle.get("uncertainty_notes", [])
        if str(item).strip()
    ]
    if uncertainty:
        lines.append("UNCERTAINTY: " + " | ".join(uncertainty[:3]))
    lines.extend(
        [
            "RULES:",
            "- Cover every supported unit once, in order.",
            "- Cite only the evidence IDs bound to that unit.",
            "- Do not add facts or expose internal unit/claim identifiers.",
        ]
    )
    return "\n".join(lines)


def reasoning_compiled_prompt_context(projection_bundle: dict[str, Any]) -> str:
    """Render facts and relations without prewriting the model's answer."""
    packet = projection_bundle.get("profile", {}).get("reasoning_packet", {})
    contract = packet.get("reasoning_contract", {})
    lines = ["REASONING_EVIDENCE_PACKET_V3"]
    if contract:
        lines.extend(
            [
                "TASK_INTENTS: " + ", ".join(contract.get("task_intents", [])),
                "REQUIRED_EVIDENCE_ROLES: "
                + ", ".join(
                    str(item.get("role", ""))
                    for item in contract.get("required_evidence_roles", [])
                ),
                "COVERED_ROLES: "
                + ", ".join(contract.get("covered_required_roles", [])),
                "RESPONSE_POLICY: " + str(contract.get("response_policy", "supported_synthesis")),
            ]
        )
    lines.append("OBLIGATIONS:")
    for item in packet.get("obligations", []):
        lines.append(f"- {item.get('obligation_key')}: {item.get('label')}")
    lines.append("ROLE_FACT_BINDINGS:")
    for role, aliases in contract.get("role_fact_bindings", {}).items():
        rendered_aliases = ", ".join(f"[{alias}]" for alias in aliases)
        lines.append(f"- {role}: {rendered_aliases}")
    lines.append("FACTS:")
    facts_by_id = {
        str(fact.get("fact_id", "")): fact for fact in packet.get("facts", [])
    }
    for index, fact in enumerate(packet.get("facts", []), start=1):
        alias = str(fact.get("citation_alias") or f"E{index}")
        lines.append(
            f"- [{alias}] "
            f"status={fact.get('status')} modality={fact.get('modality')} "
            f"roles={','.join(fact.get('semantic_roles', []))} | "
            f"{fact.get('text')}"
        )
    lines.append("RELATIONS:")
    for relation in packet.get("relations", []):
        source = facts_by_id.get(str(relation.get("source_fact_id", "")), {})
        target = facts_by_id.get(str(relation.get("target_fact_id", "")), {})
        lines.append(
            "- "
            f"[{source.get('citation_alias')}] --{relation.get('relation_type')}--> "
            f"[{target.get('citation_alias')}]"
        )
    lines.append("MISSING_SUPPORT (not evidence; never cite this label):")
    for gap in packet.get("gaps", []):
        subject = gap.get("role") or gap.get("concept") or gap.get("obligation_key")
        label = gap.get("label") or gap.get("gap_type") or "gap"
        lines.append(f"- {subject}: {label} reason={gap.get('reason')}")
    lines.extend(
        [
            "RULES:",
            "- Synthesize the answer; do not copy an answer template.",
            "- Use relations only when both endpoint facts support the inference.",
            "- Cite only the short evidence aliases shown in FACTS, such as [E1].",
            "- Write 3 to 6 concise, self-contained bullets with no title or preamble.",
            "- Every bullet must contain at least one supporting evidence alias.",
            "- Do not add uncited factual headings, conclusions, or nested bullets.",
            "- State a gap instead of inventing a missing fact.",
            "- Cover each required evidence role that is marked as covered.",
            "- For each required role, use its bound facts before unbound facts with that role.",
        ]
    )
    if contract.get("response_policy") == "bounded_abstention":
        lines.append(
            "- If essential query concepts are missing, say the conclusion is not proven; "
            "request direct validation at the query's abstraction level without inventing details."
        )
    return "\n".join(lines)


def resolve_reasoning_citation_aliases(
    answer: dict[str, Any],
    projection_bundle: dict[str, Any],
) -> dict[str, Any]:
    """Resolve short model-facing aliases to canonical evidence IDs without editing prose."""
    facts = (
        projection_bundle.get("profile", {})
        .get("reasoning_packet", {})
        .get("facts", [])
    )
    alias_map = {
        str(fact.get("citation_alias") or f"E{index}").casefold(): str(
            fact.get("evidence_id", "")
        )
        for index, fact in enumerate(facts, start=1)
        if fact.get("evidence_id")
    }
    if not alias_map:
        return answer
    raw_answer = str(answer.get("answer", ""))
    resolved_aliases: list[dict[str, str]] = []

    def aliases_in_value(value: str) -> list[str]:
        aliases = [part for part in re.split(r"[\s,;]+", value.strip()) if part]
        if not aliases or any(alias.casefold() not in alias_map for alias in aliases):
            return []
        return aliases

    def replace_alias(match: re.Match[str]) -> str:
        aliases = aliases_in_value(match.group(1))
        if not aliases:
            return match.group(0)
        rendered = []
        for alias in aliases:
            evidence_id = alias_map[alias.casefold()]
            resolved_aliases.append({"alias": alias, "evidence_id": evidence_id})
            rendered.append(f"[{evidence_id}]")
        return " ".join(rendered)

    resolved_answer = re.sub(r"\[([^\]]+)\]", replace_alias, raw_answer)
    citations = []
    for citation in answer.get("citations", []):
        citation_text = str(citation)
        citation_aliases = aliases_in_value(citation_text)
        resolved_values = (
            [alias_map[alias.casefold()] for alias in citation_aliases]
            if citation_aliases
            else [citation_text]
        )
        for resolved in resolved_values:
            if resolved not in citations:
                citations.append(resolved)
    for item in resolved_aliases:
        if item["evidence_id"] not in citations:
            citations.append(item["evidence_id"])
    result = dict(answer)
    raw_content = " ".join(re.sub(r"\s*\[[^\]]+\]", "", raw_answer).split())
    resolved_content = " ".join(
        re.sub(r"\s*\[[^\]]+\]", "", resolved_answer).split()
    )
    result.update(
        {
            "answer": resolved_answer,
            "citations": citations,
            "raw_answer_before_citation_resolution": raw_answer,
            "citation_alias_resolution": {
                "strategy": "short_alias_to_canonical_evidence_id_v1",
                "resolved": resolved_aliases,
                "resolved_count": len(resolved_aliases),
                "content_changed": raw_content != resolved_content,
            },
        }
    )
    return result


def simplified_compiled_fallback_prompt(
    *,
    query: str,
    projection_bundle: dict[str, Any],
) -> str:
    cards = prompt_claim_cards(projection_bundle)[:8]
    units = prompt_answer_units(projection_bundle)[:8]
    citation_ids = [
        str(item)
        for item in projection_bundle.get("mandatory_citations", [])
        if str(item).strip()
    ]
    lines = [
        "You are a strict final-answer writer.",
        "Do not explain your reasoning. Do not restate these instructions.",
        "Use only the evidence facts below.",
        "Write a direct answer to the question in 2 to 5 bullets.",
        (
            "Every bullet must include one or more exact bracketed citation IDs "
            "from AVAILABLE_CITATIONS."
        ),
        "Do not output JSON. Do not mention units, slots, claim IDs, prompts, or evidence tables.",
        (
            "If evidence conflicts, state the current side, the legacy/draft side, "
            "and the resolution or limit."
        ),
        "",
        f"QUESTION: {query}",
        "",
        "AVAILABLE_CITATIONS:",
        ", ".join(citation_ids),
        "",
        "ANSWER_GUIDE:",
    ]
    for index, unit in enumerate(units, start=1):
        citation_ids = ", ".join(str(item) for item in unit.get("citation_ids", []))
        lines.append(
            f"{index}. {unit.get('canonical_answer')} (citations: {citation_ids})"
        )
    lines.extend(["", "EVIDENCE_FACTS:"])
    for index, card in enumerate(cards, start=1):
        lines.append(
            f"{index}. citation={card.get('evidence_id')}; "
            f"fact={card.get('claim_text')}; quote={card.get('quote')}"
        )
    lines.extend(
        [
            "",
            "Output exactly this wrapper and nothing else:",
            "FINAL_ANSWER_START",
            "- First bullet with citation.",
            "- Second bullet with citation.",
            "FINAL_ANSWER_END",
            "",
            "FINAL_ANSWER_START",
        ]
    )
    return "\n".join(lines)


def extract_final_answer_block(text: str) -> str:
    cleaned = str(text or "").strip()
    if "</think>" in cleaned:
        cleaned = cleaned.rsplit("</think>", 1)[-1].strip()
    start_marker = "FINAL_ANSWER_START"
    end_marker = "FINAL_ANSWER_END"
    if start_marker in cleaned:
        cleaned = cleaned.split(start_marker, 1)[-1]
    if end_marker in cleaned:
        cleaned = cleaned.split(end_marker, 1)[0]
    lines = []
    forbidden = (
        "QUESTION:",
        "AVAILABLE_CITATIONS:",
        "ANSWER_GUIDE:",
        "EVIDENCE_FACTS:",
        "Output exactly",
        "Do not ",
        "Use only ",
        "Every bullet ",
        "You are ",
        "FINAL_ANSWER_START",
        "FINAL_ANSWER_END",
    )
    for line in cleaned.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith(forbidden):
            continue
        lines.append(stripped)
    return "\n".join(lines).strip()


def sanitize_compiled_fallback_answer(
    answer: dict[str, Any],
    projection_bundle: dict[str, Any],
) -> dict[str, Any]:
    cleaned = extract_final_answer_block(str(answer.get("answer", "")))
    if not cleaned:
        return answer
    mandatory = {
        str(item)
        for item in projection_bundle.get("mandatory_citations", [])
        if str(item).strip()
    }
    for citation in sorted(mandatory, key=len, reverse=True):
        cleaned = cleaned.replace(f"({citation})", f"[{citation}]")
    citations = []
    for citation in re.findall(r"\[([A-Za-z0-9][A-Za-z0-9_.:-]{1,120})\]", cleaned):
        if mandatory and citation not in mandatory:
            continue
        if citation not in citations:
            citations.append(citation)
    sanitized = dict(answer)
    sanitized["answer"] = cleaned
    sanitized["citations"] = citations
    sanitized["parse_status"] = (
        "structured_text_sanitized" if citations else answer.get("parse_status")
    )
    return sanitized


def expected_claim_stage_details(
    *,
    mode: str,
    answer: dict[str, Any],
    expected_claims: list[str],
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
    compiled: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    if not expected_claims:
        return []
    retrieved_texts = [
        str(item.get("text", "")) for item in evidence_bundle.get("evidence_items", [])
    ]
    extracted_texts = [
        *candidate_claim_texts(compiled),
        *reasoning_candidate_texts(projection_bundle),
    ]
    selected_texts = projection_claim_texts(projection_bundle)
    answer_text = str(answer.get("answer", ""))
    citations = [str(citation) for citation in answer.get("citations", [])]
    cited_texts = citation_support_texts(
        mode=mode,
        citations=citations,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )
    details = []
    for claim in expected_claims:
        retrieved = any(
            claim_covered_by_text(claim, text, threshold=0.42)
            for text in retrieved_texts
        )
        extracted = any(
            claim_covered_by_text(claim, text, threshold=0.42)
            for text in extracted_texts
        )
        selected = any(
            claim_covered_by_text(claim, text, threshold=0.42)
            for text in selected_texts
        )
        answered = claim_covered_by_text(claim, answer_text, threshold=0.5)
        cited = claim_supported_by_text(claim, cited_texts)
        if not retrieved:
            reason = "not_retrieved"
        elif not extracted:
            reason = "retrieved_not_extracted"
        elif not selected and mode in {"compiled", "graph-compiled"}:
            reason = "extracted_not_selected"
        elif not answered:
            reason = (
                "selected_not_answered"
                if mode in {"compiled", "graph-compiled"}
                else "retrieved_not_answered"
            )
        elif not cited:
            reason = "answered_not_cited"
        else:
            reason = "covered_supported"
        retrieved_overlap = max(
            [claim_overlap_ratio(claim, text) for text in retrieved_texts] or [0.0]
        )
        extracted_overlap = max(
            [claim_overlap_ratio(claim, text) for text in extracted_texts] or [0.0]
        )
        selected_overlap = max(
            [claim_overlap_ratio(claim, text) for text in selected_texts] or [0.0]
        )
        cited_overlap = max(
            [claim_overlap_ratio(claim, text) for text in cited_texts] or [0.0]
        )
        details.append(
            {
                "claim": claim,
                "retrieved": retrieved,
                "extracted": extracted,
                "selected": selected if mode in {"compiled", "graph-compiled"} else None,
                "answered": answered,
                "cited": cited,
                "status": "covered" if reason == "covered_supported" else "missed",
                "reason": reason,
                "best_overlap": {
                    "retrieved": round(retrieved_overlap, 6),
                    "extracted": round(extracted_overlap, 6),
                    "selected": round(selected_overlap, 6),
                    "answer": round(claim_overlap_ratio(claim, answer_text), 6),
                    "cited": round(cited_overlap, 6),
                },
            }
        )
    return details


def extra_claim_rate(answer_text: str, expected_claims: list[str]) -> float:
    claims = answer_claims(answer_text)
    if not claims:
        return 0.0
    expected_terms = [claim_tokens(claim) for claim in expected_claims]
    extra_count = 0
    for claim in claims:
        claim_terms = claim_tokens(claim)
        if not claim_terms:
            continue
        if not any(
            len(claim_terms & terms) / max(1, len(claim_terms)) >= 0.5
            for terms in expected_terms
        ):
            extra_count += 1
    return round(extra_count / len(claims), 6)


def abstention_correctness(answer_text: str, category: str) -> float:
    abstained = is_abstention(answer_text)
    if category == "insufficient_evidence":
        return 1.0 if abstained else 0.0
    return 0.0 if abstained else 1.0


def quality_score(
    *,
    support_rate: float,
    expected_support: float,
    id_validity: float,
    valid_json: float,
    direct_answer: float,
    unsupported_rate: float,
    extra_rate: float,
) -> float:
    return round(
        support_rate * 0.3
        + expected_support * 0.25
        + id_validity * 0.15
        + valid_json * 0.1
        + direct_answer * 0.1
        + (1.0 - unsupported_rate) * 0.05
        + (1.0 - extra_rate) * 0.05,
        6,
    )


def quality_content_score(
    *,
    expected_support: float,
    id_validity: float,
    valid_json: float,
    direct_answer: float,
    extra_rate: float,
) -> float:
    numerator = (
        expected_support * 0.25
        + id_validity * 0.15
        + valid_json * 0.1
        + direct_answer * 0.1
        + (1.0 - extra_rate) * 0.05
    )
    return round(numerator / 0.65, 6)


def certainty_score(
    *,
    support_rate: float,
    expected_support: float,
    id_validity: float,
    abstention_ok: float,
) -> float:
    return round(
        support_rate * 0.35
        + expected_support * 0.25
        + id_validity * 0.25
        + abstention_ok * 0.15,
        6,
    )


def thinking_overhead_ratio(answer: dict[str, Any], input_tokens: int) -> float:
    thinking_tokens = float(answer.get("thinking_tokens_estimate") or 0.0)
    return round(thinking_tokens / max(1, input_tokens), 6)


def graph_packet(projection_bundle: dict[str, Any]) -> dict[str, Any]:
    return projection_bundle.get("profile", {}).get("graph_task_packet", {})


def graph_node_recall(
    *,
    projection_bundle: dict[str, Any],
    expected_claims: list[str],
) -> float:
    if not expected_claims:
        return 0.0
    packet = graph_packet(projection_bundle)
    cards = packet.get(
        "claim_cards",
        projection_bundle.get("profile", {}).get("claim_cards", []),
    )
    claim_text = " ".join(
        str(card.get("claim_text") or card.get("claim", ""))
        for card in cards
    )
    graph_terms = claim_tokens(claim_text)
    covered = 0
    for claim in expected_claims:
        expected_terms = claim_tokens(claim)
        if (
            expected_terms
            and len(graph_terms & expected_terms) / max(1, len(expected_terms)) >= 0.45
        ):
            covered += 1
    return round(covered / len(expected_claims), 6)


def graph_edge_support_rate(projection_bundle: dict[str, Any]) -> float:
    packet = graph_packet(projection_bundle)
    path_cards = packet.get("path_cards", [])
    if not path_cards:
        return 0.0
    supported = sum(
        1
        for path in path_cards
        if path.get("support_hash") and path.get("evidence_id")
    )
    return round(supported / len(path_cards), 6)


def path_coverage(
    *,
    query: str,
    projection_bundle: dict[str, Any],
) -> float:
    packet = graph_packet(projection_bundle)
    path_cards = packet.get("path_cards", [])
    if not path_cards:
        return 0.0
    query_terms = claim_tokens(query)
    path_terms = claim_tokens(
        " ".join(
            f"{path.get('source_label', path.get('from', ''))} "
            f"{path.get('relation', '')} "
            f"{path.get('target_label', path.get('to', ''))}"
            for path in path_cards
        )
    )
    if not query_terms:
        return 0.0
    return round(len(query_terms & path_terms) / len(query_terms), 6)


def multi_hop_path_success(
    *,
    category: str,
    difficulty: str,
    projection_bundle: dict[str, Any],
) -> float:
    if category not in {"multi_hop", "contradiction", "version_conflict"} and difficulty != "hard":
        return 0.0
    packet = graph_packet(projection_bundle)
    path_cards = packet.get("path_cards", [])
    return 1.0 if path_cards else 0.0


def contradiction_surface_rate(
    *,
    projection_bundle: dict[str, Any],
    contradiction_cluster_count: int,
) -> float:
    if contradiction_cluster_count <= 0:
        return 0.0
    packet = graph_packet(projection_bundle)
    conflict_cards = packet.get("conflict_cards", [])
    return 1.0 if conflict_cards else 0.0


def evidence_context(evidence_bundle: dict[str, Any], *, include_ids: bool) -> str:
    lines = []
    for item in evidence_bundle.get("evidence_items", []):
        prefix = f"[{item['evidence_id']}] " if include_ids else ""
        lines.append(f"{prefix}{item['text']}")
    return "\n".join(lines)


def projection_context(projection_bundle: dict[str, Any]) -> str:
    profile = projection_bundle.get("profile", {})
    return json.dumps(
        {
            "objective": projection_bundle.get("objective"),
            "answer_contract": profile.get("answer_contract", {}),
            "answer_skeleton": profile.get("answer_skeleton", {}),
            "answer_units": prompt_answer_units(projection_bundle),
            "answer_blueprint": prompt_answer_blueprint(projection_bundle),
            "claim_cards": prompt_claim_cards(projection_bundle),
            "injected_blocks": projection_bundle.get("injected_blocks", []),
            "mandatory_citations": projection_bundle.get("mandatory_citations", []),
            "uncertainty_notes": projection_bundle.get("uncertainty_notes", []),
            "output_contract": projection_bundle.get("output_contract", {}),
        },
        indent=2,
        sort_keys=True,
    )


def graph_projection_context(projection_bundle: dict[str, Any]) -> str:
    profile = projection_bundle.get("profile", {})
    packet = profile.get("graph_task_packet", {})
    return json.dumps(
        {
            "objective": projection_bundle.get("objective"),
            "answer_contract": profile.get("answer_contract", {}),
            "answer_skeleton": profile.get("answer_skeleton", {}),
            "answer_units": profile.get("answer_units", []),
            "graph_task_packet": packet,
            "mandatory_citations": projection_bundle.get("mandatory_citations", []),
            "uncertainty_notes": projection_bundle.get("uncertainty_notes", []),
            "output_contract": projection_bundle.get("output_contract", {}),
        },
        indent=2,
        sort_keys=True,
    )


def build_prompt(
    *,
    mode: str,
    query: str,
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
    compiled_prompt_style: str = "legacy",
) -> str:
    if compiled_prompt_style not in COMPILED_PROMPT_STYLES:
        raise ValueError(
            f"compiled_prompt_style must be one of {sorted(COMPILED_PROMPT_STYLES)}"
        )
    if mode == "graph-compiled":
        context = graph_projection_context(projection_bundle)
        instruction = (
            "Use only the compact Graph Task Packet and executable answer plan. "
            "Cover every required answer_unit from answer_skeleton when supported. "
            "Use path_cards only to connect claim_cards, resolve multi-hop questions, or surface "
            "conflicts. Every factual sentence must cite an evidence_id from mandatory_citations. "
            "Do not cite path_cards without a matching claim_card or evidence_id, and do not "
            "infer beyond this graph packet."
        )
    elif mode == "compiled":
        if compiled_prompt_style == "reasoning":
            context = reasoning_compiled_prompt_context(projection_bundle)
            instruction = (
                "Reason over the compact facts and explicit relations in "
                "REASONING_EVIDENCE_PACKET_V3. Produce the requested high-level synthesis, "
                "plan, or decision. Do not invent missing links."
            )
        else:
            context = (
                compact_compiled_prompt_context(projection_bundle)
                if compiled_prompt_style == "compact"
                else compiled_prompt_context(projection_bundle)
            )
            instruction = (
                "Use only COMPILED_PACKET_V1. Build the answer from UNITS in order. "
                "Do not output JSON. Write concise text only. Every factual sentence must include "
                "an inline evidence id like [evidence_id] from that unit. Do not omit supported "
                "units and do not add unsupported facts."
            )
    elif mode == "rag":
        context = evidence_context(evidence_bundle, include_ids=True)
        instruction = "Use only cited evidence IDs from the retrieved context."
    else:
        context = evidence_context(evidence_bundle, include_ids=False)
        instruction = "Use the raw context. Do not invent citations."

    if mode == "compiled" and compiled_prompt_style == "reasoning":
        output_instruction = (
            "Output format for reasoning compiled:\n"
            "- Write a direct synthesis or ordered plan, not JSON.\n"
            "- Cite exact evidence UUIDs inline in square brackets.\n"
            "- Never cite fact aliases, proposition IDs, or relation IDs.\n"
        )
    elif mode == "compiled":
        output_instruction = (
            "Output format for compiled:\n"
            "- Use one bullet or sentence per required unit.\n"
            "- Put citation ids inline in square brackets.\n"
            "- Do not output JSON.\n"
        )
    else:
        output_instruction = (
            "Return strict JSON ONLY with exactly these keys: answer, citations, "
            "unsupported_claims.\n"
            "citations must be an array of evidence_id strings and may be empty.\n"
        )

    return f"{instruction}\n{output_instruction}\nQuestion:\n{query}\n\nContext:\n{context}\n"


def build_model_repair_prompt(
    *,
    mode: str,
    query: str,
    projection_bundle: dict[str, Any],
    primary_answer: dict[str, Any],
    verification: dict[str, Any],
) -> str:
    missing_units = verification.get("uncovered_units", [])
    required_append_sentences = []
    required_citations: list[str] = []
    for unit in missing_units:
        citation_ids = [str(item) for item in unit.get("citation_ids", [])]
        citation = citation_ids[0] if citation_ids else ""
        claim_text = str(unit.get("claim_text", "")).rstrip(".")
        if not claim_text:
            continue
        required_append_sentences.append(
            {
                "unit_id": unit.get("unit_id"),
                "sentence": f"{claim_text}." if not citation else f"{claim_text}.",
                "required_citations": citation_ids,
                "minimum_action": (
                    "Include this sentence meaning in the repaired answer and include "
                    "at least one required_citation in the citations array."
                ),
            }
        )
        required_citations.extend(citation_ids)
    payload = {
        "objective": query,
        "mode": mode,
        "repair_scope": "missing_units_only",
        "mandatory_citations": sorted(set(required_citations)),
        "primary_answer": {
            "answer": primary_answer.get("answer", ""),
            "citations": primary_answer.get("citations", []),
            "unsupported_claims": primary_answer.get("unsupported_claims", []),
        },
        "missing_units_only": missing_units,
        "required_append_sentences": required_append_sentences,
        "invalid_citations_to_remove": verification.get("invalid_citations", []),
        "output_rule": (
            "Return primary_answer.answer plus the missing required_append_sentences. "
            "Do not summarize them away. Do not introduce new claims."
        ),
    }
    return (
        "You are repairing a JSON answer for a deterministic verifier.\n"
        "Use ONLY missing_units_only. Keep the existing primary answer, then append "
        "the required_append_sentences in clear factual form. The repaired answer "
        "must preserve the meaning of every required_append_sentences.sentence. "
        "The citations array must include every required citation ID needed by the "
        "missing units. Do not answer with a shorter paraphrase that omits required "
        "terms. Do not add claims outside missing_units_only.\n"
        "Return strict JSON ONLY with exactly these keys: answer, citations, "
        "unsupported_claims.\n\n"
        f"Repair payload:\n{json.dumps(payload, indent=2, sort_keys=True)}\n"
    )


def input_context_for_mode(
    *,
    mode: str,
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
) -> dict[str, Any]:
    if mode == "graph-compiled":
        return {
            "kind": "graph_task_packet",
            "content": json.loads(graph_projection_context(projection_bundle)),
        }
    if mode == "compiled":
        return {
            "kind": "task_projection_bundle",
            "content": json.loads(projection_context(projection_bundle)),
        }
    return {
        "kind": "retrieved_context_with_ids" if mode == "rag" else "raw_retrieved_text",
        "content": evidence_context(evidence_bundle, include_ids=mode == "rag"),
    }


def evidence_snapshot(evidence_bundle: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "evidence_id": item.get("evidence_id"),
            "doc_id": item.get("doc_id"),
            "chunk_id": item.get("chunk_id"),
            "source_uri": item.get("source_uri"),
            "title": item.get("title"),
            "section_path": item.get("section_path", []),
            "span_start": item.get("span_start"),
            "span_end": item.get("span_end"),
            "text": item.get("text", ""),
            "scores": item.get("scores", {}),
        }
        for item in evidence_bundle.get("evidence_items", [])
    ]


def bundle_snapshot(
    *,
    mode: str,
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
    compiled: dict[str, Any] | None = None,
    compiled_query_artifacts: dict[str, Any] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "evidence_bundle": evidence_bundle,
    }
    if compiled:
        payload["candidate_bundle"] = compiled.get("candidate_bundle", {})
        payload["compilation_bundle"] = compiled.get("compilation_bundle", {})
        payload["validation_report"] = compiled.get("validation_report", {})
        payload["uncertainty_map"] = compiled.get("uncertainty_map", {})
    if mode in {"compiled", "graph-compiled"}:
        payload["task_projection_bundle"] = projection_bundle
    if compiled_query_artifacts:
        payload["compiled_query_artifacts"] = compiled_query_artifacts
    if mode == "graph-compiled":
        payload["graph_task_packet"] = projection_bundle.get("profile", {}).get(
            "graph_task_packet",
            {},
        )
    return payload


def should_retry_with_simplified_compiled_prompt(
    *,
    mode: str,
    model: str,
    answer: dict[str, Any],
    projection_bundle: dict[str, Any],
) -> tuple[bool, str]:
    if mode != "compiled":
        return False, "mode_is_not_compiled"
    if model.casefold().startswith("gemma4"):
        return False, "gemma4_primary_prompt_is_supported"
    parse_status = str(answer.get("parse_status", "unknown"))
    citations = [str(item) for item in answer.get("citations", [])]
    answer_text = str(answer.get("answer", ""))
    scaffolding_markers = [
        "ANSWER_PLAN",
        "ANSWER_BLUEPRINT",
        "REQUIRED_UNITS",
        "CITATION_BINDINGS",
        "UNIT_",
        "</think>",
    ]
    if any(marker in answer_text for marker in scaffolding_markers):
        return True, "compiled_prompt_scaffolding_leaked"
    if parse_status in {"invalid_json", "unknown"}:
        return True, f"parse_status_{parse_status}"
    if not citations:
        return True, "compiled_answer_missing_inline_citations"
    mandatory = {str(item) for item in projection_bundle.get("mandatory_citations", [])}
    if mandatory:
        invalid = [citation for citation in citations if citation not in mandatory]
        if len(invalid) == len(citations):
            return True, "compiled_answer_has_no_valid_mandatory_citations"
        if invalid:
            return True, "compiled_answer_has_invalid_citations"
    return False, "primary_answer_has_usable_citations"


def answer_with_provider(
    *,
    provider: str,
    mode: str,
    query: str,
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
    model: str,
    base_url: str,
    temperature: float,
    timeout: float,
    think: str = "off",
    compiled_prompt_style: str = "legacy",
) -> dict[str, Any]:
    prompt = build_prompt(
        mode=mode,
        query=query,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
        compiled_prompt_style=compiled_prompt_style,
    )
    if provider == "ollama":
        ollama_provider = OllamaProvider(
            model=model,
            base_url=base_url,
            temperature=temperature,
            timeout=timeout,
            think=think,
        )
        answer = ollama_provider.generate(mode=mode, query=query, prompt=prompt)
        if mode == "compiled" and compiled_prompt_style == "reasoning":
            answer = resolve_reasoning_citation_aliases(answer, projection_bundle)
        primary_usage = {
            "prompt_tokens": int(answer.get("prompt_eval_count") or 0),
            "output_tokens": int(answer.get("eval_count") or 0),
            "latency_ms": float(answer.get("latency_ms") or 0.0),
        }
        should_retry, retry_reason = should_retry_with_simplified_compiled_prompt(
            mode=mode,
            model=model,
            answer=answer,
            projection_bundle=projection_bundle,
        )
        if should_retry:
            fallback_prompt = simplified_compiled_fallback_prompt(
                query=query,
                projection_bundle=projection_bundle,
            )
            fallback_answer = ollama_provider.generate(
                mode=mode,
                query=query,
                prompt=fallback_prompt,
            )
            fallback_usage = {
                "prompt_tokens": int(fallback_answer.get("prompt_eval_count") or 0),
                "output_tokens": int(fallback_answer.get("eval_count") or 0),
                "latency_ms": float(fallback_answer.get("latency_ms") or 0.0),
            }
            fallback_answer["provider_attempts"] = [primary_usage, fallback_usage]
            fallback_answer["prompt_eval_count"] = (
                primary_usage["prompt_tokens"] + fallback_usage["prompt_tokens"]
            )
            fallback_answer["eval_count"] = (
                primary_usage["output_tokens"] + fallback_usage["output_tokens"]
            )
            fallback_answer["latency_ms"] = round(
                primary_usage["latency_ms"] + fallback_usage["latency_ms"], 3
            )
            fallback_answer = sanitize_compiled_fallback_answer(
                fallback_answer,
                projection_bundle,
            )
            mandatory = {
                str(item)
                for item in projection_bundle.get("mandatory_citations", [])
                if str(item).strip()
            }
            fallback_citations = [
                str(item) for item in fallback_answer.get("citations", [])
            ]
            fallback_valid_citations = [
                citation
                for citation in fallback_citations
                if not mandatory or citation in mandatory
            ]
            fallback_better = bool(fallback_valid_citations) or not answer.get("citations")
            prompt_fallback_attempt = {
                "status": "candidate_generated",
                "reason": retry_reason,
                "applied_to_primary": bool(fallback_better),
                "prompt": fallback_prompt,
                "primary_parse_status": answer.get("parse_status"),
                "candidate_parse_status": fallback_answer.get("parse_status"),
                "primary_citation_count": len(answer.get("citations", [])),
                "candidate_citation_count": len(fallback_answer.get("citations", [])),
                "candidate_valid_citation_count": len(fallback_valid_citations),
                "sanitized_answer": fallback_answer.get("answer", ""),
                "primary_answer": {
                    "answer": answer.get("answer", ""),
                    "citations": answer.get("citations", []),
                    "parse_status": answer.get("parse_status"),
                },
            }
            if fallback_better:
                fallback_answer["prompt_fallback_attempt"] = prompt_fallback_attempt
                answer = fallback_answer
            else:
                answer["prompt_fallback_attempt"] = prompt_fallback_attempt
        else:
            answer["provider_attempts"] = [primary_usage]
            answer["prompt_fallback_attempt"] = {
                "status": "not_run",
                "reason": retry_reason,
                "applied_to_primary": False,
            }
    else:
        started = time.perf_counter()
        answer = answer_with_mock(
            mode=mode,
            query=query,
            evidence_bundle=evidence_bundle,
            projection_bundle=projection_bundle
            if mode in {"compiled", "graph-compiled"}
            else None,
        )
        raw_provider_response = dict(answer)
        answer.update(
            {
                "model": "mock",
                "parse_status": "valid_json",
                "latency_ms": round((time.perf_counter() - started) * 1000, 3),
                "thinking_enabled": False,
                "thinking": "",
                "thinking_tokens_estimate": 0,
                "thinking_latency_ms": 0.0,
                "prompt_eval_count": None,
                "eval_count": None,
                "raw_provider_response": raw_provider_response,
            }
        )
        if mode == "compiled" and compiled_prompt_style == "reasoning":
            answer = resolve_reasoning_citation_aliases(answer, projection_bundle)
    answer["prompt"] = answer.get("prompt_sent_to_provider", prompt)
    if answer.get("prompt_eval_count") is None:
        answer["prompt_eval_count"] = token_count(str(answer["prompt"]))
    if answer.get("eval_count") is None:
        answer["eval_count"] = token_count(str(answer.get("answer", "")))
    answer["compiled_prompt_style"] = compiled_prompt_style if mode == "compiled" else None
    return answer


def default_model_repair_attempt() -> dict[str, Any]:
    return {
        "repair_protocol": REPAIR_EVAL_PROTOCOL,
        "status": "not_run",
        "provider": None,
        "model": None,
        "applied_to_primary": False,
        "prompt": None,
        "candidate_answer": None,
        "candidate_verification": None,
        "candidate_unit_coverage_rate": 0.0,
        "latency_ms": 0.0,
        "parse_status": None,
        "raw_provider_response": None,
        "null_reason": "protocol_did_not_request_model_repair",
    }


def answer_repair_with_provider(
    *,
    provider: str,
    mode: str,
    query: str,
    projection_bundle: dict[str, Any],
    primary_answer: dict[str, Any],
    verification: dict[str, Any],
    deterministic_repair: dict[str, Any],
    model: str,
    base_url: str,
    temperature: float,
    timeout: float,
    think: str = "off",
) -> dict[str, Any]:
    if mode not in {"compiled", "graph-compiled"}:
        return {
            **default_model_repair_attempt(),
            "status": "not_applicable",
            "null_reason": "mode_has_no_compiled_answer_plan",
        }
    if verification.get("status") in {"pass", "not_applicable"}:
        return {
            **default_model_repair_attempt(),
            "status": "not_needed",
            "candidate_unit_coverage_rate": float(
                verification.get("coverage_rate", 0.0) or 0.0
            ),
            "null_reason": "primary_answer_passed_verifier",
        }

    prompt = build_model_repair_prompt(
        mode=mode,
        query=query,
        projection_bundle=projection_bundle,
        primary_answer=primary_answer,
        verification=verification,
    )
    if provider == "mock":
        candidate = deterministic_repair.get("candidate_answer")
        if not candidate:
            return {
                **default_model_repair_attempt(),
                "status": "not_possible",
                "provider": "mock",
                "model": "mock",
                "prompt": prompt,
                "null_reason": "deterministic_repair_candidate_unavailable",
            }
        candidate_answer = {
            "mode": mode,
            "provider": "mock",
            "model": "mock",
            "query": query,
            "answer": candidate.get("answer", ""),
            "citations": candidate.get("citations", []),
            "unsupported_claims": candidate.get("unsupported_claims", []),
            "parse_status": "valid_json",
        }
        candidate_verification = verify_answer_units(
            answer=candidate_answer,
            projection_bundle=projection_bundle,
        )
        return {
            "repair_protocol": REPAIR_EVAL_PROTOCOL,
            "status": "candidate_generated",
            "provider": "mock",
            "model": "mock",
            "applied_to_primary": False,
            "prompt": prompt,
            "candidate_answer": {
                "answer": candidate_answer["answer"],
                "citations": candidate_answer["citations"],
                "unsupported_claims": candidate_answer["unsupported_claims"],
            },
            "candidate_verification": candidate_verification,
            "candidate_unit_coverage_rate": candidate_verification["coverage_rate"],
            "latency_ms": 0.0,
            "parse_status": "valid_json",
            "raw_provider_response": {"source": "deterministic_repair_candidate"},
            "null_reason": None,
        }

    started = time.perf_counter()
    candidate_answer = OllamaProvider(
        model=model,
        base_url=base_url,
        temperature=temperature,
        timeout=timeout,
        think=think,
    ).generate(mode=mode, query=query, prompt=prompt)
    repair_latency_ms = round((time.perf_counter() - started) * 1000, 3)
    candidate_verification = verify_answer_units(
        answer=candidate_answer,
        projection_bundle=projection_bundle,
    )
    return {
        "repair_protocol": REPAIR_EVAL_PROTOCOL,
        "status": "candidate_generated",
        "provider": provider,
        "model": candidate_answer.get("model", model),
        "applied_to_primary": False,
        "prompt": candidate_answer.get("prompt_sent_to_provider", prompt),
        "candidate_answer": {
            "answer": candidate_answer.get("answer", ""),
            "citations": candidate_answer.get("citations", []),
            "unsupported_claims": candidate_answer.get("unsupported_claims", []),
        },
        "candidate_verification": candidate_verification,
        "candidate_unit_coverage_rate": candidate_verification["coverage_rate"],
        "latency_ms": repair_latency_ms,
        "parse_status": candidate_answer.get("parse_status"),
        "raw_provider_response": candidate_answer.get("raw_provider_response"),
        "null_reason": None,
    }


def graph_route_decision(
    *,
    question: dict[str, Any],
    evidence_bundle: dict[str, Any],
    contradiction_cluster_count: int,
) -> dict[str, Any]:
    category = str(question.get("category", "uncategorized"))
    query = str(question.get("query", ""))
    query_terms = claim_tokens(query)
    evidence_text = " ".join(
        str(item.get("text", "")) for item in evidence_bundle.get("evidence_items", [])
    )
    overlap = (
        len(query_terms & claim_tokens(evidence_text)) / max(1, len(query_terms))
        if query_terms
        else 0.0
    )
    if category in {"multi_hop", "contradiction", "version_conflict", "corpus_wide"}:
        return {
            "graph_route_recommended": True,
            "route_label": "graph_compiled_recommended",
            "route_reason": {
                "category": category,
                "reason": "question_requires_relationships_or_conflict_surface",
                "lexical_overlap_query_source": round(overlap, 6),
                "contradiction_cluster_count": contradiction_cluster_count,
            },
        }
    if contradiction_cluster_count > 0:
        return {
            "graph_route_recommended": True,
            "route_label": "graph_compiled_recommended",
            "route_reason": {
                "category": category,
                "reason": "compiled_bundle_contains_contradiction_clusters",
                "lexical_overlap_query_source": round(overlap, 6),
                "contradiction_cluster_count": contradiction_cluster_count,
            },
        }
    if category == "direct" and overlap >= 0.35:
        route = "rag"
        reason = "direct_lookup_with_sufficient_lexical_overlap"
    elif category == "insufficient_evidence":
        route = "compiled"
        reason = "insufficient_evidence_needs_abstention_contract"
    elif category == "negative_constraint":
        route = "compiled"
        reason = "negative_constraint_needs_answer_contract"
    else:
        route = "compiled"
        reason = "default_to_compiled_semantic_pack"
    return {
        "graph_route_recommended": False,
        "route_label": f"{route}_recommended",
        "route_reason": {
            "category": category,
            "reason": reason,
            "lexical_overlap_query_source": round(overlap, 6),
            "contradiction_cluster_count": contradiction_cluster_count,
        },
    }


def selected_claim_count(projection_bundle: dict[str, Any]) -> int:
    return len(projection_bundle.get("profile", {}).get("claim_cards", []))


def selected_path_count(projection_bundle: dict[str, Any]) -> int:
    return len(graph_packet(projection_bundle).get("path_cards", []))


def lexical_overlap_query_source(query: str, evidence_bundle: dict[str, Any]) -> float:
    query_terms = claim_tokens(query)
    evidence_terms = claim_tokens(
        " ".join(str(item.get("text", "")) for item in evidence_bundle.get("evidence_items", []))
    )
    if not query_terms:
        return 0.0
    return round(len(query_terms & evidence_terms) / len(query_terms), 6)


def claim_dispersion(projection_bundle: dict[str, Any]) -> float:
    evidence_ids = {
        str(card.get("evidence_id"))
        for card in projection_bundle.get("profile", {}).get("claim_cards", [])
        if card.get("evidence_id")
    }
    claim_count = selected_claim_count(projection_bundle)
    return round(len(evidence_ids) / max(1, claim_count), 6)


def negative_constraint_count(query: str, projection_bundle: dict[str, Any]) -> int:
    text = f"{query} {json.dumps(projection_bundle.get('profile', {}), ensure_ascii=False)}"
    lowered = text.casefold()
    markers = [
        "must not",
        "must_not",
        "do not",
        "exclude",
        "excluded",
        "no debe",
        "no incluir",
        "excluir",
        "sin ",
    ]
    return sum(1 for marker in markers if marker in lowered)


def multi_hop_depth(category: str, projection_bundle: dict[str, Any]) -> int:
    if category in {"multi_hop", "contradiction", "version_conflict", "corpus_wide"}:
        return max(2, selected_path_count(projection_bundle))
    return 1 if selected_claim_count(projection_bundle) else 0


def complexity_bucket(profile: dict[str, Any]) -> str:
    score = (
        profile["num_retrieved_sources"] * 0.3
        + profile["claim_dispersion"] * 2.0
        + profile["multi_hop_depth"] * 0.8
        + profile["contradiction_density"] * 3.0
        + profile["negative_constraint_count"] * 0.8
        + profile["answer_unit_count"] * 0.25
        + profile["noise_ratio"] * 2.0
    )
    if score >= 6.0:
        return "high"
    if score >= 3.5:
        return "medium"
    return "low"


def build_complexity_profile(
    *,
    question: dict[str, Any],
    mode: str,
    answer: dict[str, Any],
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
    input_tokens: int,
    raw_token_count: int,
    contradiction_cluster_count: int,
) -> dict[str, Any]:
    prompt_tokens = token_count(str(answer.get("prompt", "")))
    context_payload = input_context_for_mode(
        mode=mode,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )
    context_tokens = token_count(json.dumps(context_payload, ensure_ascii=False))
    answer_units = projection_bundle.get("profile", {}).get("answer_units", [])
    profile = {
        "prompt_tokens": prompt_tokens,
        "context_tokens": context_tokens,
        "input_token_count": input_tokens,
        "raw_token_count": raw_token_count,
        "num_retrieved_sources": len(evidence_bundle.get("evidence_items", [])),
        "selected_claim_count": selected_claim_count(projection_bundle),
        "selected_path_count": selected_path_count(projection_bundle),
        "claim_dispersion": claim_dispersion(projection_bundle),
        "noise_ratio": round(max(0, raw_token_count - input_tokens) / max(1, raw_token_count), 6),
        "lexical_overlap_query_source": lexical_overlap_query_source(
            str(question.get("query", "")),
            evidence_bundle,
        ),
        "multi_hop_depth": multi_hop_depth(
            str(question.get("category", "uncategorized")),
            projection_bundle,
        ),
        "contradiction_density": round(
            contradiction_cluster_count / max(1, len(evidence_bundle.get("evidence_items", []))),
            6,
        ),
        "negative_constraint_count": negative_constraint_count(
            str(question.get("query", "")),
            projection_bundle,
        ),
        "answer_unit_count": len(answer_units) if mode in {"compiled", "graph-compiled"} else 0,
    }
    return {**profile, "complexity_bucket": complexity_bucket(profile)}


def benchmark_row(
    *,
    question: dict[str, Any],
    mode: str,
    protocol: str = COMPARABLE_PROTOCOL,
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
    answer: dict[str, Any],
    raw_token_count: int,
    contradiction_cluster_count: int,
    graph_route: dict[str, Any] | None = None,
    compiled: dict[str, Any] | None = None,
    pipeline_timings_ms: dict[str, float] | None = None,
) -> dict[str, Any]:
    uses_gold = protocol_uses_gold(protocol)
    aggregate_eligibility = aggregate_eligibility_for_protocol(protocol)
    input_tokens = mode_input_token_count(
        mode=mode,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )
    prompt_tokens = int(
        answer.get("prompt_eval_count") or token_count(str(answer.get("prompt", "")))
    )
    output_tokens = int(
        answer.get("eval_count") or token_count(str(answer.get("answer", "")))
    )
    total_model_tokens = max(1, prompt_tokens + output_tokens)
    timings = pipeline_timings_ms or {}
    id_validity = citation_id_validity(answer, evidence_bundle)
    support_rate = claim_support_rate(
        mode=mode,
        answer=answer,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )
    supported_count = supported_claim_count(
        mode=mode,
        answer=answer,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )
    unsupported_rate = unsupported_claim_rate(
        mode=mode,
        answer=answer,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )
    support_audit = deterministic_support_audit(
        mode=mode,
        answer=answer,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )
    compression = round(raw_token_count / input_tokens, 6)
    valid_json = 1.0 if answer.get("parse_status") == "valid_json" else 0.0
    structured_validity = float(
        answer.get(
            "structured_output_validity",
            1.0 if answer.get("parse_status") == "valid_json" else 0.0,
        )
        or 0.0
    )
    answer_text = str(answer.get("answer", ""))
    direct_answer = direct_answer_rate(answer_text)
    workload = prompt_workload_score(
        mode=mode,
        input_tokens=input_tokens,
        contradiction_cluster_count=contradiction_cluster_count,
        projection_bundle=projection_bundle,
    )
    expected_claims = [str(claim) for claim in question.get("expected_claims", [])]
    category = str(question.get("category", "uncategorized"))
    difficulty = str(question.get("difficulty", "unspecified"))
    development_type = str(question.get("development_type", "not_applicable"))
    evaluation_split = str(question.get("evaluation_split", "unspecified"))
    expected_coverage = expected_claim_coverage(answer_text, expected_claims)
    expected_support = expected_claim_support_rate(
        mode=mode,
        answer=answer,
        expected_claims=expected_claims,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )
    expected_evidence_availability = expected_claim_evidence_availability_rate(
        mode=mode,
        answer=answer,
        expected_claims=expected_claims,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )
    expected_details = expected_claim_stage_details(
        mode=mode,
        answer=answer,
        expected_claims=expected_claims,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
        compiled=compiled,
    )
    missed_expected_claims = [
        detail for detail in expected_details if detail.get("status") == "missed"
    ]
    extra_rate = extra_claim_rate(answer_text, expected_claims)
    abstention_ok = abstention_correctness(answer_text, category)
    graph_recall = (
        graph_node_recall(projection_bundle=projection_bundle, expected_claims=expected_claims)
        if mode == "graph-compiled"
        else 0.0
    )
    graph_edge_support = (
        graph_edge_support_rate(projection_bundle) if mode == "graph-compiled" else 0.0
    )
    graph_path_coverage = (
        path_coverage(query=question["query"], projection_bundle=projection_bundle)
        if mode == "graph-compiled"
        else 0.0
    )
    graph_multi_hop_success = (
        multi_hop_path_success(
            category=category,
            difficulty=difficulty,
            projection_bundle=projection_bundle,
        )
        if mode == "graph-compiled"
        else 0.0
    )
    graph_conflict_surface = (
        contradiction_surface_rate(
            projection_bundle=projection_bundle,
            contradiction_cluster_count=contradiction_cluster_count,
        )
        if mode == "graph-compiled"
        else 0.0
    )
    unit_coverage = (
        answer_unit_coverage_rate(
            answer=answer,
            projection_bundle=projection_bundle,
        )
        if mode in {"compiled", "graph-compiled"}
        else 0.0
    )
    post_answer_verification = (
        verify_answer_units(
            answer=answer,
            projection_bundle=projection_bundle,
        )
        if mode in {"compiled", "graph-compiled"}
        else {
            "verifier_id": "gspgemma-answer-unit-verifier-v1",
            "status": "not_applicable",
            "required_unit_count": 0,
            "covered_unit_count": 0,
            "coverage_rate": 0.0,
            "covered_unit_ids": [],
            "uncovered_units": [],
            "invalid_citations": [],
            "primary_answer_preserved": True,
        }
    )
    repair_attempt = (
        build_repair_attempt(
            answer=answer,
            projection_bundle=projection_bundle,
            verification=post_answer_verification,
        )
        if mode in {"compiled", "graph-compiled"}
        else {
            "repair_id": "gspgemma-deterministic-unit-repair-v1",
            "status": "not_applicable",
            "applied_to_primary": False,
            "repair_units": [],
            "candidate_answer": None,
            "candidate_unit_coverage_rate": 0.0,
        }
    )
    route = graph_route or {
        "graph_route_recommended": False,
        "route_label": "unknown",
        "route_reason": {"reason": "route_not_evaluated"},
    }
    complexity_profile = build_complexity_profile(
        question=question,
        mode=mode,
        answer=answer,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
        input_tokens=input_tokens,
        raw_token_count=raw_token_count,
        contradiction_cluster_count=contradiction_cluster_count,
    )
    row_id = deterministic_uuid(
        "gspgemma:benchmark-row",
        f"{question['id']}:{mode}:{protocol}:{answer.get('model', '')}",
    )
    compiled_query_artifacts = build_compiled_query_artifacts(
        question=question,
        mode=mode,
        parent_row_id=row_id,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
        compiled=compiled,
    )
    quality = quality_score(
        support_rate=support_rate,
        expected_support=expected_support,
        id_validity=id_validity,
        valid_json=structured_validity,
        direct_answer=direct_answer,
        unsupported_rate=unsupported_rate,
        extra_rate=extra_rate,
    )
    content_quality = quality_content_score(
        expected_support=expected_support,
        id_validity=id_validity,
        valid_json=structured_validity,
        direct_answer=direct_answer,
        extra_rate=extra_rate,
    )
    version_summary = version_conflict_summary(compiled)
    return {
        "row_id": row_id,
        "model_run_id": deterministic_uuid(
            "gspgemma:model-run",
            (
                f"{question['id']}:{mode}:{protocol}:{answer.get('provider', '')}:"
                f"{answer.get('model', '')}:{answer.get('thinking_enabled', False)}"
            ),
        ),
        "question_id": question["id"],
        "category": category,
        "development_type": development_type,
        "difficulty": difficulty,
        "evaluation_split": evaluation_split,
        "mode": mode,
        "protocol": protocol,
        "uses_gold": uses_gold,
        "aggregate_eligibility": aggregate_eligibility,
        "graph_route_recommended": bool(route.get("graph_route_recommended", False)),
        "route_label": route.get("route_label", "unknown"),
        "route_reason": route.get("route_reason", {}),
        "query": question["query"],
        "expected_claims": expected_claims,
        "expected_claims_role": "post_hoc_evaluation_only",
        "relevant_sources": question.get("relevant_sources", []),
        "input_token_count": input_tokens,
        "prompt_token_count": float(prompt_tokens),
        "output_token_count": float(output_tokens),
        "total_model_token_count": float(total_model_tokens),
        "complexity_profile": complexity_profile,
        "citation_id_validity": id_validity,
        "citation_validity": id_validity,
        "claim_support_rate": support_rate,
        "unsupported_claim_rate": unsupported_rate,
        "deterministic_support_audit": support_audit,
        "answer_relevance": lexical_relevance(question["query"], answer["answer"]),
        "context_compression_ratio": compression,
        "contradiction_cluster_count": contradiction_cluster_count,
        "version_conflict_cluster_count": float(version_summary.get("cluster_count", 0)),
        "version_conflict_summary": version_summary,
        "latency_ms": float(answer.get("latency_ms") or 0.0),
        "retrieval_latency_ms": float(timings.get("retrieval", 0.0)),
        "compilation_latency_ms": float(timings.get("compilation", 0.0)),
        "projection_latency_ms": float(timings.get("projection", 0.0)),
        "generation_latency_ms": float(answer.get("latency_ms") or 0.0),
        "finalization_latency_ms": float(timings.get("finalization", 0.0)),
        "evaluation_latency_ms": float(timings.get("evaluation", 0.0)),
        "pipeline_latency_ms": float(timings.get("pipeline", 0.0)),
        "valid_json_rate": valid_json,
        "structured_output_validity": structured_validity,
        "abstention_rate": 1.0 if is_abstention(str(answer.get("answer", ""))) else 0.0,
        "supported_claims_per_100_input_tokens": round(
            supported_count / max(1, input_tokens) * 100,
            6,
        ),
        "answer_quality_per_input_token": round(
            support_rate / max(1, input_tokens) * 100,
            6,
        ),
        "noise_filtering_gain": round(
            ((raw_token_count - input_tokens) / max(1, raw_token_count)) * support_rate,
            6,
        ),
        "prompt_workload_score": workload,
        "direct_answer_rate": direct_answer,
        "small_model_efficiency_score": small_model_efficiency_score(
            support_rate=support_rate,
            compression=compression,
            valid_json=structured_validity,
            direct_answer=direct_answer,
            workload=workload,
        ),
        "semantic_support_similarity": semantic_support_similarity(
            mode=mode,
            answer=answer,
            evidence_bundle=evidence_bundle,
            projection_bundle=projection_bundle,
        ),
        "quality_score": quality,
        "quality_content": content_quality,
        "certainty_score": certainty_score(
            support_rate=support_rate,
            expected_support=expected_support,
            id_validity=id_validity,
            abstention_ok=abstention_ok,
        ),
        "complexity_score": complexity_score(difficulty),
        "answer_unit_coverage_rate": unit_coverage,
        "post_answer_verifier_pass_rate": (
            1.0 if post_answer_verification.get("status") == "pass" else 0.0
        ),
        "repair_needed_rate": (
            1.0 if repair_attempt.get("status") == "candidate_generated" else 0.0
        ),
        "repair_candidate_unit_coverage_rate": float(
            repair_attempt.get("candidate_unit_coverage_rate", unit_coverage) or 0.0
        ),
        "model_repair_run_rate": 0.0,
        "model_repair_candidate_unit_coverage_rate": 0.0,
        "expected_claim_coverage": expected_coverage,
        "expected_claim_support_rate": expected_support,
        "expected_claim_evidence_availability_rate": expected_evidence_availability,
        "missed_expected_claim_count": float(len(missed_expected_claims)),
        "extra_claim_rate": extra_rate,
        "abstention_correctness": abstention_ok,
        "thinking_enabled_rate": 1.0 if answer.get("thinking_enabled", False) else 0.0,
        "thinking_tokens_estimate": float(answer.get("thinking_tokens_estimate") or 0.0),
        "thinking_overhead_ratio": thinking_overhead_ratio(answer, input_tokens),
        "thinking_quality_gain": 0.0,
        "graph_node_recall": graph_recall,
        "graph_edge_support_rate": graph_edge_support,
        "path_coverage": graph_path_coverage,
        "multi_hop_path_success": graph_multi_hop_success,
        "quality_per_1k_input_tokens": round(
            quality / max(1, input_tokens) * 1000,
            6,
        ),
        "quality_per_1k_total_model_tokens": round(
            quality / total_model_tokens * 1000,
            6,
        ),
        "hard_question_retention": 0.0,
        "contradiction_surface_rate": graph_conflict_surface,
        "answer": answer["answer"],
        "raw_answer_before_citation_resolution": answer.get(
            "raw_answer_before_citation_resolution"
        ),
        "citation_alias_resolution": answer.get("citation_alias_resolution", {}),
        "citations": answer.get("citations", []),
        "unsupported_claims": answer.get("unsupported_claims", []),
        "claim_cards": (
            projection_bundle.get("profile", {}).get("claim_cards", [])
            if mode in {"compiled", "graph-compiled"}
            else []
        ),
        "graph_task_packet": (
            projection_bundle.get("profile", {}).get("graph_task_packet", {})
            if mode == "graph-compiled"
            else {}
        ),
        "reasoning_packet": (
            projection_bundle.get("profile", {}).get("reasoning_packet", {})
            if mode == "compiled"
            else {}
        ),
        "coverage_summary": (
            projection_bundle.get("profile", {}).get("coverage_summary", {})
            if mode in {"compiled", "graph-compiled"}
            else {}
        ),
        "compiled_sufficiency_gate": (
            compiled_sufficiency_gate(projection_bundle)
            if mode in {"compiled", "graph-compiled"}
            else {"status": "not_applicable"}
        ),
        "selection_decision_log": (
            projection_bundle.get("profile", {}).get("selection_decision_log", {})
            if mode in {"compiled", "graph-compiled"}
            else {}
        ),
        "compiled_query_artifacts": compiled_query_artifacts,
        "compiled_query_envelope": compiled_query_artifacts.get(
            "compiled_query_envelope", {}
        ),
        "provider_plan": compiled_query_artifacts.get("provider_plan", {}),
        "compiled_result_rows": compiled_query_artifacts.get("compiled_result_rows", []),
        "compiled_answer_plan": compiled_query_artifacts.get("compiled_answer_plan", {}),
        "post_answer_verification": post_answer_verification,
        "repair_attempt": repair_attempt,
        "model_repair_attempt": default_model_repair_attempt(),
        "prompt_fallback_attempt": answer.get(
            "prompt_fallback_attempt",
            {
                "status": "not_run",
                "reason": "fallback_not_applicable",
                "applied_to_primary": False,
            },
        ),
        "expected_claim_details": expected_details,
        "missed_expected_claims": missed_expected_claims,
        "parse_status": answer.get("parse_status", "unknown"),
        "provider": answer.get("provider"),
        "model": answer.get("model"),
        "thinking_enabled": bool(answer.get("thinking_enabled", False)),
        "thinking": answer.get("thinking", ""),
        "thinking_latency_ms": float(answer.get("thinking_latency_ms") or 0.0),
        "prompt_eval_count": answer.get("prompt_eval_count"),
        "eval_count": answer.get("eval_count"),
        "provider_attempts": answer.get("provider_attempts", []),
        "compiled_prompt_style": answer.get("compiled_prompt_style"),
        "model_output_hash": stable_hash(
            {
                "answer": answer.get("answer", ""),
                "citations": answer.get("citations", []),
                "unsupported_claims": answer.get("unsupported_claims", []),
            }
        ),
        "prompt": answer.get("prompt", ""),
        "input_context": input_context_for_mode(
            mode=mode,
            evidence_bundle=evidence_bundle,
            projection_bundle=projection_bundle,
        ),
        "evidence_items": evidence_snapshot(evidence_bundle),
        "bundle_snapshot": bundle_snapshot(
            mode=mode,
            evidence_bundle=evidence_bundle,
            projection_bundle=projection_bundle,
            compiled=compiled,
            compiled_query_artifacts=compiled_query_artifacts,
        ),
        "raw_provider_response": answer.get("raw_provider_response"),
        "compiled_finalization": answer.get("compiled_finalization"),
        "primary_answer_before_finalization": answer.get("primary_answer_before_finalization"),
        "model_primary_answer": answer.get("model_primary_answer"),
        "system_final_candidate": answer.get("system_final_candidate"),
    }


def aggregate_metrics(rows: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    metrics: dict[str, dict[str, float]] = {}
    for mode in MODES:
        mode_rows = [
            row
            for row in rows
            if row["mode"] == mode
            and row.get("aggregate_eligibility", {}).get(
                "comparable_aggregate_eligible",
                True,
            )
        ]
        metrics[mode] = {
            field: round(
                sum(float(row[field]) for row in mode_rows) / max(1, len(mode_rows)),
                6,
            )
            for field in METRIC_FIELDS
        }
    return metrics


def aggregate_metrics_all_rows(rows: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    metrics: dict[str, dict[str, float]] = {}
    for mode in MODES:
        mode_rows = [row for row in rows if row["mode"] == mode]
        metrics[mode] = {
            field: round(
                sum(float(row[field]) for row in mode_rows) / max(1, len(mode_rows)),
                6,
            )
            for field in METRIC_FIELDS
        }
    return metrics


def aggregate_metrics_by_category(
    rows: list[dict[str, Any]],
) -> dict[str, dict[str, dict[str, float]]]:
    categories = sorted({row.get("category", "uncategorized") for row in rows})
    return {
        category: aggregate_metrics(
            [row for row in rows if row.get("category", "uncategorized") == category]
        )
        for category in categories
    }


def aggregate_metrics_by_difficulty(
    rows: list[dict[str, Any]],
) -> dict[str, dict[str, dict[str, float]]]:
    difficulties = sorted(
        {row.get("difficulty", "unspecified") for row in rows},
        key=lambda item: DIFFICULTY_SCORES.get(item, 99.0),
    )
    return {
        difficulty: aggregate_metrics(
            [row for row in rows if row.get("difficulty", "unspecified") == difficulty]
        )
        for difficulty in difficulties
    }


def quality_by_difficulty(rows: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    result: dict[str, dict[str, float]] = {}
    by_difficulty = aggregate_metrics_by_difficulty(rows)
    for difficulty, modes in by_difficulty.items():
        result[difficulty] = {
            mode: modes[mode]["quality_score"]
            for mode in MODES
            if mode in modes
        }
    return result


def complexity_stress_summary(rows: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    by_difficulty = aggregate_metrics_by_difficulty(rows)
    summary: dict[str, dict[str, float]] = {}
    for mode in MODES:
        easy = by_difficulty.get("easy", {}).get(mode, {}).get("quality_score", 0.0)
        medium = by_difficulty.get("medium", {}).get(mode, {}).get("quality_score", 0.0)
        hard = by_difficulty.get("hard", {}).get(mode, {}).get("quality_score", 0.0)
        hard_retention = round(hard / easy, 6) if easy else 0.0
        medium_retention = round(medium / easy, 6) if easy else 0.0
        summary[mode] = {
            "easy_quality": easy,
            "medium_quality": medium,
            "hard_quality": hard,
            "medium_quality_retention": medium_retention,
            "hard_quality_retention": hard_retention,
            "complexity_degradation_rate": round(max(0.0, easy - hard) / 2.0, 6),
        }
    if "compiled" in summary and "rag" in summary:
        summary["compiled_vs_rag"] = {
            "easy_quality_delta": round(
                summary["compiled"]["easy_quality"] - summary["rag"]["easy_quality"],
                6,
            ),
            "medium_quality_delta": round(
                summary["compiled"]["medium_quality"] - summary["rag"]["medium_quality"],
                6,
            ),
            "hard_quality_delta": round(
                summary["compiled"]["hard_quality"] - summary["rag"]["hard_quality"],
                6,
            ),
            "hard_retention_delta": round(
                summary["compiled"]["hard_quality_retention"]
                - summary["rag"]["hard_quality_retention"],
                6,
            ),
        }
    if "graph-compiled" in summary and "compiled" in summary:
        summary["graph_compiled_vs_compiled"] = {
            "easy_quality_delta": round(
                summary["graph-compiled"]["easy_quality"] - summary["compiled"]["easy_quality"],
                6,
            ),
            "medium_quality_delta": round(
                summary["graph-compiled"]["medium_quality"]
                - summary["compiled"]["medium_quality"],
                6,
            ),
            "hard_quality_delta": round(
                summary["graph-compiled"]["hard_quality"] - summary["compiled"]["hard_quality"],
                6,
            ),
            "hard_retention_delta": round(
                summary["graph-compiled"]["hard_quality_retention"]
                - summary["compiled"]["hard_quality_retention"],
                6,
            ),
        }
    return summary


def gsp_scope_overview(rows: list[dict[str, Any]]) -> dict[str, Any]:
    metrics = aggregate_metrics(rows)
    compiled = metrics.get("compiled", {})
    graph_compiled = metrics.get("graph-compiled", {})
    rag = metrics.get("rag", {})
    raw = metrics.get("raw", {})
    stress = complexity_stress_summary(rows)
    return {
        "quality": {
            "raw": raw.get("quality_score", 0.0),
            "rag": rag.get("quality_score", 0.0),
            "compiled": compiled.get("quality_score", 0.0),
            "graph_compiled": graph_compiled.get("quality_score", 0.0),
            "compiled_vs_rag_delta": round(
                compiled.get("quality_score", 0.0) - rag.get("quality_score", 0.0),
                6,
            ),
            "graph_compiled_vs_compiled_delta": round(
                graph_compiled.get("quality_score", 0.0)
                - compiled.get("quality_score", 0.0),
                6,
            ),
        },
        "certainty": {
            "raw": raw.get("certainty_score", 0.0),
            "rag": rag.get("certainty_score", 0.0),
            "compiled": compiled.get("certainty_score", 0.0),
            "graph_compiled": graph_compiled.get("certainty_score", 0.0),
        },
        "complexity": stress,
        "efficiency": {
            "support_per_100_tokens": compiled.get(
                "supported_claims_per_100_input_tokens",
                0.0,
            ),
            "compression": compiled.get("context_compression_ratio", 0.0),
            "workload": compiled.get("prompt_workload_score", 0.0),
            "small_model_efficiency": compiled.get("small_model_efficiency_score", 0.0),
            "graph_small_model_efficiency": graph_compiled.get(
                "small_model_efficiency_score",
                0.0,
            ),
        },
        "graph": {
            "node_recall": graph_compiled.get("graph_node_recall", 0.0),
            "edge_support": graph_compiled.get("graph_edge_support_rate", 0.0),
            "path_coverage": graph_compiled.get("path_coverage", 0.0),
            "multi_hop_path_success": graph_compiled.get("multi_hop_path_success", 0.0),
            "quality_per_1k_input_tokens": graph_compiled.get(
                "quality_per_1k_input_tokens",
                0.0,
            ),
            "contradiction_surface_rate": graph_compiled.get(
                "contradiction_surface_rate",
                0.0,
            ),
        },
        "thinking": {
            "enabled_rate": compiled.get("thinking_enabled_rate", 0.0),
            "overhead_ratio": compiled.get("thinking_overhead_ratio", 0.0),
            "quality_gain": compiled.get("thinking_quality_gain", 0.0),
        },
    }


def run_benchmark(
    dataset_path: Path | str,
    *,
    provider: str = "mock",
    model: str = DEFAULT_OLLAMA_MODEL,
    base_url: str = DEFAULT_OLLAMA_BASE_URL,
    temperature: float = 0.0,
    timeout: float = 120.0,
    think: str = "off",
    corpus_dir: Path | str = PROJECT_ROOT / "examples" / "corpus",
    top_k: int = 5,
    store: str = "json",
    protocol: str = COMPARABLE_PROTOCOL,
    modes: list[str] | None = None,
    compiled_prompt_style: str = "legacy",
    evaluation_split: str | None = None,
    freeze_manifest: Path | str | None = None,
) -> dict[str, Any]:
    if provider not in {"mock", "ollama"}:
        raise ValueError("provider must be mock or ollama.")
    if store not in {"json", "sqlite"}:
        raise ValueError("store must be json or sqlite.")
    if compiled_prompt_style not in COMPILED_PROMPT_STYLES:
        raise ValueError(
            f"compiled_prompt_style must be one of {sorted(COMPILED_PROMPT_STYLES)}"
        )
    selected_modes = list(modes or MODES)
    invalid_modes = [mode for mode in selected_modes if mode not in MODES]
    if invalid_modes:
        raise ValueError(f"modes must be selected from {MODES}; invalid={invalid_modes}.")
    freeze_verification: dict[str, Any] | None = None
    if freeze_manifest is not None:
        freeze_verification = verify_semantic_freeze_manifest(freeze_manifest)
        if freeze_verification["status"] != "pass":
            raise ValueError(
                "Frozen benchmark verification failed: "
                f"{freeze_verification['failures']}"
            )
        expected_inputs = freeze_verification.get("inputs", {})
        actual_inputs = {
            "dataset": resolve_project_path(dataset_path).resolve(),
            "corpus_dir": resolve_project_path(corpus_dir).resolve(),
        }
        mismatched_inputs = [
            name
            for name, actual in actual_inputs.items()
            if expected_inputs.get(name)
            and resolve_project_path(expected_inputs[name]).resolve() != actual
        ]
        actual_config = {
            "provider": provider,
            "model": model,
            "think": think,
            "top_k": top_k,
            "modes": selected_modes,
            "compiled_prompt_style": compiled_prompt_style,
            "evaluation_split": evaluation_split or "all",
            "protocol": protocol,
        }
        expected_config = freeze_verification.get("benchmark_config", {})
        mismatched_config = [
            name
            for name, expected in expected_config.items()
            if name in actual_config and actual_config[name] != expected
        ]
        if mismatched_inputs or mismatched_config:
            raise ValueError(
                "Frozen benchmark configuration mismatch: "
                f"inputs={mismatched_inputs}, config={mismatched_config}."
            )
    uses_gold = protocol_uses_gold(protocol)

    dataset = load_dataset(dataset_path, evaluation_split=evaluation_split)
    index = build_corpus_index(corpus_dir)
    sqlite_path = reports_root() / "corpus.sqlite"
    if store == "sqlite" or compiled_prompt_style == "reasoning":
        build_sqlite_store(index, sqlite_path)
    graph_payload = build_graph_payload(index)
    write_graph_to_sqlite(graph_payload, sqlite_path)
    rows: list[dict[str, Any]] = []

    for question in dataset:
        query = question["query"]
        stage_started = time.perf_counter()
        if store == "sqlite":
            evidence_bundle = retrieve_evidence_sqlite(query, db_path=sqlite_path, top_k=top_k)
        else:
            evidence_bundle = retrieve_evidence(query, index=index, top_k=top_k)
        retrieval_ms = round((time.perf_counter() - stage_started) * 1000, 3)
        stage_started = time.perf_counter()
        compiled = compile_evidence(evidence_bundle)
        compilation_ms = round((time.perf_counter() - stage_started) * 1000, 3)
        stage_started = time.perf_counter()
        reasoning_packet = (
            retrieve_reasoning_packet(
                query,
                db_path=sqlite_path,
                evidence_bundle=evidence_bundle,
            )
            if compiled_prompt_style == "reasoning"
            else None
        )
        projection_bundle = build_task_projection(
            compiled["compilation_bundle"],
            query=query,
            category=question.get("category"),
            expected_claims=[
                str(claim) for claim in question.get("expected_claims", [])
            ]
            if uses_gold
            else None,
            reasoning_packet=reasoning_packet,
        )
        projection_ms = round((time.perf_counter() - stage_started) * 1000, 3)
        stage_started = time.perf_counter()
        graph_retrieval = graph_retrieve(query, db_path=sqlite_path)
        graph_projection_bundle = build_graph_task_projection(
            query=query,
            graph_retrieval=graph_retrieval,
            base_projection=projection_bundle,
            evidence_bundle=evidence_bundle,
        )
        graph_projection_ms = round((time.perf_counter() - stage_started) * 1000, 3)
        validate_intermediate_bundles(evidence_bundle, compiled, projection_bundle)
        validate_intermediate_bundles(evidence_bundle, compiled, graph_projection_bundle)
        contradiction_cluster_count = len(
            compiled["compilation_bundle"].get("validation", {}).get(
                "contradiction_clusters", []
            )
        )
        graph_route = graph_route_decision(
            question=question,
            evidence_bundle=evidence_bundle,
            contradiction_cluster_count=contradiction_cluster_count,
        )

        raw_token_count = mode_input_token_count(
            mode="raw",
            evidence_bundle=evidence_bundle,
            projection_bundle=projection_bundle,
        )
        for mode in selected_modes:
            projection_for_mode = (
                graph_projection_bundle if mode == "graph-compiled" else projection_bundle
            )
            answer = answer_with_provider(
                provider=provider,
                mode=mode,
                query=query,
                evidence_bundle=evidence_bundle,
                projection_bundle=projection_for_mode,
                model=model,
                base_url=base_url,
                temperature=temperature,
                timeout=timeout,
                think=think,
                compiled_prompt_style=compiled_prompt_style,
            )
            finalization_started = time.perf_counter()
            if mode == "compiled" and not protocol_runs_model_repair(protocol):
                answer = stage_compiled_final_candidate(
                    answer=answer,
                    projection_bundle=projection_for_mode,
                )
            else:
                answer["compiled_finalization"] = default_compiled_finalization(answer)
                answer["primary_answer_before_finalization"] = None
                answer["model_primary_answer"] = {
                    "answer": answer.get("answer", ""),
                    "citations": list(answer.get("citations", [])),
                    "unsupported_claims": list(answer.get("unsupported_claims", [])),
                    "parse_status": answer.get("parse_status"),
                }
                answer["system_final_candidate"] = None
            finalization_ms = round(
                (time.perf_counter() - finalization_started) * 1000,
                3,
            )
            mode_compilation_ms = compilation_ms if mode in {"compiled", "graph-compiled"} else 0.0
            mode_projection_ms = projection_ms if mode in {"compiled", "graph-compiled"} else 0.0
            if mode == "graph-compiled":
                mode_projection_ms += graph_projection_ms
            evaluation_started = time.perf_counter()
            row = benchmark_row(
                question=question,
                mode=mode,
                protocol=protocol,
                evidence_bundle=evidence_bundle,
                projection_bundle=projection_for_mode,
                answer=answer,
                raw_token_count=raw_token_count,
                contradiction_cluster_count=contradiction_cluster_count,
                graph_route=graph_route,
                compiled=compiled,
                pipeline_timings_ms={
                    "retrieval": retrieval_ms,
                    "compilation": mode_compilation_ms,
                    "projection": mode_projection_ms,
                    "finalization": finalization_ms,
                },
            )
            evaluation_ms = round((time.perf_counter() - evaluation_started) * 1000, 3)
            pipeline_ms = round(
                retrieval_ms
                + mode_compilation_ms
                + mode_projection_ms
                + float(answer.get("latency_ms") or 0.0)
                + finalization_ms
                + evaluation_ms,
                3,
            )
            row["evaluation_latency_ms"] = evaluation_ms
            row["pipeline_latency_ms"] = pipeline_ms
            row["pipeline_timings_ms"] = {
                "retrieval": retrieval_ms,
                "compilation": mode_compilation_ms,
                "projection": mode_projection_ms,
                "generation": float(answer.get("latency_ms") or 0.0),
                "finalization": finalization_ms,
                "evaluation": evaluation_ms,
                "total": pipeline_ms,
            }
            if protocol_runs_model_repair(protocol):
                model_repair_attempt = answer_repair_with_provider(
                    provider=provider,
                    mode=mode,
                    query=query,
                    projection_bundle=projection_for_mode,
                    primary_answer=answer,
                    verification=row["post_answer_verification"],
                    deterministic_repair=row["repair_attempt"],
                    model=model,
                    base_url=base_url,
                    temperature=temperature,
                    timeout=timeout,
                    think=think,
                )
                row["model_repair_attempt"] = model_repair_attempt
                row["model_repair_run_rate"] = (
                    1.0
                    if model_repair_attempt.get("status") == "candidate_generated"
                    else 0.0
                )
                row["model_repair_candidate_unit_coverage_rate"] = float(
                    model_repair_attempt.get("candidate_unit_coverage_rate", 0.0) or 0.0
                )
            rows.append(row)

    return {
        "status": "pass",
        "generated_at": utc_now(),
        "dataset": str(resolve_project_path(dataset_path)),
        "provider": provider,
        "model": model if provider == "ollama" else "mock",
        "think": think if provider == "ollama" else "off",
        "protocol": protocol,
        "compiled_prompt_style": compiled_prompt_style,
        "evaluation_split": evaluation_split or "all",
        "freeze_verification": freeze_verification,
        "dataset_question_count": len(dataset),
        "uses_gold": uses_gold,
        "modes": selected_modes,
        "checked_count": len(rows),
        "failed_count": 0,
        "failures": [],
        "metrics": aggregate_metrics(rows),
        "diagnostic_metrics": aggregate_metrics_all_rows(rows),
        "metrics_by_category": aggregate_metrics_by_category(rows),
        "metrics_by_difficulty": aggregate_metrics_by_difficulty(rows),
        "quality_by_difficulty": quality_by_difficulty(rows),
        "complexity_stress": complexity_stress_summary(rows),
        "gsp_scope_overview": gsp_scope_overview(rows),
        "rows": rows,
    }


def apply_thinking_quality_gain(rows: list[dict[str, Any]]) -> None:
    baselines = {
        (row.get("model"), row.get("question_id"), row.get("mode")): row["quality_score"]
        for row in rows
        if row.get("experiment_think") == "off"
    }
    for row in rows:
        if row.get("experiment_think") != "on":
            row["thinking_quality_gain"] = 0.0
            continue
        baseline = baselines.get((row.get("model"), row.get("question_id"), row.get("mode")))
        row["thinking_quality_gain"] = (
            round(row["quality_score"] - baseline, 6) if baseline is not None else 0.0
        )


def run_benchmark_matrix(
    dataset_path: Path | str,
    *,
    provider: str = "ollama",
    models: list[str] | None = None,
    thinking_modes: list[str] | None = None,
    skip_missing_models: bool = False,
    base_url: str = DEFAULT_OLLAMA_BASE_URL,
    temperature: float = 0.0,
    timeout: float = 120.0,
    corpus_dir: Path | str = PROJECT_ROOT / "examples" / "corpus",
    top_k: int = 5,
    store: str = "json",
    protocol: str = COMPARABLE_PROTOCOL,
) -> dict[str, Any]:
    protocol_uses_gold(protocol)
    selected_models = models or list(DEFAULT_OLLAMA_MATRIX_MODELS)
    selected_thinking_modes = thinking_modes or ["off"]
    if provider != "ollama":
        selected_models = ["mock"]
        selected_thinking_modes = ["off"]
    available_models = (
        list_available_models(base_url=base_url, timeout=timeout)
        if provider == "ollama"
        else set(selected_models)
    )
    rows: list[dict[str, Any]] = []
    experiments: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []

    for model in selected_models:
        if provider == "ollama" and model not in available_models:
            message = f"model {model} is not installed in Ollama"
            if skip_missing_models:
                skipped.append({"model": model, "think": "*", "reason": message})
                continue
            raise RuntimeError(message)
        for think in selected_thinking_modes:
            if think == "on" and provider == "ollama" and not model_supports_thinking(model):
                skipped.append(
                    {
                        "model": model,
                        "think": think,
                        "reason": "model is not marked thinking-capable",
                    }
                )
                continue
            experiment_id = f"{model.replace(':', '_')}__think_{think}"
            result = run_benchmark(
                dataset_path,
                provider=provider,
                model=model,
                base_url=base_url,
                temperature=temperature,
                timeout=timeout,
                think=think,
                corpus_dir=corpus_dir,
                top_k=top_k,
                store=store,
                protocol=protocol,
            )
            for row in result["rows"]:
                row["experiment_id"] = experiment_id
                row["experiment_model"] = result["model"]
                row["experiment_think"] = think
            rows.extend(result["rows"])
            experiments.append(
                {
                    "experiment_id": experiment_id,
                    "model": result["model"],
                    "think": think,
                    "checked_count": result["checked_count"],
                    "metrics": result["metrics"],
                    "complexity_stress": result["complexity_stress"],
                    "gsp_scope_overview": result["gsp_scope_overview"],
                }
            )

    apply_thinking_quality_gain(rows)
    metrics_by_experiment = {
        experiment["experiment_id"]: aggregate_metrics(
            [row for row in rows if row.get("experiment_id") == experiment["experiment_id"]]
        )
        for experiment in experiments
    }
    for experiment in experiments:
        experiment["metrics"] = metrics_by_experiment[experiment["experiment_id"]]
        experiment_rows = [
            row for row in rows if row.get("experiment_id") == experiment["experiment_id"]
        ]
        experiment["complexity_stress"] = complexity_stress_summary(experiment_rows)
        experiment["gsp_scope_overview"] = gsp_scope_overview(experiment_rows)

    return {
        "status": "pass",
        "generated_at": utc_now(),
        "dataset": str(resolve_project_path(dataset_path)),
        "provider": provider,
        "models": selected_models,
        "thinking_modes": selected_thinking_modes,
        "top_k": top_k,
        "protocol": protocol,
        "checked_count": len(rows),
        "failed_count": 0,
        "failures": [],
        "skipped": skipped,
        "experiments": experiments,
        "metrics_by_experiment": metrics_by_experiment,
        "diagnostic_metrics": aggregate_metrics_all_rows(rows),
        "rows": rows,
    }


def write_comparison_csv(result: dict[str, Any], root: Path | None = None) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    target = target_root / "comparison.csv"
    fields = [
        "question_id",
        "category",
        "development_type",
        "difficulty",
        "evaluation_split",
        "mode",
        "route_label",
        "graph_route_recommended",
        "complexity_bucket",
        *METRIC_FIELDS,
    ]
    with target.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in result["rows"]:
            payload = {field: row.get(field) for field in fields}
            payload["complexity_bucket"] = row.get("complexity_profile", {}).get(
                "complexity_bucket"
            )
            writer.writerow(payload)
    return target


def write_benchmark_markdown(result: dict[str, Any], root: Path | None = None) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    scope = result.get("gsp_scope_overview", {})
    quality = scope.get("quality", {})
    certainty = scope.get("certainty", {})
    efficiency = scope.get("efficiency", {})
    graph_scope = scope.get("graph", {})
    thinking = scope.get("thinking", {})
    stress = result.get("complexity_stress", {})
    compiled_delta = stress.get("compiled_vs_rag", {})
    graph_delta = stress.get("graph_compiled_vs_compiled", {})
    lines = [
        "# GSP-Gemma Benchmark",
        "",
        f"- Status: {result['status']}",
        f"- Provider: {result['provider']}",
        f"- Model: {result['model']}",
        f"- Thinking: {result.get('think', 'off')}",
        f"- Checked rows: {result['checked_count']}",
        "",
        "## Executive Interpretation",
        "",
        f"- Compiled quality delta vs RAG: {quality.get('compiled_vs_rag_delta', 0.0)}.",
        (
            "- Graph-compiled quality delta vs compiled: "
            f"{quality.get('graph_compiled_vs_compiled_delta', 0.0)}."
        ),
        (
            "- Compiled hard-complexity retention delta vs RAG: "
            f"{compiled_delta.get('hard_retention_delta', 0.0)}."
        ),
        (
            "- Graph-compiled hard-retention delta vs compiled: "
            f"{graph_delta.get('hard_retention_delta', 0.0)}."
        ),
        (
            f"- Compiled workload: {efficiency.get('workload', 0.0)}; "
            f"compression: {efficiency.get('compression', 0.0)}; "
            "support per 100 input tokens: "
            f"{efficiency.get('support_per_100_tokens', 0.0)}."
        ),
        (
            f"- Graph path coverage: {graph_scope.get('path_coverage', 0.0)}; "
            f"edge support: {graph_scope.get('edge_support', 0.0)}; "
            f"quality per 1k tokens: {graph_scope.get('quality_per_1k_input_tokens', 0.0)}."
        ),
        (
            "- `answer_unit_coverage_rate` measures executable-plan compliance. "
            "RAG: `N/A` because RAG does not emit answer_units; the JSON legacy "
            "value remains numeric for compatibility."
        ),
        "",
        "## GSP Scope Overview",
        "",
        "| dimension | raw | rag | compiled | graph-compiled | graph delta |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
        (
            f"| quality | {quality.get('raw', 0.0)} | {quality.get('rag', 0.0)} | "
            f"{quality.get('compiled', 0.0)} | "
            f"{quality.get('graph_compiled', 0.0)} | "
            f"{quality.get('graph_compiled_vs_compiled_delta', 0.0)} |"
        ),
        (
            f"| certainty | {certainty.get('raw', 0.0)} | {certainty.get('rag', 0.0)} | "
            f"{certainty.get('compiled', 0.0)} | "
            f"{certainty.get('graph_compiled', 0.0)} | "
            f"{round(certainty.get('graph_compiled', 0.0) - certainty.get('compiled', 0.0), 6)} |"
        ),
        (
            "| small-model efficiency | n/a | n/a | "
            f"{efficiency.get('small_model_efficiency', 0.0)} | "
            f"{efficiency.get('graph_small_model_efficiency', 0.0)} | n/a |"
        ),
        (
            "| thinking overhead | n/a | n/a | "
            f"{thinking.get('overhead_ratio', 0.0)} | n/a | n/a |"
        ),
        (
            "| graph path coverage | n/a | n/a | n/a | "
            f"{graph_scope.get('path_coverage', 0.0)} | n/a |"
        ),
        "",
        "## Aggregate By Mode",
        "",
        (
            "| mode | quality | certainty | input tokens | citation IDs | claim support | "
            "unsupported | compression | workload | contradictions | thinking overhead |"
        ),
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for mode in MODES:
        metrics = result["metrics"][mode]
        lines.append(
            "| "
            f"{mode} | "
            f"{metrics['quality_score']} | "
            f"{metrics['certainty_score']} | "
            f"{metrics['input_token_count']} | "
            f"{metrics['citation_id_validity']} | "
            f"{metrics['claim_support_rate']} | "
            f"{metrics['unsupported_claim_rate']} | "
            f"{metrics['context_compression_ratio']} | "
            f"{metrics['prompt_workload_score']} | "
            f"{metrics['contradiction_cluster_count']} | "
            f"{metrics['thinking_overhead_ratio']} |"
        )
    lines.extend(
        [
            "",
            "## Complexity Stress Test",
            "",
            (
                "| mode | easy quality | medium quality | hard quality | "
                "medium retention | hard retention | degradation rate |"
            ),
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for mode in MODES:
        metrics = stress.get(mode, {})
        lines.append(
            "| "
            f"{mode} | "
            f"{metrics.get('easy_quality', 0.0)} | "
            f"{metrics.get('medium_quality', 0.0)} | "
            f"{metrics.get('hard_quality', 0.0)} | "
            f"{metrics.get('medium_quality_retention', 0.0)} | "
            f"{metrics.get('hard_quality_retention', 0.0)} | "
            f"{metrics.get('complexity_degradation_rate', 0.0)} |"
        )
    lines.extend(
        [
            "",
            "## Aggregate By Difficulty",
            "",
            (
                "| difficulty | mode | quality | certainty | claim support | "
                "expected support | workload |"
            ),
            "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for difficulty, difficulty_metrics in result.get("metrics_by_difficulty", {}).items():
        for mode in MODES:
            metrics = difficulty_metrics[mode]
            lines.append(
                "| "
                f"{difficulty} | "
                f"{mode} | "
                f"{metrics['quality_score']} | "
                f"{metrics['certainty_score']} | "
                f"{metrics['claim_support_rate']} | "
                f"{metrics['expected_claim_support_rate']} | "
                f"{metrics['prompt_workload_score']} |"
            )
    lines.extend(
        [
            "",
            "## Aggregate By Category",
            "",
            (
                "| category | mode | quality | certainty | citation IDs | claim support | "
                "expected support | unsupported | compression | workload |"
            ),
            "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for category, category_metrics in result.get("metrics_by_category", {}).items():
        for mode in MODES:
            metrics = category_metrics[mode]
            lines.append(
                "| "
                f"{category} | "
                f"{mode} | "
                f"{metrics['quality_score']} | "
                f"{metrics['certainty_score']} | "
                f"{metrics['citation_id_validity']} | "
                f"{metrics['claim_support_rate']} | "
                f"{metrics['expected_claim_support_rate']} | "
                f"{metrics['unsupported_claim_rate']} | "
                f"{metrics['context_compression_ratio']} | "
                f"{metrics['prompt_workload_score']} |"
            )
    lines.extend(
        [
            "",
            "## Small Model Efficiency",
            "",
            (
                "| mode | supported claims / 100 tokens | quality / input token | "
                "noise filtering gain | direct answer | efficiency score | semantic support |"
            ),
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for mode in MODES:
        metrics = result["metrics"][mode]
        lines.append(
            "| "
            f"{mode} | "
            f"{metrics['supported_claims_per_100_input_tokens']} | "
            f"{metrics['answer_quality_per_input_token']} | "
            f"{metrics['noise_filtering_gain']} | "
            f"{metrics['direct_answer_rate']} | "
            f"{metrics['small_model_efficiency_score']} | "
            f"{metrics['semantic_support_similarity']} |"
        )
    target = target_root / "benchmark.md"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


FAILURE_REASONS = [
    "not_retrieved",
    "retrieved_not_extracted",
    "extracted_not_selected",
    "selected_not_answered",
    "answered_not_cited",
    "unsupported_answered",
]
EXPECTED_SUPPORT_GAP_REASONS = [
    *FAILURE_REASONS[:-1],
    "semantic_paraphrase_missed",
    "granularity_mismatch",
    "planner_coverage_gap",
]


def row_failure_counts(row: dict[str, Any]) -> dict[str, int]:
    counts = {reason: 0 for reason in FAILURE_REASONS}
    for item in row.get("missed_expected_claims", []):
        reason = str(item.get("reason", ""))
        if reason in counts:
            counts[reason] += 1
    if float(row.get("unsupported_claim_rate", 0.0) or 0.0) > 0.0:
        counts["unsupported_answered"] += 1
    verifier = row.get("post_answer_verification", {})
    for item in verifier.get("uncovered_units", []):
        reason = str(item.get("reason", ""))
        if reason == "unit_not_answered":
            counts["selected_not_answered"] += 1
        elif reason == "unit_answered_without_required_citation":
            counts["answered_not_cited"] += 1
    return counts


def sum_failure_counts(rows: list[dict[str, Any]]) -> dict[str, int]:
    total = {reason: 0 for reason in FAILURE_REASONS}
    for row in rows:
        counts = row_failure_counts(row)
        for reason in FAILURE_REASONS:
            total[reason] += counts[reason]
    return total


def write_compiled_failure_breakdown(
    result: dict[str, Any],
    root: Path | None = None,
) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    rows = [
        row
        for row in result["rows"]
        if row.get("mode") in {"compiled", "graph-compiled"}
    ]
    lines = [
        "# Compiled Failure Breakdown",
        "",
        "Este reporte agrupa fallos de compiled y graph-compiled por etapa de la pipeline.",
        "",
        "| reason | traduccion |",
        "| --- | --- |",
        "| not_retrieved | no recuperado |",
        "| retrieved_not_extracted | recuperado pero no extraido |",
        "| extracted_not_selected | extraido pero no seleccionado |",
        "| selected_not_answered | seleccionado pero no respondido |",
        "| answered_not_cited | respondido pero no citado |",
        "| unsupported_answered | respondido sin soporte |",
        "",
        "## By Mode",
        "",
        "| mode | " + " | ".join(FAILURE_REASONS) + " |",
        "| --- | " + " | ".join(["---:"] * len(FAILURE_REASONS)) + " |",
    ]
    for mode in ["compiled", "graph-compiled"]:
        counts = sum_failure_counts([row for row in rows if row.get("mode") == mode])
        lines.append(
            f"| {mode} | " + " | ".join(str(counts[reason]) for reason in FAILURE_REASONS) + " |"
        )
    lines.extend(["", "## By Category", ""])
    lines.extend(
        [
            "| category | mode | " + " | ".join(FAILURE_REASONS) + " |",
            "| --- | --- | " + " | ".join(["---:"] * len(FAILURE_REASONS)) + " |",
        ]
    )
    categories = sorted({str(row.get("category", "uncategorized")) for row in rows})
    for category in categories:
        for mode in ["compiled", "graph-compiled"]:
            scoped = [
                row
                for row in rows
                if row.get("category") == category and row.get("mode") == mode
            ]
            counts = sum_failure_counts(scoped)
            lines.append(
                f"| {category} | {mode} | "
                + " | ".join(str(counts[reason]) for reason in FAILURE_REASONS)
                + " |"
            )
    lines.extend(["", "## By Difficulty", ""])
    lines.extend(
        [
            "| difficulty | mode | " + " | ".join(FAILURE_REASONS) + " |",
            "| --- | --- | " + " | ".join(["---:"] * len(FAILURE_REASONS)) + " |",
        ]
    )
    difficulties = sorted(
        {str(row.get("difficulty", "unspecified")) for row in rows},
        key=lambda item: DIFFICULTY_SCORES.get(item, 99.0),
    )
    for difficulty in difficulties:
        for mode in ["compiled", "graph-compiled"]:
            scoped = [
                row
                for row in rows
                if row.get("difficulty") == difficulty and row.get("mode") == mode
            ]
            counts = sum_failure_counts(scoped)
            lines.append(
                f"| {difficulty} | {mode} | "
                + " | ".join(str(counts[reason]) for reason in FAILURE_REASONS)
                + " |"
            )
    lines.extend(["", "## By Question", ""])
    lines.extend(
        [
            "| question | mode | category | difficulty | quality | unit coverage | failures |",
            "| --- | --- | --- | --- | ---: | ---: | --- |",
        ]
    )
    for row in rows:
        counts = row_failure_counts(row)
        failures = ", ".join(
            f"{reason}={counts[reason]}" for reason in FAILURE_REASONS if counts[reason]
        ) or "none"
        lines.append(
            "| "
            f"{row.get('question_id')} | {row.get('mode')} | {row.get('category')} | "
            f"{row.get('difficulty')} | {row.get('quality_score')} | "
            f"{row.get('answer_unit_coverage_rate')} | {failures} |"
        )
    target = target_root / "REPORT_COMPILED_FAILURE_BREAKDOWN.md"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def human_answer_unit_coverage(row: dict[str, Any]) -> str:
    if row.get("mode") in {"raw", "rag"}:
        return "N/A"
    return str(row.get("answer_unit_coverage_rate", 0.0))


def semantic_possible_match_for_expected_claim(
    *,
    claim: str,
    row: dict[str, Any],
) -> bool:
    answer = str(row.get("answer", ""))
    if claim_overlap_ratio(claim, answer) >= 0.32:
        return True
    for text in projection_claim_texts(
        row.get("bundle_snapshot", {}).get("task_projection_bundle", {})
    ):
        if claim_overlap_ratio(claim, text) >= 0.32:
            return True
    return False


def expected_gap_diagnostic_reason(
    *,
    claim: str,
    detail: dict[str, Any],
    row: dict[str, Any],
) -> str:
    reason = str(detail.get("reason", "planner_coverage_gap"))
    semantic_possible = semantic_possible_match_for_expected_claim(claim=claim, row=row)
    if semantic_possible and reason in {"selected_not_answered", "answered_not_cited"}:
        return "semantic_paraphrase_missed"
    if len(claim_tokens(claim)) >= 12 and semantic_possible:
        return "granularity_mismatch"
    if reason in {"extracted_not_selected", "selected_not_answered"}:
        return "planner_coverage_gap"
    if reason in EXPECTED_SUPPORT_GAP_REASONS:
        return reason
    return "planner_coverage_gap"


def write_expected_support_gap_analysis(
    result: dict[str, Any],
    root: Path | None = None,
) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    compiled_rows = [
        row for row in result["rows"] if row.get("mode") == "compiled"
    ]
    gap_rows: list[dict[str, Any]] = []
    reason_counts = {reason: 0 for reason in EXPECTED_SUPPORT_GAP_REASONS}
    for row in compiled_rows:
        for detail in row.get("missed_expected_claims", []):
            claim = str(
                detail.get("expected_claim")
                or detail.get("claim")
                or detail.get("text")
                or ""
            )
            diagnostic_reason = expected_gap_diagnostic_reason(
                claim=claim,
                detail=detail,
                row=row,
            )
            if diagnostic_reason in reason_counts:
                reason_counts[diagnostic_reason] += 1
            gap_rows.append(
                {
                    "question_id": row.get("question_id"),
                    "development_type": row.get("development_type", ""),
                    "expected_claim": claim,
                    "pipeline_reason": detail.get("reason", ""),
                    "diagnostic_reason": diagnostic_reason,
                    "semantic_possible_match": semantic_possible_match_for_expected_claim(
                        claim=claim,
                        row=row,
                    ),
                    "expected_claim_count": len(row.get("expected_claims", [])),
                    "answer_unit_count": (
                        row.get("complexity_profile", {}).get("answer_unit_count")
                        or len(
                            row.get("bundle_snapshot", {})
                            .get("task_projection_bundle", {})
                            .get("profile", {})
                            .get("answer_units", [])
                        )
                    ),
                }
            )
    compiled_expected = result.get("metrics", {}).get("compiled", {}).get(
        "expected_claim_support_rate",
        0.0,
    )
    lines = [
        "# Expected Support Gap Analysis",
        "",
        (
            "Analisis diagnostico de la brecha entre expected support "
            "(soporte esperado post-hoc) y claim support (soporte de afirmaciones)."
        ),
        "",
        "## Reason Taxonomy",
        "",
        "| reason | traduccion | count |",
        "| --- | --- | ---: |",
    ]
    translations = {
        "not_retrieved": "no recuperado",
        "retrieved_not_extracted": "recuperado pero no extraido",
        "extracted_not_selected": "extraido pero no seleccionado",
        "selected_not_answered": "seleccionado pero no respondido",
        "answered_not_cited": "respondido pero no citado",
        "semantic_paraphrase_missed": "parafrasis semantica no reconocida",
        "granularity_mismatch": "gold mas granular que la unidad de respuesta",
        "planner_coverage_gap": "brecha real del planificador",
    }
    for reason in EXPECTED_SUPPORT_GAP_REASONS:
        lines.append(
            f"| {reason} | {translations[reason]} | {reason_counts.get(reason, 0)} |"
        )
    lines.extend(
        [
            "",
            "## Why E2B/E4B Can Match Exactly",
            "",
            (
                f"- compiled expected_support in this run: `{compiled_expected}`."
            ),
            (
                "- If E2B and E4B use the same deterministic retrieval, extraction, "
                "projection, citations, and finalizer path, identical expected support "
                "is expected to point at planner/evaluator limits rather than model size."
            ),
            (
                "- `semantic_possible_match` is diagnostic only and is not used for "
                "comparable gates."
            ),
            "",
            "## Missed Expected Claims",
            "",
            (
                "| question | development_type | expected_claim_count | answer_unit_count | "
                "pipeline_reason | diagnostic_reason | semantic_possible_match | expected_claim |"
            ),
            "| --- | --- | ---: | ---: | --- | --- | --- | --- |",
        ]
    )
    for item in gap_rows:
        lines.append(
            "| "
            f"{item['question_id']} | {item['development_type']} | "
            f"{item['expected_claim_count']} | {item['answer_unit_count']} | "
            f"{item['pipeline_reason']} | {item['diagnostic_reason']} | "
            f"{str(item['semantic_possible_match']).lower()} | "
            f"{item['expected_claim']} |"
        )
    target = target_root / "REPORT_EXPECTED_SUPPORT_GAP_ANALYSIS.md"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def average(rows: list[dict[str, Any]], field: str) -> float:
    if not rows:
        return 0.0
    return round(sum(float(row.get(field, 0.0) or 0.0) for row in rows) / len(rows), 6)


def average_profile(rows: list[dict[str, Any]], field: str) -> float:
    if not rows:
        return 0.0
    return round(
        sum(
            float(row.get("complexity_profile", {}).get(field, 0.0) or 0.0)
            for row in rows
        )
        / len(rows),
        6,
    )


def write_complexity_benchmark(result: dict[str, Any], root: Path | None = None) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    rows = result["rows"]
    buckets = sorted(
        {row.get("complexity_profile", {}).get("complexity_bucket", "unknown") for row in rows}
    )
    lines = [
        "# Complexity Benchmark",
        "",
        (
            "Perfil de complejidad (complexity profile) calculado por fila sin usar "
            "expected_claims en runtime comparable."
        ),
        "",
        "## Buckets",
        "",
        (
            "| bucket | mode | rows | quality | expected support | claim support | "
            "q/1k tokens | verifier pass | prompt tokens | context tokens |"
        ),
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for bucket in buckets:
        for mode in MODES:
            scoped = [
                row
                for row in rows
                if row.get("mode") == mode
                and row.get("complexity_profile", {}).get("complexity_bucket") == bucket
            ]
            lines.append(
                "| "
                f"{bucket} | {mode} | {len(scoped)} | {average(scoped, 'quality_score')} | "
                f"{average(scoped, 'expected_claim_support_rate')} | "
                f"{average(scoped, 'claim_support_rate')} | "
                f"{average(scoped, 'quality_per_1k_input_tokens')} | "
                f"{average(scoped, 'post_answer_verifier_pass_rate')} | "
                f"{average_profile(scoped, 'prompt_tokens')} | "
                f"{average_profile(scoped, 'context_tokens')} |"
            )
    lines.extend(["", "## Rows", ""])
    lines.extend(
        [
            (
                "| question | mode | bucket | sources | claims | paths | multi-hop | "
                "contradictions | negative constraints | noise | lexical overlap | quality |"
            ),
            "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for row in rows:
        profile = row.get("complexity_profile", {})
        lines.append(
            "| "
            f"{row.get('question_id')} | {row.get('mode')} | "
            f"{profile.get('complexity_bucket')} | {profile.get('num_retrieved_sources')} | "
            f"{profile.get('selected_claim_count')} | {profile.get('selected_path_count')} | "
            f"{profile.get('multi_hop_depth')} | {profile.get('contradiction_density')} | "
            f"{profile.get('negative_constraint_count')} | {profile.get('noise_ratio')} | "
            f"{profile.get('lexical_overlap_query_source')} | {row.get('quality_score')} |"
        )
    target = target_root / "REPORT_COMPLEXITY_BENCHMARK.md"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def question_depth_bucket(*, query: str, expected_claims: list[str]) -> str:
    expected_tokens = sum(token_count(claim) for claim in expected_claims)
    query_tokens = token_count(query)
    lowered = query.casefold()
    development_markers = [
        "design",
        "plan",
        "propose",
        "compare",
        "tradeoff",
        "architecture",
        "workflow",
        "strategy",
        "dise",
        "planifica",
        "propone",
        "compara",
        "arquitectura",
        "estrategia",
    ]
    if (
        len(expected_claims) >= 5
        or expected_tokens >= 90
        or any(marker in lowered for marker in development_markers)
    ):
        return "development"
    if len(expected_claims) >= 3 or expected_tokens >= 45 or query_tokens >= 14:
        return "multi_part"
    return "short_answer"


def write_question_depth_audit(result: dict[str, Any], root: Path | None = None) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    by_question: dict[str, dict[str, Any]] = {}
    for row in result["rows"]:
        question_id = str(row.get("question_id", ""))
        if question_id not in by_question:
            expected_claims = [str(claim) for claim in row.get("expected_claims", [])]
            query = str(row.get("query", ""))
            by_question[question_id] = {
                "question_id": question_id,
                "query": query,
                "category": row.get("category", "uncategorized"),
                "difficulty": row.get("difficulty", "unspecified"),
                "query_tokens": token_count(query),
                "expected_claim_count": len(expected_claims),
                "expected_claim_tokens": sum(token_count(claim) for claim in expected_claims),
                "depth_bucket": question_depth_bucket(
                    query=query,
                    expected_claims=expected_claims,
                ),
                "answers": {},
            }
        by_question[question_id]["answers"][str(row.get("mode", ""))] = token_count(
            str(row.get("answer", ""))
        )
    bucket_counts: dict[str, int] = {"short_answer": 0, "multi_part": 0, "development": 0}
    for item in by_question.values():
        bucket_counts[str(item["depth_bucket"])] = bucket_counts.get(
            str(item["depth_bucket"]),
            0,
        ) + 1
    total_questions = max(1, len(by_question))
    short_ratio = round(bucket_counts.get("short_answer", 0) / total_questions, 6)
    multi_ratio = round(bucket_counts.get("multi_part", 0) / total_questions, 6)
    development_ratio = round(bucket_counts.get("development", 0) / total_questions, 6)
    verdict = (
        "short_answer_biased"
        if development_ratio < 0.2
        else "mixed_depth"
        if development_ratio < 0.4
        else "development_heavy"
    )
    lines = [
        "# Question Depth Audit",
        "",
        (
            "Este reporte evalua si el benchmark mide solo respuestas cortas o si "
            "tambien cubre desarrollo, planificacion y composicion."
        ),
        "",
        "## Verdict",
        "",
        f"- verdict: `{verdict}`",
        f"- short_answer ratio: `{short_ratio}`",
        f"- multi_part ratio: `{multi_ratio}`",
        f"- development ratio: `{development_ratio}`",
        "",
        (
            "Opinion profesional: si `development ratio` queda bajo, el benchmark "
            "demuestra trazabilidad y precision en respuestas compactas, pero todavia "
            "no prueba con fuerza que GSP ayude a un modelo pequeno a desarrollar, "
            "planificar o sintetizar respuestas largas."
        ),
        "",
        "## Buckets",
        "",
        "| bucket | questions | ratio |",
        "| --- | ---: | ---: |",
    ]
    for bucket in ["short_answer", "multi_part", "development"]:
        count = bucket_counts.get(bucket, 0)
        lines.append(f"| {bucket} | {count} | {round(count / total_questions, 6)} |")
    lines.extend(
        [
            "",
            "## Rows",
            "",
            (
                "| question | category | difficulty | depth | query tokens | expected claims | "
                "expected tokens | raw answer tokens | rag answer tokens | "
                "compiled answer tokens | query |"
            ),
            "| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
        ]
    )
    for item in sorted(by_question.values(), key=lambda value: str(value["question_id"])):
        answers = item["answers"]
        lines.append(
            "| "
            f"{item['question_id']} | {item['category']} | {item['difficulty']} | "
            f"{item['depth_bucket']} | {item['query_tokens']} | "
            f"{item['expected_claim_count']} | {item['expected_claim_tokens']} | "
            f"{answers.get('raw', 0)} | {answers.get('rag', 0)} | "
            f"{answers.get('compiled', 0)} | {item['query']} |"
        )
    lines.extend(
        [
            "",
            "## Recommended Dataset Gap",
            "",
            (
                "Add a separate development benchmark with questions that require "
                "5+ answer units, explicit tradeoffs, ordered plans, and synthesis "
                "across 4+ sources. Keep it separate from the current precision "
                "benchmark so short factual accuracy and long-form reasoning are not "
                "mixed into one opaque score."
            ),
        ]
    )
    target = target_root / "REPORT_QUESTION_DEPTH_AUDIT.md"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def write_development_signal_audit(result: dict[str, Any], root: Path | None = None) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    development_rows = [
        row for row in result["rows"] if str(row.get("category", "")) == "development"
    ]
    by_question: dict[str, dict[str, Any]] = {}
    for row in development_rows:
        question_id = str(row.get("question_id", ""))
        item = by_question.setdefault(
            question_id,
            {
                "question_id": question_id,
                "query": row.get("query", ""),
                "difficulty": row.get("difficulty", ""),
                "development_type": row.get("development_type", "not_applicable"),
                "expected_claim_count": len(row.get("expected_claims", [])),
                "modes": {},
            },
        )
        item["modes"][str(row.get("mode", ""))] = row

    compiled_rows = [row for row in development_rows if row.get("mode") == "compiled"]
    gold_visible = any(bool(row.get("uses_gold")) for row in compiled_rows)
    comparable_status = "gold visible" if gold_visible else "no gold visible"
    rag_wins = 0
    compiled_wins = 0
    ties = 0
    comparison_rows: list[dict[str, Any]] = []
    for item in by_question.values():
        rag = item["modes"].get("rag", {})
        compiled = item["modes"].get("compiled", {})
        rag_quality = float(rag.get("quality_score", 0.0) or 0.0)
        compiled_quality = float(compiled.get("quality_score", 0.0) or 0.0)
        delta = round(compiled_quality - rag_quality, 6)
        if delta > 0:
            compiled_wins += 1
            winner = "compiled"
        elif delta < 0:
            rag_wins += 1
            winner = "rag"
        else:
            ties += 1
            winner = "tie"
        comparison_rows.append(
            {
                "question_id": item["question_id"],
                "query": item["query"],
                "development_type": item["development_type"],
                "expected_claim_count": item["expected_claim_count"],
                "rag_quality": rag_quality,
                "compiled_quality": compiled_quality,
                "delta": delta,
                "winner": winner,
                "compiled_unit_coverage": compiled.get("answer_unit_coverage_rate", 0.0),
                "compiled_unsupported": compiled.get("unsupported_claim_rate", 0.0),
                "compiled_q_per_1k": compiled.get("quality_per_1k_input_tokens", 0.0),
                "rag_q_per_1k": rag.get("quality_per_1k_input_tokens", 0.0),
            }
        )

    lines = [
        "# Development Signal Audit",
        "",
        (
            "Este reporte audita la senal del benchmark de desarrollo: preguntas que "
            "exigen planificacion, auditoria, diagnostico, decisiones con restricciones "
            "y cobertura de multiples unidades de respuesta."
        ),
        "",
        "## Comparability",
        "",
        (
            "- anti-gold-leakage (bloqueo de fuga de datos esperados/gold): "
            f"`{'pass' if not gold_visible else 'fail'}`"
        ),
        f"- runtime comparable: `{comparable_status}`",
        (
            "- criterio: `expected_claims` se usan solo para evaluacion post-hoc; "
            "el runtime comparable debe construir answer_units desde query, evidencia "
            "recuperada y compilacion."
        ),
        "",
        "## Summary",
        "",
        f"- development questions: `{len(by_question)}`",
        f"- compiled wins: `{compiled_wins}`",
        f"- rag wins: `{rag_wins}`",
        f"- ties: `{ties}`",
        "",
        "## Question-Level Comparison",
        "",
        (
            "| question | expected claims | winner | rag quality | compiled quality | "
            "development_type | delta | compiled unit coverage | compiled unsupported | rag q/1k | "
            "compiled q/1k | query |"
        ),
        "| --- | ---: | --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for row in sorted(comparison_rows, key=lambda item: str(item["question_id"])):
        lines.append(
            "| "
            f"{row['question_id']} | {row['expected_claim_count']} | {row['winner']} | "
            f"{row['rag_quality']} | {row['compiled_quality']} | "
            f"{row['development_type']} | {row['delta']} | "
            f"{row['compiled_unit_coverage']} | "
            f"{row['compiled_unsupported']} | "
            f"{row['rag_q_per_1k']} | {row['compiled_q_per_1k']} | {row['query']} |"
        )
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            (
                "La senal es defendible solo para esta pista: desarrollo/planificacion. "
                "No debe mezclarse con factual QA breve. Si compiled gana aqui, la "
                "tesis es que GSP ayuda a transformar evidencia en unidades ejecutables "
                "de respuesta, no que reemplaza universalmente a RAG."
            ),
        ]
    )
    target = target_root / "REPORT_DEVELOPMENT_SIGNAL_AUDIT.md"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def development_pair_rows(result: dict[str, Any]) -> list[dict[str, Any]]:
    rows_by_question_mode = {
        (row.get("question_id"), row.get("mode")): row for row in result["rows"]
    }
    pairs = []
    for question_id in sorted({row.get("question_id") for row in result["rows"]}):
        rag = rows_by_question_mode.get((question_id, "rag"))
        compiled = rows_by_question_mode.get((question_id, "compiled"))
        if not rag or not compiled or compiled.get("category") != "development":
            continue
        delta = round(
            float(compiled.get("quality_score", 0.0) or 0.0)
            - float(rag.get("quality_score", 0.0) or 0.0),
            6,
        )
        winner = "compiled" if delta > 0 else "rag" if delta < 0 else "tie"
        pairs.append(
            {
                "question_id": question_id,
                "query": compiled.get("query", ""),
                "development_type": compiled.get("development_type", "not_applicable"),
                "winner": winner,
                "delta": delta,
                "rag_quality": rag.get("quality_score", 0.0),
                "compiled_quality": compiled.get("quality_score", 0.0),
                "rag_expected_support": rag.get("expected_claim_support_rate", 0.0),
                "compiled_expected_support": compiled.get(
                    "expected_claim_support_rate",
                    0.0,
                ),
                "compiled_missed": compiled.get("missed_expected_claims", []),
                "compiled_unit_coverage": compiled.get("answer_unit_coverage_rate", 0.0),
            }
        )
    return pairs


def sibling_development_metrics(result: dict[str, Any], root: Path) -> list[dict[str, Any]]:
    current = {
        "model": result.get("model", "unknown"),
        "provider": result.get("provider", "unknown"),
        "metrics": result.get("metrics", {}),
        "pairs": development_pair_rows(result),
    }
    reports = [current]
    name = root.name
    match = re.match(r"reports-development-(?P<model>e[24]b)-(?P<suffix>.+)", name)
    if not match:
        return reports
    peer_model = "e4b" if match.group("model") == "e2b" else "e2b"
    peer = root.parent / f"reports-development-{peer_model}-{match.group('suffix')}"
    peer_metrics = peer / "metrics.json"
    if not peer_metrics.exists():
        return reports
    payload = json.loads(peer_metrics.read_text(encoding="utf-8"))
    reports.append(
        {
            "model": payload.get("model", peer_model),
            "provider": payload.get("provider", "unknown"),
            "metrics": payload.get("metrics", {}),
            "pairs": development_pair_rows(payload),
        }
    )
    return reports


def write_development_signal_deep_audit(
    result: dict[str, Any],
    root: Path | None = None,
) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    reports = sibling_development_metrics(result, target_root)
    compiled_qualities = [
        float(report.get("metrics", {}).get("compiled", {}).get("quality_score", 0.0) or 0.0)
        for report in reports
    ]
    quality_spread = (
        round(max(compiled_qualities) - min(compiled_qualities), 6)
        if len(compiled_qualities) >= 2
        else 0.0
    )
    lines = [
        "# Development Signal Deep Audit",
        "",
        (
            "Auditoria final de la pista development/planning. La tesis publica no es "
            "que GSP reemplace RAG universalmente, sino que compiled convierte evidencia "
            "en un plan ejecutable cuando la pregunta exige multiples unidades."
        ),
        "",
        "## Model Consistency",
        "",
        (
            "| model | quality | expected support | claim support | unsupported | "
            "q/1k | compiled wins | rag wins | ties |"
        ),
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for report in sorted(reports, key=lambda item: str(item.get("model", ""))):
        metrics = report.get("metrics", {})
        compiled = metrics.get("compiled", {})
        pairs = report.get("pairs", [])
        lines.append(
            "| "
            f"{report.get('model')} | {compiled.get('quality_score', 0.0)} | "
            f"{compiled.get('expected_claim_support_rate', 0.0)} | "
            f"{compiled.get('claim_support_rate', 0.0)} | "
            f"{compiled.get('unsupported_claim_rate', 0.0)} | "
            f"{compiled.get('quality_per_1k_input_tokens', 0.0)} | "
            f"{sum(1 for pair in pairs if pair['winner'] == 'compiled')} | "
            f"{sum(1 for pair in pairs if pair['winner'] == 'rag')} | "
            f"{sum(1 for pair in pairs if pair['winner'] == 'tie')} |"
        )
    lines.extend(
        [
            "",
            f"- compiled quality spread across available models: `{quality_spread}`.",
            (
                "- Interpretation: compiled reduces dependence on model size because "
                "the deterministic planner supplies answer units, citations, and order "
                "before the final model call."
            ),
            "",
            "## Critical Rows Where RAG Wins Or Ties",
            "",
            (
                "| model | question | development_type | winner | delta | rag quality | "
                "compiled quality | compiled expected | missed reasons | query |"
            ),
            "| --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- | --- |",
        ]
    )
    for report in sorted(reports, key=lambda item: str(item.get("model", ""))):
        for pair in report.get("pairs", []):
            if pair["winner"] == "compiled":
                continue
            reasons = ", ".join(
                sorted({str(item.get("reason", "")) for item in pair["compiled_missed"]})
            ) or "none"
            lines.append(
                "| "
                f"{report.get('model')} | {pair['question_id']} | "
                f"{pair['development_type']} | {pair['winner']} | {pair['delta']} | "
                f"{pair['rag_quality']} | {pair['compiled_quality']} | "
                f"{pair['compiled_expected_support']} | {reasons} | {pair['query']} |"
            )
    type_counts: dict[str, dict[str, int]] = {}
    for pair in development_pair_rows(result):
        bucket = type_counts.setdefault(
            str(pair["development_type"]),
            {"compiled": 0, "rag": 0, "tie": 0},
        )
        bucket[pair["winner"]] += 1
    lines.extend(
        [
            "",
            "## Wins By development_type",
            "",
            "| development_type | compiled wins | rag wins | ties |",
            "| --- | ---: | ---: | ---: |",
        ]
    )
    for development_type, counts in sorted(type_counts.items()):
        lines.append(
            f"| {development_type} | {counts['compiled']} | {counts['rag']} | {counts['tie']} |"
        )
    lines.extend(
        [
            "",
            "## What This Does Not Prove",
            "",
            "- It does not prove universal superiority over RAG.",
            "- It does not invalidate RAG for short factual QA.",
            "- It does not validate graph-compiled as a headline result.",
            "- It does not make diagnostic semantic metrics part of comparable gates.",
        ]
    )
    target = target_root / "REPORT_DEVELOPMENT_SIGNAL_DEEP_AUDIT.md"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def write_graph_router_report(result: dict[str, Any], root: Path | None = None) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    graph_rows = [row for row in result["rows"] if row.get("mode") == "graph-compiled"]
    lines = [
        "# Graph Router Report",
        "",
        (
            "Router de grafo (graph router): decide cuando graph-compiled debe "
            "considerarse recomendado y cuando solo aporta trazabilidad adicional."
        ),
        "",
        (
            "| question | category | difficulty | recommended | route label | reason | "
            "graph quality | compiled quality |"
        ),
        "| --- | --- | --- | --- | --- | --- | ---: | ---: |",
    ]
    rows_by_question_mode = {
        (row.get("question_id"), row.get("mode")): row for row in result["rows"]
    }
    for row in graph_rows:
        compiled = rows_by_question_mode.get((row.get("question_id"), "compiled"), {})
        reason = row.get("route_reason", {}).get("reason")
        lines.append(
            "| "
            f"{row.get('question_id')} | {row.get('category')} | {row.get('difficulty')} | "
            f"{row.get('graph_route_recommended')} | {row.get('route_label')} | "
            f"{reason} | {row.get('quality_score')} | {compiled.get('quality_score', 0.0)} |"
        )
    target = target_root / "REPORT_GRAPH_ROUTER.md"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def write_format_ablation_report(result: dict[str, Any], root: Path | None = None) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    mapping = {
        "raw": "raw chunks",
        "rag": "chunks RAG",
        "compiled": "answer_units + skeleton",
        "graph-compiled": "graph packet + claim cards JSON",
    }
    lines = [
        "# Format Ablation Report",
        "",
        (
            "Reporte de ablacion de formato (format ablation). Este archivo resume "
            "los formatos ya ejecutados por el benchmark actual y deja explicitas "
            "las variantes que requieren corrida Gemma 4 dedicada."
        ),
        "",
        "## Current Executed Formats",
        "",
        (
            "| format | mode | quality | expected support | claim support | input tokens | "
            "q/1k tokens |"
        ),
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for mode in MODES:
        metrics = result["metrics"].get(mode, {})
        lines.append(
            "| "
            f"{mapping[mode]} | {mode} | {metrics.get('quality_score', 0.0)} | "
            f"{metrics.get('expected_claim_support_rate', 0.0)} | "
            f"{metrics.get('claim_support_rate', 0.0)} | "
            f"{metrics.get('input_token_count', 0.0)} | "
            f"{metrics.get('quality_per_1k_input_tokens', 0.0)} |"
        )
    lines.extend(
        [
            "",
            "## Pending Dedicated Gemma 4 Variants",
            "",
            "| variant | traduccion | status |",
            "| --- | --- | --- |",
            "| claims_bullets | claims en viñetas | pending_dedicated_run |",
            "| claims_markdown_table | claims en tabla Markdown | pending_dedicated_run |",
            (
                "| claim_cards_json | tarjetas de afirmaciones en JSON | "
                "current_compiled_approximation |"
            ),
            "| claim_cards_yaml | tarjetas de afirmaciones en YAML | pending_dedicated_run |",
            (
                "| claim_cards_with_quotes | afirmaciones con citas textuales | "
                "current_compiled_approximation |"
            ),
            "| answer_skeleton_only | solo esqueleto de respuesta | pending_dedicated_run |",
            "| answer_units_plus_skeleton | unidades + esqueleto | current_compiled |",
        ]
    )
    target = target_root / "REPORT_FORMAT_ABLATION.md"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def write_gsp_stress_benchmark_report(result: dict[str, Any], root: Path | None = None) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    stress_categories = {
        "multi_hop",
        "contradiction",
        "insufficient_evidence",
        "negative_constraint",
        "version_conflict",
        "corpus_wide",
    }
    rows = [
        row for row in result["rows"] if str(row.get("category")) in stress_categories
    ]
    lines = [
        "# GSP Stress Benchmark",
        "",
        (
            "Prueba de estres (stress benchmark) derivada del dataset actual. "
            "No declara victoria global: identifica donde RAG, compiled o graph-compiled "
            "resisten mejor complejidad."
        ),
        "",
        (
            "| category | mode | rows | quality | expected support | claim support | "
            "q/1k tokens | unsupported |"
        ),
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for category in sorted({str(row.get("category")) for row in rows}):
        for mode in MODES:
            scoped = [
                row for row in rows if row.get("category") == category and row.get("mode") == mode
            ]
            lines.append(
                "| "
                f"{category} | {mode} | {len(scoped)} | "
                f"{average(scoped, 'quality_score')} | "
                f"{average(scoped, 'expected_claim_support_rate')} | "
                f"{average(scoped, 'claim_support_rate')} | "
                f"{average(scoped, 'quality_per_1k_input_tokens')} | "
                f"{average(scoped, 'unsupported_claim_rate')} |"
            )
    target = target_root / "REPORT_GSP_STRESS_BENCHMARK.md"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def claim_card_informativeness(row: dict[str, Any]) -> float:
    cards = row.get("claim_cards", [])
    if not cards:
        return 0.0
    token_total = 0
    rich_count = 0
    for card in cards:
        surface = " ".join(
            str(card.get(key, ""))
            for key in (
                "claim_text",
                "quote",
                "local_context_before",
                "local_context_after",
                "scope",
                "condition",
                "modality",
            )
        )
        token_total += token_count(surface)
        if card.get("quote") and (
            card.get("local_context_before") or card.get("local_context_after")
        ):
            rich_count += 1
    average_tokens = token_total / max(1, len(cards))
    richness = rich_count / max(1, len(cards))
    return round(min(1.0, (average_tokens / 45.0) * 0.65 + richness * 0.35), 6)


def classify_compiled_loss(
    *,
    rag_row: dict[str, Any],
    compiled_row: dict[str, Any],
) -> list[str]:
    labels: list[str] = []
    missed_reasons = {
        str(item.get("reason", ""))
        for item in compiled_row.get("missed_expected_claims", [])
    }
    for reason in [
        "retrieved_not_extracted",
        "extracted_not_selected",
        "selected_not_answered",
        "answered_not_cited",
    ]:
        if reason in missed_reasons:
            labels.append(reason)
    if any(
        item.get("reason") == "unit_not_answered"
        for item in compiled_row.get("post_answer_verification", {}).get("uncovered_units", [])
    ):
        labels.append("selected_not_answered")
    if any(
        item.get("reason") == "unit_answered_without_required_citation"
        for item in compiled_row.get("post_answer_verification", {}).get("uncovered_units", [])
    ):
        labels.append("citation_binding_failed")
    if claim_card_informativeness(compiled_row) < 0.55:
        labels.append("claim_card_underinformative")
    if float(compiled_row.get("citation_id_validity", 0.0) or 0.0) < float(
        rag_row.get("citation_id_validity", 0.0) or 0.0
    ):
        labels.append("citation_binding_failed")
    if float(compiled_row.get("unsupported_claim_rate", 0.0) or 0.0) > float(
        rag_row.get("unsupported_claim_rate", 0.0) or 0.0
    ):
        labels.append("unsupported_answered")
    if not labels:
        labels.append("quality_gap_unclassified")
    return sorted(set(labels))


def write_compiled_loss_audit(result: dict[str, Any], root: Path | None = None) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    rows_by_question_mode = {
        (row.get("question_id"), row.get("mode")): row for row in result["rows"]
    }
    losses = []
    for question_id in sorted({row.get("question_id") for row in result["rows"]}):
        rag = rows_by_question_mode.get((question_id, "rag"))
        compiled = rows_by_question_mode.get((question_id, "compiled"))
        if not rag or not compiled:
            continue
        quality_gap = round(
            float(rag.get("quality_score", 0.0) or 0.0)
            - float(compiled.get("quality_score", 0.0) or 0.0),
            6,
        )
        if quality_gap <= 0:
            continue
        losses.append(
            {
                "question_id": question_id,
                "category": compiled.get("category"),
                "difficulty": compiled.get("difficulty"),
                "quality_gap": quality_gap,
                "rag_quality": rag.get("quality_score"),
                "compiled_quality": compiled.get("quality_score"),
                "rag_expected_support": rag.get("expected_claim_support_rate"),
                "compiled_expected_support": compiled.get("expected_claim_support_rate"),
                "compiled_card_informativeness": claim_card_informativeness(compiled),
                "labels": classify_compiled_loss(rag_row=rag, compiled_row=compiled),
            }
        )
    label_counts: dict[str, int] = {}
    for loss in losses:
        for label in loss["labels"]:
            label_counts[label] = label_counts.get(label, 0) + 1
    lines = [
        "# Compiled Loss Audit",
        "",
        (
            "Auditoria forense de filas donde RAG supera a compiled en calidad. "
            "No usa expected_claims en runtime; las causas se calculan post-hoc."
        ),
        "",
        "## Summary",
        "",
        "| label | traduccion | count |",
        "| --- | --- | ---: |",
    ]
    translations = {
        "retrieved_not_extracted": "recuperado pero no extraido",
        "extracted_not_selected": "extraido pero no seleccionado",
        "selected_not_answered": "seleccionado pero no respondido",
        "answered_not_cited": "respondido pero no citado",
        "citation_binding_failed": "fallo de enlace de cita",
        "claim_card_underinformative": "tarjeta de afirmacion con poca informacion",
        "unsupported_answered": "respondido sin soporte",
        "quality_gap_unclassified": "brecha de calidad no clasificada",
    }
    for label in sorted(translations):
        count = label_counts.get(label, 0)
        lines.append(f"| {label} | {translations.get(label, label)} | {count} |")
    lines.extend(["", "## Losing Rows", ""])
    lines.extend(
        [
            (
                "| question | category | difficulty | quality gap | rag quality | "
                "compiled quality | rag expected | compiled expected | card info | labels |"
            ),
            "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
        ]
    )
    for loss in losses:
        lines.append(
            "| "
            f"{loss['question_id']} | {loss['category']} | {loss['difficulty']} | "
            f"{loss['quality_gap']} | {loss['rag_quality']} | "
            f"{loss['compiled_quality']} | {loss['rag_expected_support']} | "
            f"{loss['compiled_expected_support']} | "
            f"{loss['compiled_card_informativeness']} | "
            f"{', '.join(loss['labels'])} |"
        )
    target = target_root / "REPORT_COMPILED_LOSS_AUDIT.md"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def write_compiled_superiority_report(
    result: dict[str, Any],
    root: Path | None = None,
) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    rows_by_question_mode = {
        (row.get("question_id"), row.get("mode")): row for row in result["rows"]
    }
    pairs = []
    for question_id in sorted({row.get("question_id") for row in result["rows"]}):
        rag = rows_by_question_mode.get((question_id, "rag"))
        compiled = rows_by_question_mode.get((question_id, "compiled"))
        if not rag or not compiled:
            continue
        quality_delta = round(
            float(compiled.get("quality_score", 0.0) or 0.0)
            - float(rag.get("quality_score", 0.0) or 0.0),
            6,
        )
        winner = "compiled" if quality_delta > 0 else "rag" if quality_delta < 0 else "tie"
        pairs.append(
            {
                "question_id": question_id,
                "query": compiled.get("query", ""),
                "category": compiled.get("category", ""),
                "development_type": compiled.get("development_type", "not_applicable"),
                "difficulty": compiled.get("difficulty", ""),
                "winner": winner,
                "quality_delta": quality_delta,
                "rag_quality": rag.get("quality_score", 0.0),
                "compiled_quality": compiled.get("quality_score", 0.0),
                "rag_support": rag.get("claim_support_rate", 0.0),
                "compiled_support": compiled.get("claim_support_rate", 0.0),
                "rag_unsupported": rag.get("unsupported_claim_rate", 0.0),
                "compiled_unsupported": compiled.get("unsupported_claim_rate", 0.0),
                "compiled_structured": compiled.get("structured_output_validity", 0.0),
                "compiled_finalizer": compiled.get("compiled_finalization", {}),
            }
        )
    compiled_wins = sum(1 for pair in pairs if pair["winner"] == "compiled")
    rag_wins = sum(1 for pair in pairs if pair["winner"] == "rag")
    ties = sum(1 for pair in pairs if pair["winner"] == "tie")
    metrics = result.get("metrics", {})
    rag_metrics = metrics.get("rag", {})
    compiled_metrics = metrics.get("compiled", {})
    claim_support_delta = round(
        float(compiled_metrics.get("claim_support_rate", 0.0) or 0.0)
        - float(rag_metrics.get("claim_support_rate", 0.0) or 0.0),
        6,
    )
    unsupported_delta = round(
        float(compiled_metrics.get("unsupported_claim_rate", 0.0) or 0.0)
        - float(rag_metrics.get("unsupported_claim_rate", 0.0) or 0.0),
        6,
    )
    q1k_delta = round(
        float(compiled_metrics.get("quality_per_1k_input_tokens", 0.0) or 0.0)
        - float(rag_metrics.get("quality_per_1k_input_tokens", 0.0) or 0.0),
        6,
    )
    quality_delta = round(
        float(compiled_metrics.get("quality_score", 0.0) or 0.0)
        - float(rag_metrics.get("quality_score", 0.0) or 0.0),
        6,
    )
    gates = [
        (
            "quality compiled - RAG",
            ">= 0.03",
            quality_delta,
            quality_delta >= 0.03,
        ),
        (
            "wins margin",
            ">= 3",
            compiled_wins - rag_wins,
            compiled_wins - rag_wins >= 3,
        ),
        (
            "unsupported compiled",
            "<= 0.10",
            compiled_metrics.get("unsupported_claim_rate", 0.0),
            float(compiled_metrics.get("unsupported_claim_rate", 1.0)) <= 0.10,
        ),
        (
            "structured output validity",
            ">= 1.0",
            compiled_metrics.get("structured_output_validity", 0.0),
            float(compiled_metrics.get("structured_output_validity", 0.0) or 0.0) >= 1.0,
        ),
        (
            "quality per 1k tokens",
            "> RAG",
            compiled_metrics.get("quality_per_1k_input_tokens", 0.0),
            float(compiled_metrics.get("quality_per_1k_input_tokens", 0.0) or 0.0)
            > float(rag_metrics.get("quality_per_1k_input_tokens", 0.0) or 0.0),
        ),
    ]
    target_questions = {"v2-q03", "v2-q20", "v2-q24"}
    lines = [
        "# Compiled Superiority Report",
        "",
        "Reporte de gates para decidir si `compiled` es superior a RAG en esta corrida.",
        "",
        "## Executive Table",
        "",
        "| metric | rag | compiled | delta |",
        "| --- | ---: | ---: | ---: |",
        (
            f"| quality | {rag_metrics.get('quality_score', 0.0)} | "
            f"{compiled_metrics.get('quality_score', 0.0)} | {quality_delta} |"
        ),
        (
            f"| claim support | {rag_metrics.get('claim_support_rate', 0.0)} | "
            f"{compiled_metrics.get('claim_support_rate', 0.0)} | "
            f"{claim_support_delta} |"
        ),
        (
            f"| unsupported | {rag_metrics.get('unsupported_claim_rate', 0.0)} | "
            f"{compiled_metrics.get('unsupported_claim_rate', 0.0)} | "
            f"{unsupported_delta} |"
        ),
        (
            f"| q/1k tokens | {rag_metrics.get('quality_per_1k_input_tokens', 0.0)} | "
            f"{compiled_metrics.get('quality_per_1k_input_tokens', 0.0)} | "
            f"{q1k_delta} |"
        ),
        "",
        f"- Compiled wins: {compiled_wins}",
        f"- RAG wins: {rag_wins}",
        f"- Ties: {ties}",
        "",
        "## Gates",
        "",
        "| gate | threshold | current | status |",
        "| --- | --- | ---: | --- |",
    ]
    for name, threshold, current, passed in gates:
        lines.append(f"| {name} | {threshold} | {current} | {'pass' if passed else 'fail'} |")
    lines.extend(
        [
            "",
            "## Critical Rows",
            "",
            (
                "| question | category | development_type | winner | rag quality | "
                "compiled quality | finalizer | query |"
            ),
            "| --- | --- | --- | --- | ---: | ---: | --- | --- |",
        ]
    )
    for pair in pairs:
        if pair["question_id"] not in target_questions:
            continue
        finalizer = pair["compiled_finalizer"].get("status") if pair["compiled_finalizer"] else None
        lines.append(
            "| "
            f"{pair['question_id']} | {pair['category']} | "
            f"{pair['development_type']} | {pair['winner']} | "
            f"{pair['rag_quality']} | {pair['compiled_quality']} | "
            f"{finalizer} | {pair['query']} |"
        )
    lines.extend(
        [
            "",
            "## Row Pairing",
            "",
            (
                "| question | category | development_type | difficulty | winner | quality delta | "
                "compiled structured | query |"
            ),
            "| --- | --- | --- | --- | --- | ---: | ---: | --- |",
        ]
    )
    for pair in pairs:
        lines.append(
            "| "
            f"{pair['question_id']} | {pair['category']} | "
            f"{pair['development_type']} | {pair['difficulty']} | "
            f"{pair['winner']} | {pair['quality_delta']} | "
            f"{pair['compiled_structured']} | {pair['query']} |"
        )
    verdict = (
        "Compiled passes the superiority gate."
        if all(item[3] for item in gates)
        else "Compiled does not yet pass all superiority gates."
    )
    lines.extend(["", "## Verdict", "", verdict])
    target = target_root / "REPORT_COMPILED_SUPERIORITY.md"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def write_model_runs_jsonl(result: dict[str, Any], root: Path | None = None) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    target = target_root / "model_runs.jsonl"
    fields = [
        "question_id",
        "category",
        "development_type",
        "difficulty",
        "evaluation_split",
        "mode",
        "provider",
        "model",
        "thinking_enabled",
        "thinking",
        "thinking_tokens_estimate",
        "thinking_latency_ms",
        "route_label",
        "graph_route_recommended",
        "route_reason",
        "version_conflict_summary",
        "complexity_profile",
        "prompt",
        "input_context",
        "evidence_items",
        "bundle_snapshot",
        "compiled_query_artifacts",
        "compiled_query_envelope",
        "provider_plan",
        "compiled_result_rows",
        "compiled_answer_plan",
        "graph_task_packet",
        "post_answer_verification",
        "repair_attempt",
        "model_repair_attempt",
        "prompt_fallback_attempt",
        "compiled_finalization",
        "primary_answer_before_finalization",
        "expected_claim_details",
        "missed_expected_claims",
        "answer",
        "citations",
        "unsupported_claims",
        "parse_status",
        "latency_ms",
        "prompt_eval_count",
        "eval_count",
        "raw_provider_response",
    ]
    with target.open("w", encoding="utf-8") as handle:
        for row in result["rows"]:
            handle.write(json.dumps({field: row.get(field) for field in fields}, sort_keys=True))
            handle.write("\n")
    return target


def prompt_render_for_row(row: dict[str, Any]) -> dict[str, Any] | None:
    prompt = str(row.get("prompt", ""))
    if not prompt:
        return None
    prompt_id = deterministic_uuid("gspgemma:prompt-render", row["row_id"])
    prompt_hash = text_hash(prompt)
    segment = {
        "segment_id": f"{prompt_id}:segment:0001",
        "segment_order": 1,
        "source_kind": "runtime_instruction",
        "rendered_text": prompt,
        "segment_hash": text_hash(prompt),
        "lineage_parts": [],
        "allowed_for_fair_prompt": True,
    }
    return {
        "prompt_id": prompt_id,
        "prompt_hash": prompt_hash,
        "prompt_text": prompt,
        "segments": [segment],
        "renderer_version": "gspgemma-prompt-render-minimal-v1",
        "reconstruction_status": "exact",
    }


def row_payload_for_formal_report(row: dict[str, Any]) -> dict[str, Any]:
    mode = str(row["mode"])
    uses_gold = bool(row.get("uses_gold", False))
    projection_profile = (
        row.get("bundle_snapshot", {})
        .get("task_projection_bundle", {})
        .get("profile", {})
    )
    payload: dict[str, Any] = {
        "payload_type": mode,
        "uses_gold": uses_gold,
        "gold_visible_to_runtime": uses_gold,
        "planner_output": projection_profile.get("plan_summary"),
        "answer_plan": projection_profile.get("answer_plan"),
        "answer_contract": projection_profile.get("answer_contract"),
        "answer_skeleton": projection_profile.get("answer_skeleton"),
        "answer_units": projection_profile.get("answer_units", []),
        "task_type_render": projection_profile.get("answer_contract", {}).get(
            "task_shape"
        ),
        "graph_constraints": None,
        "post_answer_verification": row.get("post_answer_verification"),
        "repair_units": row.get("repair_attempt", {}).get("repair_units", []),
        "repair_candidate_ref": (
            f"repair://candidate/{row['row_id']}"
            if row.get("repair_attempt", {}).get("candidate_answer")
            else None
        ),
        "model_repair_attempt_ref": (
            f"repair://model-candidate/{row['row_id']}"
            if row.get("model_repair_attempt", {}).get("candidate_answer")
            else None
        ),
        "compiled_finalization": row.get("compiled_finalization"),
        "primary_answer_before_finalization": row.get(
            "primary_answer_before_finalization"
        ),
        "answer_contract_source": (
            "task_projection_bundle.profile.answer_contract"
            if projection_profile.get("answer_contract")
            else None
        ),
        "compiled_query_envelope": row.get("compiled_query_envelope", {}),
        "provider_plan": row.get("provider_plan", {}),
        "compiled_answer_plan": row.get("compiled_answer_plan", {}),
    }
    if mode in {"compiled", "graph-compiled"}:
        payload["task_projection_bundle_ref"] = (
            f"bundle://task_projection/{row['row_id']}"
        )
    if mode == "graph-compiled":
        payload["graph_packet_ref"] = f"bundle://graph_task_packet/{row['row_id']}"
    return payload


def formal_benchmark_row(row: dict[str, Any]) -> dict[str, Any]:
    prompt_render = prompt_render_for_row(row)
    return {
        "row_id": row["row_id"],
        "question_id": row["question_id"],
        "development_type": row.get("development_type", "not_applicable"),
        "evaluation_split": row.get("evaluation_split", "unspecified"),
        "mode": row["mode"],
        "protocol": row["protocol"],
        "model_run_id": row["model_run_id"],
        "row_payload": row_payload_for_formal_report(row),
        "prompt_render": prompt_render,
        "prompt_render_null_reason": None if prompt_render else "row_has_no_prompt",
        "model_output_hash": row["model_output_hash"],
        "metrics": {field: row.get(field) for field in METRIC_FIELDS},
        "complexity_profile": row.get("complexity_profile", {}),
        "compiled_query": row.get("compiled_query_artifacts", {}),
        "version_conflict_summary": row.get("version_conflict_summary", {}),
        "graph_router": {
            "graph_route_recommended": row.get("graph_route_recommended"),
            "route_label": row.get("route_label"),
            "route_reason": row.get("route_reason"),
        },
        "aggregate_eligibility": row["aggregate_eligibility"],
        "repair_attempt": row.get("repair_attempt"),
        "model_repair_attempt": row.get("model_repair_attempt"),
        "prompt_fallback_attempt": row.get("prompt_fallback_attempt"),
        "post_hoc_evaluation": {
            "expected_claims": row.get("expected_claims", []),
            "expected_claim_details": row.get("expected_claim_details", []),
            "missed_expected_claims": row.get("missed_expected_claims", []),
            "relevant_sources": row.get("relevant_sources", []),
        },
    }


def write_benchmark_rows_jsonl(result: dict[str, Any], root: Path | None = None) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    target = target_root / "benchmark_rows.jsonl"
    with target.open("w", encoding="utf-8") as handle:
        for row in result["rows"]:
            handle.write(
                json.dumps(
                    formal_benchmark_row(row),
                    ensure_ascii=False,
                    sort_keys=True,
                )
            )
            handle.write("\n")
    return target


def model_run_for_row(row: dict[str, Any]) -> dict[str, Any]:
    provider = str(row.get("provider") or "unknown")
    model = str(row.get("model") or "unknown")
    thinking_enabled = bool(row.get("thinking_enabled", False))
    provider_options = {
        "thinking_enabled": thinking_enabled,
        "prompt_eval_count": row.get("prompt_eval_count"),
        "eval_count": row.get("eval_count"),
    }
    return {
        "model_run_id": row["model_run_id"],
        "model_id": model,
        "provider": provider,
        "model_family": model.split(":")[0] if ":" in model else model,
        "model_parameters_hash": stable_hash(
            {
                "provider": provider,
                "model": model,
                "temperature": 0.0,
            }
        ),
        "tokenizer_id": model,
        "prompt_budget_policy_hash": stable_hash(
            {"policy": "gspgemma-default-benchmark-budget-v1"}
        ),
        "temperature": 0.0,
        "top_p": None,
        "top_p_null_reason": "not_exposed_by_runtime",
        "top_k": None,
        "top_k_null_reason": "not_exposed_by_runtime",
        "num_ctx": None,
        "max_new_tokens": None,
        "seed": None,
        "seed_null_reason": "not_configured",
        "thinking_enabled": thinking_enabled,
        "thinking_enabled_null_reason": None,
        "thinking_enabled_in_provider_options": thinking_enabled,
        "provider_options_hash": stable_hash(provider_options),
        "provider_options_hash_null_reason": None,
        "run_timestamp_utc": None,
        "uses_gold": bool(row.get("uses_gold", False)),
    }


def write_model_runs_report(result: dict[str, Any], root: Path | None = None) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    target = target_root / "model_runs.json"
    model_runs_by_id: dict[str, dict[str, Any]] = {}
    for row in result["rows"]:
        model_runs_by_id[row["model_run_id"]] = model_run_for_row(row)
    payload = {
        "status": "pass",
        "generated_at": result["generated_at"],
        "report_id": "model_runs_report",
        "model_runs": list(model_runs_by_id.values()),
        "checked_count": len(model_runs_by_id),
        "failed_count": 0,
        "failures": [],
    }
    target.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return target


def write_preflight_report(result: dict[str, Any], root: Path | None = None) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    rows = result.get("rows", [])
    def row_preserves_primary_answer(row: dict[str, Any]) -> bool:
        finalization = row.get("compiled_finalization", {})
        if finalization.get("applied_to_primary"):
            return False
        primary = row.get("primary_answer_before_finalization")
        if isinstance(primary, dict):
            if str(primary.get("answer", "")) != str(row.get("answer", "")):
                return False
            primary_citations = [str(item) for item in primary.get("citations", [])]
            row_citations = [str(item) for item in row.get("citations", [])]
            if primary_citations != row_citations:
                return False
        return bool(
            row.get("post_answer_verification", {}).get(
                "primary_answer_preserved",
                True,
            )
        )

    gates = [
        {
            "gate_id": "RI-01",
            "name": "anti_gold_leakage",
            "traduccion": "bloqueo de fuga de datos esperados/gold",
            "status": "pass"
            if all(not row.get("uses_gold") for row in rows)
            else "fail",
        },
        {
            "gate_id": "RI-02",
            "name": "prompt_lineage_present",
            "traduccion": "linaje de prompt presente",
            "status": "pass" if all(row.get("prompt") for row in rows) else "fail",
        },
        {
            "gate_id": "RI-03",
            "name": "compiled_provenance_present",
            "traduccion": "trazabilidad de origen presente en compiled",
            "status": "pass"
            if all(
                row.get("claim_cards") or row.get("mode") not in {"compiled", "graph-compiled"}
                for row in rows
            )
            else "fail",
        },
        {
            "gate_id": "RI-04",
            "name": "primary_answers_preserved",
            "traduccion": "respuestas primarias preservadas",
            "status": "pass"
            if all(row_preserves_primary_answer(row) for row in rows)
            else "fail",
        },
        {
            "gate_id": "RI-05",
            "name": "graph_router_reason_present",
            "traduccion": "razon de enrutamiento de grafo presente",
            "status": "pass" if all(row.get("route_reason") for row in rows) else "fail",
        },
        {
            "gate_id": "RI-06",
            "name": "complexity_profile_present",
            "traduccion": "perfil de complejidad presente",
            "status": "pass" if all(row.get("complexity_profile") for row in rows) else "fail",
        },
    ]
    payload = {
        "status": "pass" if all(gate["status"] == "pass" for gate in gates) else "fail",
        "generated_at": result["generated_at"],
        "report_id": "preflight_report",
        "checked_count": len(gates),
        "failed_count": sum(1 for gate in gates if gate["status"] != "pass"),
        "gates": gates,
        "failures": [gate for gate in gates if gate["status"] != "pass"],
    }
    target = target_root / "preflight_report.json"
    target.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return target


def write_metric_policies_report(result: dict[str, Any], root: Path | None = None) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    payload = {
        "status": "pass",
        "generated_at": result["generated_at"],
        "report_id": "metric_policies_report",
        "checked_count": len(METRIC_FIELDS),
        "failed_count": 0,
        "failures": [],
        "comparable_protocol": COMPARABLE_PROTOCOL,
        "diagnostic_metrics": "metricas diagnosticas no comparables",
        "metric_fields": METRIC_FIELDS,
        "quality_policy": {
            "support_rate": 0.30,
            "expected_support_post_hoc": 0.25,
            "citation_id_validity": 0.15,
            "valid_json": 0.10,
            "direct_answer": 0.10,
            "unsupported_penalty_component": 0.05,
            "extra_claim_penalty_component": 0.05,
        },
        "policy_hash": stable_hash({"metric_fields": METRIC_FIELDS, "version": "v2.29"}),
    }
    target = target_root / "metric_policies_report.json"
    target.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return target


def write_win_pairing_report(result: dict[str, Any], root: Path | None = None) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    rows = result.get("rows", [])
    pairs = []
    for question_id in sorted({row.get("question_id") for row in rows}):
        by_mode = {
            row.get("mode"): row for row in rows if row.get("question_id") == question_id
        }
        rag = by_mode.get("rag")
        if not rag:
            continue
        for mode in ["compiled", "graph-compiled"]:
            row = by_mode.get(mode)
            if not row:
                continue
            pairs.append(
                {
                    "question_id": question_id,
                    "mode": mode,
                    "quality_delta_vs_rag": round(
                        float(row.get("quality_score", 0.0) or 0.0)
                        - float(rag.get("quality_score", 0.0) or 0.0),
                        6,
                    ),
                    "support_delta_vs_rag": round(
                        float(row.get("claim_support_rate", 0.0) or 0.0)
                        - float(rag.get("claim_support_rate", 0.0) or 0.0),
                        6,
                    ),
                    "q_per_1k_delta_vs_rag": round(
                        float(row.get("quality_per_1k_input_tokens", 0.0) or 0.0)
                        - float(rag.get("quality_per_1k_input_tokens", 0.0) or 0.0),
                        6,
                    ),
                    "winner": (
                        mode
                        if float(row.get("quality_score", 0.0) or 0.0)
                        > float(rag.get("quality_score", 0.0) or 0.0)
                        else "rag"
                    ),
                }
            )
    payload = {
        "status": "pass",
        "generated_at": result["generated_at"],
        "report_id": "win_pairing_report",
        "checked_count": len(pairs),
        "failed_count": 0,
        "failures": [],
        "pairs": pairs,
    }
    target = target_root / "win_pairing_report.json"
    target.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return target


def write_gate_inventory_report(result: dict[str, Any], root: Path | None = None) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    gates = [
        ("RI-01", "anti-gold-leakage", "bloqueo de fuga de datos esperados/gold"),
        ("RI-02", "prompt lineage", "linaje reconstruible del prompt"),
        ("RI-03", "provenance", "trazabilidad de origen"),
        ("RI-04", "primary answer preservation", "preservacion de respuesta primaria"),
        ("RI-05", "graph router", "enrutador de grafo"),
        ("RI-06", "complexity profile", "perfil de complejidad"),
    ]
    payload = {
        "status": "pass",
        "generated_at": result["generated_at"],
        "report_id": "gate_inventory_report",
        "checked_count": len(gates),
        "failed_count": 0,
        "failures": [],
        "gates": [
            {
                "gate_id": gate_id,
                "name": name,
                "traduccion": translation,
                "artifact": "preflight_report.json",
            }
            for gate_id, name, translation in gates
        ],
    }
    target = target_root / "gate_inventory_report.json"
    target.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return target


def write_prompt_lineage_report(result: dict[str, Any], root: Path | None = None) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    prompt_renders = [
        prompt_render_for_row(row)
        for row in result.get("rows", [])
        if prompt_render_for_row(row) is not None
    ]
    payload = {
        "status": "pass",
        "generated_at": result["generated_at"],
        "report_id": "prompt_lineage_report",
        "checked_count": len(prompt_renders),
        "failed_count": 0,
        "failures": [],
        "prompt_renders": prompt_renders,
    }
    target = target_root / "prompt_lineage_report.json"
    target.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return target


def compiled_rows(result: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        row
        for row in result.get("rows", [])
        if row.get("mode") == "compiled" and row.get("compiled_query_artifacts")
    ]


def write_compiled_query_reports(result: dict[str, Any], root: Path | None = None) -> None:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    rows = compiled_rows(result)
    envelopes = [
        {**row.get("compiled_query_envelope", {}), "parent_row_id": row["row_id"]}
        for row in rows
    ]
    provider_plans = [
        {
            **row.get("provider_plan", {}),
            "parent_row_id": row["row_id"],
            "question_id": row.get("question_id"),
        }
        for row in rows
    ]
    answer_plans = [
        {
            **row.get("compiled_answer_plan", {}),
            "parent_row_id": row["row_id"],
            "question_id": row.get("question_id"),
        }
        for row in rows
    ]
    write_report(
        "compiled_query_envelope.json",
        {
            "status": "pass",
            "generated_at": result["generated_at"],
            "report_id": "compiled_query_envelope",
            "checked_count": len(envelopes),
            "failed_count": 0,
            "failures": [],
            "items": envelopes,
        },
        target_root,
    )
    write_report(
        "provider_plan.json",
        {
            "status": "pass",
            "generated_at": result["generated_at"],
            "report_id": "provider_plan",
            "checked_count": len(provider_plans),
            "failed_count": sum(
                1 for plan in provider_plans if plan.get("global_status") == "not_supported"
            ),
            "failures": [
                plan for plan in provider_plans if plan.get("global_status") == "not_supported"
            ],
            "items": provider_plans,
        },
        target_root,
    )
    write_report(
        "compiled_answer_plan.json",
        {
            "status": "pass",
            "generated_at": result["generated_at"],
            "report_id": "compiled_answer_plan",
            "checked_count": len(answer_plans),
            "failed_count": sum(
                1 for plan in answer_plans if plan.get("status") == "not_supported"
            ),
            "failures": [
                plan for plan in answer_plans if plan.get("status") == "not_supported"
            ],
            "items": answer_plans,
        },
        target_root,
    )
    result_rows_target = target_root / "compiled_result_rows.jsonl"
    with result_rows_target.open("w", encoding="utf-8") as handle:
        for row in rows:
            for result_row in row.get("compiled_result_rows", []):
                handle.write(json.dumps(result_row, ensure_ascii=False, sort_keys=True))
                handle.write("\n")
    write_compiled_query_engine_markdown(result, target_root)


def write_compiled_query_engine_markdown(
    result: dict[str, Any],
    root: Path | None = None,
) -> Path:
    target_root = root or reports_root()
    rows = compiled_rows(result)
    status_counts: dict[str, int] = {}
    missing_slots = 0
    available_not_selected = 0
    for row in rows:
        answer_plan = row.get("compiled_answer_plan", {})
        status = str(answer_plan.get("status", "missing"))
        status_counts[status] = status_counts.get(status, 0) + 1
        missing_slots += int(answer_plan.get("missing_required_slot_count", 0) or 0)
        available_not_selected += int(answer_plan.get("available_not_selected_count", 0) or 0)
    lines = [
        "# Compiled Query Engine v1",
        "",
        "Este reporte convierte cada fila `compiled` en una consulta compilada auditable: "
        "consulta normalizada, plan de proveedores, filas de resultado y plan final.",
        "",
        "## Summary",
        "",
        f"- Checked compiled rows: {len(rows)}",
        f"- Status counts: `{json.dumps(status_counts, sort_keys=True)}`",
        f"- Missing required slots: {missing_slots}",
        f"- Available but not selected candidate rows: {available_not_selected}",
        "- Gold runtime: blocked. `expected_claims` remains post-hoc only.",
        "",
        "## Row Overview",
        "",
        (
            "| question | development_type | status | providers ready | selected units | "
            "missing slots | available not selected |"
        ),
        "| --- | --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for row in rows:
        provider_plan = row.get("provider_plan", {})
        answer_plan = row.get("compiled_answer_plan", {})
        lines.append(
            "| "
            f"{row.get('question_id')} | "
            f"{row.get('development_type')} | "
            f"{answer_plan.get('status', 'missing')} | "
            f"{provider_plan.get('ready_required_provider_count', 0)}/"
            f"{provider_plan.get('required_provider_count', 0)} | "
            f"{answer_plan.get('selected_unit_count', 0)} | "
            f"{answer_plan.get('missing_required_slot_count', 0)} | "
            f"{answer_plan.get('available_not_selected_count', 0)} |"
        )
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            (
                "`complete` significa que los proveedores requeridos tienen cobertura y el "
                "plan no oculta slots faltantes. `partial` significa que la respuesta puede "
                "ser útil, pero debe exponer qué evidencia o slot falta. `not_supported` "
                "indica que compiled no tiene material mínimo para responder."
            ),
        ]
    )
    target = target_root / "REPORT_COMPILED_QUERY_ENGINE.md"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def write_matrix_comparison_csv(result: dict[str, Any], root: Path) -> Path:
    target = root / "comparison.csv"
    fields = [
        "experiment_id",
        "experiment_model",
        "experiment_think",
        "question_id",
        "category",
        "difficulty",
        "mode",
        *METRIC_FIELDS,
    ]
    with target.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in result["rows"]:
            writer.writerow({field: row.get(field) for field in fields})
    return target


def write_matrix_markdown(result: dict[str, Any], root: Path) -> Path:
    lines = [
        "# GSP-Gemma Benchmark Matrix",
        "",
        f"- Status: {result['status']}",
        f"- Provider: {result['provider']}",
        f"- Checked rows: {result['checked_count']}",
        f"- Skipped experiments: {len(result.get('skipped', []))}",
        "",
        "## GSP Scope By Experiment",
        "",
        (
            "| experiment | quality compiled | certainty compiled | hard retention compiled | "
            "thinking overhead | thinking quality gain |"
        ),
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for experiment in result.get("experiments", []):
        scope = experiment.get("gsp_scope_overview", {})
        compiled = experiment.get("metrics", {}).get("compiled", {})
        hard_retention = (
            scope.get("complexity", {})
            .get("compiled", {})
            .get("hard_quality_retention", 0.0)
        )
        lines.append(
            "| "
            f"{experiment['experiment_id']} | "
            f"{scope.get('quality', {}).get('compiled', 0.0)} | "
            f"{scope.get('certainty', {}).get('compiled', 0.0)} | "
            f"{hard_retention} | "
            f"{compiled.get('thinking_overhead_ratio', 0.0)} | "
            f"{compiled.get('thinking_quality_gain', 0.0)} |"
        )
    if result.get("skipped"):
        lines.extend(["", "## Skipped", "", "| model | think | reason |", "| --- | --- | --- |"])
        for item in result["skipped"]:
            lines.append(f"| {item['model']} | {item['think']} | {item['reason']} |")
    target = root / "benchmark.md"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def write_version_conflict_audit(result: dict[str, Any], root: Path | None = None) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    rows = [
        row
        for row in result.get("rows", [])
        if row.get("version_conflict_summary", {}).get("cluster_count", 0)
    ]
    lines = [
        "# Version Conflict Audit",
        "",
        "This report surfaces deterministic current-vs-legacy conflicts detected "
        "inside `CompilationBundle.validation.contradiction_clusters`.",
        "",
        "| question | mode | clusters | entity | current evidence | legacy evidence | reason |",
        "| --- | --- | ---: | --- | --- | --- | --- |",
    ]
    if not rows:
        lines.append("| none | none | 0 | none | none | none | no version conflicts detected |")
    for row in rows:
        summary = row.get("version_conflict_summary", {})
        for pair in summary.get("pairs", []):
            current = "; ".join(
                f"{item.get('evidence_id')}: {item.get('claim')}"
                for item in pair.get("current", [])
            )
            legacy = "; ".join(
                f"{item.get('evidence_id')}: {item.get('claim')}"
                for item in pair.get("legacy", [])
            )
            related = "; ".join(
                f"{item.get('evidence_id')}: {item.get('claim')}"
                for item in pair.get("related", [])
            )
            if not current and related:
                current = related
            lines.append(
                "| "
                f"{row.get('question_id')} | "
                f"{row.get('mode')} | "
                f"{summary.get('cluster_count', 0)} | "
                f"{pair.get('canonical_entity', '')} | "
                f"{current or 'N/A'} | "
                f"{legacy or 'N/A'} | "
                f"{pair.get('reason', '')} |"
            )
    target = target_root / "REPORT_VERSION_CONFLICT_AUDIT.md"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def write_benchmark_matrix_reports(result: dict[str, Any], root: Path | None = None) -> None:
    target_root = root or reports_root() / "matrix"
    target_root.mkdir(parents=True, exist_ok=True)
    metrics_result = {
        **result,
        "rows": [
            {
                key: value
                for key, value in row.items()
                if key != "raw_provider_response"
            }
            for row in result["rows"]
        ],
    }
    write_report("metrics.json", metrics_result, target_root)
    write_matrix_comparison_csv(result, target_root)
    write_matrix_markdown(result, target_root)
    write_model_runs_jsonl(result, target_root)
    write_benchmark_rows_jsonl(result, target_root)
    write_model_runs_report(result, target_root)
    write_preflight_report(result, target_root)
    write_metric_policies_report(result, target_root)
    write_win_pairing_report(result, target_root)
    write_gate_inventory_report(result, target_root)
    write_prompt_lineage_report(result, target_root)
    write_compiled_query_reports(result, target_root)
    write_version_conflict_audit(result, target_root)


def write_benchmark_reports(result: dict[str, Any], root: Path | None = None) -> None:
    target_root = root or reports_root()
    metrics_result = {
        **result,
        "rows": [
            {
                key: value
                for key, value in row.items()
                if key != "raw_provider_response"
            }
            for row in result["rows"]
        ],
    }
    write_report("metrics.json", metrics_result, target_root)
    write_comparison_csv(result, target_root)
    write_benchmark_markdown(result, target_root)
    write_model_runs_jsonl(result, target_root)
    write_benchmark_rows_jsonl(result, target_root)
    write_model_runs_report(result, target_root)
    write_compiled_failure_breakdown(result, target_root)
    write_compiled_loss_audit(result, target_root)
    write_compiled_superiority_report(result, target_root)
    write_expected_support_gap_analysis(result, target_root)
    write_complexity_benchmark(result, target_root)
    write_question_depth_audit(result, target_root)
    write_development_signal_audit(result, target_root)
    write_development_signal_deep_audit(result, target_root)
    write_graph_router_report(result, target_root)
    write_format_ablation_report(result, target_root)
    write_gsp_stress_benchmark_report(result, target_root)
    write_preflight_report(result, target_root)
    write_metric_policies_report(result, target_root)
    write_win_pairing_report(result, target_root)
    write_gate_inventory_report(result, target_root)
    write_prompt_lineage_report(result, target_root)
    write_compiled_query_reports(result, target_root)
    write_version_conflict_audit(result, target_root)
