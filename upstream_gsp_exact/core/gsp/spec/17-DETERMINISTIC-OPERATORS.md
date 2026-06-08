---
title: "17 — Operadores deterministas"
scope: scoring, packing, merge, supersession, context assembly, abstention
---

# 17 — Operadores deterministas

## 0. Tesis

El pipeline ya define módulos y contratos. La capa que completa la definición operativa fija **operadores deterministas**: fórmulas, thresholds, tie-breakers y orden de decisión. Este documento congela esos operadores por defecto.

Todos los valores aquí definidos son los **defaults canónicos**. Pueden ajustarse por configuración, pero ningún deployment **MUST** quedar sin defaults explícitos.

---

## 1. Query routing score

El query router calcula un `route_profile` por request con estas clases:

- `exact_factual`
- `semantic_exploration`
- `multi_hop`
- `document_audit`
- `regulatory_or_numeric`
- `conversation_continuation`
- `global_theme`

### 1.1 Features mínimas

```text
f_exact_term_ratio
f_numeric_density
f_table_likelihood
f_conversation_anaphora
f_comparison_markers
f_temporal_markers
f_multi_hop_markers
f_length
```

### 1.2 Reglas de routing

1. Si `f_numeric_density >= 0.18` o hay operadores comparativos/temporales explícitos, activar `sparse + metadata + table-aware route`.
2. Si hay anáfora/elipsis conversacional, ejecutar `conversation rewrite` antes de candidate generation.
3. Si `multi_hop_markers >= 1`, activar decomposition obligatoria.
4. Si la consulta es global o temática, elevar `dense` y `document-level recall`.

### 1.3 Channels por perfil

| Perfil | Sparse | Dense | Metadata | Multivector | Decomposition |
|---|---:|---:|---:|---:|---:|
| exact_factual | 1.0 | 0.6 | 1.0 | 0.0 | 0.0 |
| semantic_exploration | 0.6 | 1.0 | 0.4 | 0.3 | 0.2 |
| multi_hop | 0.8 | 0.9 | 0.6 | 0.3 | 1.0 |
| document_audit | 0.8 | 0.8 | 0.9 | 0.2 | 0.5 |
| regulatory_or_numeric | 1.0 | 0.5 | 1.0 | 0.0 | 0.3 |
| conversation_continuation | 0.7 | 0.9 | 0.5 | 0.2 | 0.3 |
| global_theme | 0.5 | 1.0 | 0.3 | 0.5 | 0.2 |

---

## 2. Fusion score canónico

Cada `evidence_item` recibe un `final_rank_score`:

```text
final_rank_score =
  0.35 * rerank_norm
+ 0.20 * fusion_norm
+ 0.10 * sparse_norm
+ 0.10 * dense_norm
+ 0.08 * trust_norm
+ 0.07 * freshness_norm
+ 0.05 * structural_bonus
+ 0.05 * subquery_coverage_bonus
```

### 2.1 Defaults

- `rerank_norm`: 0 si no hay reranker
- `fusion_norm`: normalización min-max post-fusión
- `structural_bonus`:
  - `+1.0` si el chunk preserva tabla/lista/encabezado útil
  - `+0.5` si hay parent context
  - `0` en otro caso
- `subquery_coverage_bonus`:
  - `1.0` si cubre una subquery aún no cubierta
  - `0.4` si refuerza cobertura ya cubierta
  - `0` si no aporta cobertura nueva

### 2.2 Tie-breakers exactos

A igualdad de `final_rank_score`, ordenar por:

1. mayor `trust_norm`
2. mayor `freshness_norm`
3. menor `chunk_span_length`
4. menor `doc_global_rank`
5. menor `evidence_id` lexicográfico

---

## 3. Evidence packing determinista

### 3.1 Objetivo

Maximizar simultáneamente:

- cobertura de subqueries
- diversidad de fuentes
- autoridad/trust
- utilidad estructural
- ajuste al token budget

### 3.2 Algoritmo

