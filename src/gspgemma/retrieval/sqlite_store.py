from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from pathlib import Path
from typing import Any

from gspgemma.projection.obligations import infer_query_obligations
from gspgemma.retrieval.pipeline import (
    deterministic_uuid,
    evidence_item,
    expanded_query_tokens,
    expanded_retrieval_query,
    lexical_score,
    normalize_query,
)
from gspgemma.semantic.pipeline import (
    REASONING_RELATION_TYPES,
    infer_reasoning_contract,
)
from gspgemma.semantic.pipeline import (
    normalized_tokens as semantic_tokens,
)


def build_sqlite_store(index: dict[str, Any], db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as connection:
        connection.executescript(
            """
            DROP TABLE IF EXISTS documents;
            DROP TABLE IF EXISTS chunks;
            DROP TABLE IF EXISTS chunks_fts;
            DROP TABLE IF EXISTS proposition_relations;
            DROP TABLE IF EXISTS propositions_fts;
            DROP TABLE IF EXISTS propositions;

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

            CREATE TABLE propositions (
              proposition_id TEXT PRIMARY KEY,
              text TEXT NOT NULL,
              quote TEXT NOT NULL,
              context_before TEXT NOT NULL,
              context_after TEXT NOT NULL,
              entities_json TEXT NOT NULL,
              roles_json TEXT NOT NULL,
              status TEXT NOT NULL,
              modality TEXT NOT NULL,
              authority_weight REAL NOT NULL,
              support_hash TEXT NOT NULL,
              doc_id TEXT NOT NULL,
              chunk_id TEXT NOT NULL,
              source_uri TEXT NOT NULL,
              span_start INTEGER NOT NULL,
              span_end INTEGER NOT NULL
            );

            CREATE VIRTUAL TABLE propositions_fts USING fts5(
              proposition_id UNINDEXED,
              text,
              context,
              entities
            );

            CREATE TABLE proposition_relations (
              relation_id TEXT PRIMARY KEY,
              source_id TEXT NOT NULL,
              target_id TEXT NOT NULL,
              relation_type TEXT NOT NULL,
              weight REAL NOT NULL,
              reason TEXT NOT NULL,
              provenance_json TEXT NOT NULL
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
            INSERT INTO propositions (
              proposition_id, text, quote, context_before, context_after,
              entities_json, roles_json, status, modality, authority_weight, support_hash,
              doc_id, chunk_id, source_uri, span_start, span_end
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    proposition["proposition_id"],
                    proposition["text"],
                    proposition["quote"],
                    proposition.get("context_before", ""),
                    proposition.get("context_after", ""),
                    json.dumps(proposition.get("entities", [])),
                    json.dumps(proposition.get("semantic_roles", [])),
                    proposition.get("status", "unspecified"),
                    proposition.get("modality", "asserted"),
                    float(proposition.get("authority_weight", 0.0)),
                    proposition.get("support_hash", ""),
                    proposition.get("provenance", {}).get("doc_id", ""),
                    proposition.get("provenance", {}).get("chunk_id", ""),
                    proposition.get("provenance", {}).get("source_uri", ""),
                    int(proposition.get("provenance", {}).get("span_start", 0)),
                    int(proposition.get("provenance", {}).get("span_end", 0)),
                )
                for proposition in index.get("propositions", [])
            ],
        )
        connection.executemany(
            """
            INSERT INTO propositions_fts (proposition_id, text, context, entities)
            VALUES (?, ?, ?, ?)
            """,
            [
                (
                    proposition["proposition_id"],
                    proposition["text"],
                    " ".join(
                        part
                        for part in [
                            proposition.get("context_before", ""),
                            proposition.get("context_after", ""),
                        ]
                        if part
                    ),
                    " ".join(proposition.get("entities", [])),
                )
                for proposition in index.get("propositions", [])
            ],
        )
        connection.executemany(
            """
            INSERT INTO proposition_relations (
              relation_id, source_id, target_id, relation_type,
              weight, reason, provenance_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    relation["relation_id"],
                    relation["source_id"],
                    relation["target_id"],
                    relation["relation_type"],
                    float(relation.get("weight", 0.0)),
                    relation.get("reason", ""),
                    json.dumps(relation.get("provenance", {}), sort_keys=True),
                )
                for relation in index.get("proposition_relations", [])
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


def retrieve_reasoning_packet(
    query: str,
    *,
    db_path: Path,
    evidence_bundle: dict[str, Any],
    fact_limit: int = 8,
    relation_limit: int = 10,
) -> dict[str, Any]:
    """Select a compact proposition subgraph from the chunks already retrieved by RAG."""
    evidence_by_chunk = {
        str(item.get("chunk_id", "")): str(item.get("evidence_id", ""))
        for item in evidence_bundle.get("evidence_items", [])
        if item.get("chunk_id") and item.get("evidence_id")
    }
    evidence_metadata_by_chunk = {
        str(item.get("chunk_id", "")): item
        for item in evidence_bundle.get("evidence_items", [])
        if item.get("chunk_id")
    }
    evidence_rank_by_chunk = {
        str(item.get("chunk_id", "")): rank
        for rank, item in enumerate(
            evidence_bundle.get("evidence_items", []),
            start=1,
        )
        if item.get("chunk_id")
    }
    eligible_chunks = sorted(evidence_by_chunk)
    obligations = infer_query_obligations(query, category="development")
    reasoning_contract = infer_reasoning_contract(query)
    if not eligible_chunks:
        required_roles = [
            str(item["role"])
            for item in reasoning_contract["required_evidence_roles"]
            if item.get("required", True)
        ]
        reasoning_contract.update(
            {
                "available_required_roles": [],
                "covered_required_roles": [],
                "missing_required_roles": required_roles,
                "role_coverage_rate": 0.0,
                "available_role_coverage_rate": 0.0,
                "covered_query_concepts": [],
                "missing_query_concepts": reasoning_contract["query_concepts"],
                "abstention_recommended": True,
            }
        )
        return {
            "packet_version": "reasoning-evidence-packet-v3",
            "objective": query,
            "obligations": obligations,
            "reasoning_contract": reasoning_contract,
            "facts": [],
            "relations": [],
            "gaps": [
                {
                    "obligation_key": item["obligation_key"],
                    "label": item["label"],
                    "reason": "no_rag_eligible_chunks",
                }
                for item in obligations
            ],
            "selection": {
                "algorithm": "role_aware_proposition_path_packer_v3",
                "rag_chunk_constraint": True,
                "navigation_relation_types": [],
                "exposed_relation_types": [],
                "eligible_chunk_count": 0,
                "candidate_count": 0,
                "selected_count": 0,
                "decision_log": [],
            },
        }

    placeholders = ",".join("?" for _ in eligible_chunks)
    with sqlite3.connect(db_path) as connection:
        connection.row_factory = sqlite3.Row
        proposition_rows = connection.execute(
            f"""
            SELECT * FROM propositions
            WHERE chunk_id IN ({placeholders})
            ORDER BY proposition_id ASC
            """,
            eligible_chunks,
        ).fetchall()
        relation_rows = connection.execute(
            f"""
            SELECT relations.*
            FROM proposition_relations AS relations
            JOIN propositions AS source ON source.proposition_id = relations.source_id
            JOIN propositions AS target ON target.proposition_id = relations.target_id
            WHERE source.chunk_id IN ({placeholders})
              AND target.chunk_id IN ({placeholders})
            ORDER BY relations.weight DESC, relations.relation_id ASC
            """,
            [*eligible_chunks, *eligible_chunks],
        ).fetchall()

    candidates = [dict(row) for row in proposition_rows]
    all_relations = [dict(row) for row in relation_rows]
    reasoning_relations = [
        row
        for row in all_relations
        if str(row["relation_type"]) in REASONING_RELATION_TYPES
    ]
    navigation_relations = [
        row
        for row in all_relations
        if str(row["relation_type"]) in REASONING_RELATION_TYPES
        or str(row["relation_type"]) == "adjacent_context"
    ]
    query_terms = semantic_tokens(query)
    required_role_targets = {
        str(item["role"]): int(item.get("minimum_count", 1))
        for item in reasoning_contract["required_evidence_roles"]
        if item.get("required", True)
    }
    required_roles = set(required_role_targets)
    for candidate in candidates:
        candidate["semantic_roles"] = json.loads(candidate.pop("roles_json"))
        evidence_metadata = evidence_metadata_by_chunk.get(str(candidate["chunk_id"]), {})
        section_path = evidence_metadata.get("section_path", [])
        anchor_surface = " ".join(
            [
                str(candidate["text"]),
                str(evidence_metadata.get("title", "")),
                " ".join(str(item) for item in section_path),
            ]
        )
        candidate["anchor_terms"] = sorted(semantic_tokens(anchor_surface))
        candidate["retrieval_rank_gain"] = (
            (
                len(eligible_chunks)
                - evidence_rank_by_chunk[str(candidate["chunk_id"])]
                + 1
            )
            / len(eligible_chunks)
            if str(candidate["chunk_id"]) in evidence_rank_by_chunk
            else 0.0
        )
    version_requested = bool(
        query_terms & {"current", "legacy", "version", "supersedes", "deprecated", "vigente"}
    )
    relation_neighbors: dict[str, set[str]] = defaultdict(set)
    for item in navigation_relations:
        relation_neighbors[str(item["source_id"])].add(str(item["target_id"]))
        relation_neighbors[str(item["target_id"])].add(str(item["source_id"]))

    selected: list[dict[str, Any]] = []
    selected_ids: set[str] = set()
    covered_query_terms: set[str] = set()
    covered_statuses: set[str] = set()
    covered_role_counts: dict[str, int] = defaultdict(int)
    selected_sources: set[str] = set()
    selection_steps = []
    reserved_path_type = None
    reasoning_intents = set(reasoning_contract.get("task_intents", []))
    if "sequence" in reasoning_intents:
        candidate_by_id = {
            str(candidate["proposition_id"]): candidate for candidate in candidates
        }
        sequence_edges: dict[str, list[str]] = defaultdict(list)
        incoming: set[str] = set()
        for item in reasoning_relations:
            if str(item["relation_type"]) != "precedes":
                continue
            source_id = str(item["source_id"])
            target_id = str(item["target_id"])
            sequence_edges[source_id].append(target_id)
            incoming.add(target_id)
        paths: list[list[str]] = []

        def walk_sequence(node_id: str, path: list[str]) -> None:
            if len(path) >= min(5, fact_limit):
                paths.append(path)
                return
            next_ids = [
                item
                for item in sorted(sequence_edges.get(node_id, []))
                if item not in path
            ]
            if not next_ids:
                paths.append(path)
                return
            for next_id in next_ids:
                walk_sequence(next_id, [*path, next_id])

        starts = sorted(set(sequence_edges) - incoming) or sorted(sequence_edges)
        for start in starts:
            walk_sequence(start, [start])
        valid_paths = [
            path
            for path in paths
            if len(path) >= 2 and all(item in candidate_by_id for item in path)
        ]
        if valid_paths:
            best_path = max(
                valid_paths,
                key=lambda path: (
                    len(path),
                    len(
                        query_terms
                        & set().union(
                            *(
                                semantic_tokens(str(candidate_by_id[item]["text"]))
                                for item in path
                            )
                        )
                    ),
                    sum(float(candidate_by_id[item]["authority_weight"]) for item in path),
                    tuple(path),
                ),
            )
            reserved_path_type = "precedes"
            for proposition_id in best_path:
                candidate = candidate_by_id[proposition_id]
                candidate_terms = set(candidate["anchor_terms"])
                overlap = query_terms & candidate_terms
                semantic_roles = set(candidate["semantic_roles"])
                required_role_matches = semantic_roles & required_roles
                selected.append(candidate)
                selected_ids.add(proposition_id)
                covered_query_terms.update(overlap)
                covered_statuses.add(str(candidate["status"]))
                for role in required_role_matches:
                    covered_role_counts[role] += 1
                selected_sources.add(str(candidate["doc_id"]))
                selection_steps.append(
                    {
                        "step": len(selected),
                        "fact_id": proposition_id,
                        "candidate_text": candidate["text"],
                        "selected": True,
                        "score": None,
                        "query_overlap_terms": sorted(overlap),
                        "new_query_terms": sorted(overlap),
                        "semantic_roles": candidate["semantic_roles"],
                        "required_role_matches": sorted(required_role_matches),
                        "new_required_roles": sorted(required_role_matches),
                        "connected_selected_count": 0,
                        "source_diversity_gain": 0,
                        "version_status_gain": 0,
                        "presentation_penalty": 0,
                        "rejection_reason": None,
                        "selection_reason": "reserved_typed_procedure_path",
                    }
                )
    while len(selected) < fact_limit:
        scored = []
        for candidate in candidates:
            proposition_id = str(candidate["proposition_id"])
            if proposition_id in selected_ids:
                continue
            candidate_terms = semantic_tokens(str(candidate["text"]))
            candidate_anchor_terms = set(candidate["anchor_terms"])
            overlap = query_terms & candidate_anchor_terms
            new_query_terms = overlap - covered_query_terms
            semantic_roles = set(candidate["semantic_roles"])
            required_role_matches = semantic_roles & required_roles
            new_required_roles = {
                role
                for role in required_role_matches
                if covered_role_counts[role] < required_role_targets[role]
            }
            connected_count = len(relation_neighbors[proposition_id] & selected_ids)
            role_anchor_overlap = overlap - {"check", "checks"}
            role_is_anchored = bool(role_anchor_overlap or connected_count)
            if not role_is_anchored:
                required_role_matches = set()
                new_required_roles = set()
            status = str(candidate["status"])
            status_gain = int(
                version_requested
                and status in {"current", "legacy", "deprecated", "draft"}
                and status not in covered_statuses
            )
            redundancy = 0.0
            for selected_item in selected:
                selected_terms = semantic_tokens(str(selected_item["text"]))
                union = candidate_terms | selected_terms
                if union:
                    redundancy = max(redundancy, len(candidate_terms & selected_terms) / len(union))
            source_gain = int(str(candidate["doc_id"]) not in selected_sources)
            query_surface = query.casefold()
            presentation_requested = (
                any(
                    marker in query_surface
                    for marker in ["dashboard", "presentation", "screenshot", "color"]
                )
                and not any(
                    marker in query_surface for marker in ["rather than", "not merely"]
                )
            )
            presentation_penalty = int(
                "presentation_only" in semantic_roles and not presentation_requested
            )
            score = (
                len(new_required_roles) * 12
                + len(required_role_matches) * 3
                + len(new_query_terms) * 4
                + len(overlap) * 1.5
                + connected_count * 3
                + status_gain * 5
                + source_gain * 1.5
                + float(candidate["authority_weight"]) * 2
                + float(candidate["retrieval_rank_gain"]) * 4
                - redundancy * 5
                - presentation_penalty * 12
            )
            scored.append(
                {
                    "score": score,
                    "candidate": candidate,
                    "fact_id": proposition_id,
                    "overlap": sorted(overlap),
                    "new_query_terms": sorted(new_query_terms),
                    "required_role_matches": sorted(required_role_matches),
                    "new_required_roles": sorted(new_required_roles),
                    "connected_count": connected_count,
                    "role_is_anchored": role_is_anchored,
                    "retrieval_rank_gain": round(
                        float(candidate["retrieval_rank_gain"]), 6
                    ),
                    "status_gain": status_gain,
                    "source_gain": source_gain,
                    "presentation_penalty": presentation_penalty,
                }
            )
        if not scored:
            break
        scored.sort(
            reverse=True,
            key=lambda item: (
                item["score"],
                len(item["new_required_roles"]),
                len(item["new_query_terms"]),
                item["connected_count"],
                item["fact_id"],
            ),
        )
        best = scored[0]
        if selected and best["score"] <= 0:
            break
        if (
            selected
            and not best["new_required_roles"]
            and not best["new_query_terms"]
            and not best["connected_count"]
            and not best["status_gain"]
        ):
            break
        candidate = best["candidate"]
        selected.append(candidate)
        selected_ids.add(str(candidate["proposition_id"]))
        covered_query_terms.update(best["overlap"])
        covered_statuses.add(str(candidate["status"]))
        for role in best["required_role_matches"]:
            covered_role_counts[role] += 1
        selected_sources.add(str(candidate["doc_id"]))
        selection_steps.append(
            {
                "step": len(selected),
                "fact_id": candidate["proposition_id"],
                "candidate_text": candidate["text"],
                "selected": True,
                "score": round(float(best["score"]), 6),
                "query_overlap_terms": best["overlap"],
                "new_query_terms": best["new_query_terms"],
                "semantic_roles": candidate["semantic_roles"],
                "required_role_matches": best["required_role_matches"],
                "new_required_roles": best["new_required_roles"],
                "connected_selected_count": best["connected_count"],
                "role_is_anchored": best["role_is_anchored"],
                "retrieval_rank_gain": best["retrieval_rank_gain"],
                "source_diversity_gain": best["source_gain"],
                "version_status_gain": best["status_gain"],
                "presentation_penalty": best["presentation_penalty"],
                "rejection_reason": None,
            }
        )

    facts = [
        {
            "citation_alias": f"E{index}",
            "fact_id": item["proposition_id"],
            "text": item["text"],
            "quote": item["quote"],
            "context_before": item["context_before"],
            "context_after": item["context_after"],
            "status": item["status"],
            "modality": item["modality"],
            "entities": json.loads(item["entities_json"]),
            "semantic_roles": item["semantic_roles"],
            "evidence_id": evidence_by_chunk[str(item["chunk_id"])],
            "source_id": item["doc_id"],
            "chunk_id": item["chunk_id"],
            "support_hash": item["support_hash"],
        }
        for index, item in enumerate(selected, start=1)
    ]
    role_fact_bindings = {
        role: [
            str(fact["citation_alias"])
            for fact in facts
            if role in fact["semantic_roles"]
        ][:target]
        for role, target in required_role_targets.items()
    }
    packet_relations = []
    for item in reasoning_relations:
        if item["source_id"] not in selected_ids or item["target_id"] not in selected_ids:
            continue
        source_fact = next(fact for fact in facts if fact["fact_id"] == item["source_id"])
        target_fact = next(fact for fact in facts if fact["fact_id"] == item["target_id"])
        packet_relations.append(
            {
                "relation_id": item["relation_id"],
                "source_fact_id": item["source_id"],
                "target_fact_id": item["target_id"],
                "relation_type": item["relation_type"],
                "weight": float(item["weight"]),
                "reason": item["reason"],
                "evidence_ids": sorted(
                    {source_fact["evidence_id"], target_fact["evidence_id"]}
                ),
            }
        )
        if len(packet_relations) >= relation_limit:
            break

    available_role_counts: dict[str, int] = defaultdict(int)
    selected_role_counts: dict[str, int] = defaultdict(int)
    for candidate in candidates:
        for role in set(candidate["semantic_roles"]):
            available_role_counts[role] += 1
    for fact in facts:
        for role in set(fact["semantic_roles"]):
            selected_role_counts[role] += 1
    available_required_roles = sorted(
        role
        for role, target in required_role_targets.items()
        if available_role_counts[role] >= target
    )
    covered_required_roles = sorted(
        role
        for role, target in required_role_targets.items()
        if selected_role_counts[role] >= target
    )
    missing_required_roles = sorted(required_roles - set(covered_required_roles))
    all_candidate_terms = set().union(
        *(semantic_tokens(str(candidate["text"])) for candidate in candidates)
    ) if candidates else set()
    query_concepts = set(reasoning_contract["query_concepts"])
    covered_query_concepts = sorted(query_concepts & covered_query_terms)
    missing_query_concepts = sorted(query_concepts - all_candidate_terms)
    total_role_target = sum(required_role_targets.values())
    covered_role_units = sum(
        min(selected_role_counts[role], target)
        for role, target in required_role_targets.items()
    )
    available_role_units = sum(
        min(available_role_counts[role], target)
        for role, target in required_role_targets.items()
    )
    role_coverage_rate = covered_role_units / max(1, total_role_target)
    available_role_coverage_rate = available_role_units / max(1, total_role_target)
    reasoning_contract.update(
        {
            "available_required_roles": available_required_roles,
            "covered_required_roles": covered_required_roles,
            "missing_required_roles": missing_required_roles,
            "role_fact_bindings": role_fact_bindings,
            "required_role_counts": required_role_targets,
            "available_role_counts": {
                role: available_role_counts[role] for role in required_role_targets
            },
            "selected_role_counts": {
                role: selected_role_counts[role] for role in required_role_targets
            },
            "role_coverage_rate": round(role_coverage_rate, 6),
            "available_role_coverage_rate": round(available_role_coverage_rate, 6),
            "covered_query_concepts": covered_query_concepts,
            "missing_query_concepts": missing_query_concepts,
            "abstention_recommended": bool(
                reasoning_contract["response_policy"] == "bounded_abstention"
                and missing_query_concepts
            ),
        }
    )
    gaps = [
        {
            "gap_type": "missing_required_role",
            "role": role,
            "reason": (
                "available_but_not_selected"
                if available_role_counts[role] >= required_role_targets[role]
                else "not_available_in_rag_evidence"
            ),
        }
        for role in missing_required_roles
    ]
    if reasoning_contract["response_policy"] == "bounded_abstention":
        gaps.extend(
            {
                "gap_type": "missing_query_concept",
                "concept": concept,
                "reason": "not_available_in_rag_evidence",
            }
            for concept in missing_query_concepts
        )

    selected_step_by_id = {str(row["fact_id"]): row for row in selection_steps}
    decision_log = []
    for candidate in candidates:
        fact_id = str(candidate["proposition_id"])
        if fact_id in selected_step_by_id:
            decision_log.append(selected_step_by_id[fact_id])
            continue
        candidate_roles = set(candidate["semantic_roles"])
        presentation_only = "presentation_only" in candidate_roles
        decision_log.append(
            {
                "step": None,
                "fact_id": fact_id,
                "candidate_text": candidate["text"],
                "selected": False,
                "score": None,
                "query_overlap_terms": sorted(
                    query_terms & set(candidate["anchor_terms"])
                ),
                "new_query_terms": [],
                "semantic_roles": candidate["semantic_roles"],
                "required_role_matches": sorted(candidate_roles & required_roles),
                "new_required_roles": [],
                "connected_selected_count": len(
                    relation_neighbors[fact_id] & selected_ids
                ),
                "role_is_anchored": bool(
                    (query_terms & set(candidate["anchor_terms"])) - {"check", "checks"}
                    or relation_neighbors[fact_id] & selected_ids
                ),
                "retrieval_rank_gain": round(
                    float(candidate["retrieval_rank_gain"]), 6
                ),
                "source_diversity_gain": int(
                    str(candidate["doc_id"]) not in selected_sources
                ),
                "version_status_gain": 0,
                "presentation_penalty": int(presentation_only),
                "rejection_reason": (
                    "presentation_only_noise"
                    if presentation_only
                    else "budget_lower_marginal_gain"
                    if len(selected) >= fact_limit
                    else "no_positive_marginal_gain"
                ),
            }
        )
    return {
        "packet_version": "reasoning-evidence-packet-v3",
        "objective": query,
        "obligations": obligations,
        "reasoning_contract": reasoning_contract,
        "facts": facts,
        "relations": packet_relations,
        "gaps": gaps,
        "selection": {
            "algorithm": "role_aware_proposition_path_packer_v3",
            "rag_chunk_constraint": True,
            "navigation_relation_types": sorted(
                {str(row["relation_type"]) for row in navigation_relations}
            ),
            "exposed_relation_types": sorted(
                {str(row["relation_type"]) for row in packet_relations}
            ),
            "reserved_path_type": reserved_path_type,
            "eligible_chunk_count": len(eligible_chunks),
            "candidate_count": len(candidates),
            "selected_count": len(facts),
            "decision_log": decision_log,
        },
    }
