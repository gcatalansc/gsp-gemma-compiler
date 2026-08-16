from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from itertools import combinations
from typing import Any

SEMANTIC_INDEX_VERSION = "gspgemma.semantic-index.v3"

# Navigation edges remain useful offline, but only these typed edges are safe to
# expose as reasoning structure to a small model.
REASONING_RELATION_TYPES = {
    "causes",
    "contradicts",
    "precedes",
    "requires",
    "supersedes",
    "version_contrast",
}
SENTENCE_RE = re.compile(r"[^.!?\n]+(?:[.!?]+|$)")
TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)
STOPWORDS = {
    "after",
    "also",
    "and",
    "are",
    "across",
    "before",
    "can",
    "con",
    "del",
    "desde",
    "did",
    "does",
    "el",
    "for",
    "from",
    "into",
    "its",
    "las",
    "los",
    "must",
    "para",
    "por",
    "que",
    "rather",
    "should",
    "than",
    "the",
    "that",
    "this",
    "una",
    "with",
}

TOKEN_ALIASES = {
    "diagnose": "diagnos",
    "diagnosed": "diagnos",
    "diagnosis": "diagnos",
    "failed": "fail",
    "failure": "fail",
    "failures": "fail",
    "fixes": "fix",
    "preserve": "preserv",
    "preserved": "preserv",
    "preserving": "preserv",
    "prioritization": "priority",
    "prioritize": "priority",
    "prioritized": "priority",
    "retries": "retry",
    "retried": "retry",
    "recovery": "recover",
    "regions": "region",
    "validation": "validat",
    "validate": "validat",
    "validated": "validat",
    "verification": "verify",
    "verified": "verify",
}

QUERY_OPERATOR_TERMS = {
    "additional",
    "address",
    "answer",
    "available",
    "conservatively",
    "directly",
    "does",
    "evidence",
    "explain",
    "give",
    "identify",
    "include",
    "including",
    "merely",
    "needed",
    "process",
    "prove",
    "rather",
    "release",
    "requested",
    "which",
    "what",
    "when",
    "where",
    "while",
    "why",
}

ROLE_MARKERS = {
    "cause": [
        "because",
        "caused",
        "delayed",
        "due to",
        "lacked",
        "root cause",
        "which delayed",
    ],
    "failure": [
        "diagnosis",
        "failed",
        "failure",
        "incident",
        "lag",
        "lacked",
        "missing",
        "obsolete",
        "stalled",
    ],
    "corrective_action": [
        "add ",
        "capture ",
        "implement",
        "open an incident",
        "preserve ",
        "repair",
        "rehearse",
        "restore ",
        "retry",
        "run ",
    ],
    "verification": [
        "acceptance",
        "check",
        "confirm",
        "drill",
        "pass",
        "rehearse",
        "test",
        "validate",
        "verification",
        "verify",
    ],
    "trigger": ["above", "exceeds", "if ", "trigger", "when "],
    "evidence": [
        "approval ticket",
        "artifact digest",
        "audit",
        "evidence",
        "incident record",
        "logs",
        "metric",
        "timestamp",
    ],
    "evidence_inventory": [
        "each item must include",
        "evidence inventory",
        "must be able to connect",
        "required evidence",
        "required item",
    ],
    "evidence_boundary": [
        "cannot establish",
        "does not establish",
        "insufficient",
        "missing evidence",
        "not proven",
        "not recorded",
        "not supported",
    ],
    "escalation": ["escalate", "owner", "reviewer", "security lead"],
    "dependency": [
        "after ",
        "before ",
        "depends",
        "dependency",
        "finally ",
        "next ",
        "only after",
        "then ",
    ],
    "decision_criterion": [
        "avoids",
        "choose",
        "criteria",
        "preserve customer",
        "priority",
        "separate",
        "threshold",
        "trade-off",
    ],
    "presentation_only": [
        "color palette",
        "dashboard uses",
        "presentation notes",
        "styling",
    ],
    "capability": [
        " added ",
        " compares ",
        " exposes ",
        " includes ",
        " implements ",
        " is a ",
        " keeps ",
        " provides ",
        " runs ",
        " stores ",
        " supports ",
    ],
    "limitation": [
        "cannot ",
        "does not ",
        "limited",
        "not establish",
        "not prove",
        "optional",
        "outside",
        "skipped",
        "without ",
    ],
    "scope_inclusion": [
        "belongs",
        "in scope",
        "includes",
        "implementation must",
        "mvp includes",
        "project is",
        "scope covers",
    ],
    "scope_exclusion": [
        "deferred",
        "excluded",
        "must not implement",
        "must not require",
        "out of scope",
        "outside",
    ],
    "comparison_option": [
        "alternative",
        "compares",
        "mode",
        "option",
        "route",
        "versus",
    ],
    "prerequisite": [
        "before ",
        "invalid for",
        "only after",
        "prerequisite",
        "requires ",
        "must pass",
    ],
    "rationale": [
        "because",
        "ensures",
        "in order to",
        "meaning",
        "so that",
        "therefore",
    ],
}


