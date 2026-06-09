from __future__ import annotations

from typing import Any


def estimate_tokens(text: str) -> int:
    return max(1, len(text.split()))


def normalized_tokens(text: str) -> set[str]:
    import re

    stopwords = {
        "a",
        "al",
        "and",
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
        "para",
        "por",
        "que",
        "the",
        "to",
        "un",
        "una",
        "y",
    }
    return {
        token
        for token in re.findall(r"[^\W_]+", text.casefold())
        if len(token) > 2 and token not in stopwords
    }


def claim_card_score(card: dict[str, Any], query: str) -> tuple[int, int]:
    query_terms = normalized_tokens(query)
    card_terms = normalized_tokens(
        f"{card.get('claim_text', '')} {card.get('quote', '')} {card.get('claim_type', '')}"
    )
    overlap = len(query_terms & card_terms)
    return (overlap, min(120, len(str(card.get("claim_text", "")))))


def is_multi_hop_query(query: str, category: str | None = None) -> bool:
    if category in {"multi_hop", "contradiction", "version_conflict"}:
        return True
    normalized = query.casefold()
    return any(
        marker in normalized
        for marker in [
            "and",
            "conecta",
            "connect",
            "why",
            "por qué",
            "porque",
            "despite",
            "pese",
            "current",
            "actual",
            "legacy",
            "contradicción",
            "contradiction",
        ]
    )


def coverage_terms_for_card(card: dict[str, Any], query: str) -> list[str]:
    card_terms = normalized_tokens(
        f"{card.get('claim_text', '')} {card.get('quote', '')} {card.get('claim_type', '')}"
    )
    return sorted(normalized_tokens(query) & card_terms)


def coverage_score(
    pair: tuple[dict[str, Any], dict[str, Any]],
    *,
    query_terms: set[str],
    covered_terms: set[str],
) -> tuple[int, int, int]:
    card = pair[1]
    card_terms = normalized_tokens(f"{card.get('claim_text', '')} {card.get('quote', '')}")
    new_terms = len((query_terms & card_terms) - covered_terms)
    overlap = len(query_terms & card_terms)
    compactness = -estimate_tokens(str(card.get("claim_text", "")))
    return (new_terms, overlap, compactness)


def select_claim_cards_by_coverage(
    candidate_pairs: list[tuple[dict[str, Any], dict[str, Any]]],
    *,
    query: str,
    limit: int,
) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    query_terms = normalized_tokens(query)
    selected: list[tuple[dict[str, Any], dict[str, Any]]] = []
    covered: set[str] = set()
    remaining = list(candidate_pairs)

    while remaining and len(selected) < limit:
        best = remaining[0]
        best_score = coverage_score(best, query_terms=query_terms, covered_terms=covered)
        for pair in remaining[1:]:
            pair_score = coverage_score(
                pair,
                query_terms=query_terms,
                covered_terms=covered,
            )
            if pair_score > best_score:
                best = pair
                best_score = pair_score
        if best_score[0] == 0 and selected:
            break
        selected.append(best)
        covered |= query_terms & normalized_tokens(
            f"{best[1].get('claim_text', '')} {best[1].get('quote', '')}"
        )
        remaining.remove(best)

    return selected


def secondary_quote_for_card(
    card: dict[str, Any],
    remaining_pairs: list[tuple[dict[str, Any], dict[str, Any]]],
    *,
    query: str,
) -> dict[str, str] | None:
    primary_terms = normalized_tokens(f"{card.get('claim_text', '')} {query}")
    candidates = [
        other_card
        for _, other_card in remaining_pairs
        if other_card.get("evidence_id") != card.get("evidence_id")
        and normalized_tokens(str(other_card.get("quote", ""))) & primary_terms
    ]
    if not candidates:
        return None
    best = max(candidates, key=lambda item: claim_card_score(item, query))
    return {
        "evidence_id": str(best.get("evidence_id", "")),
        "quote": str(best.get("quote", "")),
        "source_id": str(best.get("source_id", "")),
        "support_hash": str(best.get("support_hash", "")),
    }


def accepted_frames(compilation_bundle: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        frame
        for frame in compilation_bundle.get("frames", [])
        if frame.get("validation_state", {}).get("final_status") == "accepted"
    ]


