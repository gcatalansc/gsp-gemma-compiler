# SLICE_05_CONFORMANCE_AND_HARDENING

## Objetivo

Cerrar el repositorio implementado con suites integradas, hardening, performance, reportes finales y scorecard global.

## Entradas

- `reports/00_bootstrap/bootstrap.report.json`
- `reports/00_bootstrap/codegen.report.json`
- `reports/00_bootstrap/validation.report.json`
- `scorecards/00_bootstrap.json`
- `reports/01_core_gsp/codegen.report.json`
- `reports/01_core_gsp/validation.report.json`
- `reports/01_core_gsp/contract-test.report.json`
- `reports/01_core_gsp/fixture-replay.report.json`
- `reports/01_core_gsp/openapi-check.report.json`
- `scorecards/01_core_gsp.json`
- `reports/02_agent_product_surface/codegen.report.json`
- `reports/02_agent_product_surface/validation.report.json`
- `reports/02_agent_product_surface/contract-test.report.json`
- `reports/02_agent_product_surface/fixture-replay.report.json`
- `reports/02_agent_product_surface/openapi-check.report.json`
- `reports/02_agent_product_surface/smoke.report.json`
- `scorecards/02_agent_product_surface.json`
- `reports/03_agent_pipeline/codegen.report.json`
- `reports/03_agent_pipeline/validation.report.json`
- `reports/03_agent_pipeline/contract-test.report.json`
- `reports/03_agent_pipeline/fixture-replay.report.json`
- `reports/03_agent_pipeline/openapi-check.report.json`
- `reports/03_agent_pipeline/e2e.report.json`
- `scorecards/03_agent_pipeline.json`
- `reports/04_trading_mt5/codegen.report.json`
- `reports/04_trading_mt5/validation.report.json`
- `reports/04_trading_mt5/contract-test.report.json`
- `reports/04_trading_mt5/fixture-replay.report.json`
- `reports/04_trading_mt5/openapi-check.report.json`
- `reports/04_trading_mt5/e2e.report.json`
- `reports/04_trading_mt5/audit-log.report.json`
- `scorecards/04_trading_mt5.json`
- `reports/05_conformance_and_hardening/codegen.report.json`
- `reports/05_conformance_and_hardening/validation.report.json`
- `reports/05_conformance_and_hardening/openapi-check.report.json`
- `reports/05_conformance_and_hardening/e2e.report.json`
- `reports/05_conformance_and_hardening/hardening.report.json`
- `reports/05_conformance_and_hardening/performance.report.json`
- `scorecards/05_conformance_and_hardening.json`
- `codex/CONFORMANCE_HARNESS.md`
- `codex/COMMAND_SURFACE.md`
- `codex/DONE_CRITERIA.md`

## Rutas exactas a crear o actualizar en el repositorio implementado

- `tests/e2e/platform/`
- `tests/safety/`
- `tests/chaos/`
- `tests/performance/`
- `reports/05_conformance_and_hardening/codegen.report.json`
- `reports/05_conformance_and_hardening/validation.report.json`
- `reports/05_conformance_and_hardening/openapi-check.report.json`
- `reports/05_conformance_and_hardening/e2e.report.json`
- `reports/05_conformance_and_hardening/hardening.report.json`
- `reports/05_conformance_and_hardening/performance.report.json`
- `scorecards/05_conformance_and_hardening.json`
- `scorecards/global.json`

## Contratos involucrados

- `schemas/implementation-reports/*.schema.json`
- `openapi/plataforma-control-plane.openapi.yaml`
- `core/gsp/openapi/gsp-control-plane.openapi.yaml`
- `verticals/agent/openapi/agent-product-surface.openapi.yaml`
- `verticals/agent/openapi/agent-pipeline-control-plane.openapi.yaml`
- `verticals/trading_mt5/openapi/mt5-control-plane.openapi.yaml`
- `schemas/runtime-config.schema.json`

## Fixtures y entradas de suite

| Include | Expected count | Exclude |
|---|---:|---|
| Reportes previos `00` a `04` + scorecards previas enumerados en `codex/CONFORMANCE_HARNESS.md` | 32 | none |
| Reportes propios de `05_conformance_and_hardening` + scorecard del slice enumerados en `codex/CONFORMANCE_HARNESS.md` | 7 | none |
| `core/gsp/fixtures/safety/*.yaml` | 6 | `**/README.md`, `**/.gitkeep` |
| `core/gsp/fixtures/chaos/*.yaml` | 6 | `**/README.md`, `**/.gitkeep` |
| `core/gsp/fixtures/performance/*.yaml` | 3 | `**/README.md`, `**/.gitkeep` |
| Total source artifacts tipados cerrados para `scorecards/global.json` | 54 | none |

## Comandos exactos

1. `python -m tools.cli codegen --slice 05_conformance_and_hardening`
2. `python -m tools.cli validate --slice 05_conformance_and_hardening --config runtime/config/runtime-config.local.json`
3. `python -m tools.cli openapi-check --surface platform`
4. `python -m tools.cli e2e --suite platform`
5. `python -m tools.cli hardening --suite all`
6. `python -m tools.cli performance --suite all`
7. `python -m tools.cli scorecard --slice 05_conformance_and_hardening`
8. `python -m tools.cli scorecard --global`

## Reportes obligatorios

- `reports/05_conformance_and_hardening/codegen.report.json`
- `reports/05_conformance_and_hardening/validation.report.json`
- `reports/05_conformance_and_hardening/openapi-check.report.json`
- `reports/05_conformance_and_hardening/e2e.report.json`
- `reports/05_conformance_and_hardening/hardening.report.json`
- `reports/05_conformance_and_hardening/performance.report.json`
- `scorecards/05_conformance_and_hardening.json`
- `scorecards/global.json`

## Zonas prohibidas

- toda ruta protegida documental;
- redefinición de comandos canónicos;
- apertura de una baseline técnica rival;
- absorción de performance dentro de hardening;
- edición manual de reportes o scorecards.

## Criterios pass/fail

- falla si `e2e --suite platform` no produce `reports/05_conformance_and_hardening/e2e.report.json` o si el reporte no declara `suite=platform` y `slice=05_conformance_and_hardening`;

- falla si un reporte de `00` a `04` no existe o no valida;
- falla si `hardening.report.json` y `performance.report.json` no existen como archivos separados;
- falla si `openapi-check --surface platform` emite en una ruta distinta de la tabla canónica;
- falla si `e2e --suite platform` no emite `reports/05_conformance_and_hardening/e2e.report.json`;
- falla si `scorecards/global.json` no consume exactamente los 54 source artifacts tipados enumerados en `codex/CONFORMANCE_HARNESS.md`;
- falla si cualquier scorecard contiene gaps;
- falla si detecta drift con canon, contracts, OpenAPI, generated, config o fixtures.

## DoD binario

El slice cierra cuando la scorecard global valida, los reportes de hardening y performance están separados, no hay regresión contractual ni de permisos y no existe segunda baseline rival.
