from __future__ import annotations

import json
import math
import re
import uuid
from pathlib import Path
from typing import Any

from gspgemma.ingest.pipeline import default_corpus_index_path

TOKEN_RE = re.compile(r"[a-z0-9]+")


def normalize_query(query: str) -> str:
    return " ".join(query.casefold().split())


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.casefold())


def lexical_score(query_tokens: list[str], text: str) -> float:
    if not query_tokens:
        return 0.0
    text_tokens = tokenize(text)
    if not text_tokens:
        return 0.0
    counts = {token: text_tokens.count(token) for token in set(query_tokens)}
    matched = sum(counts.values())
    coverage = len([token for token in set(query_tokens) if counts.get(token, 0) > 0]) / len(
        set(query_tokens)
    )
    length_penalty = math.sqrt(len(text_tokens))
    return round((matched / length_penalty) + coverage, 6)


def deterministic_uuid(namespace: str, value: str) -> str:
    return str(uuid.uuid5(uuid.uuid5(uuid.NAMESPACE_URL, namespace), value))


def ranked_chunks(query: str, index: dict[str, Any], top_k: int) -> list[dict[str, Any]]:
    query_tokens = tokenize(query)
    scored: list[dict[str, Any]] = []
    for chunk in index.get("chunks", []):
        score = lexical_score(query_tokens, chunk["text"])
        if score <= 0:
            continue
        scored.append({"chunk": chunk, "score": score})
    scored.sort(key=lambda item: (-item["score"], item["chunk"]["chunk_id"]))
    return scored[:top_k]


def evidence_item(query: str, ranked: dict[str, Any]) -> dict[str, Any]:
    chunk = ranked["chunk"]
    score = ranked["score"]
    evidence_id = deterministic_uuid("gspgemma:evidence", f"{query}:{chunk['chunk_id']}")
    return {
        "evidence_id": evidence_id,
        "doc_id": chunk["doc_id"],
        "chunk_id": chunk["chunk_id"],
        "source_uri": chunk["source_uri"],
        "title": chunk["title"],
        "section_path": chunk["section_path"],
        "modality": "text",
        "span_start": chunk["span_start"],
        "span_end": chunk["span_end"],
        "text": chunk["text"],
        "metadata": {
            "language": "en",
            "trust_tier": "high",
            "version": "1",
        },
        "scores": {
            "sparse": score,
            "fusion": score,
            "trust": 1.0,
        },
        "retrieval_path": {
            "channels": ["lexical"],
            "matched_subqueries": [normalize_query(query)],
        },
        "flags": {
            "low_trust": False,
            "likely_injected": False,
        },
    }


def retrieve_evidence(
    query: str,
    *,
    index: dict[str, Any] | None = None,
    index_path: Path | None = None,
    top_k: int = 5,
) -> dict[str, Any]:
    if index is None:
        path = index_path or default_corpus_index_path()
        index = json.loads(path.read_text(encoding="utf-8"))

    normalized = normalize_query(query)
    ranked = ranked_chunks(query, index, top_k)
    items = [evidence_item(query, item) for item in ranked]
    confidence = round(min(1.0, sum(item["scores"]["sparse"] for item in items) / max(top_k, 1)), 6)
    sufficiency = "sufficient" if items else "insufficient"

    return {
        "request_id": deterministic_uuid("gspgemma:retrieval-request", normalized),
        "normalized_query": normalized,
        "rewritten_queries": [normalized],
        "subqueries": [normalized],
        "route_taken": ["lexical"],
        "retrieval_confidence": confidence,
        "evidence_sufficiency": sufficiency,
        "conflicts_present": False,
        "evidence_items": items,
        "debug": {
            "dropped_candidates": max(0, len(index.get("chunks", [])) - len(items)),
            "rerank_depth": len(ranked),
            "corrective_rounds_used": 0,
        },
    }
