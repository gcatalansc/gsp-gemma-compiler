# COMMAND_SURFACE

## Superficie canónica

La superficie canónica del repositorio implementado se expone vía:

```text
python -m tools.cli <command>
```

No existe una segunda superficie de comandos con semántica distinta. Los comandos mutantes y los comandos read-only están separados. Cada reporte obligatorio de un slice tiene un productor canónico único.

## Comandos canónicos

| Comando | Tipo | Inputs obligatorios | Outputs obligatorios | Condición de éxito |
|---|---|---|---|---|
| `bootstrap` | mutante | `--profile <codex_profile_id>`, `--config <path>` | `reports/00_bootstrap/bootstrap.report.json` | árbol base creado, config válida, perfiles válidos, exit code `0` |
| `codegen` | mutante | `--slice <slice>` | `reports/<slice>/codegen.report.json` | artefactos derivados regenerados solo en rutas declaradas, source hashes trazados, exit code `0` |
| `validate` | read-only | `--slice <slice>` o `--all`, `--config <path>` | `reports/<slice>/validation.report.json` | schemas, config, perfiles, refs y generated freshness verificados sin mutar, exit code `0` |
| `contract-test` | read-only | `--slice <slice>` | `reports/<slice>/contract-test.report.json` | fixtures válidos e inválidos del slice producen resultado esperado, exit code `0` |
| `fixture-replay` | read-only | `--slice <slice>` | `reports/<slice>/fixture-replay.report.json` | replay determinista del set exacto de fixtures del slice, exit code `0` |
| `smoke` | read-only | `--surface agent_product` | `reports/02_agent_product_surface/smoke.report.json` | smoke tests de surface producto agente verdes, exit code `0` |
| `audit-log` | read-only | `--slice 04_trading_mt5` | `reports/04_trading_mt5/audit-log.report.json` | eventos audit log MT5 validan contra contrato y fixtures, exit code `0` |
| `openapi-check` | read-only | `--surface <surface>` | ruta definida por la tabla surface mapping | OpenAPI alinea con schemas y refs, exit code `0` |
| `scorecard` | read-only | `--slice <slice>` o `--global` | `scorecards/<slice>.json` o `scorecards/global.json` | scorecard valida contra schema, verifica hashes físicos, revalida precondiciones actuales de reportes fuente y no contiene gaps abiertos, exit code `0` |
| `e2e` | read-only | `--suite <suite>` | ruta definida por la tabla suite mapping | secuencia E2E objetivo verde, exit code `0` |
| `hardening` | read-only | `--suite safety|chaos|all` | `reports/05_conformance_and_hardening/hardening.report.json` | suites safety/chaos verdes, exit code `0` |
| `performance` | read-only | `--suite all` | `reports/05_conformance_and_hardening/performance.report.json` | budgets y regresiones de performance verificados, exit code `0` |

## Reglas de mutación

## Semántica obligatoria de perfiles Codex

Todo comando resuelve un `codex_profile_id` antes de ejecutar. Si el usuario no entrega `--profile`, el stub seed usa `controlled_write` para `codegen` y `read_only` para `validate`/`scorecard`. La ejecución falla antes de escribir reportes si se cumple cualquiera de estas condiciones:

- el comando no está en `enabled_commands`;
- el comando está en `disabled_commands`;
- el `slice_id` no está en `target_slices`;
- el productor canónico del reporte exige un perfil específico y se entrega otro.

Para `00_bootstrap`, `bootstrap` exige `controlled_write`; `bootstrap --profile read_only` es un fallo contractual y no puede producir `bootstrap.report.json`.

- `codegen` es el único comando que genera artefactos derivados.
- `validate` es read-only y falla si detecta generated stale.
- `contract-test`, `fixture-replay`, `smoke`, `audit-log`, `openapi-check`, `e2e`, `hardening`, `performance` y `scorecard` no regeneran implícitamente.
- Todo comando que produce reporte emite un archivo validable contra `schemas/implementation-reports/`.
- Todo implementation report producido por comandos distintos de `scorecard` contiene `schema_id`, `command`, `slice`, `status`, `started_at`, `completed_at`, `inputs`, `outputs`, `source_hashes`, `checks`, `warnings`, `gaps` y `pass_fail_reason`.
- Las scorecards no heredan `report-common.schema.json`: usan `scorecard.report.schema.json` o `global-scorecard.schema.json`, con `generated_at`, `source_reports`, `source_scorecards`, `auxiliary_artifacts` y `source_artifact_count` según corresponda.
- Todo reporte específico y toda scorecard fija `schema_id` mediante `const` en su schema dedicado.
- `openapi-check.report.json` declara `surface`, `slice`, `inputs` y `outputs` coherentes con la tabla `Surface mapping OpenAPI`.
- `codegen.report.json`, `hardening.report.json`, `performance.report.json`, `scorecard.report.schema.json` y `global-scorecard.schema.json` cierran mecánicamente sus outputs/source reports obligatorios por slice y source artifacts globales tipados.

