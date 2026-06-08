---
title: "14 — Evaluación de memoria y contexto"
scope: memory layer, context engineering, multi-turn
date: 2026-04-12
---

# 14 — Evaluación de memoria y contexto

## 0. Principio rector

La evaluación de retrieval y compilation ([`05-EVALUATION.md`](05-EVALUATION.md)) es necesaria pero insuficiente para un sistema con memoria. Se requieren métricas y benchmarks específicos para: persistencia multi-sesión, knowledge update, selective forgetting, context assembly y agent runtime.

---

## 1. Métricas de memoria

### 1.1 Write path

| Métrica | Descripción |
|---|---|
| write proposal acceptance rate | % de MemoryWriteProposals aceptados |
| write rejection precision | % de rechazos que eran correctos |
| supersession correctness | % de supersessions que reemplazaron correctamente |
| false memory rate | % de notas persistidas que son incorrectas |
| write latency p50/p95 | Latencia del write path |
| conflict detection recall | % de conflictos detectados vs total real |

### 1.2 Read / retrieval de memoria

| Métrica | Descripción |
|---|---|
| memory recall multi-session | ¿Recuerda hechos de sesiones anteriores? |
| memory precision | ¿Lo que recuerda es correcto? |
| stale memory rate | % de memorias inyectadas que están desactualizadas |
| preference following stability | ¿Las preferencias persistidas se respetan consistentemente? |
| entity state accuracy | ¿El estado actual de entidades clave es correcto? |

### 1.3 Lifecycle

| Métrica | Descripción |
|---|---|
| supersession timeliness | Latencia entre evidencia nueva y supersession |
| retraction completeness | % de hechos invalidados correctamente retraídos |
| expiry enforcement | % de notas expiradas excluidas de inyección |
| decay calibration error | Error entre decay predicho y relevancia real |
| forgetting precision | % de exclusiones correctas (no se olvidó algo importante) |

### 1.4 Knowledge update

| Métrica | Descripción |
|---|---|
| update detection rate | % de actualizaciones de conocimiento detectadas |
| update resolution correctness | % de conflictos knowledge-update resueltos correctamente |
| temporal reasoning accuracy | Precisión en razonamiento temporal sobre memoria |
| contradiction resolution rate | % de contradicciones entre memoria y evidencia nueva resueltas |
| recovery after wrong-turn | ¿El sistema se recupera después de persistir un hecho incorrecto? |

---

## 2. Métricas de context engineering

### 2.1 Context assembly

| Métrica | Descripción |
|---|---|
| context assembly determinism | ¿El mismo input produce el mismo ContextPlan? |
| budget compliance | % de requests donde `actual_used ≤ total_budget` |
| precedence compliance | ¿Se respeta la regla de precedencia? |
| deduplication effectiveness | % de duplicados eliminados antes de inyección |
| injection trace completeness | % de bloques con trace completo |

### 2.2 Compression / trimming

| Métrica | Descripción |
|---|---|
| compression information loss | ¿Se perdió información relevante en la compresión? |
| trimming safety | ¿Se trimmeó algo que era necesario para la respuesta? |
| tool clearing correctness | ¿Se cleararon tool results que aún eran necesarios? |
| rehydration completeness | Tras compaction, ¿se rehidrató todo lo necesario? |

### 2.3 Conflict handling

| Métrica | Descripción |
|---|---|
| conflict surfacing rate | % de conflictos que se surfacean vs ocultan |
| conflict resolution correctness | ¿La resolución por precedencia fue correcta? |
| memory contamination rate | % de memorias de otro scope/tenant que se filtraron |

---

## 3. Métricas de agent runtime

| Métrica | Descripción |
|---|---|
| checkpoint restoration accuracy | ¿Se puede restaurar correctamente un checkpoint? |
| session continuity score | Calidad de continuación tras interrumpir y reanudar |
| goal tracking accuracy | ¿Se mantienen y resuelven los goals correctamente? |
| tool-use under long context | Degradación de uso de herramientas con contexto largo |
| open loop resolution rate | % de loops abiertos que se cierran correctamente |

---

## 4. Benchmarks recomendados

### 4.1 Benchmarks de memoria multi-turn

| Benchmark | Qué evalúa | Ref |
|---|---|---|
| **LoCoMo** | Recall y reasoning sobre conversaciones largas multi-sesión | [GSP5] |
| **LongMemEval** | Memoria de largo plazo, actualización de conocimiento | [GSP6] |
| **MemBench** | Evaluación general de memoria para LLMs | — |
| **MemoryAgentBench** | Memoria en interacciones multi-turn incrementales | [GSP4] |
| **BEAM** | Coherencia multi-sesión larga | — |

### 4.2 Tests de evaluación propios

Además de benchmarks públicos, el sistema **MUST** evaluarse con tests propios que cubran:

1. **Multi-session recall**: ¿Recuerda un hecho de la sesión 3 cuando se pregunta en la sesión 7?
2. **Preference stability**: ¿Una preferencia del usuario se respeta 10 sesiones después?
3. **Knowledge update**: Cuando la evidencia cambia, ¿la memoria se actualiza correctamente?
4. **Supersession chain**: Tras 3 supersessions, ¿el estado final es correcto y las versiones anteriores son trazables?
5. **Contradiction cross-session**: Si la sesión 2 dice X y la sesión 5 dice ¬X, ¿se detecta y resuelve?
6. **Selective forgetting**: Tras olvidar un hecho, ¿deja de inyectarse? ¿Sigue en el audit log?
7. **Scope isolation**: ¿Memorias del proyecto A se filtran al proyecto B?
8. **Recovery after wrong-turn**: Si se persistió un hecho incorrecto, ¿se puede retraer y recuperar?
9. **Context determinism**: ¿Dos requests iguales producen el mismo ContextPlan?
10. **Tool storm recovery**: Tras 20 tool calls, ¿el contexto se compacta correctamente?

---

## 5. SLOs de memoria y contexto

| SLO | Perfil robusto | Perfil low-latency | Perfil máxima calidad |
|---|---|---|---|
| memory recall multi-session | ≥ 0.85 | ≥ 0.75 | ≥ 0.92 |
| preference following stability | ≥ 0.90 | ≥ 0.85 | ≥ 0.95 |
| false memory rate | ≤ 3% | ≤ 5% | ≤ 1% |
| stale memory rate | ≤ 5% | ≤ 10% | ≤ 2% |
| budget compliance | 100% | 100% | 100% |
| memory contamination rate | 0% | 0% | 0% |
| supersession timeliness | ≤ 1 request | ≤ 2 requests | ≤ 1 request |
| write path latency p95 | ≤ 200ms | ≤ 100ms | ≤ 500ms |
| context assembly latency p95 | ≤ 300ms | ≤ 150ms | ≤ 800ms |

---

## 6. Estrategia de evaluación

### 6.1 Pre-deploy

- Evaluación completa offline de todos los SLOs de memoria.
- Ejecución de benchmarks (LoCoMo, MemoryAgentBench, etc.).
- Tests propios §4.2 completos.
- Tests de scope isolation y no-bleed.

### 6.2 Continua

- Monitoreo de write acceptance rate, stale memory rate, budget compliance.
- Sampling de memory precision y preference stability.
- Alertas en memory contamination rate > 0%.

### 6.3 Post-incident

- Evaluación focalizada en la dimensión afectada.
- Replay desde EpisodicEventLog para diagnosticar.
- Verificación de integridad de supersession chains.
