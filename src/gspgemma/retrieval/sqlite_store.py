from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from gspgemma.retrieval.pipeline import (
    deterministic_uuid,
    evidence_item,
    expanded_query_tokens,
    expanded_retrieval_query,
    lexical_score,
    normalize_query,
)


def build_sqlite_store(index: dict[str, Any], db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as connection:
        connection.executescript(
            """
            DROP TABLE IF EXISTS documents;
            DROP TABLE IF EXISTS chunks;
            DROP TABLE IF EXISTS chunks_fts;

            CREATE TABLE documents (
              doc_id TEXT PRIMARY KEY,
              source_uri TEXT NOT NULL,
              relative_path TEXT NOT NULL,
              title TEXT NOT NULL,
              sha256 TEXT NOT NULL,
              chunk_count INTEGER NOT NULL
            );

            CREATE TABLE chunks (
              chunk_id TEXT PRIMARY KEY,
              doc_id TEXT NOT NULL,
              source_uri TEXT NOT NULL,
              title TEXT NOT NULL,
              section_path_json TEXT NOT NULL,
              modality TEXT NOT NULL,
              span_start INTEGER NOT NULL,
              span_end INTEGER NOT NULL,
              text TEXT NOT NULL
            );

            CREATE VIRTUAL TABLE chunks_fts USING fts5(
              chunk_id UNINDEXED,
              text,
              title,
              section_path
            );
            """
        )
        connection.executemany(
            """
            INSERT INTO documents (
              doc_id, source_uri, relative_path, title, sha256, chunk_count
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    document["doc_id"],
                    document["source_uri"],
                    document["relative_path"],
                    document["title"],
                    document["sha256"],
                    document["chunk_count"],
                )
                for document in index.get("documents", [])
            ],
        )
        connection.executemany(
            """
            INSERT INTO chunks (
              chunk_id, doc_id, source_uri, title, section_path_json,
              modality, span_start, span_end, text
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    chunk["chunk_id"],
                    chunk["doc_id"],
                    chunk["source_uri"],
                    chunk["title"],
                    json.dumps(chunk["section_path"]),
                    chunk["modality"],
                    chunk["span_start"],
                    chunk["span_end"],
                    chunk["text"],
                )
                for chunk in index.get("chunks", [])
            ],
        )
        connection.executemany(
            """
            INSERT INTO chunks_fts (chunk_id, text, title, section_path)
            VALUES (?, ?, ?, ?)
            """,
            [
                (
                    chunk["chunk_id"],
                    chunk["text"],
                    chunk["title"],
                    " ".join(chunk.get("section_path", [])),
                )
                for chunk in index.get("chunks", [])
            ],
        )


def fts_query(query: str) -> str:
    tokens = expanded_query_tokens(expanded_retrieval_query(query))
    return " OR ".join(tokens) if tokens else query


def retrieve_evidence_sqlite(
    query: str,
    *,
    db_path: Path,
    top_k: int = 5,
    scoring: str = "length_penalty",
) -> dict[str, Any]:
    normalized = normalize_query(query)
    retrieval_query = expanded_retrieval_query(query)
    rows: list[sqlite3.Row]
    with sqlite3.connect(db_path) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            """
            SELECT
              chunks.chunk_id,
              chunks.doc_id,
              chunks.source_uri,
              chunks.title,
              chunks.section_path_json,
              chunks.modality,
              chunks.span_start,
              chunks.span_end,
              chunks.text,
              bm25(chunks_fts) * -1 AS score
            FROM chunks_fts
            JOIN chunks ON chunks.chunk_id = chunks_fts.chunk_id
            WHERE chunks_fts MATCH ?
            ORDER BY score DESC, chunks.chunk_id ASC
            LIMIT ?
            """,
            (fts_query(query), max(top_k * 6, 20)),
        ).fetchall()

    ranked = []
    for row in rows:
        lexical = lexical_score(
            expanded_query_tokens(retrieval_query),
            " ".join(
                [
                    row["text"],
                    row["title"],
                    " ".join(json.loads(row["section_path_json"])),
                ]
            ),
            scoring=scoring,
        )
        hybrid_score = round(float(row["score"]) + lexical, 6)
        ranked.append(
            {
                "chunk": {
                    "chunk_id": row["chunk_id"],
                    "doc_id": row["doc_id"],
                    "source_uri": row["source_uri"],
                    "title": row["title"],
                    "section_path": json.loads(row["section_path_json"]),
                    "modality": row["modality"],
                    "span_start": row["span_start"],
                    "span_end": row["span_end"],
                    "text": row["text"],
                },
                "score": hybrid_score,
            }
        )
    ranked.sort(key=lambda item: (-item["score"], item["chunk"]["chunk_id"]))
    ranked = ranked[:top_k]

    items = [evidence_item(query, item) for item in ranked]
    confidence = round(min(1.0, sum(item["scores"]["sparse"] for item in items) / max(top_k, 1)), 6)
    return {
        "request_id": deterministic_uuid("gspgemma:retrieval-request", normalized),
        "normalized_query": normalized,
        "rewritten_queries": [normalize_query(retrieval_query)],
        "subqueries": [normalize_query(retrieval_query)],
        "route_taken": ["sqlite_fts5"],
        "retrieval_confidence": confidence,
        "evidence_sufficiency": "sufficient" if items else "insufficient",
        "conflicts_present": False,
        "evidence_items": items,
        "debug": {
            "dropped_candidates": 0,
            "rerank_depth": len(ranked),
            "corrective_rounds_used": 0,
        },
    }
