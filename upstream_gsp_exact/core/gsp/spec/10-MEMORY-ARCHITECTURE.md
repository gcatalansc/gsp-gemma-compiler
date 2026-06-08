---
title: "10 — Arquitectura de memoria"
scope: post-compilation, cross-session
date: 2026-04-12
upstream: CompilationBundle (03-SEMANTIC-COMPILATION.md)
downstream: ContextPlan (11-CONTEXT-ENGINEERING.md), TaskProjectionBundle (12-TASK-PROJECTION.md)
---

# 10 — Arquitectura de memoria

## 0. Tesis

El `CompilationBundle` es un artefacto semántico por request. No es memoria operativa.

Una arquitectura completa de agentes necesita una **capa de memoria explícita** que distinga qué recordar, cómo persistirlo, cómo depurarlo, cómo reinyectarlo y bajo qué reglas manda sobre el resto del contexto.

Sin esta capa, GSP sigue siendo un pipeline documental, no una arquitectura de memoria para agentes.

> **La diferencia entre compilar evidencia y compilar memoria es estructural, no cosmética.**

---

## 1. Base empírica

La práctica fuerte en 2025–2026 ya no se queda en "RAG + structured extraction". El patrón emergente incluye:

- Estado persistente estructurado con políticas de write/validate/commit [GSP1][GSP2].
- Memoria destilada, no solo historial bruto; sistemas como Mem0 demuestran valor de memoria escalable para agentes en producción [GSP3].
- Jerarquía de memorias (working / episodic / semantic / scratchpad) como patrón recurrente en architectures de agentes [GSP3][GSP4].
- Benchmarks de memoria multi-turn y multi-sesión (LoCoMo, LongMemEval, MemBench, MemoryAgentBench) muestran que retrieval/faithfulness no bastan como métricas [GSP4][GSP5][GSP6].
- LLMs se degradan en conversaciones multi-turn largas; el contexto activo debe gestionarse, no solo acumularse [GSP7].
- Selective forgetting, supersession y freshness son capacidades requeridas, no opcionales, en memoria viva [GSP1][GSP3].

---

## 2. Principios normativos

### 2.1 Principios no negociables

1. La capa de memoria **MUST** ser distinta del pipeline de compilación. Compilar no es recordar.

2. No todo lo compilado debe persistir. **MUST** existir una distinción formal entre: **compiled fact** (artefacto de request), **durable memory candidate** (propuesto para persistencia), **accepted memory note** (validado y persistido), **transient working note** (efímero), **discarded intermediate reasoning** (no persistido).

3. La memoria **MUST** tener un **write path seguro** con validación, conflict resolution y commit explícito. Una inferencia dudosa **MUST NOT** convertirse silenciosamente en hecho recordado.

4. La memoria **MUST** soportar **supersession, retraction, expiry y decay**. Acumular sin gestionar no es memoria; es basura.

5. La memoria **MUST** operar con **scopes** (`user`, `org`, `workspace`, `project`, `task`, `session`) con herencia controlada y no-bleed entre tenants.

6. La memoria **MUST** distinguir entre **observado** (proviene de evidencia) y **recordado** (persistido por el sistema). Un recuerdo no es una fuente primaria.

7. Toda inyección de memoria al contexto **MUST** ser trazable: qué se inyectó, por qué, qué se omitió, qué se comprimió.

8. La memoria **MUST** ser append-only a nivel de audit log. Las supersessions y retractions no borran; marcan y versionan.

### 2.2 Regla de precedencia

El sistema **MUST** operar con una jerarquía de precedencia explícita para resolver conflictos entre fuentes de contexto:

```text
1. policies / system constraints          (máxima precedencia)
2. ACL / permissions
3. authoritative state (validated, current)
4. validated durable memory notes
5. freshly compiled evidence (CompilationBundle)
6. recent conversation turns
7. raw tool outputs                       (mínima precedencia)
```

