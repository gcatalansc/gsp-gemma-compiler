from __future__ import annotations

import csv
import json
import os
import time
from pathlib import Path
from typing import Any

from gspgemma.compiler.pipeline import compile_evidence
from gspgemma.contracts.loader import load_schema_catalog
from gspgemma.contracts.validator import build_schema_registry, validate_instance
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
    DEFAULT_OLLAMA_MODEL,
    OllamaProvider,
    list_available_models,
    model_supports_thinking,
)
from gspgemma.paths import PROJECT_ROOT, reports_root, resolve_project_path
from gspgemma.projection.pipeline import build_task_projection
from gspgemma.reports import utc_now, write_report
from gspgemma.retrieval.pipeline import retrieve_evidence
from gspgemma.retrieval.sqlite_store import build_sqlite_store, retrieve_evidence_sqlite

MODES = ["raw", "rag", "compiled", "graph-compiled"]
METRIC_FIELDS = [
    "input_token_count",
    "citation_id_validity",
    "citation_validity",
    "claim_support_rate",
    "unsupported_claim_rate",
    "answer_relevance",
    "context_compression_ratio",
    "contradiction_cluster_count",
    "latency_ms",
    "valid_json_rate",
    "abstention_rate",
    "supported_claims_per_100_input_tokens",
    "answer_quality_per_input_token",
    "noise_filtering_gain",
    "prompt_workload_score",
    "direct_answer_rate",
    "small_model_efficiency_score",
    "semantic_support_similarity",
    "quality_score",
    "certainty_score",
    "complexity_score",
    "expected_claim_coverage",
    "expected_claim_support_rate",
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
    "hard_question_retention",
    "contradiction_surface_rate",
]
DIFFICULTY_SCORES = {"easy": 1.0, "medium": 2.0, "hard": 3.0}
STOPWORDS = {
    "a",
    "al",
    "and",
    "antes",
    "by",
    "con",
    "de",
    "del",
    "el",
    "en",
    "for",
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


def load_dataset(dataset_path: Path | str) -> list[dict[str, Any]]:
    path = resolve_project_path(dataset_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("Benchmark dataset must be a JSON list.")
    return data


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
    tokens = {
        token
        for token in re_split_words(text)
        if len(token) > 2 and token not in STOPWORDS
    }
    return tokens


def re_split_words(text: str) -> list[str]:
    import re

    return re.findall(r"[^\W_]+", text.casefold())


def answer_claims(answer_text: str) -> list[str]:
    import re

    claims = []
    for part in re.split(r"(?<=[.!?])\s+", answer_text):
        normalized = part.strip()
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
        cards = projection_bundle.get("profile", {}).get("claim_cards", [])
        support_texts = []
        for card in cards:
            if card.get("evidence_id") in citations:
                support_texts.append(f"{card.get('claim_text', '')} {card.get('quote', '')}")
            secondary = card.get("secondary_quote") or {}
            if secondary.get("evidence_id") in citations:
                support_texts.append(str(secondary.get("quote", "")))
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
    return False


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
    supported = sum(
        1 for expected_claim in expected_claims if claim_supported_by_text(expected_claim, supports)
    )
    return round(supported / len(expected_claims), 6)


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
    return json.dumps(
        {
            "objective": projection_bundle.get("objective"),
            "claim_cards": projection_bundle.get("profile", {}).get("claim_cards", []),
            "injected_blocks": projection_bundle.get("injected_blocks", []),
            "mandatory_citations": projection_bundle.get("mandatory_citations", []),
            "uncertainty_notes": projection_bundle.get("uncertainty_notes", []),
            "output_contract": projection_bundle.get("output_contract", {}),
        },
        indent=2,
        sort_keys=True,
    )


def graph_projection_context(projection_bundle: dict[str, Any]) -> str:
    packet = projection_bundle.get("profile", {}).get("graph_task_packet", {})
    return json.dumps(
        {
            "objective": projection_bundle.get("objective"),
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
) -> str:
    if mode == "graph-compiled":
        context = graph_projection_context(projection_bundle)
        instruction = (
            "Use only the compact Graph Task Packet. Answer primarily from claim_cards. "
            "Use path_cards only to connect claim_cards, resolve multi-hop questions, or surface "
            "conflicts. Every factual sentence must cite an evidence_id from mandatory_citations. "
            "Do not cite path_cards without a matching claim_card or evidence_id, and do not "
            "infer beyond this graph packet."
        )
    elif mode == "compiled":
        context = projection_context(projection_bundle)
        instruction = (
            "Use only claim_cards from the compiled task projection. "
            "Every factual sentence must be supported by a cited evidence_id from "
            "mandatory_citations. If no claim_card supports the answer, abstain."
        )
    elif mode == "rag":
        context = evidence_context(evidence_bundle, include_ids=True)
        instruction = "Use only cited evidence IDs from the retrieved context."
    else:
        context = evidence_context(evidence_bundle, include_ids=False)
        instruction = "Use the raw context. Do not invent citations."

    return (
        f"{instruction}\n"
        "Return strict JSON ONLY with exactly these keys: answer, citations, "
        "unsupported_claims.\n"
        "citations must be an array of evidence_id strings and may be empty.\n\n"
        f"Question:\n{query}\n\nContext:\n{context}\n"
    )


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
) -> dict[str, Any]:
    prompt = build_prompt(
        mode=mode,
        query=query,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )
    if provider == "ollama":
        answer = OllamaProvider(
            model=model,
            base_url=base_url,
            temperature=temperature,
            timeout=timeout,
            think=think,
        ).generate(mode=mode, query=query, prompt=prompt)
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
    answer["prompt"] = answer.get("prompt_sent_to_provider", prompt)
    return answer


def benchmark_row(
    *,
    question: dict[str, Any],
    mode: str,
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
    answer: dict[str, Any],
    raw_token_count: int,
    contradiction_cluster_count: int,
) -> dict[str, Any]:
    input_tokens = mode_input_token_count(
        mode=mode,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )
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
    compression = round(raw_token_count / input_tokens, 6)
    valid_json = 1.0 if answer.get("parse_status") == "valid_json" else 0.0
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
    expected_coverage = expected_claim_coverage(answer_text, expected_claims)
    expected_support = expected_claim_support_rate(
        mode=mode,
        answer=answer,
        expected_claims=expected_claims,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )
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
    return {
        "question_id": question["id"],
        "category": category,
        "difficulty": difficulty,
        "mode": mode,
        "query": question["query"],
        "expected_claims": expected_claims,
        "relevant_sources": question.get("relevant_sources", []),
        "input_token_count": input_tokens,
        "citation_id_validity": id_validity,
        "citation_validity": id_validity,
        "claim_support_rate": support_rate,
        "unsupported_claim_rate": unsupported_rate,
        "answer_relevance": lexical_relevance(question["query"], answer["answer"]),
        "context_compression_ratio": compression,
        "contradiction_cluster_count": contradiction_cluster_count,
        "latency_ms": float(answer.get("latency_ms") or 0.0),
        "valid_json_rate": valid_json,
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
            valid_json=valid_json,
            direct_answer=direct_answer,
            workload=workload,
        ),
        "semantic_support_similarity": semantic_support_similarity(
            mode=mode,
            answer=answer,
            evidence_bundle=evidence_bundle,
            projection_bundle=projection_bundle,
        ),
        "quality_score": quality_score(
            support_rate=support_rate,
            expected_support=expected_support,
            id_validity=id_validity,
            valid_json=valid_json,
            direct_answer=direct_answer,
            unsupported_rate=unsupported_rate,
            extra_rate=extra_rate,
        ),
        "certainty_score": certainty_score(
            support_rate=support_rate,
            expected_support=expected_support,
            id_validity=id_validity,
            abstention_ok=abstention_ok,
        ),
        "complexity_score": complexity_score(difficulty),
        "expected_claim_coverage": expected_coverage,
        "expected_claim_support_rate": expected_support,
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
            quality_score(
                support_rate=support_rate,
                expected_support=expected_support,
                id_validity=id_validity,
                valid_json=valid_json,
                direct_answer=direct_answer,
                unsupported_rate=unsupported_rate,
                extra_rate=extra_rate,
            )
            / max(1, input_tokens)
            * 1000,
            6,
        ),
        "hard_question_retention": 0.0,
        "contradiction_surface_rate": graph_conflict_surface,
        "answer": answer["answer"],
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
        "coverage_summary": (
            projection_bundle.get("profile", {}).get("coverage_summary", {})
            if mode in {"compiled", "graph-compiled"}
            else {}
        ),
        "parse_status": answer.get("parse_status", "unknown"),
        "provider": answer.get("provider"),
        "model": answer.get("model"),
        "thinking_enabled": bool(answer.get("thinking_enabled", False)),
        "thinking": answer.get("thinking", ""),
        "thinking_latency_ms": float(answer.get("thinking_latency_ms") or 0.0),
        "prompt_eval_count": answer.get("prompt_eval_count"),
        "eval_count": answer.get("eval_count"),
        "prompt": answer.get("prompt", ""),
        "raw_provider_response": answer.get("raw_provider_response"),
    }


