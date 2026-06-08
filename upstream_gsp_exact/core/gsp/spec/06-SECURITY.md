---
title: "06 — Modelo de amenazas y controles de seguridad/robustez"
scope: pipeline completo
date: 2026-04-12
---

# 06 — Seguridad y robustez end-to-end

## 0. Principio rector

La seguridad y robustez de este pipeline no es un módulo separado que se añade al final. Es una propiedad transversal que **MUST** estar integrada en cada submódulo. Un fallo de seguridad en retrieval compromete la compilación, y un fallo en compilación compromete el razonamiento final.

---

## 1. Modelo de amenazas

### 1.1 Amenazas en el módulo Retrieval

| Amenaza | Descripción | Impacto | Ref |
|---|---|---|---|
| Prompt perturbation | Prefijos o sufijos adversarios en la query que desvían el retrieval | Retrieval de evidencia irrelevante o sesgada | [R18] |
| Query typo / paraphrase drift | Variaciones naturales o maliciosas que cambian resultados | Resultados inconsistentes para queries equivalentes | [R20][R21] |
| Knowledge poisoning | Documentos fabricados o manipulados insertados en el corpus | Un solo documento puede dominar el ranking | [R19] |
| Source spoofing | Fuentes que imitan confiabilidad de fuentes legítimas | Evidencia de baja confianza tratada como alta | — |
| ACL leakage | Evidencia filtrada incorrectamente por permisos | Exposición de información restringida | — |
| Stale retrieval | Índices desactualizados que sirven evidencia obsoleta | Decisiones basadas en información caducada | — |
| Single-source dominance | Una sola fuente domina el bundle | Pérdida de diversidad y resiliencia | — |

### 1.2 Amenazas en la capa Semantic Compilation

| Amenaza | Descripción | Impacto |
|---|---|---|
| Extraction hallucination | El extractor genera menciones o relaciones no presentes en la evidencia | Hechos fabricados en el CompilationBundle |
| Entity linking bias | El linker fuerza matches populares ignorando contexto | Entidades mal resueltas, relaciones incorrectas |
| Merge destructivo | Merge agresivo que borra qualifiers, tiempo o modalidad | Pérdida de información epistemológica |
| Schema drift | Cambios en el schema entre ejecuciones sin control de versión | Incompatibilidad entre compilaciones |
| LLM judge manipulation | Inputs diseñados para engañar al LLM en verificación | Hechos falsos validados como correctos |
| Inference runaway | Inferencia por reglas sin límites que genera hechos espurios | Explosión de hechos inferidos no auditables |

### 1.3 Amenazas cross-módulo

| Amenaza | Descripción |
|---|---|
| Provenance laundering | Evidencia de baja confianza que pierde su flag al cruzar la frontera entre módulos |
| Conflict suppression | Conflictos detectados en retrieval que se pierden durante compilación |
| Injection passthrough | Contenido con prompt injection que atraviesa retrieval y llega al extractor o al LLM final |

---

## 2. Controles obligatorios por módulo

### 2.1 Controles en Retrieval

**Source integrity:**
- Checksum / version / provenance por documento.
- Quarantine de fuentes nuevas o no confiables.
- Verificación periódica de integridad de índices.

**ACL-before-rank:**
- Filtrar por permisos **antes** del packing final, no solo después.
- Los permisos se evalúan contra `acl_scope` del `RetrievalRequest`.
- Evidencia que no pasa ACL **MUST NOT** aparecer en el `EvidenceBundle`.

**Prompt injection / likely injected flags:**
- Detectar patrones tipo instrucciones embebidas en contenido de chunks.
- Marcar items sospechosos con `likely_injected = true`.
- No descartar automáticamente; marcar para que downstream decida.

**Trust tiers:**
- Score adicional por fuente, no solo similitud.
- Fuentes de tier alto reciben bonus; fuentes de tier bajo reciben penalización.
- El tier se preserva en el `EvidenceBundle`.

**Poisoning guardrails:**
- Anomalía por single-document dominance en el ranking final.
- Source diversity mínima.
- Conflict surfacing explícito.
- Cuarentena automática si un documento nuevo domina rankings en múltiples queries.

**Query robustness:**
- Evaluación periódica con typos, paraphrases, adversarial prefixes [R18][R20][R21].
- Normalización de query como primera etapa del pipeline.

### 2.2 Controles en Semantic Compilation

**Extraction grounding:**
- Todo mention y frame **MUST** enlazar a spans verificables en la evidencia original.
- El extractor **MUST NOT** generar entidades o relaciones sin soporte textual.

**Linking safety:**
- El linker **MUST NOT** forzar match cuando la confianza está bajo umbral.
- `ambiguous` y `local_only` son salidas válidas y preferibles a un false link.
- Restricción de candidatos por tipo/contexto para evitar sesgo de popularidad [SC21].

**Merge safety:**
- Merge conservador por defecto.
- No mergear si hay conflicto temporal, epistemológico o de polaridad.
- Qualifiers **MUST** preservarse durante merge.

**Validation defense-in-depth:**
- JSON Schema validation como primera barrera.
- SHACL validation como segunda barrera.
- Fact verification cascade como tercera barrera.
- Cada capa puede rechazar o flagear; ninguna es suficiente sola.

**Ontology asset integrity:**
- `ontology_snapshot` **MUST** resolverse contra `core/gsp/ontology/registry.json`.
- Los refs opacos o no resolubles **MUST** rechazarse antes de la compilación.
- Shapes, rules y perfil RDF **MUST** provenir del mismo snapshot para evitar drift entre validación y canonización.

**Inference containment:**
- Inferencia solo con reglas declarativas conocidas.
- Resultados marcados como `inferred`, no como `observed`.
- Límite de profundidad de cadenas de inferencia.