Sin esta regla, una conversación vieja puede pisar una preferencia nueva, un tool result stale puede invalidar una decisión cerrada, o una hipótesis provisional puede entrar al prompt como canon.

---

## 3. Capas de memoria

La arquitectura de memoria **MUST** implementar al menos cuatro almacenes con funciones diferenciadas.

### 3.1 AuthoritativeStateStore

**Función:** fuente de verdad estructurada y vigente. Estado canónico del mundo conocido por el sistema.

**Contenido típico:**
- usuario / tenant / proyecto / tarea activa;
- permisos y alcance vigentes;
- objetivos abiertos y restricciones activas;
- preferencias durables validadas;
- decisiones ya tomadas;
- estado actual de entidades clave;
- configuraciones y umbrales activos.

**Propiedades:**
- Cada entrada tiene `valid_from`, `valid_to`, `source`, `confidence`, `scope`.
- Las actualizaciones pasan por el write path (§4).
- Es la primera fuente no-policy que se consulta para context assembly.
- **MUST NOT** contener datos no validados.

### 3.2 EpisodicEventLog

**Función:** log append-only de eventos y cambios. Registro temporal de lo que ha ocurrido.

**Contenido típico:**
- cambios de preferencia;
- decisiones aprobadas;
- planes modificados;
- conflictos resueltos;
- herramientas ejecutadas y sus resultados;
- evidencia invalidada;
- memorias supersedidas;
- errores y correcciones.

**Propiedades:**
- Estrictamente append-only.
- Cada entrada tiene `timestamp`, `event_type`, `actor`, `scope`, `payload`, `provenance`.
- Es la fuente de trazabilidad y la base para replay/rollback.
- El context compiler puede seleccionar episodios relevantes para inyectar.

### 3.3 SemanticMemoryIndex

**Función:** memoria recuperable de hechos, notas, grafos, embeddings y artefactos derivados.

**Contenido típico:**
- hechos validados del `CompilationBundle` que pasaron el write path;
- notas de usuario validadas;
- entidades canónicas y sus relaciones;
- resúmenes de conversaciones previas;
- perfiles y preferencias aprendidas;
- knowledge graph persistente.

**Propiedades:**
- Recuperable por query semántica, por entidad, por scope, por tipo.
- Cada nota tiene `memory_id`, `memory_kind`, `scope`, `source`, `created_at`, `expires_at`, `superseded_by`, `confidence`.
- Los hechos tienen `epistemic_status` heredado del `CompilationBundle`.
- Soporta supersession, retraction y expiry.

### 3.4 WorkingMemory

**Función:** estado corto de la ejecución actual. Buffer efímero que no persiste entre sesiones salvo commit explícito.

**Contenido típico:**
- objetivos activos del turno;
- subproblemas abiertos;
- últimos tool results relevantes;
- entidades activas en la conversación;
- hipótesis de trabajo;
- pendientes y preguntas abiertas;
- scratchpad de razonamiento intermedio.

**Propiedades:**
- Efímero por defecto. No sobrevive al fin de sesión.
- Puede contener datos no validados (hipótesis, intermedios).
- El context compiler lee de aquí para el turno actual.
- Items pueden promoverse a `MemoryWriteProposal` si el sistema o el usuario lo decide.

### 3.5 ScratchpadMemory

**Función:** razonamiento intermedio desechable y no canónico.

**Contenido típico:**
- chain-of-thought intermedios;
- candidatos descartados;
- comparaciones no finalizadas;
- borradores.

**Propiedades:**
- **MUST NOT** persistir ni inyectarse en contexto de sesiones futuras.
- Puede usarse para debugging intra-turno.
- Se descarta al finalizar el turno o al compactar.

---

## 4. Write path seguro

### 4.1 Flujo

```text
Source (LLM / compiler / user / tool / operator)
  ↓
MemoryWriteProposal
  ↓
Schema validator
  ↓
Conflict resolver
  ↓
Policy checker (scope, permissions, confidence threshold)
  ↓
MemoryCommit
  ↓
AuthoritativeStateStore / SemanticMemoryIndex (según scope y kind)
  +
EpisodicEventLog (siempre)
```

