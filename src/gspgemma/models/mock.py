from __future__ import annotations

from typing import Any


def answer_with_mock(
    *,
    mode: str,
    query: str,
    projection_bundle: dict[str, Any] | None = None,
    evidence_bundle: dict[str, Any] | None = None,
) -> dict[str, Any]:
    citations: list[str] = []
    if mode in {"compiled", "graph-compiled"} and projection_bundle:
        citations = list(projection_bundle.get("mandatory_citations", []))
    elif mode == "rag" and evidence_bundle:
        citations = [item["evidence_id"] for item in evidence_bundle.get("evidence_items", [])]

    if mode == "graph-compiled" and projection_bundle:
        if projection_bundle["abstention_policy"]["should_abstain"]:
            answer = "Insufficient validated graph evidence to answer confidently."
        else:
            packet = projection_bundle.get("profile", {}).get("graph_task_packet", {})
            claim_cards = packet.get("claim_cards", [])
            claim_texts = [
                str(card.get("claim_text") or card.get("claim", "")).rstrip(".")
                for card in claim_cards[:3]
                if card.get("claim_text") or card.get("claim")
            ]
            evidence_text = ". ".join(claim_texts)
            if not evidence_text:
                evidence_text = f"Graph-compiled evidence supports the answer to: {query}"
            citation_text = ", ".join(citations)
            answer = f"{evidence_text}. Citations: {citation_text}"
    elif mode == "compiled" and projection_bundle:
        if projection_bundle["abstention_policy"]["should_abstain"]:
            answer = "Insufficient validated compiled evidence to answer confidently."
        else:
            answer_units = projection_bundle.get("profile", {}).get("answer_units", [])
            claim_cards = projection_bundle.get("profile", {}).get("claim_cards", [])
            unit_claims = [
                str(unit.get("claim_text", "")).rstrip(".")
                for unit in answer_units[:3]
                if unit.get("claim_text")
            ]
            if unit_claims:
                claim_text = ". ".join(unit_claims)
            else:
                claim_text = (
                    str(claim_cards[0].get("claim_text", ""))
                    if claim_cards
                    else f"Compiled evidence supports the answer to: {query}"
                )
            citation_text = ", ".join(citations)
            answer = f"{claim_text}. Citations: {citation_text}"
    elif mode == "rag" and evidence_bundle:
        citation_text = ", ".join(citations)
        answer = f"RAG evidence was retrieved for: {query}. Citations: {citation_text}"
    else:
        answer = f"Raw context answer placeholder for: {query}."

    return {
        "mode": mode,
        "provider": "mock",
        "query": query,
        "answer": answer,
        "citations": citations,
        "unsupported_claims": [],
    }
