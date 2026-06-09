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


def build_task_projection(compilation_bundle: dict[str, Any], *, query: str) -> dict[str, Any]:
    frames = accepted_frames(compilation_bundle)
    candidate_pairs = [
        (frame, claim_card_for_frame(frame))
        for frame in frames
    ]
    candidate_pairs = [
        (frame, card)
        for frame, card in candidate_pairs
        if card["evidence_id"] and card["claim_text"] and card["quote"]
    ]
    candidate_pairs.sort(
        key=lambda pair: claim_card_score(pair[1], query),
        reverse=True,
    )
    selected_pairs = candidate_pairs[:3]
    mandatory_citations: list[str] = []
    injected_blocks: list[dict[str, Any]] = []
    claim_cards: list[dict[str, Any]] = []

    for index, (frame, card) in enumerate(selected_pairs, start=1):
        claim_cards.append(card)
        evidence_ids = [card["evidence_id"]]
        mandatory_citations.extend(evidence_ids)
        surface = card["claim_text"]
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