### 4.2 Reglas del write path

1. Todo write **MUST** originar un `MemoryWriteProposal` con provenance, source, confidence y scope.
2. El validator **MUST** verificar schema, tipos, cardinalidad y coherencia con la ontología vigente.
3. El conflict resolver **MUST** detectar si la propuesta contradice el authoritative state o memoria existente. Si hay conflicto, aplica la regla de precedencia (§2.2) y puede: aceptar, rechazar, flagear para revisión humana, o mantener ambos visibles para resolución con `epistemic_status = conflicted` y `lifecycle.status = active` o `pending_review` según policy.
4. El policy checker **MUST** verificar que el scope del write es válido para el actor (e.g., un tool no puede escribir en scope `org` sin autorización).
5. Writes con `requires_human_review = true` **MUST** quedar en estado pendiente hasta aprobación.
6. Todo commit **MUST** registrarse en el `EpisodicEventLog`.
7. Writes que superseden un hecho anterior **MUST** marcar el hecho previo como supersedido, no borrarlo.

### 4.3 Fuentes de write y sus restricciones

| Source | Scopes permitidos (default) | Requiere review (default) |
|---|---|---|
| user | session, user, project, task | no |
| operator | todos | no |
| compiler | session, task | no si confidence ≥ threshold |
| llm | session | sí si scope > session |
| tool | session, task | sí si scope > task |

---

## 5. Lifecycle de memoria

### 5.1 Supersession

Un hecho **supersede** a otro cuando lo reemplaza con una versión más reciente o más autoritativa.

```yaml
SupersessionRule:
  new_memory_id: string
  supersedes: list[string]       # memory_ids reemplazados
  reason: string
  source_authority: string
  effective_from: datetime
```

El hecho supersedido **MUST NOT** borrarse. Se marca como `superseded_by` y deja de inyectarse en contexto.

### 5.2 Retraction

Un hecho se invalida sin reemplazo.

El hecho retraído se marca como `retracted`, con `retraction_reason` y `retracted_by`. Permanece en el log.

### 5.3 Expiry

Los recuerdos con `expires_at` dejan de inyectarse en contexto después de esa fecha.

El sistema **SHOULD** ejecutar un proceso periódico que marque recuerdos expirados como `expired`.

### 5.4 Decay

La relevancia de un recuerdo puede decrecer con el tiempo.

El sistema **MAY** implementar una función de decay que reduzca la prioridad de inyección basada en: antigüedad, frecuencia de acceso, scope, y tipo de memoria.

### 5.5 Selective forgetting

El sistema **SHOULD** poder excluir recuerdos de la inyección en contexto sin borrarlos del log. Razones válidas: irrelevancia sostenida, contradicción resuelta, cambio de scope, o decisión explícita del usuario/operador.

---

## 6. Scopes y contaminación

### 6.1 Jerarquía de scopes

```text
org
  └─ workspace
       └─ project
            └─ task
                 └─ session
```

### 6.2 Reglas de herencia

- Un scope hijo **hereda** lectura del padre (ve las memorias del proyecto al que pertenece la tarea).
- Un scope hijo **MUST NOT** escribir en un scope padre sin autorización explícita.
- La herencia es **read-only por defecto**.

### 6.3 No-bleed

- Memorias de un tenant **MUST NOT** filtrarse a otro tenant bajo ninguna circunstancia.
- Memorias de un usuario **MUST NOT** filtrarse a otro usuario salvo en scopes compartidos explícitos.
- La capa de memoria **MUST** aplicar scope filtering **antes** de retrieval semántico, no después.

### 6.4 Clasificación de visibilidad

Cada memoria **SHOULD** tener un atributo de visibilidad: `public` (visible en scope y herederos), `private` (solo visible para el actor que la creó), `confidential` (visible solo con permisos explícitos).