def aggregate_metrics(rows: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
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
) -> dict[str, Any]:
    if provider not in {"mock", "ollama"}:
        raise ValueError("provider must be mock or ollama.")
    if store not in {"json", "sqlite"}:
        raise ValueError("store must be json or sqlite.")

    dataset = load_dataset(dataset_path)
    index = build_corpus_index(corpus_dir)
    sqlite_path = reports_root() / "corpus.sqlite"
    if store == "sqlite":
        build_sqlite_store(index, sqlite_path)
    graph_payload = build_graph_payload(index)
    write_graph_to_sqlite(graph_payload, sqlite_path)
    rows: list[dict[str, Any]] = []

    for question in dataset:
        query = question["query"]
        if store == "sqlite":
            evidence_bundle = retrieve_evidence_sqlite(query, db_path=sqlite_path, top_k=top_k)
        else:
            evidence_bundle = retrieve_evidence(query, index=index, top_k=top_k)
        compiled = compile_evidence(evidence_bundle)
        projection_bundle = build_task_projection(
            compiled["compilation_bundle"],
            query=query,
            category=question.get("category"),
        )
        graph_retrieval = graph_retrieve(query, db_path=sqlite_path)
        graph_projection_bundle = build_graph_task_projection(
            query=query,
            graph_retrieval=graph_retrieval,
            base_projection=projection_bundle,
            evidence_bundle=evidence_bundle,
        )
        validate_intermediate_bundles(evidence_bundle, compiled, projection_bundle)
        validate_intermediate_bundles(evidence_bundle, compiled, graph_projection_bundle)
        contradiction_cluster_count = len(
            compiled["compilation_bundle"].get("validation", {}).get(
                "contradiction_clusters", []
            )
        )

        raw_token_count = mode_input_token_count(
            mode="raw",
            evidence_bundle=evidence_bundle,
            projection_bundle=projection_bundle,
        )
        for mode in MODES:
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
            )
            rows.append(
                benchmark_row(
                    question=question,
                    mode=mode,
                    evidence_bundle=evidence_bundle,
                    projection_bundle=projection_for_mode,
                    answer=answer,
                    raw_token_count=raw_token_count,
                    contradiction_cluster_count=contradiction_cluster_count,
                )
            )

    return {
        "status": "pass",
        "generated_at": utc_now(),
        "dataset": str(resolve_project_path(dataset_path)),
        "provider": provider,
        "model": model if provider == "ollama" else "mock",
        "think": think if provider == "ollama" else "off",
        "modes": MODES,
        "checked_count": len(rows),
        "failed_count": 0,
        "failures": [],
        "metrics": aggregate_metrics(rows),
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
) -> dict[str, Any]:
    selected_models = models or [DEFAULT_OLLAMA_MODEL]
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
        "checked_count": len(rows),
        "failed_count": 0,
        "failures": [],
        "skipped": skipped,
        "experiments": experiments,
        "metrics_by_experiment": metrics_by_experiment,
        "rows": rows,
    }


