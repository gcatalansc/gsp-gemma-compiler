---
title: "15 — Agent Runtime"
scope: session management, checkpoints, tool state, resume semantics
date: 2026-04-12
upstream: Memory Layer (10), Context Engineering (11), Task Projection (12)
downstream: LLM Final / Tool Execution
---

# 15 — Agent Runtime

## 0. Tesis

Los módulos anteriores resuelven retrieval, compilation, memoria y context assembly como pipeline por request. Pero un agente de larga duración necesita además: estado de sesión, checkpoints, gestión de herramientas, loops abiertos, reentrada y recuperación ante fallos.

Sin esta capa, la arquitectura resuelve *request processing* pero no *long-running agent execution*.

---

## 1. Principios normativos

1. El runtime **MUST** mantener un `SessionState` explícito que sobreviva entre turnos de una misma sesión.

2. El runtime **MUST** soportar **checkpoints** que permitan restaurar el estado a un punto anterior.

3. El runtime **MUST** gestionar **tool state**: resultados de herramientas, estado de ejecuciones en curso, y clearing de resultados consumidos.

4. El runtime **MUST** mantener un registro de **open loops**: goals pendientes, preguntas sin responder, acciones iniciadas pero no completadas.

5. El runtime **MUST** soportar **resume semantics**: si una sesión se interrumpe y se reanuda, el agente debe poder continuar desde el último checkpoint sin repetir trabajo.

6. El runtime **MUST** registrar un **ActionTrace** de todas las acciones ejecutadas (tool calls, memory writes, responses) para trazabilidad y debugging.

---

## 2. SessionState

El runtime mantiene un `SessionState` por sesión activa (contrato completo en [`13-MEMORY-CONTRACTS.md`](13-MEMORY-CONTRACTS.md) §6).

### 2.1 Ciclo de vida de sesión

```text
session_start
  ↓
rehydration (AuthoritativeState + durable memory + resume state)
  ↓
turn_loop:
  ├─ receive user input
  ├─ context assembly (ContextPlan)
  ├─ task projection (TaskProjectionBundle)
  ├─ LLM execution
  ├─ tool execution (si aplica)
  ├─ working memory update
  ├─ memory write proposals (si aplica)
  ├─ checkpoint (si criteria met)
  └─ response
  ↓
session_end
  ↓
final_compaction + checkpoint + session summary
```

### 2.2 Rehydration al inicio de sesión

Al iniciar una sesión, el runtime **MUST**:

1. Cargar `AuthoritativeState` vigente para el scope.
2. Inyectar durable memory notes relevantes.
3. Si existe un checkpoint previo de la misma tarea, restaurar `WorkingMemory` y `pending_goals`.
4. Si existe resumen de sesión anterior, incluirlo en contexto.

### 2.3 Compaction al fin de sesión

Al finalizar una sesión, el runtime **SHOULD**:

1. Crear un checkpoint final.
2. Comprimir el historial de conversación a un resumen.
3. Promover items de working memory a `MemoryWriteProposal` si son durables.
4. Registrar `session_ended` en EpisodicEventLog.
5. Limpiar scratchpad memory.

---

## 3. Checkpoints

### 3.1 Cuándo crear checkpoints

El runtime **SHOULD** crear checkpoints cuando:

- Se completa un goal o subgoal.
- Se ejecuta un tool call con side effects.
- Se alcanza N turnos sin checkpoint previo.
- El usuario lo solicita explícitamente.
- Se detecta un error que requiere posible rollback.

### 3.2 Contenido de un checkpoint

```yaml
Checkpoint:
  checkpoint_id: string
  session_id: string
  sequence_no: int
  created_at: datetime
  reason: string
  state_snapshot:
    working_memory: object
    pending_goals: list[string]
    open_questions: list[string]
    open_loops: list[OpenLoop]
    authoritative_state_refs: list[string]
    tool_state: map[string, any]
    high_watermarks:
      - stream: string
        position: int
        updated_at: optional[datetime]
    turn_count: int
    last_user_input: string
    last_response_summary: string
  memory_writes_since_last: list[string]
  applied_commit_refs: list[string]
  actions_since_last: list[string]
  restore_event_ref: optional[string]
```

### 3.3 Restauración

Para restaurar un checkpoint, el runtime:

1. Carga el `state_snapshot`.
2. Re-ejecuta el rehydration del inicio de sesión.
3. Rehidrata hasta `high_watermark` cuando aplica y registra `restore_event`.
4. Inserta una nota operativa en contexto indicando el checkpoint restaurado.
5. No re-ejecuta las acciones registradas en `actions_since_last`.

