---
title: "04 — Contratos de datos"
scope: pipeline completo
date: 2026-04-12
---

# 04 — Contratos de datos

Este documento consolida todos los schemas de interfaz del pipeline. Cada contrato define la estructura exacta de los objetos que cruzan fronteras entre módulos o submódulos.

---

## 1. RetrievalRequest

Entrada del módulo Retrieval / RAG.

```yaml
RetrievalRequest:
  request_id: string
  query: string
  conversation_context: optional[list[string]]
  task_type_hint: optional[
    qa | planning | audit | compare | summarize | extract | verify
  ]
  domain_hint: optional[string]
  language: optional[string]
  modality_requirements: optional[list[text | table | image | code]]
  freshness_requirements:
    recency_sensitive: bool
    valid_from: optional[datetime]
    valid_to: optional[datetime]
  source_constraints:
    source_allowlist: optional[list[string]]
    source_denylist: optional[list[string]]
    trust_tiers: optional[list[high | medium | low]]
    acl_scope: optional[list[string]]
  budgets:
    latency_ms: int
    token_budget_out: int
    max_candidates_per_channel: int
    max_rerank_depth: int
    max_corrective_rounds: int
  retrieval_policy:
    allow_query_rewrite: bool
    allow_decomposition: bool
    allow_hyde: bool
    allow_external_live_sources: bool
```

### Notas de diseño

- `task_type_hint` permite al router de query seleccionar políticas de retrieval especializadas (ver [`02-RETRIEVAL-RAG.md`](02-RETRIEVAL-RAG.md) §3.2).
- `budgets` limita latencia, profundidad de candidatos y rondas correctivas; el módulo **MUST** respetar estos límites.
- `retrieval_policy` habilita o deshabilita transformaciones; permite al caller controlar si HyDE, decomposition o rewrite están activos.

---

## 2. EvidenceBundle

Salida del módulo Retrieval / RAG. Entrada (por referencia) del módulo Semantic Compilation.

**Este es el contrato frontera entre los dos módulos principales.**

```yaml
EvidenceBundle:
  request_id: string
  normalized_query: string
  rewritten_queries: list[string]
  subqueries: list[string]
  route_taken: list[string]
  retrieval_confidence: float            # [0.0, 1.0]
  evidence_sufficiency: enum[sufficient, partial, insufficient]
  conflicts_present: bool
  evidence_items:
    - evidence_id: string
      doc_id: string
      chunk_id: string
      source_uri: string
      title: optional[string]
      section_path: optional[list[string]]
      modality: enum[text, table, image, code]
      page: optional[int]
      span_start: optional[int]
      span_end: optional[int]
      text: string
      local_context: optional[string]
      parent_context: optional[string]
      metadata:
        created_at: optional[datetime]
        updated_at: optional[datetime]
        language: optional[string]
        trust_tier: optional[string]
        version: optional[string]
      scores:
        sparse: optional[float]
        dense: optional[float]
        multivector: optional[float]
        fusion: optional[float]
        rerank: optional[float]
        trust: optional[float]
        freshness: optional[float]
      retrieval_path:
        channels: list[string]
        matched_subqueries: list[string]
      flags:
        duplicate_group: optional[string]
        conflict_group: optional[string]
        low_trust: bool
        likely_injected: bool
  debug:
    dropped_candidates: optional[int]
    rerank_depth: optional[int]
    corrective_rounds_used: int
```

### Invariantes del `EvidenceBundle`

1. `evidence_items` **MUST** estar ordenados según la lógica de packing (§F.5 de [`02-RETRIEVAL-RAG.md`](02-RETRIEVAL-RAG.md)).
2. Cada `evidence_id` **MUST** ser único dentro del bundle.
3. `retrieval_confidence` **MUST** reflejar confianza del retrieval, no del contenido. Son señales separadas.
4. Si `evidence_sufficiency = insufficient`, el downstream **SHOULD** considerar un corrective loop o limitar su confianza.
5. Si `conflicts_present = true`, al menos dos items **MUST** tener `conflict_group` no nulo.
6. `likely_injected = true` marca items sospechosos de prompt injection; el downstream **SHOULD** tratarlos con precaución adicional.