def claim_card_for_frame(frame: dict[str, Any]) -> dict[str, Any]:
    qualifiers = frame.get("qualifiers", {})
    supports = frame.get("provenance", {}).get("support", [])
    support = supports[0] if supports else {}
    evidence_id = str(qualifiers.get("evidence_id") or support.get("evidence_id") or "")
    claim_text = str(qualifiers.get("claim_text") or qualifiers.get("surface_text") or "")
    quote = str(qualifiers.get("quote") or claim_text)
    return {
        "claim_id": str(qualifiers.get("claim_id") or frame["frame_id"]),
        "frame_id": frame["frame_id"],
        "claim_text": claim_text,
        "claim_type": str(qualifiers.get("claim_type") or frame.get("frame_type") or "claim"),
        "evidence_id": evidence_id,
        "quote": quote,
        "source_id": str(qualifiers.get("source_id") or support.get("source_id") or ""),
        "support_hash": str(qualifiers.get("support_hash") or ""),
        "support_status": frame.get("validation_state", {}).get("support_status", "unsupported"),
    }


def build_task_projection(
    compilation_bundle: dict[str, Any],
    *,
    query: str,
    category: str | None = None,
) -> dict[str, Any]:
    frames = accepted_frames(compilation_bundle)
    candidate_pairs = [(frame, claim_card_for_frame(frame)) for frame in frames]
    candidate_pairs = [
        (frame, card)
        for frame, card in candidate_pairs
        if card["evidence_id"] and card["claim_text"] and card["quote"]
    ]
    is_multi_hop = is_multi_hop_query(query, category)
    max_cards = 5 if is_multi_hop else 3
    selected_pairs = select_claim_cards_by_coverage(
        candidate_pairs,
        query=query,
        limit=max_cards,
    )
    remaining_pairs = [pair for pair in candidate_pairs if pair not in selected_pairs]
    mandatory_citations: list[str] = []
    injected_blocks: list[dict[str, Any]] = []
    claim_cards: list[dict[str, Any]] = []
    covered_terms: set[str] = set()
    query_terms = normalized_tokens(query)

    for index, (frame, card) in enumerate(selected_pairs, start=1):
        card = {**card, "coverage_terms": coverage_terms_for_card(card, query)}
        covered_terms.update(card["coverage_terms"])
        if is_multi_hop:
            secondary_quote = secondary_quote_for_card(card, remaining_pairs, query=query)
            if secondary_quote:
                card = {**card, "secondary_quote": secondary_quote}
        claim_cards.append(card)
        evidence_ids = [card["evidence_id"]]
        if secondary := card.get("secondary_quote"):
            evidence_ids.append(str(secondary.get("evidence_id", "")))
        mandatory_citations.extend(evidence_ids)
        surface = f"{card['claim_text']} {card['quote']}"
        if "secondary_quote" in card:
            secondary = card["secondary_quote"]
            surface = f"{surface} {secondary.get('quote', '')}"
        injected_blocks.append(
            {
                "block_id": f"blk-{index:03d}",
                "role": "evidence",
                "tokens": estimate_tokens(surface),
                "source_ref": f"frame://{frame['frame_id']}",
            }
        )

    uncertainty_notes = [
        {
            "frame_id": frame["frame_id"],
            "issue": "flagged",
            "description": "Frame was not accepted by validation.",
        }
        for frame in compilation_bundle.get("frames", [])
        if frame.get("validation_state", {}).get("final_status") != "accepted"
    ]
    uncertainty_notes.extend(
        {
            "frame_id": item["target_node"],
            "issue": "conflicted",
            "description": "; ".join(item.get("notes", [])) or "Conflict surfaced.",
        }
        for item in compilation_bundle.get("uncertainty_map", {}).get("items", [])
    )

    confidence_values = [
        frame.get("epistemic", {}).get("confidence", {}).get("final", 0.0) for frame in frames
    ]
    current_confidence = (
        round(sum(confidence_values) / len(confidence_values), 6) if confidence_values else 0.0
    )

    return {
        "request_id": compilation_bundle["request_id"],
        "task_type": "qa",
        "objective": query,
        "context_plan_ref": f"context://projection/{compilation_bundle['request_id']}",
        "profile": {
            "source": "compiled",
            "accepted_frame_count": len(claim_cards),
            "total_frame_count": len(compilation_bundle.get("frames", [])),
            "selection_strategy": "coverage",
            "is_multi_hop": is_multi_hop,
            "coverage_summary": {
                "query_terms": sorted(query_terms),
                "covered_terms": sorted(covered_terms),
                "missing_terms": sorted(query_terms - covered_terms),
            },
            "claim_cards": claim_cards,
            "require_citations": True,
        },
        "injected_blocks": injected_blocks,
        "mandatory_citations": sorted(set(mandatory_citations)),
        "abstention_policy": {
            "threshold": 0.7,
            "current_confidence": current_confidence,
            "should_abstain": current_confidence < 0.7,
            "abstention_scope": "partial",
        },
        "uncertainty_notes": uncertainty_notes,
        "output_contract": {
            "format": "verdict_with_evidence",
            "max_tokens": 700,
            "required_fields": ["answer", "citations", "unsupported_claims"],
            "citation_format": "evidence_id",
        },
    }
