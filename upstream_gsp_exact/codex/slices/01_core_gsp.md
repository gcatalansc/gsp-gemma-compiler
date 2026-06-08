# SLICE_01_CORE_GSP

## Objetivo

Materializar el núcleo reusable GSP sin tocar las rutas protegidas declaradas y preservando la potencia de Retrieval/RAG y Semantic Compilation.

## Entradas

- `core/gsp/AGENTS.md`
- `codex/STACK_FREEZE.md`
- `codex/CODEGEN_MATRIX.md`
- `codex/GENERATED_BOUNDARIES.md`
- `core/gsp/spec/04-CONTRACTS.md`
- `core/gsp/spec/16-EXECUTABLE-CONTRACTS.md`
- `core/gsp/spec/17-DETERMINISTIC-OPERATORS.md`
- `core/gsp/spec/18-TRANSACTION-AND-CONCURRENCY.md`
- `core/gsp/spec/19-CONFORMANCE-SUITE.md`
- `core/gsp/openapi/gsp-control-plane.openapi.yaml`
- `core/gsp/schemas/`
- `core/gsp/ontology/`
- `core/gsp/fixtures/`

## Rutas exactas a crear o actualizar en el repositorio implementado

- `libs/contract_models/core_gsp/`
- `libs/gsp_retrieval/`
- `libs/gsp_compilation/`
- `libs/gsp_memory/`
- `libs/gsp_context/`
- `libs/gsp_task_projection/`
- `libs/gsp_runtime/`
- `apps/control_plane/`
- `tests/contracts/core_gsp/`
- `tests/fixture_replay/core_gsp/`
- `tests/smoke/core_gsp/`
- `generated/contracts/core_gsp/`
- `generated/clients/gsp_control_plane/`
- `reports/01_core_gsp/`
- `scorecards/01_core_gsp.json`

## Contratos involucrados

- `core/gsp/schemas/*.schema.json`
- `core/gsp/openapi/gsp-control-plane.openapi.yaml`
- `core/gsp/ontology/**`
- `core/gsp/spec/19-CONFORMANCE-SUITE.md`
- `schemas/implementation-reports/*.schema.json`

## Fixtures

| Include | Expected count | Exclude |
|---|---:|---|
| `core/gsp/fixtures/contracts/*.yaml` | 140 | none |
| `core/gsp/fixtures/golden/*.yaml` | 5 | none |
| `core/gsp/fixtures/chaos/*.yaml` | 6 | none |
| `core/gsp/fixtures/metamorphic/*.yaml` | 6 | none |
| `core/gsp/fixtures/runtime/*.yaml` | 6 | none |
| `core/gsp/fixtures/safety/*.yaml` | 6 | none |
| `core/gsp/fixtures/performance/*.yaml` | 3 | none |
| `core/gsp/fixtures/memory/*.yaml` | 4 | none |

## Comandos exactos

1. `python -m tools.cli codegen --slice 01_core_gsp`
2. `python -m tools.cli validate --slice 01_core_gsp --config runtime/config/runtime-config.local.json`
3. `python -m tools.cli contract-test --slice 01_core_gsp`
4. `python -m tools.cli fixture-replay --slice 01_core_gsp`
5. `python -m tools.cli openapi-check --surface gsp`
6. `python -m tools.cli scorecard --slice 01_core_gsp`

## Reportes obligatorios

- `reports/01_core_gsp/codegen.report.json`
- `reports/01_core_gsp/validation.report.json`
- `reports/01_core_gsp/contract-test.report.json`
- `reports/01_core_gsp/fixture-replay.report.json`
- `reports/01_core_gsp/openapi-check.report.json`
- `scorecards/01_core_gsp.json`

## Zonas prohibidas

- `core/gsp/schemas/`
- `core/gsp/ontology/`
- `core/gsp/openapi/`
- `core/gsp/fixtures/`
- `spec/RETRIEVAL_RAG.md`
- `spec/SEMANTIC_COMPILATION.md`

## Criterios pass/fail

- falla si el set de fixtures no coincide con los conteos exactos;
- falla si `codegen` no emite modelos y clientes declarados;
- falla si `validate` muta archivos;
- falla si Retrieval/RAG queda sin lexical, dense, fusion, reranker o evidence packer;
- falla si Semantic Compilation queda sin JSON IR, RDF, SHACL, OWL/rules, provenance o contradiction scan;
- falla si `core/gsp/openapi/gsp-control-plane.openapi.yaml` no alinea con `core/gsp/schemas/*.schema.json`.

## DoD binario

El slice cierra cuando core GSP materializa contratos, retrieval, compilation, memory, context, runtime y reports sin drift con schemas, ontology, OpenAPI ni fixtures protegidos.
