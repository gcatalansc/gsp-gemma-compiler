---
title: "11 — Context Engineering"
scope: context assembly, trimming, compression, injection
date: 2026-04-12
upstream: Memory Layer (10-MEMORY-ARCHITECTURE.md), CompilationBundle (03-SEMANTIC-COMPILATION.md)
downstream: TaskProjectionBundle (12-TASK-PROJECTION.md)
---

# 11 — Context Engineering

## 0. Tesis

No basta con recuperar buen contexto. Hay que **ensamblar, priorizar, comprimir, inyectar y mantener limpio** el contexto que alimenta al LLM final.

El Context Compiler es el submódulo que convierte las múltiples fuentes de información (memoria, evidencia compilada, conversación, tool results) en un **ContextPlan** optimizado bajo presupuesto de tokens y reglas de precedencia.

Sin esta capa, la fase más delicada del sistema queda implícita y artesanal.

---

## 1. Principios normativos

1. El context compiler **MUST** operar bajo un **presupuesto de tokens** explícito. El token budget no es una sugerencia; es un hard constraint.

2. El context compiler **MUST** aplicar la **regla de precedencia** definida en [`10-MEMORY-ARCHITECTURE.md`](10-MEMORY-ARCHITECTURE.md) §2.2.

3. Toda inyección al contexto **MUST** ser trazable vía `InjectionTrace`: qué se inyectó, de dónde viene, por qué se incluyó, cuántos tokens consume.

4. El context compiler **MUST** deduplicar información que aparezca en múltiples fuentes antes de inyectar.

5. El context compiler **SHOULD** comprimir antes de truncar. Truncar es pérdida; comprimir puede preservar semántica.

6. El context compiler **MUST** distinguir entre contenido **obligatorio** (policies, ACLs, authoritative state) y contenido **opcional** (episodios, tool results viejos, contexto de conversación).

7. El context compiler **MUST NOT** inyectar scratchpad memory ni intermediate reasoning descartado en sesiones futuras.

8. Los conflictos no resueltos entre fuentes **MUST** surfacerse explícitamente en el `ContextPlan`, no ocultarse.

---

## 2. Fuentes de contexto

El context compiler recibe información de las siguientes fuentes, en orden de precedencia:

```text
┌─────────────────────────────────────────────┐
│  1. Policies / system constraints           │  ← siempre inyectado
│  2. ACL / permissions                       │  ← siempre inyectado
│  3. AuthoritativeState (vigente)            │  ← siempre inyectado
│  4. Durable memory notes (relevantes)       │  ← inyectado por relevancia
│  5. CompilationBundle (fresh evidence)      │  ← inyectado por request
│  6. Recent conversation turns               │  ← inyectado con trimming
│  7. Tool results (recientes, relevantes)    │  ← inyectado con clearing
│  8. WorkingMemory (turno actual)            │  ← inyectado si activa
│  9. Episodic events (relevantes)            │  ← inyectado selectivamente
└─────────────────────────────────────────────┘
```

### 2.1 Bloques obligatorios vs opcionales

**Obligatorios** (siempre presentes, presupuesto reservado):
- Policies / system prompt.
- ACL / permissions relevantes.
- AuthoritativeState vigente.

**Opcionales** (compiten por el presupuesto restante):
- Durable memory notes.
- CompilationBundle.
- Conversación reciente.
- Tool results.
- WorkingMemory.
- Episodios.

El presupuesto para bloques opcionales se asigna por relevancia y precedencia.

---

## 3. Operaciones del context compiler

### 3.1 Token budgeting

```text
total_budget (T)
  ├─ reserved_policies (fijo)
  ├─ reserved_auth_state (fijo o proporcional)
  └─ remaining = T - reserved
       ├─ durable_memory (porción por relevancia)
       ├─ compilation_bundle (porción por request)
       ├─ conversation (porción con trimming)
       ├─ tool_results (porción con clearing)
       └─ working_memory + episodes (residuo)
```

El context compiler **MUST** calcular el budget por bloque antes de ensamblar, no después.