---

## 3. SemanticCompilationRequest

Entrada del módulo Semantic Compilation.

```yaml
SemanticCompilationRequest:
  request_id: string
  evidence_bundle_ref: string            # referencia al EvidenceBundle
  schema_registry:
    schema_version: string
    entity_types: list[string]
    frame_types: list[string]
    predicates: list[string]
    roles: list[string]
    cardinalities: map
    closed_world_properties: optional[list[string]]
  ontology_snapshot: OntologySnapshot
  policies:
    allow_llm_fallback: bool
    allow_external_kb_linking: bool
    max_relation_candidates_per_doc: int
    validation_strictness: enum[relaxed, standard, strict]
    merge_policy: enum[conservative, balanced, aggressive]
  budgets:
    latency_ms: int
    token_budget: optional[int]
    max_patch_rounds: int
```

### 3.1 OntologySnapshot

```yaml
OntologySnapshot:
  ontology_version: string
  snapshot_manifest_ref: string
  type_hierarchy_ref: string
  predicate_registry_ref: string
  relation_constraints_ref: string
  alias_maps_ref: string
  kb_snapshot_ref: string
  shacl_shapes_ref: string
  shacl_rules_ref: string
  rdf_projection_ref: string
  provenance_profile_ref: string
```

### Notas de diseño

- `schema_registry` define el contrato de extracción: qué tipos de entidad, frames, predicados y roles son válidos.
- `ontology_snapshot` es el snapshot exacto consumido por el compilador; `snapshot_manifest_ref` **MUST** resolver una familia cerrada de assets mediante `core/gsp/ontology/registry.json` y todos los refs explícitos **MUST** pertenecer a ese mismo snapshot.
- `snapshot_manifest_ref` fija la resolución cerrada del conjunto de assets; `predicate_registry_ref` publica el mapping 1:1 entre IDs contractuales y predicados ontológicos (CURIE/IRI).
- `validation_strictness` controla si la validación es permisiva o estricta. `strict` rechaza más frames; `relaxed` los marca como `flagged` pero no los descarta.
- `merge_policy` controla agresividad del merge de entidades y frames. `conservative` es el default recomendado.

---

## 4. CandidateBundle

Salida del submódulo `micro-extractor`. Entrada del `canonical compiler`.

```yaml
CandidateBundle:
  request_id: string
  extractor_version: string
  mentions:
    - mention_id: string
      evidence_id: string
      text: string
      span: {start: int, end: int}
      type_candidates:
        - type_id: string
          score: float
      cluster_id: optional[string]
      extractor_score: float
  candidate_frames:
    - candidate_frame_id: string
      frame_type: string
      predicate_candidate: string
      arguments:
        role_name: mention_id
      qualifiers: map[string, any]
      polarity: optional[string]
      modality: optional[string]
      temporal: map[string, any]
      support:
        - evidence_id: string
          span: {start: int, end: int}
      scores:
        extraction: float
  candidate_relations:
    - relation_candidate_id: string
      relation_type_candidate: string
      source_candidate: string
      target_candidate: string
      score: float
```

### Invariantes del `CandidateBundle`

1. Los candidatos son **propuestas**, no verdad canónica. El canonical compiler decide identidad final.
2. Todo mention y frame **MUST** enlazar a al menos un `evidence_id` del `EvidenceBundle` original.
3. Los scores son del extractor; el compilador y validador añadirán sus propios scores.

---

## 5. CompilationBundle

Salida final de la capa Semantic Compilation.

