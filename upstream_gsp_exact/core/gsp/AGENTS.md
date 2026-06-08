# GSP_AGENTS

## Orden exacto de lectura local

1. `AGENTS.md`
2. `codex/IMPLEMENTATION_SEQUENCE.md`
3. `codex/STACK_FREEZE.md`
4. `codex/CODEGEN_MATRIX.md`
5. `codex/GENERATED_BOUNDARIES.md`
6. `codex/COMMAND_SURFACE.md`
7. `codex/slices/01_core_gsp.md`
8. `core/gsp/spec/04-CONTRACTS.md`
9. `core/gsp/spec/16-EXECUTABLE-CONTRACTS.md`
10. `core/gsp/spec/17-DETERMINISTIC-OPERATORS.md`
11. `core/gsp/spec/18-TRANSACTION-AND-CONCURRENCY.md`
12. `core/gsp/spec/19-CONFORMANCE-SUITE.md`
13. `core/gsp/spec/23-REFERENCE-REPOSITORY.md`
14. `core/gsp/openapi/gsp-control-plane.openapi.yaml`
15. `core/gsp/schemas/`
16. `core/gsp/ontology/`
17. `core/gsp/fixtures/`

## Alcance de escritura del slice core

- `apps/control_plane/`
- `libs/contract_models/core_gsp/`
- `libs/gsp_retrieval/`
- `libs/gsp_compilation/`
- `libs/gsp_memory/`
- `libs/gsp_context/`
- `libs/gsp_task_projection/`
- `libs/gsp_runtime/`
- `tests/contracts/core_gsp/`
- `tests/fixture_replay/core_gsp/`
- `tests/smoke/core_gsp/`
- `tools/`
- `generated/contracts/core_gsp/`
- `generated/clients/gsp_control_plane/`
- `reports/01_core_gsp/`
- `scorecards/01_core_gsp.json`

## Rutas prohibidas

- `core/gsp/schemas/`
- `core/gsp/ontology/`
- `core/gsp/openapi/`
- `core/gsp/fixtures/`
- `spec/RETRIEVAL_RAG.md`
- `spec/SEMANTIC_COMPILATION.md`

## Artefactos esperados

- modelos y validadores derivados de contracts core;
- implementación handwritten de operadores retrieval, compilation, memory, context, task projection y runtime;
- rutas core del control plane;
- replay contractual y smoke core.

## Validaciones obligatorias

- `codegen --slice 01_core_gsp`
- `validate --slice 01_core_gsp`
- `contract-test --slice 01_core_gsp`
- `fixture-replay --slice 01_core_gsp`
- `openapi-check --surface gsp`
- `scorecard --slice 01_core_gsp`

## Done local

- 100% de fixtures contractuales core válidos e inválidos producen resultado esperado;
- `gsp-control-plane` alinea request/response/error con schemas publicados;
- no existe artefacto generated fuera de `generated/` ni archivo generated editado a mano;
- reportes del slice validan contra `schemas/implementation-reports/`;
- Retrieval/RAG conserva lexical + dense + fusion + rerank + packer;
- Semantic Compilation conserva JSON IR + RDF + SHACL + OWL/rules + provenance + contradiction scan.