def contains_marker(surface: str, marker: str) -> bool:
    return marker in surface


def proposition_semantic_roles(
    text: str,
    *,
    status: str | None = None,
    modality: str | None = None,
) -> set[str]:
    """Classify evidence by generic reasoning role, independent of project vocabulary."""
    surface = text.casefold()
    roles = {
        role
        for role, markers in ROLE_MARKERS.items()
        if any(contains_marker(surface, marker) for marker in markers)
    }
    resolved_status = status or proposition_status(text)
    resolved_modality = modality or proposition_modality(text)
    if resolved_status in {"current", "legacy", "deprecated", "draft"}:
        roles.add("version_authority")
    if resolved_modality in {"required", "prohibited"}:
        roles.add("constraint")
    if resolved_modality == "prohibited":
        roles.add("negative_constraint")
    if not roles:
        roles.add("observation")
    return roles


def infer_reasoning_contract(query: str) -> dict[str, Any]:
    """Turn a question into domain-neutral reasoning obligations without using gold."""
    surface = query.casefold()
    intents: list[str] = []
    if any(
        marker in surface
        for marker in [
            "does the available evidence prove",
            "does this corpus prove",
            "refuse to claim",
            "insufficient evidence",
            "missing evidence explicit",
            "missing evidence made explicit",
            "not enough evidence",
            "no hay evidencia",
            "prove production readiness",
            "whether the technical corpus proves",
        ]
    ):
        intents.append("evidence_sufficiency")
    if any(
        marker in surface
        for marker in [
            "current",
            "legacy",
            "draft",
            "supersed",
            "deprecated",
            "historical",
            "disagreement",
            "contradiction",
            "conflict",
        ]
    ):
        intents.append("version_resolution")
    if any(
        marker in surface
        for marker in ["why did", "what caused", "diagnos", "root cause", "failure rather"]
    ):
        intents.append(
            "failure_analysis"
            if "failure mode" in surface and "why " not in surface
            else "diagnosis"
        )
    if not intents and any(
        marker in surface
        for marker in ["prioritize", "rank ", "smallest set", "order them", "priority"]
    ):
        intents.append("prioritization")
    sequence_surface = any(
        marker in surface
        for marker in [
            "sequence",
            "steps",
            "from halt",
            "from indexing through",
            "multi-stage",
            "roadmap",
            "ordered",
            "starts at",
        ]
    ) or ("from " in surface and " through " in surface)
    if not intents and sequence_surface:
        intents.append("sequence")
    if not intents and any(
        marker in surface
        for marker in ["compare", "which mode", "which route", "which option"]
    ):
        intents.append("comparison")
    if not intents and any(
        marker in surface
        for marker in [
            "belongs in",
            "constraints and non-goals",
            "non-goals",
            "stay out",
            "in scope",
            "out of scope",
            "mvp",
        ]
    ):
        intents.append("scope_decision")
    if not intents and (
        any(marker in surface for marker in ["recruiter", "stakeholder", "portfolio"])
        and any(
            marker in surface
            for marker in [
                "caveat",
                "limited",
                "limitation",
                "limits",
                "not overstat",
                "without overstat",
            ]
        )
    ):
        intents.append("bounded_explanation")
    if not intents and any(
        marker in surface
        for marker in ["checked first", "check first", "triage first", "fails publication"]
    ):
        intents.append("triage")
    if not intents and any(
        marker in surface
        for marker in [
            "before trusting",
            "can be trusted",
            "must be rejected",
            "reject or limit",
            "rejected or limited",
        ]
    ):
        intents.append("evidence_filtering")
    if "version_resolution" not in intents and any(
        marker in surface
        for marker in [
            "choose between",
            "decide between",
            "decision criteria",
            "trade-off",
            "tradeoff",
        ]
    ):
        intents.append("decision")
    if any(marker in surface for marker in ["audit", "checklist", "inspectable"]):
        intents.append("audit")
    if not intents:
        intents.append("direct_synthesis")

    evidence_sufficiency_roles = (
        [("limitation", 2), ("evidence", 1)]
        if "refuse to claim" in surface or "only describe" in surface
        else [("evidence_boundary", 1), ("verification", 1)]
    )
    prioritization_roles = [
        ("corrective_action", 2),
        ("verification", 1),
        ("constraint", 1),
    ]
    if any(marker in surface for marker in ["order", "dependency", "smallest set"]):
        prioritization_roles.extend([("cause", 1), ("dependency", 1)])
    roles_by_intent = {
        "evidence_sufficiency": evidence_sufficiency_roles,
        "version_resolution": [("version_authority", 2), ("constraint", 1)],
        "diagnosis": [("cause", 2), ("corrective_action", 1), ("verification", 1)],
        "failure_analysis": [
            ("failure", 2),
            ("limitation", 1),
            ("evidence", 1),
            ("verification", 1),
        ],
        "evidence_filtering": [
            ("limitation", 2),
            ("verification", 1),
            ("evidence", 1),
        ],
        "prioritization": prioritization_roles,
        "sequence": [
            ("trigger", 1),
            ("corrective_action", 2),
            ("dependency", 1),
            ("verification", 1),
            ("evidence", 1),
        ],
        "decision": [
            ("decision_criterion", 1),
            ("constraint", 1),
            ("corrective_action", 1),
            ("verification", 1),
        ],
        "audit": [
            ("evidence_inventory", 1),
            ("evidence", 2),
            ("verification", 1),
            ("evidence_boundary", 1),
        ],
        "comparison": [("comparison_option", 2), ("decision_criterion", 1), ("limitation", 1)],
        "scope_decision": [("scope_inclusion", 1), ("scope_exclusion", 1), ("constraint", 1)],
        "bounded_explanation": [("capability", 2), ("evidence", 1), ("limitation", 1)],
        "triage": [("failure", 1), ("prerequisite", 1), ("verification", 1), ("rationale", 1)],
        "direct_synthesis": [("evidence", 1)],
    }
    if any(
        marker in surface
        for marker in ["escalat", "reviewer", "who must review", "who should review"]
    ):
        roles_by_intent = {
            **roles_by_intent,
            "explicit_escalation": [("escalation", 1)],
        }
        intents.append("explicit_escalation")

    role_targets: dict[str, int] = {}
    for intent in intents:
        for role, minimum_count in roles_by_intent[intent]:
            role_targets[role] = max(role_targets.get(role, 0), minimum_count)
    concepts = sorted(normalized_tokens(query) - QUERY_OPERATOR_TERMS)
    return {
        "contract_version": "reasoning-contract-v1",
        "task_intents": intents,
        "required_evidence_roles": [
            {"role": role, "required": True, "minimum_count": minimum_count}
            for role, minimum_count in role_targets.items()
        ],
        "query_concepts": concepts,
        "response_policy": (
            "bounded_abstention"
            if "evidence_sufficiency" in intents
            else "supported_synthesis"
        ),
    }