```yaml
CompilationBundle:
  request_id: string
  extractor_version: string
  schema_version: string
  ontology_version: string
  timestamp: datetime
  compilation_version: string
  assumptions:
    world_assumption: enum[open, hybrid]
    closed_world_properties: list[string]

  mentions:
    - mention_id: string
      evidence_id: string
      text: string
      span:
        start: int
        end: int
      type_candidates:
        - type_id: string
          score: float
      cluster_id: optional[string]
      extractor_score: float

  canonical_entities:
    - entity_id: string
      canonical_name: string
      type_id: string
      kb_id: optional[string]
      aliases: list[string]
      mention_ids: list[string]
      resolution_status: enum[linked, local_only, ambiguous]
      timestamp: datetime
      epistemic_status: enum[observed, inferred, reported, user_stated,
                              hypothesis, negated, conflicted, retracted]
      confidence:
        linker: float
        aggregate: float
      provenance:
        support:
          - evidence_id: string
            source_id: string
            span:
              start: int
              end: int
            mention_id: optional[string]
            rule_ref: optional[string]
            timestamp: optional[datetime]

  frames:
    - frame_id: string
      frame_type: enum[event, state, claim, measurement,
                        requirement, decision, relation]
      predicate_id: string
      arguments: map[string, string]     # role -> entity_id | frame_id
      qualifiers: map[string, any]
      polarity: enum[positive, negative]
      modality: enum[asserted, reported, desired, possible, conditional]
      temporal:
        event_time: optional[string]
        valid_from: optional[string]
        valid_to: optional[string]
        asserted_at: optional[string]
      epistemic:
        status: enum[observed, inferred, reported, user_stated,
                      hypothesis, negated, conflicted, retracted]
        confidence:
          extractor: optional[float]
          compiler: optional[float]
          validator: optional[float]
          final: float
      provenance:
        support:
          - evidence_id: string
            source_id: string
            span:
              start: int
              end: int
            mention_id: optional[string]
            rule_ref: optional[string]
            timestamp: optional[datetime]
      validation_state:
        structural_valid: bool
        ontology_valid: bool
        support_status: enum[supported, weakly_supported, unsupported]
        contradiction_status: enum[none, local_conflict, corpus_conflict]
        temporal_consistency: enum[consistent, unknown, inconsistent]
        final_status: enum[accepted, flagged, rejected]

  relations:
    - relation_id: string
      relation_type: enum[supports, contradicts, depends_on,
                          blocks, causes, precedes, corefers_with, same_as]
      source_node: string
      target_node: string
      confidence: float
      provenance:
        support:
          - evidence_id: string
            source_id: string
            span:
              start: int
              end: int
            mention_id: optional[string]
            rule_ref: optional[string]
            timestamp: optional[datetime]

  validation:
    status: enum[pass, partial, fail]
    shape_violations: list[object]
    ontology_violations: list[object]
    contradiction_clusters: list[object]
    inferred_facts: list[string]
    unresolved_items: list[string]

  uncertainty_map:
    request_id: string
    compilation_bundle_ref: string
    generated_at: datetime
    items:
      - target_node: string
        target_kind: enum[mention, entity, frame, relation, bundle]
        uncertainty_type: enum[identity_ambiguity, evidence_gap, weak_support,
                                ontology_misalignment, conflict, temporal_unknown,
                                validation_partial]
        severity: enum[low, medium, high]
        confidence: float
        evidence_ids: list[string]
        related_relations: optional[list[string]]
        notes: list[string]
    summary:
      high_severity_count: optional[int]
      partial_validation: optional[bool]

  patch_log:
    - patch_id: string
      format: enum[json_patch, internal_op]
      author: string
      reason: string
```

### Invariantes del `CompilationBundle`