---

## 7. Distinción compiled vs remembered

| Concepto | Definición | Persiste | Se inyecta |
|---|---|---|---|
| compiled fact | Salida del CompilationBundle, artefacto de request | No (por defecto) | Solo en el request actual |
| durable memory candidate | Compiled fact propuesto para persistencia | En pending | No hasta commit |
| accepted memory note | Validado y persistido vía write path | Sí | Sí, según relevancia |
| transient working note | Estado de la ejecución actual | No (salvo commit) | Solo en sesión activa |
| discarded intermediate | Razonamiento descartado | No | No |

El sistema **MUST** implementar esta distinción. Sin ella, corre dos riesgos simétricos: guardar demasiado o no guardar nada útil.

---

## 8. Knowledge updates

Cuando llega evidencia nueva que contradice o actualiza memoria existente, el sistema **MUST** seguir un flujo de resolución:

### 8.1 Flujo de actualización

```text
Nueva evidencia (vía CompilationBundle)
  ↓
Conflict detection contra SemanticMemoryIndex + AuthoritativeState
  ↓
¿Conflicto?
  ├─ No → MemoryWriteProposal normal
  └─ Sí → Resolución por:
         1. source authority (fuente más autoritativa gana)
         2. freshness (más reciente gana si la fuente es equivalente)
         3. human override (escalación si no es resolvible)
         ↓
         SupersessionRule / Retraction / Flageo para review
```

### 8.2 Relaciones de actualización

El sistema **MUST** modelar explícitamente:

- `supersedes` — reemplaza un hecho anterior;
- `retracts` — invalida sin reemplazo;
- `updated_by` — versión parcial de un hecho;
- `valid_from` / `valid_to` — ventana temporal de validez;
- `resolution_method` — cómo se resolvió el conflicto (authority / freshness / human).

---

## 9. Observabilidad de memoria

La capa de memoria **MUST** exponer las siguientes señales de observabilidad:

### 9.1 Reads

- Qué memorias se leyeron para un request.
- Qué memorias se inyectaron al contexto.
- Por qué se inyectaron (relevancia, scope, precedencia).
- Qué memorias fueron candidatas pero se omitieron.
- Qué memorias se comprimieron y cuánto.
- Costo en tokens de cada bloque inyectado.

### 9.2 Writes

- Qué writes se propusieron.
- Qué writes fueron aceptados, rechazados o puestos en review.
- Por qué se rechazó un write (conflicto, scope, policy, confidence).
- Qué supersessions y retractions se aplicaron.

### 9.3 Conflictos

- Qué conflictos se detectaron entre memoria y evidencia nueva.
- Cómo se resolvieron.
- Qué conflictos se escalaron a revisión humana.
- Qué conflictos se ocultaron (y por qué, si aplica).

---

## 10. Interacción con módulos upstream

### 10.1 ← CompilationBundle

La capa de memoria consume el `CompilationBundle` como fuente de hechos compilados candidatos a persistencia. No todo compiled fact se convierte en memoria.

### 10.2 → Context Compiler

La capa de memoria alimenta al Context Compiler (ver [`11-CONTEXT-ENGINEERING.md`](11-CONTEXT-ENGINEERING.md)) con:
- AuthoritativeState vigente;
- memorias durables relevantes al request;
- episodios recientes relevantes;
- working memory del turno actual.

### 10.3 → Retrieval (feedback)

La capa de memoria **MAY** informar al módulo de Retrieval sobre:
- Entidades conocidas que no necesitan re-retrieval;
- Preferencias de fuente del usuario;
- Queries anteriores sobre el mismo tema (dedup).

> Para los contratos formales de memoria, ver [`13-MEMORY-CONTRACTS.md`](13-MEMORY-CONTRACTS.md).
> Para métricas de evaluación de memoria, ver [`14-MEMORY-EVALUATION.md`](14-MEMORY-EVALUATION.md).
