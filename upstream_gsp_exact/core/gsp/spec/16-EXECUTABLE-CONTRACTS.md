---
title: "16 — Contratos ejecutables"
scope: schemas JSON, OpenAPI, compatibilidad, codegen
---

# 16 — Contratos ejecutables

## 0. Tesis

Una especificación en prosa no basta para una frontera robusta. A partir de esta capa, los contratos del pipeline **MUST** existir en dos formas sincronizadas:

1. **Forma explicativa**: los documentos `04-CONTRACTS.md` y `13-MEMORY-CONTRACTS.md`.
2. **Forma ejecutable**: schemas JSON Schema Draft 2020-12 y superficie OpenAPI 3.1.

La **fuente de verdad operativa** es la forma ejecutable. La prosa explica la semántica; el schema decide validez.

---

## 1. Artefactos obligatorios

La superficie ejecutable **MUST** incluir:

- `core/gsp/schemas/common.schema.json`
- `core/gsp/schemas/` con un schema por contrato frontera
- `core/gsp/schemas/schema-registry.json`
- `core/gsp/schemas/schema-registry.schema.json`
- `core/gsp/openapi/gsp-control-plane.openapi.yaml`
- `core/gsp/fixtures/contracts/`
- `core/gsp/fixtures/golden/`

Si falta uno de estos artefactos, la superficie ejecutable queda incompleta.

---

## 2. Reglas normativas para los schemas

### 2.1 Draft normativo del schema

Todos los schemas **MUST** declararse en JSON Schema Draft 2020-12.

### 2.2 Restricción estructural

Todo objeto frontera **MUST** usar:

- `type: object`
- `additionalProperties: false`
- `required` explícito
- enums cerrados donde exista vocabulario controlado
- strings RFC 3339 para fechas/horas
- identificadores con patrones estables o UUIDs

### 2.3 Discriminación de uniones

`oneOf` y `anyOf` **SHOULD** minimizarse en contratos destinados a salidas estructuradas del modelo. Cuando una unión sea necesaria, **MUST** existir un campo discriminador estable.

### 2.4 Campo nulo vs campo ausente

- Campo **ausente** = no provisto.
- Campo **nulo** = provisto pero vacío o desconocido.

Los callers y validadores **MUST NOT** colapsar ambas situaciones.

### 2.5 Enumeraciones

Las enumeraciones de scopes, task types, frame types, epistemic states, lifecycle states y sources **MUST** definirse una vez en `core/gsp/schemas/common.schema.json` y reutilizarse vía `$ref`.

### 2.6 Compatibilidad

Los cambios de contrato se clasifican en:

- `additive_compatible`
- `behavioral_compatible`
- `breaking_contract`

#### Reglas

1. Agregar un campo opcional = `additive_compatible`
2. Cambiar enum, tipo o required = `breaking_contract`
3. Cambiar semántica sin cambiar shape = `behavioral_compatible`

Todo cambio **MUST** registrarse en `core/gsp/schemas/schema-registry.json` con:

El registry **MUST** declarar `resolution_base: core/gsp`; cada `path` se resuelve como `resolution_base/path`. Un resolver no puede asumir como base `core/gsp/schemas/` ni el working directory del proceso.

- `schema_name`
- `schema_id`
- `compatibility_class`
- `effective_at`
- `supersedes`

---

## 3. Política contract-first

Toda evolución de contrato **MUST** conservar este encadenamiento:

1. schema
2. fixtures asociados
3. validadores
4. consumidores de la frontera

Ningún campo nuevo puede aparecer fuera de schema. Si un campo nuevo es necesario, primero se modifica schema + fixture + documentación.

---

## 4. Code generation obligatorio

Los schemas ejecutables **SHOULD** usarse para generar o validar:

- modelos tipados del backend
- DTOs de API
- validadores de entrada/salida
- plantillas de structured outputs del LLM
- contratos de herramientas MCP

Se recomienda la siguiente disciplina:

```text
core/gsp/schemas/
    ↓
codegen (backend types / validators / client types)
    ↓
implementación
    ↓
contract tests
```