```text
Input: ranked evidence_items, token_budget
Output: packed evidence_items

1. Inicializar packed = [] y covered_subqueries = {}
2. Tomar el mejor item por subquery no cubierta
3. Añadir luego items por score descendente si:
   a. no exceden token budget
   b. no duplican duplicate_group ya presente
   c. no provocan dominance > 0.45 por un solo doc_id
4. Si conflicts_present = true, asegurar al menos 2 lados del conflicto
5. Si modality_requirements incluye table/image/code, reservar 15% del budget para esa modalidad
6. Terminar cuando no quepa un item completo o se alcance sufficiency target
```

### 3.3 Sufficiency target

`evidence_sufficiency = sufficient` solo si:

- ≥ 0.80 de subqueries cubiertas, y
- ≥ 2 fuentes distintas cuando la tarea sea `audit`, `verify` o `compare`, y
- no existe conflicto crítico sin representación de ambos lados

En otro caso:

- `partial` si cobertura está en `[0.45, 0.80)`
- `insufficient` si cobertura `< 0.45`

---

## 4. Conservative merge del compiler

Dos entidades o frames solo pueden mergearse automáticamente si cumplen todas las condiciones obligatorias.

### 4.1 Entity merge

`merge(entity_a, entity_b) = true` si y solo si:

1. `type_id` coincide
2. `canonical_name` normalizado coincide **o** alias exacto validado
3. la distancia temporal no contradice `valid_from/valid_to`
4. no existe evidencia explícita de diferenciación
5. `aggregate_confidence >= 0.82`

Si falla cualquier condición: no merge automático.

### 4.2 Frame merge

`merge(frame_a, frame_b) = true` si y solo si:

1. `predicate_id` coincide
2. roles obligatorios coinciden
3. qualifiers críticos coinciden
4. polaridad y modality coinciden
5. temporalidad es compatible
6. no hay contradicción explícita

### 4.3 Estado de salida

- Merge aceptado → nuevo `patch_log` append-only
- Merge dudoso → `flagged`
- Merge imposible → coexistencia explícita con relación `contradicts` o `depends_on`

---

## 5. Memory write admissibility

Toda `MemoryWriteProposal` recibe un `write_score`:

```text
write_score =
  0.30 * source_authority
+ 0.20 * evidence_support
+ 0.15 * schema_completeness
+ 0.15 * novelty
+ 0.10 * scope_fit
+ 0.10 * temporal_validity
- 0.20 * contradiction_penalty
```

### 5.1 Tablas de scoring

#### source_authority

| source | score |
|---|---:|
| user | 1.00 |
| operator | 0.95 |
| tool | 0.85 |
| compiler | 0.80 |
| llm | 0.55 |

#### evidence_support

- 1.00 = evidencia explícita multi-source
- 0.75 = evidencia explícita single-source alta confianza
- 0.50 = evidencia indirecta o compilada
- 0.20 = inferencia débil
- 0.00 = sin soporte

#### contradiction_penalty

- 1.00 si contradice estado autoritativo activo
- 0.50 si contradice memoria durable no resuelta
- 0.00 si no hay contradicción

### 5.2 Decisión

- `accepted` si `write_score >= 0.78` y no exige revisión humana
- `pending_review` si `write_score in [0.60, 0.78)` o `requires_human_review = true`
- `rejected` si `write_score < 0.60`

### 5.3 Regla crítica

Una propuesta con `source = llm` **MUST NOT** sobrescribir directamente una memoria `user_stated` o una decisión de operador sin revisión explícita.

---

## 6. Supersession y retraction

### 6.1 Precedencia de autoridad

```text
policy > operator > user_stated > tool_verified > compiler_derived > llm_derived
```

### 6.2 Supersession automática permitida

Una memoria nueva puede superseder otra sin revisión humana solo si:

1. ambos objetos comparten `memory_kind`, `scope` y target semántico
2. la nueva tiene autoridad mayor o igual
3. la nueva tiene `write_score` mayor
4. la vieja no está protegida por policy o legal hold

