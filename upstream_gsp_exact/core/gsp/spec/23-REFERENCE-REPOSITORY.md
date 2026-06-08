
---
title: "23 — Topología estructural de referencia"
scope: topología objetivo de implementación, particiones semánticas, superficies de validación, auxiliares declarativos
---

# 23 — Topología estructural de referencia

## 0. Clasificación

Este documento describe la **topología objetivo de implementación** del sistema.
No describe el árbol físico real del ZIP entregado.

- árbol físico real del paquete: `MANIFEST.md` y manifests verticales
- topología objetivo de implementación: este documento
- topología conceptual / de referencia: `spec/ARCHITECTURE.md` y `spec/SCALABILITY_TOPOLOGY.md`

## 1. Tesis

La topología objetivo debe reflejar las particiones semánticas del sistema y separar con claridad canon, superficies públicas, validación y auxiliares declarativos.

## 2. Layout raíz objetivo de implementación

```text
/
├─ AGENTS.md
├─ spec/
├─ core/gsp/schemas/
├─ core/gsp/ontology/
├─ core/gsp/openapi/
├─ core/gsp/fixtures/
├─ apps/
├─ libs/
├─ tests/
├─ tools/
└─ codex/
```

## 3. Particiones semánticas

### `spec/`
Arquitectura, límites, operadores y contratos narrativos.

### `core/gsp/schemas/`
Fuente ejecutable para interfaces y salidas estructuradas.

### `core/gsp/ontology/`
Snapshots ontológicos resolubles, shapes SHACL, reglas declarativas y perfil RDF persistente.

### `core/gsp/openapi/`
Superficie control-plane y contratos HTTP/JSON.

### `core/gsp/fixtures/`
Evidencia sintética y packs de validación.

### `apps/` y `libs/`
Partición entre procesos expuestos y lógica reusable.

### `tests/`
Verificación estructural, funcional, metamórfica, de seguridad y de rendimiento.

### `tools/`
Auxiliares de codegen, lint, comparación y scorecards.

### `codex/`
Auxiliares declarativos alineados con el canon, sin introducir semántica nueva.

## 4. Grafo de dependencia

```text
schemas -> contracts consumidos por libs/apps/tests
fixtures -> tests y scorecards
spec -> semántica normativa del árbol
openapi -> publicación HTTP/JSON
```

## 5. Boundary mapping objetivo

### `libs/retrieval`
- query normalization
- routing
- sparse/dense adapters
- fusion
- reranking
- evidence packing

### `libs/compilation`
- mention spotting
- typing
- role assembly
- canonical compiler
- validation
- patch logging

### `libs/memory`
- note model
- proposal validator
- commit resolver
- supersession / retraction
- semantic index adapters

### `libs/context`
- token budgeting
- dedup
- compaction
- injection tracing
- context plan assembly

### `libs/task_projection`
- profile selection
- abstention
- citation rules
- output contract assembly

### `libs/runtime`
- session state
- checkpoints
- restore
- tool state
- open loops
- recovery

## 6. Superficies de validación objetivo

- `tests/contracts/` para schema y OpenAPI alignment
- `tests/golden/` para secuencias E2E deterministas
- `tests/metamorphic/` para equivalencias bajo perturbación
- `tests/safety/` para ACL, injection, contamination y poisoning
- `tests/chaos/` para retries, lag, stale restores y duplicate proposals
- `tests/memory/`, `tests/runtime/` y `tests/performance/` para capas específicas

## 7. Auxiliares declarativos

`codex/` publica matrices textuales, perfiles declarativos y guías de consistencia local. Su rol es auxiliar la navegación y la alineación del árbol, nunca redefinir contratos ni vocabularios.
