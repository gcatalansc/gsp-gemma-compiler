from __future__ import annotations

import json
import math
import sqlite3
from hashlib import sha256
from pathlib import Path
from typing import Any

from gspgemma.compiler.pipeline import compile_evidence, normalize_text, stable_node_id
from gspgemma.ingest.pipeline import build_corpus_index
from gspgemma.reports import utc_now, write_report
from gspgemma.retrieval.pipeline import deterministic_uuid, normalize_query
from gspgemma.retrieval.sqlite_store import build_sqlite_store

GRAPH_VERSION = "gspgemma-semantic-graph-v1"
GRAPH_SUPPORTED_EDGE_TYPES = {
    "supports",
    "contradicts",
    "depends_on",
    "same_as",
    "corefers_with",
    "precedes",
}
STOPWORDS = {
    "a",
    "al",
    "and",
    "ante",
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


def token_set(text: str) -> set[str]:
    return {
        token
        for token in normalize_text(text).split()
        if len(token) > 2 and token not in STOPWORDS
    }


def graph_id(prefix: str, value: str) -> str:
    return stable_node_id(prefix, value)


def compact_hash(value: str) -> str:
    return sha256(value.encode("utf-8")).hexdigest()


def provenance_from_support(support: dict[str, Any] | None) -> dict[str, Any]:
    support = support or {}
    evidence_id = str(support.get("evidence_id", ""))
    source_id = str(support.get("source_id", ""))
    return {
        "support": [
            {
                "evidence_id": evidence_id,
                "source_id": source_id,
                "span": support.get("span", {"start": 0, "end": 0}),
            }
        ]
    }


def first_support(payload: dict[str, Any]) -> dict[str, Any]:
    supports = payload.get("provenance", {}).get("support", [])
    return supports[0] if supports else {}


def corpus_evidence_bundle(index: dict[str, Any]) -> dict[str, Any]:
    items = []
    for chunk in index.get("chunks", []):
        evidence_id = deterministic_uuid("gspgemma:graph-evidence", chunk["chunk_id"])
        items.append(
            {
                "evidence_id": evidence_id,
                "doc_id": chunk["doc_id"],
                "chunk_id": chunk["chunk_id"],
                "source_uri": chunk["source_uri"],
                "title": chunk["title"],
                "section_path": chunk["section_path"],
                "modality": chunk["modality"],
                "span_start": chunk["span_start"],
                "span_end": chunk["span_end"],
                "text": chunk["text"],
                "metadata": {
                    "language": "unknown",
                    "trust_tier": "high",
                    "version": "1",
                },
                "scores": {
                    "sparse": 1.0,
                    "fusion": 1.0,
                    "trust": 1.0,
                },
                "retrieval_path": {
                    "channels": ["offline_graph_build"],
                    "matched_subqueries": ["offline_graph_build"],
                },
                "flags": {
                    "low_trust": False,
                    "likely_injected": False,
                },
            }
        )
    return {
        "request_id": deterministic_uuid(
            "gspgemma:graph-build-request",
            str(index.get("corpus_dir", "corpus")),
        ),
        "normalized_query": "offline_graph_build",
        "rewritten_queries": ["offline_graph_build"],
        "subqueries": ["offline_graph_build"],
        "route_taken": ["offline_graph_build"],
        "retrieval_confidence": 1.0 if items else 0.0,
        "evidence_sufficiency": "sufficient" if items else "insufficient",
        "conflicts_present": False,
        "evidence_items": items,
        "debug": {
            "dropped_candidates": 0,
            "rerank_depth": len(items),
            "corrective_rounds_used": 0,
        },
    }


def node(
    *,
    node_id: str,
    node_type: str,
    label: str,
    text: str,
    provenance: dict[str, Any],
    score: float = 1.0,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    support = provenance.get("support", [])
    if not support:
        raise ValueError(f"graph node {node_id} is missing provenance support")
    support_hash = compact_hash(json.dumps(support, sort_keys=True))
    return {
        "node_id": node_id,
        "node_type": node_type,
        "label": label,
        "text": text,
        "tokens": sorted(token_set(f"{label} {text}")),
        "score": round(score, 6),
        "support_hash": support_hash,
        "provenance": provenance,
        "metadata": metadata or {},
    }


def edge(
    *,
    edge_id: str,
    edge_type: str,
    source_node: str,
    target_node: str,
    provenance: dict[str, Any],
    confidence: float,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if edge_type not in GRAPH_SUPPORTED_EDGE_TYPES:
        raise ValueError(f"unsupported graph edge type: {edge_type}")
    support = provenance.get("support", [])
    if not support:
        raise ValueError(f"graph edge {edge_id} is missing provenance support")
    support_hash = compact_hash(json.dumps(support, sort_keys=True))
    return {
        "edge_id": edge_id,
        "edge_type": edge_type,
        "source_node": source_node,
        "target_node": target_node,
        "confidence": round(confidence, 6),
        "support_hash": support_hash,
        "provenance": provenance,
        "metadata": metadata or {},
    }


def build_graph_payload(index: dict[str, Any]) -> dict[str, Any]:
    evidence_bundle = corpus_evidence_bundle(index)
    compiled = compile_evidence(evidence_bundle)
    compilation_bundle = compiled["compilation_bundle"]
    generated_at = utc_now()
    nodes: dict[str, dict[str, Any]] = {}
    edges: dict[str, dict[str, Any]] = {}

    for document in index.get("documents", []):
        doc_chunks = [
            chunk for chunk in index.get("chunks", []) if chunk["doc_id"] == document["doc_id"]
        ]
        support = {
            "evidence_id": deterministic_uuid(
                "gspgemma:graph-document-evidence",
                document["doc_id"],
            ),
            "source_id": document["doc_id"],
            "span": {"start": 0, "end": 0},
        }
        nodes[document["doc_id"]] = node(
            node_id=document["doc_id"],
            node_type="document",
            label=document["title"],
            text=document.get("relative_path", document["source_uri"]),
            provenance=provenance_from_support(support),
            score=1.0,
            metadata={"chunk_count": len(doc_chunks), "source_uri": document["source_uri"]},
        )

    evidence_by_id = {item["evidence_id"]: item for item in evidence_bundle["evidence_items"]}
    for item in evidence_bundle["evidence_items"]:
        evidence_node_id = graph_id("ev", item["evidence_id"])
        support = {
            "evidence_id": item["evidence_id"],
            "source_id": item["doc_id"],
            "span": {"start": item["span_start"], "end": item["span_end"]},
        }
        nodes[evidence_node_id] = node(
            node_id=evidence_node_id,
            node_type="evidence",
            label=item["chunk_id"],
            text=item["text"],
            provenance=provenance_from_support(support),
            score=1.0,
            metadata={
                "evidence_id": item["evidence_id"],
                "chunk_id": item["chunk_id"],
                "doc_id": item["doc_id"],
                "source_uri": item["source_uri"],
            },
        )
        edge_id = graph_id("edge", f"{item['doc_id']}:supports:{evidence_node_id}")
        edges[edge_id] = edge(
            edge_id=edge_id,
            edge_type="supports",
            source_node=item["doc_id"],
            target_node=evidence_node_id,
            provenance=provenance_from_support(support),
            confidence=1.0,
            metadata={"kind": "document_to_evidence"},
        )

    for entity in compilation_bundle.get("canonical_entities", []):
        support = first_support(entity)
        nodes[entity["entity_id"]] = node(
            node_id=entity["entity_id"],
            node_type="entity",
            label=entity["canonical_name"],
            text=" ".join(entity.get("aliases", [])),
            provenance=entity["provenance"],
            score=entity.get("confidence", {}).get("aggregate", 0.0),
            metadata={
                "type_id": entity["type_id"],
                "evidence_id": support.get("evidence_id", ""),
                "source_id": support.get("source_id", ""),
            },
        )

    frame_by_id = {frame["frame_id"]: frame for frame in compilation_bundle.get("frames", [])}
    for frame in compilation_bundle.get("frames", []):
        qualifiers = frame.get("qualifiers", {})
        support = first_support(frame)
        nodes[frame["frame_id"]] = node(
            node_id=frame["frame_id"],
            node_type="claim",
            label=str(qualifiers.get("claim_text", frame["predicate_id"])),
            text=str(qualifiers.get("quote", qualifiers.get("claim_text", ""))),
            provenance=frame["provenance"],
            score=frame.get("epistemic", {}).get("confidence", {}).get("final", 0.0),
            metadata={
                "claim_id": qualifiers.get("claim_id", frame["frame_id"]),
                "claim_text": qualifiers.get("claim_text", ""),
                "claim_type": qualifiers.get("claim_type", frame["frame_type"]),
                "predicate_id": frame["predicate_id"],
                "polarity": frame["polarity"],
                "evidence_id": support.get("evidence_id", ""),
                "source_id": support.get("source_id", ""),
                "quote": qualifiers.get("quote", ""),
                "support_status": frame.get("validation_state", {}).get(
                    "support_status",
                    "unsupported",
                ),
                "validation_status": frame.get("validation_state", {}).get(
                    "final_status",
                    "flagged",
                ),
            },
        )
        evidence_id = str(support.get("evidence_id", ""))
        evidence_node_id = graph_id("ev", evidence_id)
        if evidence_node_id in nodes:
            edge_id = graph_id("edge", f"{frame['frame_id']}:supports:{evidence_node_id}")
            edges[edge_id] = edge(
                edge_id=edge_id,
                edge_type="supports",
                source_node=frame["frame_id"],
                target_node=evidence_node_id,
                provenance=frame["provenance"],
                confidence=0.98,
                metadata={"kind": "claim_to_evidence"},
            )
        for role, entity_id in sorted(frame.get("arguments", {}).items()):
            if entity_id in nodes:
                edge_id = graph_id("edge", f"{frame['frame_id']}:depends_on:{entity_id}:{role}")
                edges[edge_id] = edge(
                    edge_id=edge_id,
                    edge_type="depends_on",
                    source_node=frame["frame_id"],
                    target_node=entity_id,
                    provenance=frame["provenance"],
                    confidence=0.82,
                    metadata={"kind": "claim_argument", "role": role},
                )

    for relation in compilation_bundle.get("relations", []):
        if relation["source_node"] not in frame_by_id or relation["target_node"] not in frame_by_id:
            continue
        edges[relation["relation_id"]] = edge(
            edge_id=relation["relation_id"],
            edge_type=relation["relation_type"],
            source_node=relation["source_node"],
            target_node=relation["target_node"],
            provenance=relation["provenance"],
            confidence=relation["confidence"],
            metadata={"kind": "compilation_relation"},
        )

    frames = list(compilation_bundle.get("frames", []))
    for left_index, left in enumerate(frames):
        left_support = first_support(left)
        left_evidence = evidence_by_id.get(str(left_support.get("evidence_id", "")), {})
        left_terms = token_set(
            " ".join(
                [
                    str(left.get("qualifiers", {}).get("claim_text", "")),
                    str(left.get("qualifiers", {}).get("quote", "")),
                    str(left_evidence.get("title", "")),
                ]
            )
        )
        for right in frames[left_index + 1 :]:
            if left["frame_id"] == right["frame_id"]:
                continue
            right_support = first_support(right)
            same_source = left_support.get("source_id") == right_support.get("source_id")
            right_terms = token_set(
                f"{right.get('qualifiers', {}).get('claim_text', '')} "
                f"{right.get('qualifiers', {}).get('quote', '')}"
            )
            overlap = left_terms & right_terms
            if not same_source and len(overlap) < 2:
                continue
            confidence = min(0.88, 0.5 + len(overlap) * 0.08 + (0.12 if same_source else 0.0))
            provenance = {
                "support": [
                    *left["provenance"]["support"],
                    *right["provenance"]["support"],
                ]
            }
            edge_id = graph_id("edge", f"{left['frame_id']}:depends_on:{right['frame_id']}")
            edges[edge_id] = edge(
                edge_id=edge_id,
                edge_type="depends_on",
                source_node=left["frame_id"],
                target_node=right["frame_id"],
                provenance=provenance,
                confidence=confidence,
                metadata={"kind": "lexical_or_source_path", "overlap_terms": sorted(overlap)},
            )

    return {
        "status": "pass",
        "generated_at": generated_at,
        "graph_version": GRAPH_VERSION,
        "corpus_dir": index.get("corpus_dir"),
        "checked_count": len(nodes) + len(edges),
        "failed_count": 0,
        "failures": [],
        "node_count": len(nodes),
        "edge_count": len(edges),
        "node_type_counts": count_by(nodes.values(), "node_type"),
        "edge_type_counts": count_by(edges.values(), "edge_type"),
        "evidence_bundle": evidence_bundle,
        "compilation_bundle": compilation_bundle,
        "nodes": sorted(nodes.values(), key=lambda item: item["node_id"]),
        "edges": sorted(edges.values(), key=lambda item: item["edge_id"]),
    }


def count_by(items: Any, key: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in items:
        value = str(item.get(key, "unknown"))
        counts[value] = counts.get(value, 0) + 1
    return dict(sorted(counts.items()))


def reset_graph_tables(connection: sqlite3.Connection) -> None:
    connection.executescript(
        """
        DROP TABLE IF EXISTS graph_nodes;
        DROP TABLE IF EXISTS graph_edges;
        DROP TABLE IF EXISTS graph_metadata;

        CREATE TABLE graph_nodes (
          node_id TEXT PRIMARY KEY,
          node_type TEXT NOT NULL,
          label TEXT NOT NULL,
          text TEXT NOT NULL,
          tokens_json TEXT NOT NULL,
          score REAL NOT NULL,
          support_hash TEXT NOT NULL,
          provenance_json TEXT NOT NULL,
          metadata_json TEXT NOT NULL
        );

        CREATE TABLE graph_edges (
          edge_id TEXT PRIMARY KEY,
          edge_type TEXT NOT NULL,
          source_node TEXT NOT NULL,
          target_node TEXT NOT NULL,
          confidence REAL NOT NULL,
          support_hash TEXT NOT NULL,
          provenance_json TEXT NOT NULL,
          metadata_json TEXT NOT NULL
        );

        CREATE TABLE graph_metadata (
          key TEXT PRIMARY KEY,
          value_json TEXT NOT NULL
        );
        """
    )


def write_graph_to_sqlite(payload: dict[str, Any], db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as connection:
        reset_graph_tables(connection)
        connection.executemany(
            """
            INSERT INTO graph_nodes (
              node_id, node_type, label, text, tokens_json, score,
              support_hash, provenance_json, metadata_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    item["node_id"],
                    item["node_type"],
                    item["label"],
                    item["text"],
                    json.dumps(item["tokens"], sort_keys=True),
                    item["score"],
                    item["support_hash"],
                    json.dumps(item["provenance"], sort_keys=True),
                    json.dumps(item["metadata"], sort_keys=True),
                )
                for item in payload["nodes"]
            ],
        )
        connection.executemany(
            """
            INSERT INTO graph_edges (
              edge_id, edge_type, source_node, target_node, confidence,
              support_hash, provenance_json, metadata_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    item["edge_id"],
                    item["edge_type"],
                    item["source_node"],
                    item["target_node"],
                    item["confidence"],
                    item["support_hash"],
                    json.dumps(item["provenance"], sort_keys=True),
                    json.dumps(item["metadata"], sort_keys=True),
                )
                for item in payload["edges"]
            ],
        )
        metadata = {
            "graph_version": payload["graph_version"],
            "generated_at": payload["generated_at"],
            "node_count": payload["node_count"],
            "edge_count": payload["edge_count"],
            "node_type_counts": payload["node_type_counts"],
            "edge_type_counts": payload["edge_type_counts"],
        }
        connection.executemany(
            "INSERT INTO graph_metadata (key, value_json) VALUES (?, ?)",
            [(key, json.dumps(value, sort_keys=True)) for key, value in metadata.items()],
        )


def load_graph_from_sqlite(db_path: Path) -> dict[str, Any]:
    if not db_path.exists():
        raise FileNotFoundError(f"SQLite graph store does not exist: {db_path}")
    with sqlite3.connect(db_path) as connection:
        connection.row_factory = sqlite3.Row
        nodes = [
            {
                "node_id": row["node_id"],
                "node_type": row["node_type"],
                "label": row["label"],
                "text": row["text"],
                "tokens": json.loads(row["tokens_json"]),
                "score": float(row["score"]),
                "support_hash": row["support_hash"],
                "provenance": json.loads(row["provenance_json"]),
                "metadata": json.loads(row["metadata_json"]),
            }
            for row in connection.execute("SELECT * FROM graph_nodes ORDER BY node_id").fetchall()
        ]
        edges = [
            {
                "edge_id": row["edge_id"],
                "edge_type": row["edge_type"],
                "source_node": row["source_node"],
                "target_node": row["target_node"],
                "confidence": float(row["confidence"]),
                "support_hash": row["support_hash"],
                "provenance": json.loads(row["provenance_json"]),
                "metadata": json.loads(row["metadata_json"]),
            }
            for row in connection.execute("SELECT * FROM graph_edges ORDER BY edge_id").fetchall()
        ]
        metadata = {
            row["key"]: json.loads(row["value_json"])
            for row in connection.execute("SELECT * FROM graph_metadata").fetchall()
        }
    return {"nodes": nodes, "edges": edges, "metadata": metadata}


def build_graph_index(
    corpus_dir: Path | str,
    *,
    db_path: Path,
    rebuild_store: bool = True,
) -> dict[str, Any]:
    index = build_corpus_index(corpus_dir)
    if rebuild_store:
        build_sqlite_store(index, db_path)
    payload = build_graph_payload(index)
    write_graph_to_sqlite(payload, db_path)
    return payload


def write_graph_index_reports(payload: dict[str, Any], root: Path | None = None) -> None:
    target_root = root
    report_payload = {
        key: value
        for key, value in payload.items()
        if key not in {"evidence_bundle", "compilation_bundle"}
    }
    write_report("graph_index.json", report_payload, target_root)
    lines = [
        "# GSP Semantic Graph Index",
        "",
        f"- Status: {payload['status']}",
        f"- Graph version: {payload['graph_version']}",
        f"- Nodes: {payload['node_count']}",
        f"- Edges: {payload['edge_count']}",
        "",
        "## Node Types",
        "",
        "| type | count |",
        "| --- | ---: |",
    ]
    for key, value in payload["node_type_counts"].items():
        lines.append(f"| {key} | {value} |")
    lines.extend(["", "## Edge Types", "", "| type | count |", "| --- | ---: |"])
    for key, value in payload["edge_type_counts"].items():
        lines.append(f"| {key} | {value} |")
    lines.extend(
        [
            "",
            "## Inspection",
            "",
            "Every graph node and edge includes provenance support and support_hash.",
            "The graph is rich offline; runtime sends only compact path cards to the model.",
        ]
    )
    target = (target_root or Path("reports")) / "graph_index.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")


def query_overlap_score(query_terms: set[str], node: dict[str, Any]) -> float:
    node_terms = set(node.get("tokens", [])) | token_set(
        f"{node.get('label', '')} {node.get('text', '')}"
    )
    if not query_terms or not node_terms:
        return 0.0
    overlap = len(query_terms & node_terms)
    return round(overlap / max(1, len(query_terms)), 6)


def adjacency(edges: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    graph: dict[str, list[dict[str, Any]]] = {}
    for item in edges:
        graph.setdefault(item["source_node"], []).append(item)
        reverse = {**item, "source_node": item["target_node"], "target_node": item["source_node"]}
        graph.setdefault(item["target_node"], []).append(reverse)
    for values in graph.values():
        values.sort(key=lambda edge_item: (-edge_item["confidence"], edge_item["edge_id"]))
    return graph


def graph_retrieve(
    query: str,
    *,
    db_path: Path,
    token_budget: int = 420,
    max_claims: int = 3,
    max_paths: int = 3,
) -> dict[str, Any]:
    graph = load_graph_from_sqlite(db_path)
    nodes = {item["node_id"]: item for item in graph["nodes"]}
    edges = graph["edges"]
    by_adj = adjacency(edges)
    query_terms = token_set(query)
    activated = []
    for item in graph["nodes"]:
        if item["node_type"] not in {"claim", "entity", "concept", "evidence"}:
            continue
        overlap = query_overlap_score(query_terms, item)
        if overlap <= 0:
            continue
        centrality = min(1.0, len(by_adj.get(item["node_id"], [])) / 8.0)
        support = float(item.get("score", 0.0))
        score = round(overlap * 0.55 + support * 0.25 + centrality * 0.2, 6)
        activated.append({**item, "activation_score": score, "query_overlap": overlap})
    activated.sort(key=lambda item: (-item["activation_score"], item["node_id"]))

    selected_claims = [item for item in activated if item["node_type"] == "claim"][:max_claims]
    if not selected_claims:
        selected_claims = [
            item for item in sorted(
                [node_item for node_item in nodes.values() if node_item["node_type"] == "claim"],
                key=lambda node_item: (-node_item["score"], node_item["node_id"]),
            )
        ][: min(2, max_claims)]

    path_cards = []
    used_edges: set[str] = set()
    for claim in selected_claims:
        neighbors = by_adj.get(claim["node_id"], [])
        ranked_neighbors = []
        for edge_item in neighbors:
            target = nodes.get(edge_item["target_node"])
            if not target:
                continue
            target_overlap = query_overlap_score(query_terms, target)
            target_type = str(target.get("node_type", ""))
            edge_bonus = 0.0
            if edge_item["edge_type"] in {"contradicts", "depends_on"}:
                edge_bonus += 0.28
            if target_type == "claim":
                edge_bonus += 0.22
            elif target_type in {"entity", "concept"}:
                edge_bonus += 0.1
            elif target_type == "evidence":
                edge_bonus -= 0.25
            score = round(
                edge_item["confidence"] * 0.45
                + float(target.get("score", 0.0)) * 0.25
                + target_overlap * 0.25
                + edge_bonus,
                6,
            )
            ranked_neighbors.append((score, edge_item, target))
        ranked_neighbors.sort(key=lambda item: (-item[0], item[1]["edge_id"]))
        for score, edge_item, target in ranked_neighbors[:2]:
            if len(path_cards) >= max_paths:
                break
            used_edges.add(edge_item["edge_id"])
            path_cards.append(
                {
                    "path_id": graph_id("path", f"{claim['node_id']}:{edge_item['edge_id']}"),
                    "score": score,
                    "source_node": claim["node_id"],
                    "source_label": claim["label"],
                    "relation": edge_item["edge_type"],
                    "target_node": target["node_id"],
                    "target_type": target["node_type"],
                    "target_label": target["label"],
                    "evidence_id": first_evidence_id(edge_item["provenance"]),
                    "evidence_ids": evidence_ids_from_provenance(edge_item["provenance"]),
                    "support_hash": edge_item["support_hash"],
                    "provenance": edge_item["provenance"],
                }
            )
        if len(path_cards) >= max_paths:
            break

    selected_node_ids = {item["node_id"] for item in selected_claims}
    for path in path_cards:
        selected_node_ids.add(path["source_node"])
        selected_node_ids.add(path["target_node"])
    selected_edges = [item for item in edges if item["edge_id"] in used_edges]
    selected_nodes = [nodes[node_id] for node_id in sorted(selected_node_ids) if node_id in nodes]
    conflict_cards = [
        {
            "edge_id": item["edge_id"],
            "source_node": item["source_node"],
            "target_node": item["target_node"],
            "evidence_ids": evidence_ids_from_provenance(item["provenance"]),
            "support_hash": item["support_hash"],
            "provenance": item["provenance"],
        }
        for item in edges
        if item["edge_type"] == "contradicts"
        and (item["source_node"] in selected_node_ids or item["target_node"] in selected_node_ids)
    ]

    token_estimate = graph_packet_token_estimate(selected_claims, path_cards, conflict_cards)
    while selected_claims and token_estimate > token_budget:
        selected_claims.pop()
        selected_node_ids = {item["node_id"] for item in selected_claims}
        path_cards = [
            path
            for path in path_cards
            if path["source_node"] in selected_node_ids or path["target_node"] in selected_node_ids
        ]
        conflict_cards = [
            card
            for card in conflict_cards
            if card["source_node"] in selected_node_ids or card["target_node"] in selected_node_ids
        ]
        token_estimate = graph_packet_token_estimate(selected_claims, path_cards, conflict_cards)

    return {
        "status": "pass",
        "generated_at": utc_now(),
        "graph_version": graph["metadata"].get("graph_version", GRAPH_VERSION),
        "query": query,
        "normalized_query": normalize_query(query),
        "token_budget": token_budget,
        "token_estimate": token_estimate,
        "activated_nodes": [
            summarize_node(item) for item in activated[: min(20, len(activated))]
        ],
        "selected_nodes": [summarize_node(item) for item in selected_nodes],
        "selected_edges": selected_edges,
        "claim_nodes": [summarize_node(item) for item in selected_claims],
        "path_cards": path_cards,
        "conflict_cards": conflict_cards,
        "checked_count": len(selected_nodes) + len(selected_edges),
        "failed_count": 0,
        "failures": [],
    }


def summarize_node(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "node_id": item["node_id"],
        "node_type": item["node_type"],
        "label": item["label"],
        "text": item.get("text", ""),
        "score": item.get("score", 0.0),
        "activation_score": item.get("activation_score", 0.0),
        "query_overlap": item.get("query_overlap", 0.0),
        "support_hash": item["support_hash"],
        "provenance": item["provenance"],
        "metadata": item.get("metadata", {}),
    }


def first_evidence_id(provenance: dict[str, Any]) -> str:
    ids = evidence_ids_from_provenance(provenance)
    return ids[0] if ids else ""


def evidence_ids_from_provenance(provenance: dict[str, Any]) -> list[str]:
    return [
        str(item.get("evidence_id", ""))
        for item in provenance.get("support", [])
        if item.get("evidence_id")
    ]


def graph_packet_token_estimate(
    claims: list[dict[str, Any]],
    path_cards: list[dict[str, Any]],
    conflict_cards: list[dict[str, Any]],
) -> int:
    claim_surfaces = []
    for item in claims:
        secondary = item.get("secondary_quote") or {}
        secondary_quote = (
            secondary.get("quote", "") if isinstance(secondary, dict) else str(secondary)
        )
        claim_surfaces.append(
            " ".join(
                [
                    str(item.get("label", "")),
                    str(item.get("claim", "")),
                    str(item.get("claim_text", "")),
                    str(item.get("quote", "")),
                    secondary_quote,
                ]
            ).strip()
        )
    text = json.dumps(
        {
            "claims": claim_surfaces,
            "paths": path_cards,
            "conflicts": conflict_cards,
        },
        sort_keys=True,
    )
    return max(1, math.ceil(len(text.split()) * 1.15))


def short_text(value: Any, *, max_words: int = 14) -> str:
    words = str(value).split()
    if len(words) <= max_words:
        return " ".join(words)
    return " ".join(words[:max_words])


def compact_quote(claim_text: Any, quote: Any, *, max_words: int = 18) -> str:
    claim = str(claim_text)
    source_quote = str(quote or "")
    if not source_quote or normalize_text(source_quote) == normalize_text(claim):
        return ""
    return short_text(source_quote, max_words=max_words)


def prompt_claim_card(card: dict[str, Any]) -> dict[str, Any]:
    prompt_card = {
        "claim_text": card.get("claim_text", ""),
        "evidence_id": card.get("evidence_id", ""),
    }
    if card.get("quote"):
        prompt_card["quote"] = card["quote"]
    if secondary := card.get("secondary_quote"):
        prompt_card["secondary_evidence_id"] = secondary.get("evidence_id", "")
        prompt_card["secondary_quote"] = secondary.get("quote", "")
    return {key: value for key, value in prompt_card.items() if value}


def prompt_path_card(path: dict[str, Any]) -> dict[str, Any]:
    prompt_card = {
        "source_label": short_text(path.get("source_label", ""), max_words=10),
        "relation": path.get("relation", ""),
        "target_label": short_text(path.get("target_label", ""), max_words=10),
        "evidence_id": path.get("evidence_id", ""),
        "support_hash": path.get("support_hash", ""),
    }
    return {key: value for key, value in prompt_card.items() if value}


def path_touches_selected_claim(path: dict[str, Any], claim_cards: list[dict[str, Any]]) -> bool:
    path_terms = token_set(
        f"{path.get('source_label', '')} {path.get('target_label', '')}"
    )
    if not path_terms:
        return False
    for card in claim_cards:
        claim_terms = token_set(
            f"{card.get('claim_text', '')} {card.get('quote', '')}"
        )
        if len(path_terms & claim_terms) >= 2:
            return True
    return False


def path_card_rejection_reason(
    path: dict[str, Any],
    *,
    path_evidence: str,
    claim_cards: list[dict[str, Any]],
) -> str | None:
    if not path_evidence:
        return "missing_citable_evidence"
    if path.get("relation") not in {"depends_on", "contradicts"}:
        return "non_reasoning_relation"
    if path.get("target_type") == "evidence":
        return "evidence_node_not_reasoning_connector"
    if not path_touches_selected_claim(path, claim_cards):
        return "does_not_touch_selected_claim"
    return None


def build_graph_task_projection(
    *,
    query: str,
    graph_retrieval: dict[str, Any],
    base_projection: dict[str, Any],
    evidence_bundle: dict[str, Any] | None = None,
) -> dict[str, Any]:
    claim_cards = []
    mandatory_citations: list[str] = []
    seen_claim_keys: set[str] = set()
    base_claim_cards = list(base_projection.get("profile", {}).get("claim_cards", []))
    for card in base_claim_cards:
        claim_key = normalize_text(
            f"{card.get('claim_text', '')} {card.get('evidence_id', '')}"
        )
        if not claim_key:
            continue
        seen_claim_keys.add(claim_key)
        evidence_id = str(card.get("evidence_id", ""))
        if evidence_id:
            mandatory_citations.append(evidence_id)
        claim_text = str(card.get("claim_text", ""))
        claim_cards.append(
            {
                "claim_id": str(card.get("claim_id", "")),
                "frame_id": str(card.get("frame_id", "")),
                "claim_text": claim_text,
                "claim_type": str(card.get("claim_type", "claim")),
                "evidence_id": evidence_id,
                "quote": compact_quote(claim_text, card.get("quote", "")),
                "source_id": str(card.get("source_id", "")),
                "support_hash": str(card.get("support_hash", "")),
                "support_status": str(card.get("support_status", "supported")),
                "coverage_terms": list(card.get("coverage_terms", [])),
                "graph_score": 0.86,
                "graph_origin": "base_compiled",
            }
        )
        if secondary := card.get("secondary_quote"):
            secondary_evidence_id = str(secondary.get("evidence_id", ""))
            if secondary_evidence_id:
                mandatory_citations.append(secondary_evidence_id)
            claim_cards[-1]["secondary_quote"] = {
                "evidence_id": secondary_evidence_id,
                "quote": short_text(secondary.get("quote", ""), max_words=20),
                "source_id": str(secondary.get("source_id", "")),
            }

    max_claim_cards = max(5, len(claim_cards))
    for node_item in graph_retrieval.get("claim_nodes", []):
        if len(claim_cards) >= max_claim_cards:
            break
        metadata = node_item.get("metadata", {})
        evidence_id = remap_evidence_id(
            str(metadata.get("evidence_id") or first_evidence_id(node_item["provenance"])),
            node_item["provenance"],
            evidence_bundle,
        )
        evidence_id = keep_only_query_evidence(evidence_id, evidence_bundle)
        if evidence_id:
            mandatory_citations.append(evidence_id)
        graph_card = {
            "claim_id": str(metadata.get("claim_id", node_item["node_id"])),
            "frame_id": node_item["node_id"],
            "claim_text": str(metadata.get("claim_text") or node_item["label"]),
            "claim_type": str(metadata.get("claim_type", "claim")),
            "evidence_id": evidence_id,
            "source_id": str(metadata.get("source_id", "")),
            "support_hash": node_item["support_hash"],
            "support_status": str(metadata.get("support_status", "supported")),
            "graph_score": node_item.get("activation_score", node_item.get("score", 0.0)),
            "graph_origin": "graph_retrieval",
        }
        graph_card["quote"] = compact_quote(
            graph_card["claim_text"],
            metadata.get("quote") or node_item.get("text", ""),
        )
        claim_key = normalize_text(f"{graph_card['claim_text']} {graph_card['evidence_id']}")
        if claim_key in seen_claim_keys:
            continue
        seen_claim_keys.add(claim_key)
        claim_cards.append(graph_card)
    compact_path_cards = []
    rejected_path_cards = []
    for path in graph_retrieval.get("path_cards", []):
        path_evidence = remap_evidence_id(
            str(path.get("evidence_id", "")),
            path.get("provenance", {}),
            evidence_bundle,
        )
        path_evidence = keep_only_query_evidence(path_evidence, evidence_bundle)
        rejection_reason = path_card_rejection_reason(
            path,
            path_evidence=path_evidence,
            claim_cards=claim_cards,
        )
        if rejection_reason:
            rejected_path_cards.append(
                {
                    "path_id": path.get("path_id", ""),
                    "reason": rejection_reason,
                    "relation": path.get("relation", ""),
                    "target_type": path.get("target_type", ""),
                }
            )
            continue
        mandatory_citations.append(path_evidence)
        compact_path_cards.append(
            {
                "path_id": path.get("path_id", ""),
                "score": path.get("score", 0.0),
                "source_label": short_text(path.get("source_label", "")),
                "relation": path.get("relation", ""),
                "target_label": short_text(path.get("target_label", "")),
                "target_type": path.get("target_type", ""),
                "evidence_id": path_evidence,
                "support_hash": path.get("support_hash", ""),
            }
        )
    compact_conflict_cards = []
    for conflict in graph_retrieval.get("conflict_cards", []):
        remapped_evidence_ids = sorted(
            {
                remap_evidence_id(str(item), conflict.get("provenance", {}), evidence_bundle)
                for item in conflict.get("evidence_ids", [])
            }
        )
        remapped_evidence_ids = [
            item
            for item in remapped_evidence_ids
            if keep_only_query_evidence(item, evidence_bundle)
        ]
        mandatory_citations.extend(remapped_evidence_ids)
        compact_conflict_cards.append(
            {
                "edge_id": conflict.get("edge_id", ""),
                "source_node": conflict.get("source_node", ""),
                "target_node": conflict.get("target_node", ""),
                "evidence_ids": remapped_evidence_ids,
                "support_hash": conflict.get("support_hash", ""),
            }
        )

    mandatory_citations = sorted({item for item in mandatory_citations if item})
    graph_packet = {
        "objective": query,
        "claim_cards": [prompt_claim_card(card) for card in claim_cards],
        "path_cards": [prompt_path_card(path) for path in compact_path_cards],
        "conflict_cards": compact_conflict_cards,
        "activated_node_count": len(graph_retrieval.get("activated_nodes", [])),
        "selected_node_count": len(graph_retrieval.get("selected_nodes", [])),
        "selected_edge_count": len(graph_retrieval.get("selected_edges", [])),
        "token_estimate": graph_packet_token_estimate(
            [prompt_claim_card(card) for card in claim_cards],
            [prompt_path_card(path) for path in compact_path_cards],
            compact_conflict_cards,
        ),
        "instruction": (
            "Answer from claim_cards first. Use path_cards only as connectors. "
            "Do not infer beyond this packet."
        ),
    }
    injected_blocks = []
    for index, card in enumerate(claim_cards, start=1):
        injected_blocks.append(
            {
                "block_id": f"gblk-{index:03d}",
                "role": "evidence",
                "tokens": max(
                    1,
                    len(f"{card.get('claim_text', '')} {card.get('quote', '')}".split()),
                ),
                "source_ref": f"graph://{card['frame_id']}",
            }
        )
    for index, path in enumerate(compact_path_cards, start=1):
        injected_blocks.append(
            {
                "block_id": f"gpath-{index:03d}",
                "role": "constraint",
                "tokens": max(1, len(json.dumps(path, sort_keys=True).split())),
                "source_ref": f"graph-path://{path['path_id']}",
            }
        )
    uncertainty_notes = list(base_projection.get("uncertainty_notes", []))
    for conflict in compact_conflict_cards:
        uncertainty_notes.append(
            {
                "frame_id": conflict["source_node"],
                "issue": "conflicted",
                "description": f"Graph contradiction with {conflict['target_node']}.",
            }
        )

    current_confidence = 0.0
    if claim_cards:
        current_confidence = round(
            sum(float(card.get("graph_score", 0.0)) for card in claim_cards) / len(claim_cards),
            6,
        )
    return {
        **base_projection,
        "profile": {
            **base_projection.get("profile", {}),
            "claim_cards": claim_cards,
            "graph_task_packet": graph_packet,
            "coverage_summary": {
                **base_projection.get("profile", {}).get("coverage_summary", {}),
                "graph_selected_claims": len(claim_cards),
                "graph_selected_paths": len(compact_path_cards),
                "graph_rejected_paths": len(rejected_path_cards),
                "graph_rejected_path_cards": rejected_path_cards,
                "graph_conflicts": len(compact_conflict_cards),
            },
        },
        "injected_blocks": injected_blocks,
        "mandatory_citations": mandatory_citations,
        "uncertainty_notes": uncertainty_notes,
        "abstention_policy": {
            **base_projection.get("abstention_policy", {}),
            "current_confidence": current_confidence,
            "should_abstain": not claim_cards,
        },
    }


def write_graph_retrieval_report(report: dict[str, Any], root: Path | None = None) -> Path:
    return write_report("graph_retrieval.json", report, root)


def remap_evidence_id(
    evidence_id: str,
    provenance: dict[str, Any],
    evidence_bundle: dict[str, Any] | None,
) -> str:
    if not evidence_bundle:
        return evidence_id
    query_items = evidence_bundle.get("evidence_items", [])
    query_ids = {str(item.get("evidence_id", "")) for item in query_items}
    if evidence_id in query_ids:
        return evidence_id
    supports = provenance.get("support", [])
    for support in supports:
        source_id = str(support.get("source_id", ""))
        span = support.get("span", {})
        start = int(span.get("start", 0))
        end = int(span.get("end", 0))
        for item in query_items:
            same_doc = item.get("doc_id") == source_id
            overlaps = start <= int(item.get("span_end", 0)) and end >= int(
                item.get("span_start", 0)
            )
            if same_doc and overlaps:
                return str(item["evidence_id"])
    return evidence_id


def keep_only_query_evidence(
    evidence_id: str,
    evidence_bundle: dict[str, Any] | None,
) -> str:
    if not evidence_bundle or not evidence_id:
        return evidence_id
    query_ids = {
        str(item.get("evidence_id", ""))
        for item in evidence_bundle.get("evidence_items", [])
    }
    return evidence_id if evidence_id in query_ids else ""