### 6.3 Retraction

La retraction **MUST** dejar rastro; nunca se borra la nota original. El contexto solo inyecta `status = active`.

---

## 7. Forgetting / exclusion score

La política de olvido no destruye registros; decide inyección o archivado.

```text
retain_score =
  0.30 * importance
+ 0.20 * authority
+ 0.15 * recency
+ 0.15 * access_frequency
+ 0.10 * scope_proximity
+ 0.10 * task_relevance
```

### 7.1 Reglas

- `decision`, `constraint`, `preference` y `goal` tienen `importance >= 0.85` por defecto
- memorias `expired` o `retracted` no se inyectan
- memorias `superseded` solo se recuperan para trazabilidad o conflicto

---

## 8. Context budget allocation

### 8.1 Budget de referencia

Para una tarea general:

| Bloque | % budget |
|---|---:|
| policies + permissions | 10 |
| authoritative_state | 15 |
| durable_memory_notes | 18 |
| compilation/evidence | 28 |
| recent_turns | 12 |
| tool_results | 7 |
| working_memory | 5 |
| open_loops + episodes | 5 |

### 8.2 Overrides por task_type

- `audit` / `verify`: `compilation/evidence = 36`, `durable_memory = 14`
- `planning`: `durable_memory = 24`, `working_memory = 10`
- `compare`: reservar `>= 2` bloques de evidencia por lado comparado
- `summarize`: priorizar compaction y diversidad documental

### 8.3 Orden de recorte

Cuando no cabe todo, recortar en este orden exacto:

1. tool results ya consumidos
2. turnos conversacionales viejos
3. episodic events no activos
4. memory notes redundantes
5. evidence de baja prioridad

Nunca recortar:

- policies
- permisos
- estado autoritativo activo
- conflictos críticos surfaceados

---

## 9. Conflict resolution operator

Cuando dos fuentes contradicen entre sí:

```text
resolver =
  precedence_rule
  -> temporal_validity
  -> evidence_strength
  -> human_override
  -> surface_to_llm
```

### 9.1 evidence_strength

```text
evidence_strength =
  0.40 * source_authority
+ 0.25 * multi_source_support
+ 0.15 * validation_state
+ 0.10 * freshness
+ 0.10 * provenance_quality
```

### 9.2 Resultado

- `resolved_by_precedence`
- `resolved_by_evidence`
- `deferred_for_review`
- `surfaced_to_llm`

---

## 10. Abstention operator

El task projector calcula `answer_confidence`:

```text
answer_confidence =
  0.30 * evidence_sufficiency_score
+ 0.25 * compilation_validation_score
+ 0.20 * retrieval_confidence
+ 0.15 * context_completeness
+ 0.10 * conflict_cleanliness
```

### 10.1 Thresholds

- `qa`: abstener si `< 0.62`
- `verify`: abstener si `< 0.72`
- `audit`: abstener parcialmente si `< 0.70`
- `planning`: no abstención total; degradar a propuesta condicionada si `< 0.58`

### 10.2 Formas de salida

- `total`: no hay base suficiente
- `partial`: responder solo subpartes soportadas
- `conditional`: responder con caveats y citas obligatorias

---

## 11. Checkpoint operator

Crear checkpoint si se cumple cualquiera:

- side effect exitoso
- resolución de subgoal
- `turn_count % 5 == 0`
- compaction ejecutada
- before rollback

El checkpoint **MUST** capturar referencias, no blobs crudos, salvo `working_memory` efímera indispensable.

---

## 12. Determinismo verificable

Toda implementación **MUST** demostrar:

- mismo input + mismo state snapshot + mismo config = mismo `ContextPlan`
- mismo `MemoryWriteProposal` = mismo resultado de validación
- mismo conjunto de candidatos = mismo packing y mismo order
- mismos conflictos = misma resolución o mismo surface

Si esto no se cumple, el deployment no es canónico.