def stable_semantic_id(prefix: str, value: str) -> str:
    return f"{prefix}-{hashlib.sha256(value.encode('utf-8')).hexdigest()[:16]}"


def normalized_tokens(value: str) -> set[str]:
    normalized_value = value.casefold().replace("customer records", "customer data")
    return {
        TOKEN_ALIASES.get(token, token)
        for token in TOKEN_RE.findall(normalized_value)
        if len(token) >= 3 and token not in STOPWORDS
    }


def sentence_spans(text: str) -> list[tuple[int, int, str]]:
    rows = []
    for match in SENTENCE_RE.finditer(text):
        sentence = match.group(0).strip()
        if sentence:
            leading = len(match.group(0)) - len(match.group(0).lstrip())
            start = match.start() + leading
            rows.append((start, start + len(sentence), sentence))
    return rows or [(0, len(text), text.strip())]


def proposition_status(text: str) -> str:
    surface = text.casefold()
    if any(marker in surface for marker in ["draft", "borrador"]):
        return "draft"
    if any(marker in surface for marker in ["obsolete", "deprecated", "obsoleto", "obsoleta"]):
        return "deprecated"
    if any(marker in surface for marker in ["legacy", "historical", "heredado", "heredada"]):
        if any(marker in surface for marker in ["supersedes", "replaces", "reemplaza"]):
            return "current"
        return "legacy"
    if any(
        marker in surface
        for marker in ["current", "effective", "vigente", "supersedes", "replaces", "prevalece"]
    ):
        return "current"
    return "unspecified"


