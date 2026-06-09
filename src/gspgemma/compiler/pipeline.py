from __future__ import annotations

import re
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any

from gspgemma.reports import utc_now
from gspgemma.retrieval.pipeline import deterministic_uuid

EXTRACTOR_VERSION = "gspgemma-claim-extractor-v3"
COMPILATION_VERSION = "gspgemma-deterministic-compiler-v2"
SCHEMA_VERSION = "gsp-core"
ONTOLOGY_VERSION = "core"
REQUIREMENT_PATTERNS = [
    re.compile(
        r"(?P<subject>.+?)\s+must\s+(?P<post_negation>not\s+)?"
        r"(?P<object>.+?)(?:\.(?=\s|$)|$)",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?P<subject>.+?)\s+(?P<pre_negation>no\s+)?"
        r"(?:debe(?:n)?|deber[ií]a(?:n)?|tiene(?:n)?\s+que|"
        r"es\s+obligatorio|se\s+requiere)\s+"
        r"(?P<post_negation>no\s+)?(?P<object>.+?)(?:\.(?=\s|$)|$)",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?P<subject>.+?)\s+(?P<pre_negation>no\s+)(?:puede(?:n)?|se\s+debe)\s+"
        r"(?P<object>.+?)(?:\.(?=\s|$)|$)",
        re.IGNORECASE,
    ),
]
DECLARATIVE_PATTERNS = [
    re.compile(
        r"(?P<subject>.+?)\s+(?P<predicate>is|are|stores?|writes?|shows?|uses?|"
        r"validates?|requires?|replaces?|supersedes?)\s+(?P<object>.+?)(?:\.(?=\s|$)|$)",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?P<subject>.+?)\s+(?P<predicate>es|son|almacena(?:n)?|guarda(?:n)?|"
        r"escribe(?:n)?|muestra(?:n)?|usa(?:n)?|valida(?:n)?|requiere(?:n)?|queda|"
        r"contiene(?:n)?|incluye(?:n)?|permanece(?:n)?|reemplaza(?:n)?)\s+"
        r"(?P<object>.+?)(?:\.(?=\s|$)|$)",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?P<subject>.+?)\s+(?P<predicate>se\s+almacena\s+en|se\s+guarda\s+en|"
        r"se\s+escribe\s+en|se\s+genera\s+bajo|se\s+muestra\s+en)\s+"
        r"(?P<object>.+?)(?:\.(?=\s|$)|$)",
        re.IGNORECASE,
    ),
]
SENTENCE_RE = re.compile(
    r"[^.!?¿?]+(?:[.!?](?!\s|$)[^.!?¿?]+)*(?:[.!?](?=\s|$)|$)",
    re.UNICODE,
)


@dataclass(frozen=True)
class ExtractedClaim:
    candidate_id: str
    evidence_id: str
    source_id: str
    text: str
    span_start: int
    span_end: int
    subject: str
    predicate: str
    object_text: str
    claim_type: str
    quote: str
    support_hash: str
    polarity: str
    confidence: float

    @property
    def normalized_key(self) -> str:
        return (
            f"{normalize_text(self.subject)}|{normalize_text(self.predicate)}|"
            f"{normalize_text(self.object_text)}"
        )


