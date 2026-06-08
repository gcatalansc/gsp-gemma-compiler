---
title: "22 — MCP y superficie de herramientas"
scope: resources, prompts, tools, approvals, side-effect classes
---

# 22 — MCP y superficie de herramientas

## 0. Tesis

El ecosistema actual converge hacia superficies estándar para herramientas y recursos. Este proyecto **SHOULD** ser consumible no solo como librerías, sino también como servidores y clientes compatibles con MCP.

---

## 1. Objetivo

Exponer el GSP como un conjunto de:

- **resources**: corpus, schemas, fixtures, scorecards, traces
- **prompts**: plantillas operativas y flows de evaluación
- **tools**: retrieval, compilation, memory write, context planning, restore, eval execution

---

## 2. Servidores MCP recomendados

### 2.1 `gsp-corpus-server`

Expone recursos y búsquedas sobre corpus, evidence y bundles.

### 2.2 `gsp-schema-server`

Expone schemas, OpenAPI, enum registries y compatibilidad.

### 2.3 `gsp-runtime-server`

Expone herramientas side-effectful del runtime:

- create proposal
- commit memory
- create checkpoint
- restore checkpoint
- fetch session state

### 2.4 `gsp-evals-server`

Expone fixtures, ejecución de suites, scorecards y replays.

---

## 3. Tool classes

Toda tool **MUST** declararse en una de estas clases:

- `read_only`
- `state_mutating`
- `external_side_effect`
- `diagnostic`

### Reglas

- `read_only` no requiere aprobación adicional salvo datos sensibles.
- `state_mutating` requiere idempotency key y trace.
- `external_side_effect` requiere policy explícita de aprobación.
- `diagnostic` no puede modificar estado.

---

## 4. Tool contract mínimo

Toda tool MCP **MUST** declarar:

- `name`
- `description`
- `input_schema`
- `output_schema`
- `side_effect_class`
- `timeout_ms`
- `retry_policy`
- `idempotency_supported`
- `trace_fields`

Ejemplo conceptual:

```yaml
ToolSpec:
  name: create_memory_proposal
  side_effect_class: state_mutating
  input_schema_ref: core/gsp/schemas/memory.write.proposal.schema.json
  output_schema_ref: core/gsp/schemas/memory.commit.schema.json
  timeout_ms: 2000
  retry_policy: idempotent_safe
  idempotency_supported: true
  trace_fields: [trace_id, request_id, session_id]
  approval_required: false
  approval_source: automatic
```

---

## 5. Resource naming

Los resources **SHOULD** usar nombres estables:

```text
schema://contracts/context-plan
schema://contracts/memory-note
fixture://golden/verify_conflict
trace://session/{session_id}
scorecard://artifact/{artifact_id}
```

Esto evita acoplar clientes a paths físicos del repositorio.

---

## 6. Prompt catalog

El servidor de prompts **MAY** publicar plantillas para:

- contract-check
- conformance-check
- replay-trace
- compare-bundles
- generate-scorecard

Pero estas plantillas **MUST NOT** reemplazar la especificación ni introducir semántica nueva.

---

## 7. Approvals y seguridad

### 7.1 Regla

Una tool `external_side_effect` **MUST NOT** ejecutarse automáticamente sin policy explícita.

### 7.2 Required audit fields

Toda invocación mutante **MUST** registrar:

- `trace_id`
- `session_id` si aplica
- `actor`
- `tool_name`
- `input_hash`
- `result_status`
- `approval_source`

---

## 8. Streaming y long-running tools

Para herramientas de larga duración, la superficie **SHOULD** soportar:

- `accepted`
- `running`
- `completed`
- `failed`
- `cancelled`

con polling o eventos, pero siempre con `execution_id` estable.

---

## 9. Result normalization

Las tools **MUST** devolver resultados canónicos y pequeños. Resultados voluminosos:

- se guardan como resource persistido
- se referencian por ID en la respuesta
- no se inyectan crudos al contexto salvo necesidad explícita

---

## 10. Conformance MCP

La compatibilidad MCP queda alineada cuando:

- tools tienen schemas válidos
- resources tienen naming estable
- prompts no contradicen contracts
- side-effect classes están declaradas
- logs de aprobación existen

---

## 11. Síntesis operativa

Esta capa vuelve al proyecto portable: no solo implementable como librería o servicio interno, sino integrable como superficie estándar de herramientas y recursos para agentes modernos.