def proposition_modality(text: str) -> str:
    surface = text.casefold()
    if any(marker in surface for marker in ["must not", "prohibited", "forbidden", "no debe"]):
        return "prohibited"
    if any(marker in surface for marker in ["must", "required", "requires", "debe", "obligatorio"]):
        return "required"
    if any(marker in surface for marker in ["should", "recommended", "deberia", "debería"]):
        return "recommended"
    if any(marker in surface for marker in ["may", "allowed", "puede", "permitido"]):
        return "permitted"
    return "asserted"


def authority_weight(status: str) -> float:
    return {
        "current": 1.0,
        "unspecified": 0.8,
        "legacy": 0.5,
        "draft": 0.35,
        "deprecated": 0.2,
    }[status]


def proposition_for_sentence(
    chunk: dict[str, Any],
    sentences: list[tuple[int, int, str]],
    index: int,
) -> dict[str, Any]:
    local_start, local_end, text = sentences[index]
    status = proposition_status(text)
    if status == "unspecified":
        container_surface = " ".join(
            [
                str(chunk.get("title", "")),
                " ".join(str(item) for item in chunk.get("section_path", [])),
            ]
        )
        container_status = proposition_status(container_surface)
        if container_status != "unspecified":
            status = container_status
    modality = proposition_modality(text)
    proposition_id = stable_semantic_id(
        "prop",
        f"{chunk['chunk_id']}:{local_start}:{text}",
    )
    before = sentences[index - 1][2] if index > 0 else ""
    after = sentences[index + 1][2] if index + 1 < len(sentences) else ""
    return {
        "proposition_id": proposition_id,
        "text": text,
        "quote": text,
        "context_before": before,
        "context_after": after,
        "entities": sorted(normalized_tokens(text)),
        "status": status,
        "modality": modality,
        "semantic_roles": sorted(
            proposition_semantic_roles(text, status=status, modality=modality)
        ),
        "authority_weight": authority_weight(status),
        "support_hash": hashlib.sha256(
            f"{chunk['chunk_id']}:{local_start}:{local_end}:{text}".encode()
        ).hexdigest(),
        "provenance": {
            "doc_id": chunk["doc_id"],
            "chunk_id": chunk["chunk_id"],
            "source_uri": chunk["source_uri"],
            "span_start": int(chunk.get("span_start", 0)) + local_start,
            "span_end": int(chunk.get("span_start", 0)) + local_end,
        },
    }


def relation(
    source: dict[str, Any],
    target: dict[str, Any],
    relation_type: str,
    *,
    weight: float,
    reason: str,
) -> dict[str, Any]:
    relation_id = stable_semantic_id(
        "rel",
        f"{source['proposition_id']}:{relation_type}:{target['proposition_id']}",
    )
    return {
        "relation_id": relation_id,
        "source_id": source["proposition_id"],
        "target_id": target["proposition_id"],
        "relation_type": relation_type,
        "weight": weight,
        "reason": reason,
        "provenance": {
            "source_chunk_id": source["provenance"]["chunk_id"],
            "target_chunk_id": target["provenance"]["chunk_id"],
        },
    }


def adjacent_reasoning_relation_type(
    source: dict[str, Any],
    target: dict[str, Any],
) -> tuple[str, str] | None:
    """Infer only explicit discourse relations between adjacent propositions."""
    source_surface = str(source["text"]).casefold().strip()
    target_surface = str(target["text"]).casefold().strip()
    if target_surface.startswith(
        ("this caused", "this delayed", "as a result", "therefore", "consequently")
    ):
        return "causes", "explicit_consequence_marker"
    if target_surface.startswith(("then ", "next ", "finally ")) or (
        source_surface.startswith("first ")
        and target_surface.startswith(("after ", "then ", "next ", "finally "))
    ):
        return "precedes", "explicit_sequence_marker"
    return None