def normalize_text(value: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", value.casefold(), flags=re.UNICODE))


def display_name(value: str) -> str:
    return " ".join(value.strip().split()).rstrip(".")


def support_hash(evidence_id: str, quote: str) -> str:
    return sha256(f"{evidence_id}|{quote}".encode()).hexdigest()


def claim_type_for(predicate: str, text: str, *, is_requirement: bool) -> str:
    normalized = normalize_text(f"{predicate} {text}")
    if is_requirement:
        if any(
            term in normalized
            for term in ["no debe", "no deben", "no puede", "no pueden", "must not"]
        ):
            return "negative_constraint"
        return "requirement"
    if any(term in normalized for term in ["model", "modelo", "provider", "proveedor"]):
        return "model_config"
    if any(
        term in normalized
        for term in [
            "legacy",
            "actual",
            "current",
            "nota antigua",
            "reemplaza",
            "supersedes",
            "diferido",
            "no validado",
        ]
    ):
        return "version_policy"
    if any(term in normalized for term in ["report", "reports", "reporte", "reportes"]):
        return "location"
    return "fact"


def sentence_windows(text: str) -> list[tuple[int, str]]:
    windows = []
    for match in SENTENCE_RE.finditer(text):
        sentence = match.group(0).strip()
        if sentence:
            windows.append((match.start(), sentence))
    return windows or [(0, text)]


def extract_claims(evidence_bundle: dict[str, Any]) -> list[ExtractedClaim]:
    claims: list[ExtractedClaim] = []
    for item in evidence_bundle.get("evidence_items", []):
        text = item["text"]
        for sentence_offset, sentence in sentence_windows(text):
            match = next(
                (
                    candidate
                    for pattern in REQUIREMENT_PATTERNS
                    if (candidate := pattern.search(sentence))
                ),
                None,
            )
            is_requirement = bool(match)
            if match:
                predicate = "requires"
                groups = match.groupdict()
                polarity = (
                    "negative"
                    if groups.get("pre_negation") or groups.get("post_negation")
                    else "positive"
                )
            else:
                match = next(
                    (
                        candidate
                        for pattern in DECLARATIVE_PATTERNS
                        if (candidate := pattern.search(sentence))
                    ),
                    None,
                )
                if not match:
                    continue
                predicate = normalize_text(match.group("predicate"))
                polarity = "positive"
            subject = display_name(match.group("subject"))
            object_text = display_name(match.group("object"))
            quote = display_name(match.group(0))
            if not subject or not object_text:
                continue
            span_start = item.get("span_start", 0) + sentence_offset + match.start()
            span_end = item.get("span_start", 0) + sentence_offset + match.end()
            claim_id = stable_node_id("cand", f"{item['evidence_id']}:{quote}")
            claims.append(
                ExtractedClaim(
                    candidate_id=claim_id,
                    evidence_id=item["evidence_id"],
                    source_id=item["doc_id"],
                    text=quote,
                    span_start=span_start,
                    span_end=span_end,
                    subject=subject,
                    predicate=predicate,
                    object_text=object_text,
                    claim_type=claim_type_for(predicate, quote, is_requirement=is_requirement),
                    quote=quote,
                    support_hash=support_hash(item["evidence_id"], quote),
                    polarity=polarity,
                    confidence=0.86 if is_requirement else 0.78,
                )
            )
    return claims


def stable_node_id(prefix: str, value: str) -> str:
    return f"{prefix}-{deterministic_uuid(f'gspgemma:{prefix}', value).split('-')[0]}"


def support_for_claim(claim: ExtractedClaim, *, include_source: bool = True) -> dict[str, Any]:
    support: dict[str, Any] = {
        "evidence_id": claim.evidence_id,
        "span": {"start": claim.span_start, "end": claim.span_end},
    }
    if include_source:
        support["source_id"] = claim.source_id
    return support


def build_candidate_bundle(
    evidence_bundle: dict[str, Any], claims: list[ExtractedClaim]
) -> dict[str, Any]:
    mentions = []
    frames = []
    for claim in claims:
        subject_mention = stable_node_id("men", f"{claim.candidate_id}:subject")
        object_mention = stable_node_id("men", f"{claim.candidate_id}:object")
        mentions.extend(
            [
                {
                    "mention_id": subject_mention,
                    "evidence_id": claim.evidence_id,
                    "text": claim.subject,
                    "span": {
                        "start": claim.span_start,
                        "end": claim.span_start + len(claim.subject),
                    },
                    "type_candidates": [{"type_id": "local_entity", "score": 0.82}],
                    "extractor_score": claim.confidence,
                },
                {
                    "mention_id": object_mention,
                    "evidence_id": claim.evidence_id,
                    "text": claim.object_text,
                    "span": {"start": claim.span_start, "end": claim.span_end},
                    "type_candidates": [{"type_id": "requirement_target", "score": 0.82}],
                    "extractor_score": claim.confidence,
                },
            ]
        )
        frames.append(
            {
                "candidate_frame_id": claim.candidate_id,
                "frame_type": (
                    "requirement"
                    if claim.claim_type in {"requirement", "negative_constraint"}
                    else "claim"
                ),
                "predicate_candidate": claim.predicate,
                "arguments": {"subject": subject_mention, "object": object_mention},
                "qualifiers": {
                    "claim_id": claim.candidate_id,
                    "claim_text": claim.text,
                    "claim_type": claim.claim_type,
                    "quote": claim.quote,
                    "support_hash": claim.support_hash,
                    "surface_text": claim.text,
                },
                "polarity": claim.polarity,
                "modality": "asserted",
                "temporal": {},
                "support": [support_for_claim(claim, include_source=False)],
                "scores": {"extraction": claim.confidence},
            }
        )
    return {
        "request_id": evidence_bundle["request_id"],
        "extractor_version": EXTRACTOR_VERSION,
        "mentions": mentions,
        "candidate_frames": frames,
        "candidate_relations": [],
    }


def contradiction_pairs(
    claims: list[ExtractedClaim],
) -> list[tuple[ExtractedClaim, ExtractedClaim]]:
    pairs = []
    for left_index, left in enumerate(claims):
        for right in claims[left_index + 1 :]:
            same_key = left.normalized_key == right.normalized_key
            different_polarity = left.polarity != right.polarity
            if same_key and different_polarity:
                pairs.append((left, right))
    return pairs


def build_compilation_bundle(
    evidence_bundle: dict[str, Any],
    candidate_bundle: dict[str, Any],
    claims: list[ExtractedClaim],
) -> dict[str, Any]:
    generated_at = utc_now()
    pairs = contradiction_pairs(claims)
    conflicted_candidate_ids = {claim.candidate_id for pair in pairs for claim in pair}
    contradiction_clusters = [
        {
            "cluster_id": stable_node_id("conflict", f"{left.candidate_id}:{right.candidate_id}"),
            "frame_ids": [
                stable_node_id("fr", left.candidate_id),
                stable_node_id("fr", right.candidate_id),
            ],
            "evidence_ids": [left.evidence_id, right.evidence_id],
            "reason": "same normalized requirement with opposite polarity",
        }
        for left, right in pairs
    ]
    entities = []
    frames = []
    relations = []

    for claim in claims:
        subject_entity = stable_node_id("ent", normalize_text(claim.subject))
        object_entity = stable_node_id("ent", normalize_text(claim.object_text))
        for entity_id, name, type_id in [
            (subject_entity, claim.subject, "local_entity"),
            (object_entity, claim.object_text, "requirement_target"),
        ]:
            if not any(entity["entity_id"] == entity_id for entity in entities):
                entities.append(
                    {
                        "entity_id": entity_id,
                        "canonical_name": name,
                        "type_id": type_id,
                        "aliases": [name],
                        "mention_ids": [],
                        "resolution_status": "local_only",
                        "confidence": {"linker": 0.0, "aggregate": claim.confidence},
                        "timestamp": generated_at,
                        "epistemic_status": "observed",
                        "provenance": {"support": [support_for_claim(claim)]},
                    }
                )
        is_conflicted = claim.candidate_id in conflicted_candidate_ids
        frames.append(
            {
                "frame_id": stable_node_id("fr", claim.candidate_id),
                "frame_type": (
                    "requirement"
                    if claim.claim_type in {"requirement", "negative_constraint"}
                    else "claim"
                ),
                "predicate_id": claim.predicate,
                "arguments": {"subject": subject_entity, "object": object_entity},
                "qualifiers": {
                    "claim_id": claim.candidate_id,
                    "claim_text": claim.text,
                    "claim_type": claim.claim_type,
                    "evidence_id": claim.evidence_id,
                    "quote": claim.quote,
                    "source_id": claim.source_id,
                    "support_hash": claim.support_hash,
                    "surface_text": claim.text,
                },
                "polarity": claim.polarity,
                "modality": "asserted",
                "temporal": {"asserted_at": generated_at},
                "epistemic": {
                    "status": "conflicted" if is_conflicted else "observed",
                    "confidence": {
                        "extractor": claim.confidence,
                        "compiler": 0.9,
                        "validator": 0.7 if is_conflicted else 0.95,
                        "final": 0.62 if is_conflicted else 0.86,
                    },
                },
                "provenance": {"support": [support_for_claim(claim)]},
                "validation_state": {
                    "structural_valid": True,
                    "ontology_valid": True,
                    "support_status": "supported",
                    "contradiction_status": "local_conflict" if is_conflicted else "none",
                    "temporal_consistency": "unknown",
                    "final_status": "flagged" if is_conflicted else "accepted",
                },
            }
        )

    for left, right in pairs:
        relations.append(
            {
                "relation_id": stable_node_id("rel", f"{left.candidate_id}:{right.candidate_id}"),
                "relation_type": "contradicts",
                "source_node": stable_node_id("fr", left.candidate_id),
                "target_node": stable_node_id("fr", right.candidate_id),
                "confidence": 0.91,
                "provenance": {"support": [support_for_claim(left), support_for_claim(right)]},
            }
        )

    validation = {
        "status": "partial" if contradiction_clusters else "pass",
        "shape_violations": [],
        "ontology_violations": [],
        "contradiction_clusters": contradiction_clusters,
        "inferred_facts": [],
        "unresolved_items": [],
    }
    uncertainty_map = build_uncertainty_map(
        evidence_bundle["request_id"], contradiction_clusters, relations, generated_at
    )
    return {
        "request_id": evidence_bundle["request_id"],
        "extractor_version": candidate_bundle["extractor_version"],
        "schema_version": SCHEMA_VERSION,
        "ontology_version": ONTOLOGY_VERSION,
        "timestamp": generated_at,
        "compilation_version": COMPILATION_VERSION,
        "assumptions": {"world_assumption": "hybrid", "closed_world_properties": []},
        "mentions": candidate_bundle["mentions"],
        "canonical_entities": entities,
        "frames": frames,
        "relations": relations,
        "validation": validation,
        "uncertainty_map": uncertainty_map,
        "patch_log": [],
    }


def build_uncertainty_map(
    request_id: str,
    contradiction_clusters: list[dict[str, Any]],
    relations: list[dict[str, Any]],
    generated_at: str,
) -> dict[str, Any]:
    items = []
    for cluster in contradiction_clusters:
        related_relations = [relation["relation_id"] for relation in relations]
        items.append(
            {
                "target_node": cluster["cluster_id"],
                "target_kind": "bundle",
                "uncertainty_type": "conflict",
                "severity": "high",
                "confidence": 0.91,
                "evidence_ids": cluster["evidence_ids"],
                "related_relations": related_relations,
                "notes": [cluster["reason"]],
            }
        )
    return {
        "request_id": request_id,
        "compilation_bundle_ref": f"bundle://compilation/{request_id}",
        "generated_at": generated_at,
        "items": items,
        "summary": {
            "high_severity_count": len(items),
            "partial_validation": bool(items),
        },
    }


def build_validation_report(compilation_bundle: dict[str, Any]) -> dict[str, Any]:
    generated_at = compilation_bundle["timestamp"]
    request_id = compilation_bundle["request_id"]
    validation = compilation_bundle["validation"]
    return {
        "request_id": request_id,
        "compilation_bundle_ref": f"bundle://compilation/{request_id}",
        "generated_at": generated_at,
        "status": validation["status"],
        "shape_violations": validation["shape_violations"],
        "ontology_violations": validation["ontology_violations"],
        "contradiction_clusters": validation["contradiction_clusters"],
        "inferred_facts": validation["inferred_facts"],
        "unresolved_items": validation["unresolved_items"],
        "notes": ["deterministic MVP validator"],
        "uncertainty_map_ref": f"bundle://uncertainty/{request_id}",
    }


def compile_evidence(evidence_bundle: dict[str, Any]) -> dict[str, dict[str, Any]]:
    claims = extract_claims(evidence_bundle)
    candidate_bundle = build_candidate_bundle(evidence_bundle, claims)
    compilation_bundle = build_compilation_bundle(evidence_bundle, candidate_bundle, claims)
    validation_report = build_validation_report(compilation_bundle)
    return {
        "candidate_bundle": candidate_bundle,
        "compilation_bundle": compilation_bundle,
        "validation_report": validation_report,
        "uncertainty_map": compilation_bundle["uncertainty_map"],
    }


def load_evidence_bundle(path: Path) -> dict[str, Any]:
    import json

    return json.loads(path.read_text(encoding="utf-8"))