### 3.2 Trimming de conversación

El historial conversacional **SHOULD** trimmearse con esta política:

1. Mantener los últimos N turnos completos (configurable, default 3-5).
2. Para turnos anteriores, comprimir a resúmenes.
3. Para turnos muy antiguos, descartar si no son relevantes al request actual.
4. Nunca trimmear el último turno del usuario.

### 3.3 Compression

Cuando el contexto excede el budget, el compiler **SHOULD** comprimir antes de truncar:

1. **Tool result clearing**: resultados de herramientas ya procesados y reflejados en working memory o en respuestas previas se reemplazan por un resumen de una línea.
2. **Conversation compression**: turnos viejos se comprimen a resúmenes preservando decisiones y hechos clave.
3. **Memory compression**: notas de memoria similares se agrupan y resumen.
4. **Evidence compression**: evidence items de baja relevancia se resumen o descartan.

### 3.4 Compaction triggers

El context compiler **SHOULD** triggerear compaction automática cuando:

- El contexto acumulado supera el 80% del budget.
- Se detecta un "tool storm" (>5 tool calls consecutivos).
- La conversación supera N turnos sin compaction previa.
- Working memory tiene >K items.

### 3.5 Rehydration

Después de una compaction o al inicio de una sesión nueva, el compiler **SHOULD** rehydratar el contexto con:

- AuthoritativeState vigente.
- Durable memory notes relevantes al scope.
- Resumen de la sesión anterior (si existe).
- Goals y pendientes activos.

### 3.6 Deduplicación

El compiler **MUST** detectar y eliminar información duplicada entre fuentes antes de inyectar. Un hecho que aparece en AuthoritativeState y en CompilationBundle no debe inyectarse dos veces.

### 3.7 Conflict surfacing

Si hay conflictos no resueltos entre fuentes (e.g., authoritative state dice X pero evidencia nueva dice Y), el compiler **MUST**:

1. Aplicar regla de precedencia.
2. Incluir el resultado con precedencia ganadora en el contexto.
3. Registrar el conflicto en `unresolved_conflicts` del `ContextPlan`.
4. Opcionalmente, incluir una nota de conflicto en el contexto para que el LLM pueda mencionarlo.

---

## 4. Salida: ContextPlan

El context compiler produce un `ContextPlan` (ver contrato completo en [`13-MEMORY-CONTRACTS.md`](13-MEMORY-CONTRACTS.md)):

```yaml
ContextPlan:
  request_id: string
  task_objective: string
  token_budget:
    total: int
    reserved: int
    available: int
    per_block: map[string, int]
    actual_used: int
  precedence_order: list[string]
  blocks:
    - block_id: string
      source: enum[policy, acl, auth_state, memory, compilation,
                    conversation, tool_result, working_memory, episode]
      content_ref: string
      tokens: int
      priority: int
      was_compressed: bool
      compression_ratio: optional[float]
      injection_reason: string
  exclusions:
    - source_ref: string
      reason: string
  compressions:
    - source_ref: string
      original_tokens: int
      compressed_tokens: int
      method: string
  unresolved_conflicts:
    - conflict_id: string
      source_a: string
      source_b: string
      resolution: enum[precedence, deferred, surfaced]
  injection_trace: list[InjectionTrace]
```

### 4.1 Invariantes del ContextPlan

1. `actual_used ≤ token_budget.total`.
2. Bloques obligatorios siempre presentes.
3. Toda exclusión tiene `reason`.
4. Toda compresión registra método y ratio.
5. Todo conflicto surfaceado tiene resolución.
6. `injection_trace` es completa: cubre cada bloque inyectado.

---

## 5. Observabilidad

El context compiler **MUST** exponer:

- Budget allocation por bloque.
- Qué memorias se leyeron vs qué se inyectaron.
- Qué se omitió y por qué.
- Qué se comprimió y con qué ratio.
- Qué conflictos se surfacearon vs se ocultaron.
- Costo total en tokens del contexto final.
- Latencia del context assembly.
