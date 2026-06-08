# DONE_CRITERIA

## DoD global

La materialización completa se aprueba solo si se cumplen simultáneamente estas condiciones:

1. existen todos los artefactos mínimos exigidos por `codex/BOOTSTRAP_REPO.md` y por los seis documentos de slice;
2. `codegen --slice <slice>` fue ejecutado para cada slice con generated requerido. Para `00_bootstrap`, `codegen` debe producir `generated/contracts/runtime_config/runtime_config.generated.py` y `generated/contracts/codex_profiles/codex_profile.generated.py`;
3. `validate --slice <slice>` termina en verde sin mutar archivos;
4. cada implementation report obligatorio existe, valida contra su schema dedicado bajo `schemas/implementation-reports/` y declara `schema_id` constante correcto;
5. las scorecards existen, no se validan con `report-common.schema.json`, y validan contra `scorecard.report.schema.json` o `global-scorecard.schema.json`;
6. no hay drift entre contratos, OpenAPI, fixtures y generated;
7. no hay rutas protegidas modificadas por la implementación;
8. no existe generated fuera de `generated/`;
9. no existe reporte o scorecard editado manualmente; `scorecard` revalida las precondiciones actuales de sus reportes fuente y rechaza hashes recomputados sobre fuentes inválidas;
10. `ActionSuggestion -> MT5` permanece como frontera upstream única;
11. WhatsApp Business real permanece fuera de la baseline inicial;
12. Retrieval/RAG y Semantic Compilation preservan la potencia fijada en `codex/STACK_FREEZE.md`;
13. `smoke.report.json` solo es producido por `smoke --surface agent_product`;
14. `audit-log.report.json` solo es producido por `audit-log --slice 04_trading_mt5`;
15. `e2e.report.json` se produce únicamente por las suites declaradas en la tabla `Suite mapping E2E` de `codex/COMMAND_SURFACE.md`;
16. `scorecard --global` valida contra los 54 source artifacts tipados por schema en `global-scorecard.schema.json`; el orden de `source_reports`, `source_scorecards` y `auxiliary_artifacts` es canónico.

## DoD por slice

