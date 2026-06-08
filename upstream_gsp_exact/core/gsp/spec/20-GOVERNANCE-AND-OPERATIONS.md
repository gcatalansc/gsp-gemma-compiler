---
title: "20 — Gobernanza y operación"
scope: retention, redaction, backfills, incident response, multitenancy, SLOs
---

# 20 — Gobernanza y operación

## 0. Tesis

Una arquitectura implementable no termina en retrieval, memoria y runtime. Debe cubrir también el plano operativo: aislamiento, retención, borrado, reindexación, incidentes y observabilidad.

---

## 1. Tenant, scope y ACL

### 1.1 Regla madre

Toda lectura **MUST** pasar ACL antes de ranking o inyección. Ningún score puede “ganarle” a un permiso.

### 1.2 Scopes mínimos

- `org`
- `workspace`
- `project`
- `task`
- `session`
- `user`

### 1.3 No-bleed

Memorias y evidencias de scopes no autorizados **MUST NOT**:

- participar en ranking
- entrar a compaction
- influir en `ContextPlan`
- aparecer en traces visibles al caller

---

## 2. Clasificación de datos

Todo artefacto persistido **SHOULD** etiquetarse como:

- `public`
- `internal`
- `confidential`
- `restricted`

Para datos sensibles se exige además:

- redaction policy
- retention policy
- export capability de trazabilidad
- delete workflow

---

## 3. Retention matrix

| Artefacto | Retención mínima | Retención máxima sugerida | Observaciones |
|---|---:|---:|---|
| AuthoritativeState | mientras esté activo | indefinida con historial | truth store |
| MemoryNote active | según policy | indefinida si es durable crítica | no borrar sin trazabilidad |
| MemoryCommit | 365d | indefinida | historial trazable |
| EpisodicEvent | 180d | 730d | depende de compliance |
| ActionTrace | 30d | 180d | resumible |
| Tool raw results | 7d | 30d | si ya fueron compilados, resumir |
| Checkpoints | 7d | 90d | purgable por supersession |
| Derived indexes | rebuildable | rebuildable | no son verdad canónica |

---

## 4. Delete, purge y legal hold

### 4.1 Delete lógico

Para truth stores, el patrón por defecto es `retracted/expired/redacted`, no borrado físico inmediato.

### 4.2 Purga física

La purga física **MUST** existir para requisitos regulatorios o de privacidad, pero dejar un tombstone mínimo no sensible cuando la compliance lo permita.

### 4.3 Legal hold

Si un artefacto está en `legal_hold = true`, no puede ser purgado, supersedido destructivamente ni compactado a pérdida.

---

## 5. Backfills y rebuilds

### 5.1 Casos mínimos

- reindex de retrieval
- recompilación semántica con schema nuevo
- rehidratación de graph memory
- recomputación de summaries / compactions

### 5.2 Reglas

1. Los backfills **MUST** ser replayables.
2. Deben usar snapshots o high-watermarks definidos.
3. No deben mezclar outputs de dos revisiones sin etiquetado explícito.
4. Debe existir rollback plan del backfill.

---

## 6. Incident classes

### P0

- cross-tenant leak
- incorrect side effect duplicado
- corrupción de truth store
- restore con pérdida de integridad

### P1

- memory poisoning extendido
- context plans no deterministas en producción
- mismatch severo entre truth store e índices derivados

### P2

- degradación fuerte de recall
- compaction excesiva
- tiempos de respuesta fuera de SLO recurrentemente

### P3

- problemas menores de observabilidad o tooling

---

## 7. Incident playbook mínimo

Todo incidente **MUST** tener:

1. detección
2. contención
3. evaluación de blast radius
4. replay/reconstrucción
5. fix
6. postmortem
7. test de no-regresión añadido

---

## 8. Observabilidad obligatoria

### 8.1 Métricas

- retrieval hit rate
- corrective retrieval rate
- evidence insufficiency rate
- memory proposal accept/reject rate
- supersession rate
- pending_review backlog
- context compression ratio
- checkpoint restore success rate
- tool storm rate
- ACL rejection count
- index lag

### 8.2 Logs y traces

Cada request **MUST** propagar:

- `trace_id`
- `request_id`
- `session_id` si aplica
- `scope`
- `schema_id` / `policy_profile_id` cuando la traza sea de política; `runtime_profile_id` cuando la traza sea de configuración runtime; `codex_profile_id` solo en trazas del scaffold Codex

---

## 9. Redaction and privacy by design

### 9.1 Reglas

- PII sensible **SHOULD** tokenizarse o redactarse antes de indexación global.
- Los raw tool results no deben conservarse más tiempo del necesario.
- Los summaries o MemoryNotes no deben reintroducir datos ya redactados.

### 9.2 Registro de redacción

Toda redacción importante **MUST** quedar registrada como evento.

---

## 10. SLOs operativos sugeridos

- `POST /retrieval/requests`: p95 ≤ 1200 ms en perfil robusto
- `POST /compilation/requests`: p95 ≤ 2500 ms con bundle estándar
- `POST /memory/proposals`: p95 ≤ 400 ms sin revisión humana
- `POST /context/plans`: p95 ≤ 350 ms
- checkpoint restore success ≥ 99%
- cross-tenant leak = 0
- silent schema drift = 0

---

## 11. Environments

### 11.1 Local dev

- truth store local
- fixtures completos
- seeded corpora
- network opcional o cerrado

### 11.2 Staging

- synthetic tenants
- replay packs
- adversarial suite habilitada
- side effects externos stubbed o sandboxed

### 11.3 Production

- secrets segregados
- approval / side-effect policy explícita
- snapshot y backup policy
- incident routing y alerting reales

---

## 12. Síntesis operativa

El pipeline queda operativamente demostrable cuando puede demostrar: aislamiento, reconstruibilidad, purga controlada, observabilidad y respuesta a incidentes sin depender de memoria humana del equipo.