def build_relations(propositions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    relations: list[dict[str, Any]] = []
    by_chunk: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in propositions:
        by_chunk[str(item["provenance"]["chunk_id"])].append(item)
    for chunk_rows in by_chunk.values():
        chunk_rows.sort(
            key=lambda item: (
                int(item["provenance"]["span_start"]),
                int(item["provenance"]["span_end"]),
                str(item["proposition_id"]),
            )
        )
        for left, right in zip(chunk_rows, chunk_rows[1:], strict=False):
            relations.append(
                relation(left, right, "adjacent_context", weight=0.45, reason="same_chunk_order")
            )
            typed_relation = adjacent_reasoning_relation_type(left, right)
            if typed_relation:
                relation_type, reason = typed_relation
                relations.append(
                    relation(left, right, relation_type, weight=0.95, reason=reason)
                )

    by_id = {str(item["proposition_id"]): item for item in propositions}
    ids_by_entity: dict[str, list[str]] = defaultdict(list)
    for item in propositions:
        for entity in item["entities"]:
            ids_by_entity[str(entity)].append(str(item["proposition_id"]))

    shared_by_pair: dict[tuple[str, str], set[str]] = defaultdict(set)
    for entity, proposition_ids in ids_by_entity.items():
        unique_ids = sorted(set(proposition_ids))
        if len(unique_ids) < 2 or len(unique_ids) > 64:
            continue
        for left_id, right_id in combinations(unique_ids, 2):
            shared_by_pair[(left_id, right_id)].add(entity)

    relation_degree: dict[str, int] = defaultdict(int)
    ranked_pairs = sorted(
        (
            (len(shared), left_id, right_id, shared)
            for (left_id, right_id), shared in shared_by_pair.items()
            if len(shared) >= 2
        ),
        reverse=True,
    )
    for _, left_id, right_id, shared in ranked_pairs:
        if relation_degree[left_id] >= 12 or relation_degree[right_id] >= 12:
            continue
        left = by_id[left_id]
        right = by_id[right_id]
        relations.append(
            relation(
                left,
                right,
                "related_by_entities",
                weight=min(0.9, 0.35 + len(shared) * 0.08),
                reason="shared_entities:" + ",".join(sorted(shared)[:8]),
            )
        )
        relation_degree[left_id] += 1
        relation_degree[right_id] += 1
        statuses = {str(left["status"]), str(right["status"])}
        if "current" in statuses and statuses & {"legacy", "deprecated", "draft"}:
            current = left if left["status"] == "current" else right
            historical = right if current is left else left
            relations.append(
                relation(
                    current,
                    historical,
                    "version_contrast",
                    weight=1.0,
                    reason="shared_entity_current_historical_pair",
                )
            )

    historical = [
        item for item in propositions if item["status"] in {"legacy", "deprecated", "draft"}
    ]
    for source in propositions:
        surface = str(source["text"]).casefold()
        if not any(marker in surface for marker in ["supersedes", "replaces", "reemplaza"]):
            continue
        source_entities = set(source["entities"])
        targets = sorted(
            historical,
            key=lambda item: (
                len(source_entities & set(item["entities"])),
                item["authority_weight"],
                item["proposition_id"],
            ),
            reverse=True,
        )
        for target in targets[:8]:
            shared = source_entities & set(target["entities"])
            if not shared and "legacy" not in surface:
                continue
            relations.append(
                relation(
                    source,
                    target,
                    "supersedes",
                    weight=1.0,
                    reason="explicit_supersession_marker",
                )
            )

    unique = {item["relation_id"]: item for item in relations}
    return [unique[key] for key in sorted(unique)]


def build_semantic_index(index: dict[str, Any]) -> dict[str, Any]:
    propositions = []
    for chunk in index.get("chunks", []):
        sentences = sentence_spans(str(chunk.get("text", "")))
        propositions.extend(
            proposition_for_sentence(chunk, sentences, sentence_index)
            for sentence_index in range(len(sentences))
            if len(normalized_tokens(sentences[sentence_index][2])) >= 2
        )
    propositions.sort(key=lambda item: item["proposition_id"])
    return {
        "version": SEMANTIC_INDEX_VERSION,
        "propositions": propositions,
        "relations": build_relations(propositions),
    }