| Slice | Archivos mínimos existentes | Validaciones verdes | Reportes requeridos | Condición binaria de cierre |
|---|---|---|---|---|
| `00_bootstrap` | `pyproject.toml`, `tools/cli/__main__.py`, `tools/cli/main.py`, `runtime/config/runtime-config.local.json`, `apps/`, `libs/`, `tools/`, `tests/`, `generated/contracts/runtime_config/runtime_config.generated.py`, `generated/contracts/codex_profiles/codex_profile.generated.py`, `reports/00_bootstrap/`, `scorecards/` | `bootstrap`, `codegen --slice 00_bootstrap`, `validate --slice 00_bootstrap`, `scorecard --slice 00_bootstrap` | `reports/00_bootstrap/bootstrap.report.json`, `reports/00_bootstrap/codegen.report.json`, `reports/00_bootstrap/validation.report.json`, `scorecards/00_bootstrap.json` | `bootstrap`, `codegen --slice 00_bootstrap`, `validate --slice 00_bootstrap`, `scorecard --slice 00_bootstrap` |
| `01_core_gsp` | `libs/gsp_retrieval/`, `libs/gsp_compilation/`, `libs/gsp_memory/`, `generated/contracts/core_gsp/`, `generated/clients/gsp_control_plane/` | `codegen --slice 01_core_gsp`, `validate --slice 01_core_gsp`, `contract-test --slice 01_core_gsp`, `fixture-replay --slice 01_core_gsp`, `openapi-check --surface gsp`, `scorecard --slice 01_core_gsp` | `reports/01_core_gsp/codegen.report.json`, `reports/01_core_gsp/validation.report.json`, `reports/01_core_gsp/contract-test.report.json`, `reports/01_core_gsp/fixture-replay.report.json`, `reports/01_core_gsp/openapi-check.report.json`, `scorecards/01_core_gsp.json` | `codegen --slice 01_core_gsp`, `validate --slice 01_core_gsp`, `contract-test --slice 01_core_gsp`, `fixture-replay --slice 01_core_gsp`, `openapi-check --surface gsp`, `scorecard --slice 01_core_gsp` |
| `02_agent_product_surface` | `libs/agent_product/`, `generated/contracts/agent_shared/`, `generated/clients/agent_product/`, `tests/smoke/agent/` | `codegen --slice 02_agent_product_surface`, `validate --slice 02_agent_product_surface`, `contract-test --slice 02_agent_product_surface`, `fixture-replay --slice 02_agent_product_surface`, `openapi-check --surface agent_product`, `smoke --surface agent_product`, `scorecard --slice 02_agent_product_surface` | `reports/02_agent_product_surface/codegen.report.json`, `reports/02_agent_product_surface/validation.report.json`, `reports/02_agent_product_surface/contract-test.report.json`, `reports/02_agent_product_surface/fixture-replay.report.json`, `reports/02_agent_product_surface/openapi-check.report.json`, `reports/02_agent_product_surface/smoke.report.json`, `scorecards/02_agent_product_surface.json` | `codegen --slice 02_agent_product_surface`, `validate --slice 02_agent_product_surface`, `contract-test --slice 02_agent_product_surface`, `fixture-replay --slice 02_agent_product_surface`, `openapi-check --surface agent_product`, `smoke --surface agent_product`, `scorecard --slice 02_agent_product_surface` |
| `03_agent_pipeline` | `libs/agent_pipeline/`, `generated/clients/agent_pipeline/`, `tests/e2e/agent/` | `codegen --slice 03_agent_pipeline`, `validate --slice 03_agent_pipeline`, `contract-test --slice 03_agent_pipeline`, `fixture-replay --slice 03_agent_pipeline`, `openapi-check --surface agent_pipeline`, `e2e --suite agent`, `scorecard --slice 03_agent_pipeline` | `reports/03_agent_pipeline/codegen.report.json`, `reports/03_agent_pipeline/validation.report.json`, `reports/03_agent_pipeline/contract-test.report.json`, `reports/03_agent_pipeline/fixture-replay.report.json`, `reports/03_agent_pipeline/openapi-check.report.json`, `reports/03_agent_pipeline/e2e.report.json`, `scorecards/03_agent_pipeline.json` | `codegen --slice 03_agent_pipeline`, `validate --slice 03_agent_pipeline`, `contract-test --slice 03_agent_pipeline`, `fixture-replay --slice 03_agent_pipeline`, `openapi-check --surface agent_pipeline`, `e2e --suite agent`, `scorecard --slice 03_agent_pipeline` |
| `04_trading_mt5` | `libs/trading_mt5/bridge/`, `libs/trading_mt5/risk_guard/`, `libs/trading_mt5/execution_service/`, `libs/trading_mt5/audit_log/`, `generated/contracts/trading_mt5/`, `generated/clients/trading_mt5/`, `tests/e2e/trading_mt5/` | `codegen --slice 04_trading_mt5`, `validate --slice 04_trading_mt5`, `contract-test --slice 04_trading_mt5`, `fixture-replay --slice 04_trading_mt5`, `openapi-check --surface trading_mt5`, `e2e --suite trading_mt5`, `audit-log --slice 04_trading_mt5`, `scorecard --slice 04_trading_mt5` | `reports/04_trading_mt5/codegen.report.json`, `reports/04_trading_mt5/validation.report.json`, `reports/04_trading_mt5/contract-test.report.json`, `reports/04_trading_mt5/fixture-replay.report.json`, `reports/04_trading_mt5/openapi-check.report.json`, `reports/04_trading_mt5/e2e.report.json`, `reports/04_trading_mt5/audit-log.report.json`, `scorecards/04_trading_mt5.json` | `codegen --slice 04_trading_mt5`, `validate --slice 04_trading_mt5`, `contract-test --slice 04_trading_mt5`, `fixture-replay --slice 04_trading_mt5`, `openapi-check --surface trading_mt5`, `e2e --suite trading_mt5`, `audit-log --slice 04_trading_mt5`, `scorecard --slice 04_trading_mt5` |
| `05_conformance_and_hardening` | `tests/e2e/platform/`, `tests/safety/`, `tests/chaos/`, `tests/performance/`, `scorecards/global.json` | `codegen --slice 05_conformance_and_hardening`, `validate --slice 05_conformance_and_hardening`, `openapi-check --surface platform`, `e2e --suite platform`, `hardening --suite all`, `performance --suite all`, `scorecard --slice 05_conformance_and_hardening`, `scorecard --global` | `reports/05_conformance_and_hardening/codegen.report.json`, `reports/05_conformance_and_hardening/validation.report.json`, `reports/05_conformance_and_hardening/openapi-check.report.json`, `reports/05_conformance_and_hardening/e2e.report.json`, `reports/05_conformance_and_hardening/hardening.report.json`, `reports/05_conformance_and_hardening/performance.report.json`, `scorecards/05_conformance_and_hardening.json`, `scorecards/global.json` | `codegen --slice 05_conformance_and_hardening`, `validate --slice 05_conformance_and_hardening`, `openapi-check --surface platform`, `e2e --suite platform`, `hardening --suite all`, `performance --suite all`, `scorecard --slice 05_conformance_and_hardening`, `scorecard --global` |

