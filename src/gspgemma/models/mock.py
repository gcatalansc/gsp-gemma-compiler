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
    if mode == "compiled" and projection_bundle:
        citations = list(projection_bundle.get("mandatory_citations", []))
    elif mode == "rag" and evidence_bundle:
        citations = [item["evidence_id"] for item in evidence_bundle.get("evidence_items", [])]

    if mode == "compiled" and projection_bundle:
        if projection_bundle["abstention_policy"]["should_abstain"]:
            answer = "Insufficient validated compiled evidence to answer confidently."
        else:
            citation_text = ", ".join(citations)
            answer = (
                f"Compiled evidence supports the answer to: {query}. "
                f"Citations: {citation_text}"
            )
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
    }