---

## 4. Tool state management

### 4.1 Registro de tool calls

Cada tool call **MUST** registrarse con:

```yaml
ToolExecution:
  execution_id: string
  tool_name: string
  input: object
  output: object
  status: enum[success, error, timeout, pending]
  tokens_in_result: int
  started_at: datetime
  completed_at: optional[datetime]
  side_effects: optional[list[string]]
  consumed: bool                # true si el resultado ya fue procesado
```

### 4.2 Tool result clearing

El context compiler **SHOULD** clearar tool results cuando:

- El resultado ya fue procesado y reflejado en working memory o en una respuesta.
- El resultado es de una herramienta idempotente y se puede re-ejecutar si es necesario.
- El budget de tokens lo requiere.

Un tool result cleared se reemplaza por un resumen de una línea en el contexto.

### 4.3 Tool storms

Cuando se ejecutan >5 tool calls consecutivos sin respuesta al usuario, el runtime **SHOULD**:

1. Triggerear compaction del contexto.
2. Resumir los tool results intermedios.
3. Preservar solo el resultado final relevante.
4. Registrar la secuencia completa en ActionTrace.

---

## 5. Open loops

### 5.1 Definición

Un open loop es un objetivo, pregunta o acción que se ha iniciado pero no completado.

```yaml
OpenLoop:
  loop_id: string
  kind: enum[goal, question, action, plan_step, verification]
  description: string
  opened_at: datetime
  opened_by: enum[user, system, tool]
  priority: enum[high, medium, low]
  status: enum[open, in_progress, blocked, completed, abandoned]
  blocked_by: optional[string]
  completed_at: optional[datetime]
  resolution: optional[string]
```

### 5.2 Gestión

- El runtime **SHOULD** mantener una lista de open loops en working memory.
- Al inicio de cada turno, el context compiler **MAY** incluir open loops activos en el contexto.
- Al completar un loop, se marca como `completed` y se registra en EpisodicEventLog.
- Loops abandonados se marcan como `abandoned` con razón.

---

## 6. ActionTrace

### 6.1 Registro

Todo lo que el agente hace se registra como ActionTrace:

```yaml
ActionTrace:
  trace_id: string
  session_id: string
  turn_number: int
  timestamp: datetime
  action_type: enum[llm_call, tool_call, memory_write, memory_read,
                     context_assembly, checkpoint_create, response]
  input_summary: string
  output_summary: string
  tokens_consumed: int
  latency_ms: int
  status: enum[success, error, timeout]
  metadata: optional[object]
```

### 6.2 Uso

- **Debugging**: trazar qué hizo el agente y por qué.
- **Audit**: verificar que las acciones son consistentes con las políticas.
- **Replay**: reproducir una secuencia de acciones para testing.
- **Cost accounting**: calcular costo total de una sesión.

---

## 7. Recuperación ante fallos

### 7.1 Tipos de fallo

| Fallo | Estrategia de recuperación |
|---|---|
| LLM timeout | Retry con contexto compactado |
| Tool error | Marcar tool result como error; continuar sin él |
| Memory write failure | Reintentar; si falla, registrar en ActionTrace y continuar |
| Context budget overflow | Compaction forzada + retry |
| Session crash | Restaurar desde último checkpoint |
| Inconsistent state | Rollback al checkpoint anterior + alerta |

### 7.2 Rollback

El runtime **SHOULD** soportar rollback a un checkpoint anterior. El rollback:

1. Restaura el state_snapshot del checkpoint.
2. Marca las memory writes posteriores al checkpoint como `retracted` (no las borra).
3. Registra el rollback en EpisodicEventLog.
4. Alerta al operador si hubo side effects no reversibles (tool calls con side effects).

---

## 8. Interacción con otros módulos

```text
User input
  ↓
[Agent Runtime: SessionState + rehydration]
  ↓
[Retrieval/RAG] → EvidenceBundle
  ↓
[Semantic Compilation] → CompilationBundle
  ↓
[Memory Layer] → MemoryWriteProposals + reads
  ↓
[Context Compiler] → ContextPlan
  ↓
[Task Projector] → TaskProjectionBundle
  ↓
[LLM Final]
  ↓
[Tool Execution (si aplica)]
  ↓
[Agent Runtime: working memory update + checkpoint + response]
  ↓
User response
```
