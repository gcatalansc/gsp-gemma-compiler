# AGENTS

## Lectura obligatoria y orden exacto

1. `AGENTS.md`
2. `README.md`
3. `spec/CONTRACT_CANON.md`
4. `schemas/schema-registry.json`
5. `codex/config-registry.json`
6. `spec/RETRIEVAL_RAG.md`
7. `spec/SEMANTIC_COMPILATION.md`
8. `openapi/plataforma-control-plane.openapi.yaml`
9. `verticals/agent/openapi/agent-product-surface.openapi.yaml`
10. `verticals/agent/openapi/agent-pipeline-control-plane.openapi.yaml`
11. `verticals/agent/shared/schemas/`
12. `verticals/trading_mt5/openapi/mt5-control-plane.openapi.yaml`
13. `verticals/trading_mt5/schemas/`
14. `codex/IMPLEMENTATION_SEQUENCE.md`
15. `codex/BOOTSTRAP_REPO.md`
16. `codex/STACK_FREEZE.md`
17. `codex/CODEGEN_MATRIX.md`
18. `codex/GENERATED_BOUNDARIES.md`
19. `codex/COMMAND_SURFACE.md`
20. `codex/CONFORMANCE_HARNESS.md`
21. `codex/DONE_CRITERIA.md`
22. `codex/slices/<slice>.md`
23. `core/gsp/AGENTS.md`, `verticals/agent/AGENTS.md` o `verticals/trading_mt5/AGENTS.md` según slice

## Alcance de escritura permitido

Durante la materialización se escribe solo en el repositorio implementado y solo dentro del slice activo:

- `apps/`
- `libs/`
- `tests/`
- `tools/`
- `generated/`
- `reports/`
- `scorecards/`
- `runtime/config/runtime-config.local.json`
- `runtime/state/`
- `runtime/artifacts/`
- `runtime/checkpoints/`

Los documentos, schemas, OpenAPI y fixtures de este paquete son fuente de verdad de lectura para Codex.

## Rutas prohibidas

No tocar ni reespecificar durante implementación:

- `spec/RETRIEVAL_RAG.md`
- `spec/SEMANTIC_COMPILATION.md`
- `spec/CONTRACT_CANON.md`
- `schemas/`
- `openapi/`
- `codex/`
- `core/gsp/spec/`
- `core/gsp/schemas/`
- `core/gsp/ontology/`
- `core/gsp/openapi/`
- `core/gsp/fixtures/`
- `verticals/agent/openapi/`
- `verticals/agent/shared/schemas/`
- `verticals/agent/pipeline/fixtures/`
- `verticals/trading_mt5/openapi/`
- `verticals/trading_mt5/schemas/`
- `verticals/trading_mt5/fixtures/`
- `fixtures/runtime-config/`
- `README.md`
- `MASTER_CANONICO.md`
- `MANIFEST.md`
- manifests verticales

## Artefactos esperados por slice

| Slice | Artefactos esperados | Validaciones mínimas |
|---|---|---|
| `00_bootstrap` | árbol físico inicial, CLI canónica, RuntimeConfig local, perfiles validados | `bootstrap`, `codegen --slice 00_bootstrap`, `validate --slice 00_bootstrap`, `scorecard --slice 00_bootstrap` |
| `01_core_gsp` | modelos generated core, validadores, rutas core, replay contractual core | `codegen --slice 01_core_gsp`, `validate --slice 01_core_gsp`, `contract-test --slice 01_core_gsp`, `fixture-replay --slice 01_core_gsp`, `openapi-check --surface gsp`, `scorecard --slice 01_core_gsp` |
| `02_agent_product_surface` | surface producto agente, Gmail, workspaces, voz, visión | `codegen --slice 02_agent_product_surface`, `validate --slice 02_agent_product_surface`, `contract-test --slice 02_agent_product_surface`, `fixture-replay --slice 02_agent_product_surface`, `openapi-check --surface agent_product`, `smoke --surface agent_product`, `scorecard --slice 02_agent_product_surface` |
| `03_agent_pipeline` | pipeline agent, replay de gold cases, verificación y reports | `codegen --slice 03_agent_pipeline`, `validate --slice 03_agent_pipeline`, `contract-test --slice 03_agent_pipeline`, `fixture-replay --slice 03_agent_pipeline`, `openapi-check --surface agent_pipeline`, `e2e --suite agent`, `scorecard --slice 03_agent_pipeline` |
| `04_trading_mt5` | bridge local, guard de riesgo, ejecución tipada, audit log, replay MT5 simulation | `codegen --slice 04_trading_mt5`, `validate --slice 04_trading_mt5`, `contract-test --slice 04_trading_mt5`, `fixture-replay --slice 04_trading_mt5`, `openapi-check --surface trading_mt5`, `e2e --suite trading_mt5`, `audit-log --slice 04_trading_mt5`, `scorecard --slice 04_trading_mt5` |
| `05_conformance_and_hardening` | suites integradas, safety, chaos, performance, scorecard global | `codegen --slice 05_conformance_and_hardening`, `validate --slice 05_conformance_and_hardening`, `openapi-check --surface platform`, `e2e --suite platform`, `hardening --suite all`, `performance --suite all`, `scorecard --slice 05_conformance_and_hardening`, `scorecard --global` |

## Definición operativa de done

Un slice está cerrado solo si:

- existen los artefactos mínimos exigidos por su documento de slice;
- las validaciones obligatorias del slice terminan en verde;
- se generan los reportes y scorecards exigidos;
- todos los reportes validan contra `schemas/implementation-reports/`;
- no hubo escritura fuera del alcance del slice;
- no existe drift con contratos, fixtures, OpenAPI ni canon protegido.

## Qué no tocar

- no convertir documentación en implementación dentro de este paquete;
- no crear superficies nuevas fuera de las ya publicadas;
- no introducir defaults rivales al stack congelado;
- no saltarse `ActionSuggestion -> MT5`;
- no activar WhatsApp real en la baseline inicial;
- no degradar retrieval, semantic compilation ni la separación entre árbol físico, topología objetivo y topología conceptual.