def write_comparison_csv(result: dict[str, Any], root: Path | None = None) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    target = target_root / "comparison.csv"
    fields = [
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


def write_model_runs_jsonl(result: dict[str, Any], root: Path | None = None) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    target = target_root / "model_runs.jsonl"
    fields = [
        "question_id",
        "category",
        "difficulty",
        "mode",
        "provider",
        "model",
        "thinking_enabled",
        "thinking",
        "thinking_tokens_estimate",
        "thinking_latency_ms",
            "prompt",
            "graph_task_packet",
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


def write_benchmark_matrix_reports(result: dict[str, Any], root: Path | None = None) -> None:
    target_root = root or reports_root() / "matrix"
    target_root.mkdir(parents=True, exist_ok=True)
    metrics_result = {
        **result,
        "rows": [
            {
                key: value
                for key, value in row.items()
                if key not in {"prompt", "raw_provider_response", "thinking"}
            }
            for row in result["rows"]
        ],
    }
    write_report("metrics.json", metrics_result, target_root)
    write_matrix_comparison_csv(result, target_root)
    write_matrix_markdown(result, target_root)
    write_model_runs_jsonl(result, target_root)


def write_benchmark_reports(result: dict[str, Any], root: Path | None = None) -> None:
    target_root = root or reports_root()
    metrics_result = {
        **result,
        "rows": [
            {
                key: value
                for key, value in row.items()
                if key not in {"prompt", "raw_provider_response"}
            }
            for row in result["rows"]
        ],
    }
    write_report("metrics.json", metrics_result, target_root)
    write_comparison_csv(result, target_root)
    write_benchmark_markdown(result, target_root)
    write_model_runs_jsonl(result, target_root)