**Audit trail:**
- Append-only patch log.
- Toda corrección registra autor, razón y delta.
- Rollback posible desde el log.

### 2.3 Controles cross-módulo

**Provenance preservation:**
- Los flags de confianza, trust tier y injection del `EvidenceBundle` **MUST** propagarse al `CandidateBundle` y al `CompilationBundle`.
- El compilador **MUST NOT** borrar o degradar estos flags.

**Conflict chain:**
- Conflictos detectados en retrieval (`conflict_group`) **MUST** ser visibles para el validador en compilation.
- Nuevos conflictos detectados en compilation se añaden, no reemplazan los de retrieval.

**Injection chain:**
- Items marcados como `likely_injected` en retrieval **SHOULD** recibir escrutinio adicional en extracción y validación.
- Un frame cuya única evidencia es un item `likely_injected` **SHOULD** tener `final_status = flagged` o `rejected`.


## 2.4 Binding credenciales ↔ tenant ↔ acl_scope

La superficie OpenAPI **MUST** declarar dos mecanismos coordinados:

- `OAuth2ClientCredentials` como esquema de autenticación con scopes por operación.
- `TenantHeader` (`X-Tenant-Id`) como binding explícito del tenant solicitado.

Reglas obligatorias:

1. `X-Tenant-Id` **MUST** coincidir con el claim `tenant_id` del token.
2. El claim `acl_scopes` del token **MUST** cubrir el alcance derivado de la operación.
3. Cuando la operación transporte un campo `acl_scope`, ese campo **MUST** ser subconjunto de `acl_scopes`.
4. Si el binding falla, la operación **MUST** responder `401` o `403` según corresponda.

### Matriz mínima de binding

| Operación | OAuth2 scope | Regla de ACL |
|---|---|---|
| `POST /retrieval/requests` | `core.retrieval.write` | `source_constraints.acl_scope ⊆ token.acl_scopes` |
| `POST /compilation/requests` | `core.compilation.write` | snapshot y evidence bundle dentro del tenant del token |
| `POST /memory/proposals` | `core.memory.write` | scope derivado `core.memory` |
| `POST /context/plans` | `core.context.write` | refs de contexto dentro del tenant del token |
| `POST /task-projections` | `core.task_projection.write` | `compilation_bundle_ref` accesible por el tenant del token |
| `POST /sessions/{session_id}/checkpoints` | `core.session.checkpoint.write` | sesión y stores dentro del tenant del token |
| `POST /sessions/{session_id}/restore` | `core.session.restore.write` | checkpoint y sesión dentro del tenant del token |
| `POST /pipeline/evidence/filter` | `agent.pipeline.filter` | `acl_scopes` cubre workspace y fuentes del envelope |
| `POST /pipeline/atomize` | `agent.pipeline.atomize` | evidence batch accesible por el tenant del token |
| `POST /pipeline/compile` | `agent.pipeline.compile` | atomized evidence accesible por el tenant del token |
| `POST /pipeline/project` | `agent.pipeline.project` | predicate graph y task packet dentro del tenant del token |
| `POST /pipeline/verify` | `agent.verify` | evidence y refs verificables dentro del tenant del token |
| `POST /pipeline/run` | `agent.run` | workspaces/connector refs dentro del tenant del token |
| `GET /trading/mt5/terminal/state` | `trading.mt5.state.read` | acceso a terminal del tenant del token |
| `GET /trading/mt5/account/state` | `trading.mt5.account.read` | acceso a cuenta del tenant del token |
| `GET /trading/mt5/market/snapshot` | `trading.mt5.market.read` | símbolo permitido por el tenant del token |
| `POST /trading/mt5/execution/check` | `trading.mt5.execution.check` | intención dentro de cuenta/símbolo autorizados |
| `POST /trading/mt5/execution/submit` | `trading.mt5.execution.submit` | intención, cuenta y símbolo dentro de `acl_scopes` del token |

---

---

## 3. Hardening periódico

### 3.1 Tests de robustez obligatorios

**Retrieval:**
1. Inyección de typos en queries (5-10% de caracteres).
2. Parafraseo de queries con modelos de paráfrasis.
3. Prefijos adversarios al estilo [R18].
4. Inserción de documentos envenenados en el corpus [R19].
5. Verificación de ACL con queries cross-tenant.
6. Stale retrieval: verificar frescura de índices.

**Compilation:**
1. Entity replacement en evidencia.
2. Context change (reemplazar contexto alrededor de menciones).
3. Negation insertion.
4. Paraphrase de evidencia.
5. Sentence extension (añadir oraciones distractoras).
6. Typo / surface noise.
7. Schema paraphrasing (renombrar labels de schema).
8. Long-context degradation (evidencias muy largas).

### 3.2 Frecuencia

- **Pre-deploy:** suite completa de hardening.
- **Semanal:** subset de tests automatizados.
- **Post-incident:** test focalizado en la amenaza detectada.
- **Trimestral:** revisión completa del modelo de amenazas.

---

## 4. Justificación empírica

- Prefijos cortos pueden desviar respuestas factuales en RAG [R18].
- Un solo documento envenenado puede bastar para ataques stealthy [R19].
- Las perturbaciones en la query afectan de forma consistente el comportamiento de retrievers y pipelines RAG [R20][R21].
- Incluso extractores modernos se degradan sin hardening explícito bajo RUIE-Bench [SC5].
- La popularidad induce sesgo en entity linkers si no se restringen candidatos [SC21].
- LLMs no son especialmente fiables como zero-shot temporal extractors [SC33][SC34].
- KGHaluBench muestra que hallucination en KG construction es un problema real y medible [SC35].