## Report producer mapping

| Report path | Productor canónico | Schema | Inputs mínimos | Condición pass/fail |
|---|---|---|---|---|
| `reports/00_bootstrap/bootstrap.report.json` | `bootstrap --profile controlled_write --config runtime/config/runtime-config.local.json` | `schemas/implementation-reports/bootstrap.report.schema.json` | scaffold físico, config local, perfiles | pass si rutas bootstrap/config/perfiles existen y validan |
| `reports/<slice>/codegen.report.json` | `codegen --slice <slice>` | `schemas/implementation-reports/codegen.report.schema.json` | source contractual declarado en `codex/CODEGEN_MATRIX.md` | pass si generated se escribe solo donde corresponde, incluyendo los outputs obligatorios de `00_bootstrap`, y hashes quedan trazados |
| `reports/<slice>/validation.report.json` | `validate --slice <slice> --config runtime/config/runtime-config.local.json` | `schemas/implementation-reports/validation.report.schema.json` | schemas, refs, config, registries, perfiles, fixtures, generated freshness | pass si todos validan contra sus schemas, no hay gaps, mutaciones ni stale generated |
| `reports/<slice>/contract-test.report.json` | `contract-test --slice <slice>` | `schemas/implementation-reports/contract-test.report.schema.json` | fixtures válidos e inválidos del slice | pass si cada fixture produce resultado esperado |
| `reports/<slice>/fixture-replay.report.json` | `fixture-replay --slice <slice>` | `schemas/implementation-reports/fixture-replay.report.schema.json` | patrones exactos del slice | pass si conteo y replay determinista coinciden |
| `reports/02_agent_product_surface/smoke.report.json` | `smoke --surface agent_product` | `schemas/implementation-reports/smoke.report.schema.json` | `verticals/agent/openapi/agent-product-surface.openapi.yaml`, `tests/smoke/agent/` | pass si endpoints/surface producto responden conforme a contrato publicado |
| `reports/04_trading_mt5/audit-log.report.json` | `audit-log --slice 04_trading_mt5` | `schemas/implementation-reports/audit-log.report.schema.json` | `verticals/trading_mt5/schemas/implementation/mt5-audit-log-event.schema.json`, fixtures MT5 audit | pass si eventos audit log válidos pasan e inválidos fallan |
| `reports/<slice>/openapi-check.report.json` | `openapi-check --surface <surface>` | `schemas/implementation-reports/openapi-check.report.schema.json` | OpenAPI path de la tabla surface mapping | pass si OpenAPI parsea, refs resuelven y schemas alinean |
| `reports/<slice>/e2e.report.json` | `e2e --suite <suite>` | `schemas/implementation-reports/e2e.report.schema.json` | tests root de la tabla suite mapping | pass si la suite completa queda verde |
| `reports/05_conformance_and_hardening/hardening.report.json` | `hardening --suite safety|chaos|all` | `schemas/implementation-reports/hardening.report.schema.json` | `tests/safety/`, `tests/chaos/` | pass si safety/chaos cumplen criterios del harness |
| `reports/05_conformance_and_hardening/performance.report.json` | `performance --suite all` | `schemas/implementation-reports/performance.report.schema.json` | `tests/performance/` | pass si budgets y regresiones quedan dentro de umbral |
| `scorecards/<slice>.json` | `scorecard --slice <slice>` | `schemas/implementation-reports/scorecard.report.schema.json` | reportes obligatorios del slice | pass si todos los source reports existen, validan, no contienen gaps, sus `source_hashes` coinciden con SHA-256 físico de cada input y las precondiciones actuales que declaran siguen validando |
| `scorecards/global.json` | `scorecard --global` | `schemas/implementation-reports/global-scorecard.schema.json` | source artifact set global de 54 rutas tipadas en `codex/CONFORMANCE_HARNESS.md` | pass si todos los source artifacts cerrados existen, están tipados, validan cuando corresponde y no contienen gaps |

Regla global: el orden de `source_reports`, `source_scorecards` y `auxiliary_artifacts` en `global-scorecard.schema.json` es canónico y obligatorio; `prefixItems` no es incidental.

## Outputs generated obligatorios por `codegen --slice 00_bootstrap`

## Validación mínima de `00_bootstrap`

`validate --slice 00_bootstrap --config <path>` ejecuta obligatoriamente:

- `runtime/config/runtime-config.local.json` y el `<path>` explícito contra `schemas/runtime-config.schema.json`;
- `schemas/schema-registry.json` contra `schemas/schema-registry.schema.json`;
- `codex/config-registry.json` contra `codex/config-registry.schema.json`;
- `codex/profiles/*.yaml` contra `codex/profiles/profile.schema.json`;
- fixtures válidos e inválidos declarados en `codex/config-registry.json`;
- fixtures de `fixtures/implementation-reports/*.json` contra sus schemas dedicados, donde los `.valid.json` deben validar y los `.invalid_*.json` deben fallar.