1. Todo frame con `final_status = accepted` **MUST** tener `structural_valid = true` y `ontology_valid = true`.
2. Frames con `epistemic.status = inferred` **MUST** tener su regla de inferencia referenciada en provenance.
3. Frames con `epistemic.status = conflicted` **MUST** tener `contradiction_status ≠ none` y pertenecer a al menos un `contradiction_cluster`.
4. `extractor_version` y `timestamp` **MUST** cerrar la trazabilidad del lote compilado, junto con `schema_version`, `ontology_version` y `compilation_version`.
5. `canonical_entities` **MUST** publicar provenance y `epistemic_status` propios; el compilador no puede esconder esa trazabilidad dentro de los frames.
6. El `patch_log` es append-only. Las correcciones no borran entradas anteriores.
7. `compilation_version` cambia cuando se aplica un patch o se re-ejecuta la compilación.
8. `uncertainty_map` **MUST** transportar la misma granularidad publicada por `UncertaintyMap`; cuando `items = []`, la ausencia de incertidumbre queda declarada de forma explícita.
9. `relation_type` y `predicate_id` **MUST** resolverse mediante `predicate_registry_ref`; el ID contractual (`depends_on`) y el ID ontológico (`gsp:dependsOn`) no pueden quedar implícitos.

---

## 6. Artefactos auxiliares de `relation/validation`

El submódulo `relation/validation` publica dos artefactos auxiliares además del `CompilationBundle`. `el cuerpo normativo de `ValidationReport` (`status`, violations, clusters, `inferred_facts`, `unresolved_items`) se embebe en `CompilationBundle.validation`, `UncertaintyMap` se embebe completo en `CompilationBundle.uncertainty_map` y `frames[].validation_state` conserva el estado por frame; además, la frontera modular **MUST** poder exponer los artefactos auxiliares como contratos independientes.

### 6.1 ValidationReport

```yaml
ValidationReport:
  request_id: string
  compilation_bundle_ref: string
  generated_at: datetime
  status: enum[pass, partial, fail]
  shape_violations: list[object]
  ontology_violations: list[object]
  contradiction_clusters: list[object]
  inferred_facts: list[string]
  unresolved_items: list[string]
  notes: optional[list[string]]
  uncertainty_map_ref: optional[string]
```

### 6.2 UncertaintyMap

```yaml
UncertaintyMap:
  request_id: string
  compilation_bundle_ref: string
  generated_at: datetime
  items:
    - target_node: string
      target_kind: enum[mention, entity, frame, relation, bundle]
      uncertainty_type: enum[identity_ambiguity, evidence_gap, weak_support,
                              ontology_misalignment, conflict, temporal_unknown,
                              validation_partial]
      severity: enum[low, medium, high]
      confidence: float
      evidence_ids: list[string]
      related_relations: optional[list[string]]
      notes: list[string]
  summary:
    high_severity_count: optional[int]
    partial_validation: optional[bool]
```

### 6.3 CompilationFeedback

Cuando la capa de compilación detecta lagunas, **MAY** emitir señales al módulo de Retrieval para triggear corrective retrieval:

```yaml
CompilationFeedback:
  request_id: string
  feedback_type: enum[evidence_gap, low_extraction_confidence, conflict_escalation]
  details:
    missing_subqueries: optional[list[string]]
    missing_entity_types: optional[list[string]]
    ambiguous_evidence_ids: optional[list[string]]
    conflict_groups_needing_resolution: optional[list[string]]
  urgency: enum[low, medium, high]
```

Estas señales se procesan en el submódulo G del módulo de Retrieval (ver [`02-RETRIEVAL-RAG.md`](02-RETRIEVAL-RAG.md) §3.7).

---

## 7. Diagrama de flujo de contratos

```text
RetrievalRequest
      ↓
  [Módulo Retrieval/RAG]
      ↓
EvidenceBundle ─────────────────────────────────────────┐
      ↓                                                 │
SemanticCompilationRequest (+ evidence_bundle_ref + OntologySnapshot)
      ↓                                                 │
  [micro-extractor]                                     │
      ↓                                                 │
CandidateBundle                                         │
      ↓                                                 │
  [canonical compiler]                                  │
      ↓                                                 │
  [relation/validation]                                 │
      ↓                                                 │
CompilationBundle ──→ ValidationReport ──→ UncertaintyMap
      │                                                 │
      ├─→ Task Projection → LLM Final                   │
      │                                                 │
      └─→ CompilationFeedback ─────────────────────────→┘
                (optional corrective loop)
```
