---
title: "21 — Perfil estructural de consumo"
scope: superficies primarias, partición del árbol, mutabilidad coordinada
---

# 21 — Perfil estructural de consumo

## 0. Tesis

El árbol documental debe exponer con nitidez qué superficies son primarias, cuáles son derivadas y qué invariantes deben conservarse cuando una frontera cambia.

## 1. Superficies primarias

La raíz del núcleo GSP se apoya en cuatro familias primarias:

- `spec/` para semántica normativa;
- `core/gsp/schemas/` para contratos ejecutables;
- `core/gsp/openapi/` para superficies HTTP/JSON;
- `core/gsp/fixtures/` para evidencia sintética y packs de validación.

## 2. Partición estructural

### Contratos
- `04-CONTRACTS.md`
- `13-MEMORY-CONTRACTS.md`
- `core/gsp/schemas/`

### Operadores y consistencia
- `17-DETERMINISTIC-OPERATORS.md`
- `18-TRANSACTION-AND-CONCURRENCY.md`

### Evaluación y seguridad
- `05-EVALUATION.md`
- `06-SECURITY.md`
- `14-MEMORY-EVALUATION.md`
- `19-CONFORMANCE-SUITE.md`
- `20-GOVERNANCE-AND-OPERATIONS.md`

### Tooling y superficies públicas
- `16-EXECUTABLE-CONTRACTS.md`
- `22-MCP-AND-TOOLING.md`
- `23-REFERENCE-REPOSITORY.md`
- `core/gsp/openapi/gsp-control-plane.openapi.yaml`

## 3. Mutabilidad coordinada

Una frontera cambia de forma consistente solo cuando permanecen alineados:

- prosa normativa;
- schema ejecutable;
- fixtures asociados;
- superficie pública si existe;
- operadores o reglas que consumen ese contrato.

## 4. Invariantes locales

- todo contrato publicado tiene schema;
- toda frontera pública tiene path y `components.schemas` alineados;
- toda entidad con side effects conserva trazabilidad explícita;
- no aparecen campos huérfanos fuera de schema;
- no se pierde cobertura negativa cuando la frontera publica errores tipados.

## 5. Trazabilidad mínima

La trazabilidad mínima del núcleo incluye:

- fixture o evidencia sintética asociada;
- contrato o schema fuente;
- path OpenAPI si aplica;
- operadores deterministas relevantes;
- eventos o logs estructurados cuando exista mutación.