`scorecard --slice 00_bootstrap` valida cada reporte fuente contra su schema dedicado antes de consolidar, verifica cada `source_hash` contra el contenido físico actual y revalida las precondiciones actuales de `bootstrap`, `codegen` y `validate`. Un reporte `pass` con `checks` malformado, `source_hashes` vacío, `source_hashes` no SHA-256, hash no coincidente con el contenido físico, source inexistente, source no declarado en `inputs`, `outputs` inválidos, `inputs` inválidos, `gaps` no vacío, `schema_id` incorrecto o replay semántico fallido bloquea la scorecard.

| Source contractual | Output generado mínimo | Regla pass/fail |
|---|---|---|
| `schemas/runtime-config.schema.json` | `generated/contracts/runtime_config/runtime_config.generated.py` | falla si el archivo no existe, no contiene cabecera generated o no traza source_of_truth |
| `codex/profiles/profile.schema.json` | `generated/contracts/codex_profiles/codex_profile.generated.py` | falla si el archivo no existe, no contiene cabecera generated o no traza source_of_truth |

## Surface mapping OpenAPI

| Surface | OpenAPI path | Slice | Report path | Schema scope |
|---|---|---|---|---|
| `platform` | `openapi/plataforma-control-plane.openapi.yaml` | `05_conformance_and_hardening` | `reports/05_conformance_and_hardening/openapi-check.report.json` | platform aggregate |
| `gsp` | `core/gsp/openapi/gsp-control-plane.openapi.yaml` | `01_core_gsp` | `reports/01_core_gsp/openapi-check.report.json` | core GSP schemas |
| `agent_product` | `verticals/agent/openapi/agent-product-surface.openapi.yaml` | `02_agent_product_surface` | `reports/02_agent_product_surface/openapi-check.report.json` | agent shared schemas |
| `agent_pipeline` | `verticals/agent/openapi/agent-pipeline-control-plane.openapi.yaml` | `03_agent_pipeline` | `reports/03_agent_pipeline/openapi-check.report.json` | agent pipeline schemas |
| `trading_mt5` | `verticals/trading_mt5/openapi/mt5-control-plane.openapi.yaml` | `04_trading_mt5` | `reports/04_trading_mt5/openapi-check.report.json` | trading MT5 schemas |

## Suite mapping E2E

| Suite | Slice | Report path | Tests root | Schema |
|---|---|---|---|---|
| `agent` | `03_agent_pipeline` | `reports/03_agent_pipeline/e2e.report.json` | `tests/e2e/agent/` | `schemas/implementation-reports/e2e.report.schema.json` |
| `trading_mt5` | `04_trading_mt5` | `reports/04_trading_mt5/e2e.report.json` | `tests/e2e/trading_mt5/` | `schemas/implementation-reports/e2e.report.schema.json` |
| `platform` | `05_conformance_and_hardening` | `reports/05_conformance_and_hardening/e2e.report.json` | `tests/e2e/platform/` | `schemas/implementation-reports/e2e.report.schema.json` |

## Convenciones de salida

- Los reportes salen a `reports/<slice>/` salvo scorecards.
- Las scorecards salen a `scorecards/`.
- `scorecard` consolida reportes ya emitidos y no ejecuta pruebas.
- Ningún comando escribe en rutas protegidas.
- `runtime/config/runtime-config.local.json` se lee y valida; la mutación de configuración local queda restringida al slice `00_bootstrap`.

## Alias prohibidos

- No introducir comandos alternativos que cambien semántica.
- No usar scripts huérfanos fuera de `tools/cli/` para acciones canónicas del repo.
- No usar `validate` como alias de `codegen`.
- No usar `fixture-replay` como productor implícito de `audit-log.report.json`.
- No usar `validate` como productor implícito de `smoke.report.json`.

## Precondiciones anti-falso-verde

- `bootstrap` falla si falta `--profile`, si falta `--config`, si `--profile` no resuelve a `codex/profiles/<codex_profile_id>.yaml` o si la config no contiene `runtime_profile_id`.
- `codegen --slice 00_bootstrap` falla si faltan `schemas/runtime-config.schema.json` o `codex/profiles/profile.schema.json`.
- `validate --slice 00_bootstrap` falla si faltan generated outputs, si falta algún perfil Codex, si hay generated stale o si no validan los registries implementativos dedicados.
- `scorecard --slice 00_bootstrap` falla si faltan `bootstrap.report.json`, `codegen.report.json` o `validation.report.json`; no crea scorecard verde por ausencia.
- Ningún reporte `status=pass` valida si contiene `gaps`, `checks=[]`, checks no-pass o `source_hashes={}` cuando consume fuentes.