## Reglas de cierre de reportes

## Reglas anti-falso-verde `00_bootstrap`

- `python -m tools.cli` debe ejecutar mediante `tools/cli/__main__.py`.
- `bootstrap --profile read_only` debe fallar antes de escribir reporte `pass`.
- `validate --slice 00_bootstrap` debe fallar ante RuntimeConfig inválido, registry mutado, perfil Codex inválido o fixture inválido que valide indebidamente.
- `scorecard --slice 00_bootstrap` debe fallar si cualquier reporte fuente no valida contra su schema dedicado o si el replay semántico de sus precondiciones actuales falla.
- Un reporte `pass` inválido por `schema_id`, `checks`, `inputs`, `source_hashes`, `outputs` o `gaps` bloquea el slice.
- `source_hashes` debe tener una clave por cada `input`, ningún source extra, valores SHA-256 lowercase de 64 hexadecimales y coincidencia exacta con el contenido físico actual; esta coincidencia no reemplaza la validación semántica vigente de RuntimeConfig, registries, perfiles, fixtures y generated freshness.
- `schemas/schema-registry.json` y `codex/config-registry.json` son registries cerrados: omisiones, duplicados, rutas mutadas, rutas no root-relative o contratos desconocidos bloquean `validate --slice 00_bootstrap`.
- `schemas/schema-registry.json` y `codex/config-registry.json` usan `instance_schema` como campo explícito de schema de instancia; no usan `$schema` local no-URI.
- `core/gsp/schemas/schema-registry.json` declara `resolution_base=core/gsp` y valida contra `core/gsp/schemas/schema-registry.schema.json`.
- `contract-test --slice 00_bootstrap` valida fixtures de `fixtures/implementation-reports/`; los válidos deben pasar y los inválidos deben fallar.


- Cualquier `gaps` no vacío en un reporte o scorecard bloquea el cierre del slice.
- Cualquier `warnings` no vacío exige justificación en `pass_fail_reason`; una advertencia no puede ocultar drift, fixture faltante, ruta prohibida o degradación de potencia.
- Un reporte con `schema_id` distinto del schema específico que lo valida falla.
- `validate` falla si Gmail stub aparece en `environment=local`.
- `scorecards/global.json` consume exactamente los 54 source artifacts tipados y enumerados en `codex/CONFORMANCE_HARNESS.md`.
