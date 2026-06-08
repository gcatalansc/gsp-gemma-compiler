# CODEX_HANDOFF

## Propósito

Materializar el repositorio de implementación con margen mínimo de inferencia y sin reabrir el canon protegido.

## Secuencia obligatoria

1. ejecutar `00_bootstrap`;
2. ejecutar `01_core_gsp`;
3. ejecutar `02_agent_product_surface`;
4. ejecutar `03_agent_pipeline`;
5. ejecutar `04_trading_mt5`;
6. ejecutar `05_conformance_and_hardening`.

No se abre un slice si el anterior no produjo sus reportes obligatorios y su scorecard en estado `pass`.

## Inputs obligatorios por arranque

- `spec/CONTRACT_CANON.md`
- `schemas/schema-registry.json`
- `codex/config-registry.json`
- `spec/RETRIEVAL_RAG.md`
- `spec/SEMANTIC_COMPILATION.md`
- `codex/BOOTSTRAP_REPO.md`
- `codex/STACK_FREEZE.md`
- `codex/CODEGEN_MATRIX.md`
- `codex/GENERATED_BOUNDARIES.md`
- `codex/COMMAND_SURFACE.md`
- `codex/CONFORMANCE_HARNESS.md`
- `codex/DONE_CRITERIA.md`
- documento del slice activo

## Gates por slice

| Slice | Artefactos esperados | Gate de cierre |
|---|---|---|
| `00_bootstrap` | `apps/`, `libs/`, `tests/`, `tools/`, `generated/`, `reports/`, `scorecards/`, `runtime/config/runtime-config.local.json`, CLI canónica | `bootstrap`, `codegen --slice 00_bootstrap`, `validate --slice 00_bootstrap`, `scorecard --slice 00_bootstrap` |
| `01_core_gsp` | modelos generados core, rutas core, validadores y replay core | `codegen --slice 01_core_gsp`, `validate --slice 01_core_gsp`, `contract-test --slice 01_core_gsp`, `fixture-replay --slice 01_core_gsp`, `openapi-check --surface gsp`, `scorecard --slice 01_core_gsp` |
| `02_agent_product_surface` | product surface agente, Gmail, filesystem, voz, visión tipados | `codegen --slice 02_agent_product_surface`, `validate --slice 02_agent_product_surface`, `contract-test --slice 02_agent_product_surface`, `fixture-replay --slice 02_agent_product_surface`, `openapi-check --surface agent_product`, `smoke --surface agent_product`, `scorecard --slice 02_agent_product_surface` |
| `03_agent_pipeline` | pipeline agent, verificador, replay de gold cases y reports de pipeline | `codegen --slice 03_agent_pipeline`, `validate --slice 03_agent_pipeline`, `contract-test --slice 03_agent_pipeline`, `fixture-replay --slice 03_agent_pipeline`, `openapi-check --surface agent_pipeline`, `e2e --suite agent`, `scorecard --slice 03_agent_pipeline` |
| `04_trading_mt5` | bridge local, risk guard, execution service, audit log y replay MT5 | `codegen --slice 04_trading_mt5`, `validate --slice 04_trading_mt5`, `contract-test --slice 04_trading_mt5`, `fixture-replay --slice 04_trading_mt5`, `openapi-check --surface trading_mt5`, `e2e --suite trading_mt5`, `audit-log --slice 04_trading_mt5`, `scorecard --slice 04_trading_mt5` |
| `05_conformance_and_hardening` | suites integradas, chaos, safety, performance y scorecard global | `codegen --slice 05_conformance_and_hardening`, `validate --slice 05_conformance_and_hardening`, `openapi-check --surface platform`, `e2e --suite platform`, `hardening --suite all`, `performance --suite all`, `scorecard --slice 05_conformance_and_hardening`, `scorecard --global` |

## Regla de mutación

- una sola superficie de escritura activa por slice;
- generated solo por `codegen`;
- `validate --slice <slice>`, `contract-test --slice <slice>`, `fixture-replay --slice <slice>`, `openapi-check --surface <surface>`, `smoke --surface agent_product`, `audit-log --slice 04_trading_mt5`, `e2e --suite <suite>`, `hardening --suite all`, `performance --suite all`, `scorecard --slice <slice>` y `scorecard --global` son read-only;
- handwritten solo en rutas no generadas;
- reportes y scorecards siempre fuera de rutas canónicas protegidas.

## Criterio de entrega

La materialización queda aprobada solo cuando `codex/DONE_CRITERIA.md` se satisface globalmente, sin tocar rutas protegidas y sin degradar los stacks Retrieval/RAG, Semantic Compilation o MT5.