### 4.1 Structured outputs del LLM

Cuando el LLM deba producir objetos (`CandidateBundle`, `MemoryWriteProposal`, `TaskProjectionBundle`, etc.), la llamada **SHOULD** fijar salida estructurada estricta y el JSON Schema correspondiente.

### 4.2 Separación de schemas

No todos los schemas son iguales. El repositorio **SHOULD** distinguir:

- **transport schemas**: request/response de API
- **domain schemas**: objetos internos canónicos
- **model-output schemas**: subset estricto apto para structured outputs
- **storage schemas**: representación persistida en DB o event log

No mezclar estas cuatro clases evita acoplamiento y deriva.

---

## 5. Superficie OpenAPI obligatoria

La control plane implementable **MUST** exponer, como mínimo, estas fronteras:

- `POST /retrieval/requests`
- `POST /compilation/requests`
- `POST /memory/proposals`
- `POST /context/plans`
- `POST /task-projections`
- `POST /sessions/{session_id}/checkpoints`
- `POST /sessions/{session_id}/restore`

La OpenAPI **MUST**:

- usar OpenAPI 3.1
- referenciar los JSON Schemas del repositorio
- declarar idempotency key en operaciones con side effects
- declarar error envelope uniforme
- declarar `trace_id` / `request_id`
- distinguir errores de validación, conflicto y ejecución
- declarar `components.securitySchemes` y `security` por operación
- publicar el binding entre credenciales, tenant y `acl_scope` para cada operación

---

## 6. Error contract unificado

Toda frontera side-effectful **MUST** usar el mismo envelope de error:

```yaml
ErrorEnvelope:
  trace_id: string
  request_id: optional[string]
  error_code: string
  error_type: enum[
    validation_error,
    conflict_error,
    auth_error,
    rate_limit,
    transient_error,
    internal_error
  ]
  message: string
  retryable: bool
  details: optional[object]
```

### Reglas

- `validation_error` = input inválido o schema mismatch
- `conflict_error` = violación de concurrencia, supersession o idempotencia
- `transient_error` = error recuperable por retry
- `internal_error` = bug o fallo no clasificado

---

## 7. Identificadores, relojes y orden

### 7.1 IDs

Los IDs externos **SHOULD** ser UUIDv7 o equivalente monotónico. Deben permitir orden temporal razonable y evitar colisiones.

### 7.2 Timestamps

Toda fecha/hora **MUST** ser RFC 3339 UTC.

### 7.3 Secuencias

Objetos append-only (`EpisodicEvent`, `patch_log`, `ActionTrace`, `MemoryCommit`) **SHOULD** tener además de timestamp un `sequence_no` monotónico por scope o por stream para desempates deterministas.

---

## 8. Fixture policy

Todo schema registrado **MUST** tener al menos:

- 1 fixture válido mínimo
- 1 fixture válido completo
- 3 fixtures inválidos representativos

Todo fixture contractual usa envelope `meta + payload`.

```yaml
meta:
  fixture_id: string
  category: contract
  task_type: schema_conformance
  source_docs: list[string]
  expected_behavior: string
  expected_contracts: list[string]
  severity_if_fail: enum[p0, p1, p2, p3]
payload: object
invalid_reason: optional[string]
```

Todo fixture inválido **MUST** documentar la razón exacta del rechazo.

---

## 9. Conformance entre prosa y schema

Los documentos narrativos y los JSON Schemas **MUST** mantenerse alineados mediante una verificación de correspondencia:

1. cada campo descrito en prosa existe en schema
2. cada enum descrito en prosa existe en schema
3. cada invariant fuerte tiene test asociado
4. ningún schema introduce semántica no documentada

Si prosa y schema divergen, gana el schema, pero la divergencia **MUST** corregirse inmediatamente.

---

## 10. Cobertura ejecutable mínima

La superficie técnica mínima de este proyecto incluye simultáneamente:

- documentación narrativa
- schemas ejecutables
- OpenAPI control plane
- fixtures
- contract tests
- AGENTS.md operacional

Ese conjunto, y no la prosa sola, define la superficie técnica implementable.
