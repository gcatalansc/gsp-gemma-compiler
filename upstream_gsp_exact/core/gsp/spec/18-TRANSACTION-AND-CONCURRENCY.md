---
title: "18 — Semántica transaccional y concurrencia"
scope: idempotencia, ordering, consistency, rollback, outbox
---

# 18 — Semántica transaccional y concurrencia

## 0. Tesis

Un sistema con memoria persistente y runtime largo no puede quedar definido solo por objetos y algoritmos. Debe fijar su **semántica transaccional**: qué se escribe atómicamente, qué puede reintentarse, qué orden se preserva y cómo se evita corrupción por concurrencia.

---

## 1. Principios no negociables

1. El **AuthoritativeStateStore** y los objetos de memoria durable **MUST** escribirse con atomicidad transaccional.
2. Los índices derivados (vectoriales, full-text, graph projections) **MAY** actualizarse de forma asíncrona, pero deben ser reconstruibles desde la verdad canónica.
3. Todo write side-effectful **MUST** soportar idempotencia.
4. Las restauraciones de checkpoint **MUST NOT** duplicar side effects ya comprometidos.
5. Ningún tool result, checkpoint o memory commit puede quedar en estado “medio visible”.

---

## 2. Truth stores vs derived stores

### 2.1 Truth stores

Son la fuente de verdad:

- `AuthoritativeStateStore`
- `MemoryNote`
- `MemoryCommit`
- `EpisodicEventLog`
- `Checkpoint metadata`
- `ActionTrace`

### 2.2 Derived stores

Son reconstruibles:

- vector index
- BM25 / sparse index
- graph projection
- materialized summaries
- cache de context plans

Regla: si un store no puede reconstruirse desde truth stores + artefactos source, no es realmente derivado y debe tratarse como truth store.

---

## 3. Modelo de consistencia

### 3.1 Requisito mínimo

El backend canónico **MUST** ofrecer consistencia fuerte en:

- commits de memoria
- supersession / retraction
- actualizaciones de authoritative state
- checkpoint creation
- restore markers

### 3.2 Requisito aceptable para derivados

Los índices derivados pueden ser **eventually consistent**, pero:

- deben llevar `index_revision`
- deben registrar `source_commit_high_watermark`
- el runtime debe saber si un índice está atrasado

---

## 4. Idempotencia

### 4.1 Operaciones obligatorias con idempotency key

- `POST /memory/proposals`
- `POST /sessions/{id}/checkpoints`
- tool calls con side effects externos
- restore operations
- compilations persistidas

### 4.2 Construcción de key

La idempotency key **SHOULD** derivarse de:

```text
operation_name + scope + normalized_payload_hash + caller_identity
```

### 4.3 Regla

Si llega la misma key:

- mismo payload → retornar resultado previo
- payload distinto → `conflict_error`

---

## 5. Compare-and-swap del state autoritativo

Toda fila o documento de estado autoritativo **MUST** incluir:

- `state_version`
- `updated_at`
- `updated_by`

### 5.1 Escritura

```text
read current state_version
compute next_state
write where state_version = observed_version
if 0 rows affected -> conflict_error
```

Esto evita lost updates y vuelve observable la concurrencia.

---

## 6. Memory commit transaction

La secuencia canónica de commit es:

```text
1. Validate MemoryWriteProposal
2. Resolve supersession targets
3. Lock affected active notes
4. Create MemoryNote(new)
5. Mark superseded/retracted notes
6. Create MemoryCommit
7. Append EpisodicEvent
8. Append outbox event for derived stores
9. Commit transaction
```

### 6.1 Invariantes

- No puede existir `MemoryCommit.accepted` sin `MemoryNote`
- No puede existir supersession sin relación explícita
- El outbox se escribe en la misma transacción que la verdad canónica

---

## 7. Ordering y streams

### 7.1 Streams recomendados

- `memory_stream(scope)`
- `event_stream(scope)`
- `action_stream(session)`
- `checkpoint_stream(session)`

Cada stream **SHOULD** usar `sequence_no` monotónico.

### 7.2 Orden de verdad

Cuando timestamp y sequence discrepan, gana `sequence_no` del stream correspondiente.

---

## 8. Checkpoint semantics

Un checkpoint **MUST** capturar:

- referencias de estado autoritativo
- referencias de commits aplicados
- snapshot de working memory
- pending goals y open loops
- tool state vivo
- `high_watermarks` de streams observados

### 8.1 Restore

Restaurar un checkpoint significa:

1. restaurar snapshot efímero
2. rehidratar verdad durable hasta `high_watermark`
3. no reejecutar side effects ya confirmados
4. registrar un `restore_event`

---

## 9. Side effects y outbox pattern

Todo side effect externo **SHOULD** seguir:

```text
truth transaction
  + outbox append
      ↓
reliable dispatcher
      ↓
external action / derived index update
```

Esto evita que la DB confirme una acción sin rastro o que una acción externa ocurra sin commit local.

---

## 10. Retry policy

### 10.1 Safe to retry

- reads puras
- writes con idempotency key
- derived index updates
- compaction jobs sin side effects externos

### 10.2 No reintentar ciegamente

- operaciones con conflicto lógico
- restores sobre sesión activa sin lease
- side effects externos sin prueba de idempotencia

---

## 11. Session lease y single-writer rule

Para evitar carreras dentro de una sesión activa, el runtime **SHOULD** usar una `session_lease`:

- solo un writer principal por `session_id`
- operaciones concurrentes leen, pero no mutan, salvo transferencia explícita
- subagentes escriben vía cola o proposal bus; no escriben directo sobre el mismo `SessionState`

---

## 12. Concurrent scenarios obligatorios

La implementación **MUST** cubrir como mínimo estos casos:

### C1. Doble proposal idéntica

Resultado esperado: un solo commit material, respuesta idempotente.

### C2. Dos proposals contradictorias simultáneas

Resultado esperado: lock + precedence + una aceptada / otra `pending_review` o `rejected`.

### C3. Restore concurrente con tool call pendiente

Resultado esperado: restore bloqueado o tool call desacoplada vía saga; nunca doble side effect.

### C4. Checkpoint durante compaction

Resultado esperado: checkpoint referencia estado post-compaction o pre-compaction completo; nunca híbrido parcial.

### C5. Reindex atrasado

Resultado esperado: lectura durable correcta; index lag visible; fallback a truth store si necesario.

---

## 13. Rollback y compensación

### 13.1 Rollback local

Si falla antes del commit, rollback transaccional estándar.

### 13.2 Compensación

Si el side effect externo ya ocurrió, no se “borra” mágicamente. Debe generarse una acción compensatoria explícita y un evento en el log.

### 13.3 Prohibición

No se permite “silent rollback” de memoria durable ni de ActionTrace.

---

## 14. Local dev vs production

### 14.1 Local

Se permite backend único transaccional con:

- SQLite WAL o PostgreSQL
- índices locales
- dispatcher embebido

### 14.2 Production

Se recomienda:

- truth store transaccional
- cola/outbox fiable
- workers separados para indexación y compaction
- observabilidad por stream/high-watermark

---

## 15. Síntesis operativa

Un pipeline con memoria no queda completo hasta que su verdad canónica, sus índices derivados y sus side effects externos tienen semántica explícita de atomicidad, ordering, retry e idempotencia. Este documento fija esa semántica.
