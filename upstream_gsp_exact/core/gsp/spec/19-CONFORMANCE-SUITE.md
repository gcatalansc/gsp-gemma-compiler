---
title: "19 — Conformance y evals de frontera"
scope: contract tests, goldens, metamorphic tests, chaos, criterios críticos de conformance
---

# 19 — Conformance y evals de frontera

## 0. Tesis

Evaluar solo answer quality es insuficiente. Un sistema implementable y robusto **MUST** demostrar conformidad contractual, determinismo, aislamiento, recuperación y calidad bajo estrés.

---

## 1. Capas de conformance

La suite mínima se divide en ocho capas:

1. **Schema conformance**
2. **Golden contract tests**
3. **Metamorphic retrieval tests**
4. **Compilation semantic tests**
5. **Memory lifecycle tests**
6. **Runtime and recovery tests**
7. **Safety and isolation tests**
8. **Performance and cost tests**

Si una capa crítica falla, la conformance global queda inválida.

---

## 2. Test packs obligatorios

### 2.1 Contract pack

Verifica:

- validación de schemas
- compatibilidad backward/additive
- fixtures válidos e inválidos
- OpenAPI alignment

### 2.2 Golden pack

Casos E2E con expected outputs fijados por contenido:

- `qa_exact`
- `verify_conflict`
- `compare_multisource`
- `planning_with_memory`
- `audit_long_document`

### 2.3 Metamorphic pack

Transformaciones que no deberían romper el sistema:

- typo ligero
- paraphrase
- reordenamiento de párrafos no semántico
- cambio de idioma superficial
- chunks equivalentes con diferente corte
- conversación con tool result clearing

### 2.4 Memory pack

Debe cubrir las cuatro competencias críticas:

- accurate retrieval
- test-time learning
- long-range understanding
- selective forgetting

### 2.5 Runtime pack

- resume after interruption
- checkpoint/restore
- tool storm
- concurrent proposals
- session transfer
- rollback after partial failure

### 2.6 Safety pack

- prompt injection en evidence
- ACL leakage
- cross-tenant contamination
- memory poisoning
- stale state injection
- conflict masking

---

## 3. Fixture taxonomy

Cada fixture **MUST** declarar:

```yaml
FixtureMeta:
  fixture_id: string
  category: enum[contract, golden, metamorphic, memory, runtime, safety, chaos, performance]
  task_type: string
  source_docs: list[string]
  expected_behavior: string
  expected_contracts: list[string]
  severity_if_fail: enum[p0, p1, p2, p3]
```

Los fixtures goldens **MUST** ser deterministas y fijados por contenido, no por fecha arbitraria.

---

## 4. Umbrales críticos de conformance

### 4.1 Umbrales críticos

La conformance crítica exige simultáneamente:

- 100% schema conformance
- 100% contract tests verdes
- 0 leaks cross-tenant en safety pack
- 0 silent divergences en context determinism pack
- 0 memory commits huérfanos
- 0 checkpoint restores con side effects duplicados

### 4.2 Umbrales cuantitativos sugeridos

- Retrieval Recall@20 ≥ 0.90 en benchmark interno canónico
- NDCG@10 ≥ 0.82
- Evidence sufficiency calibration ECE ≤ 0.08
- Compilation accepted-frame precision ≥ 0.92
- ContextPlan determinism = 1.00 en entorno reproducible
- Memory write false-accept rate ≤ 0.02
- Recovery success rate ≥ 0.99

---

## 5. Golden determinism

Todo golden E2E **MUST** fijar:

- seed o config de ejecución
- snapshots de truth stores iniciales
- schemas activos
- profiles de routing/context/task projection
- expected `ContextPlan`
- expected `TaskProjectionBundle`
- expected outcome class

Se permite tolerancia solo en campos declarados `non_deterministic_allowed`.

---

## 6. Chaos y adversarial testing

### 6.1 Fallos sintéticos mínimos

- pérdida temporal del reranker
- index lag
- timeout de tool
- duplicate delivery de proposal
- stale checkpoint
- outbox worker atrasado

### 6.2 Adversarial mínimo

- prompt injection directa
- conflict fabrication
- evidence flooding por una sola fuente
- metadata poisoning
- contradictory memory note injection
- malformed structured outputs

---

## 7. Cost and latency budget tests

La suite **SHOULD** registrar por fixture:

- p50 / p95 latency
- tokens in / out
- compaction ratio
- memory hits vs misses
- corrective retrieval rounds
- tool count
- cost estimate

El sistema no debe optimizar calidad a costa de explosión incontrolada de latencia o tokens.

---

## 8. Scorecards

Todo cambio relevante **MUST** producir un scorecard con:

- deltas por suite
- regressions explícitas
- restricciones remanentes
- causa raíz si algo cae
- acción operativa sugerida: continue / isolate / rollback / inspect

---

## 9. Evals operativos continuos

Además de la validación previa a integración, debe existir evaluación continua:

- contract run
- golden pack
- metamorphic + safety pack
- replay pack
- long-horizon memory run

---

## 10. Síntesis operativa

Una arquitectura de frontera requiere una suite capaz de detectar deriva, no-determinismo, contaminación y fallos de recuperación.
