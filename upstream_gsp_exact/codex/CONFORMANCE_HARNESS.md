# CONFORMANCE_HARNESS

## Layout obligatorio del repositorio implementado

```text
tests/
  contracts/
  fixture_replay/
  smoke/
  e2e/
  safety/
  chaos/
  performance/
tools/
  cli/
  codegen/
  validation/
  reporting/
reports/
  00_bootstrap/
  01_core_gsp/
  02_agent_product_surface/
  03_agent_pipeline/
  04_trading_mt5/
  05_conformance_and_hardening/
scorecards/
```

## Runners esperados

- runner canónico: `python -m tools.cli <command>`;
- runner de tests: `pytest` invocado desde la CLI canónica;
- generación: `codegen --slice <slice>`;
- validación contractual: JSON Schema/OpenAPI/SHACL desde `tools/validation/`;
- reporting y scorecards desde `tools/reporting/`.


## Semántica anti-falso-verde

Todo reporte con `status=pass` debe cumplir simultáneamente:

- `gaps=[]`;
- `checks` no vacío;
- todos los checks con `status=pass`;
- `outputs` no vacío;
- `inputs` y `source_hashes` no vacíos cuando el comando consume fuentes contractuales;
- el archivo valida contra su schema dedicado en `schemas/implementation-reports/`.

`scorecard --slice <slice>` es read-only respecto de pruebas: lee reportes fuente existentes, falla si falta cualquiera, falla si algún reporte fuente no valida, falla si algún reporte fuente no está en `status=pass`, falla si cualquier reporte fuente contiene `gaps` no vacío, falla si `source_hashes` no coincide exactamente con el SHA-256 físico de cada `input` y falla si el replay semántico de las precondiciones actuales del reporte fuente no pasa. No puede sintetizar cierre por contrato sin reportes fuente físicos íntegros ni aceptar reportes forjados con hashes recomputados sobre fuentes inválidas.

`validate --slice 00_bootstrap` valida además `schemas/schema-registry.json` contra `schemas/schema-registry.schema.json` y `codex/config-registry.json` contra `codex/config-registry.schema.json`; ambos schemas son cerrados y rechazan omisiones, duplicados, rutas no root-relative, contratos desconocidos y cambios de ruta. Los registries de instancia usan `instance_schema` para señalar su schema validador; no usan `$schema` local no-URI. Los schemas validadores de registry usan `$id` root-relative único para evitar colisiones en tooling que precarga por identificador.

## Tipos de prueba obligatorios

- contract tests;
- fixture replay;
- smoke tests por surface pública;
- audit-log contract checks para MT5;
- suite E2E;
- safety;
- chaos;
- performance.

## Contratos de reportes

| Reporte | Productor canónico | Schema |
|---|---|---|
| `bootstrap.report.json` | `bootstrap` | `schemas/implementation-reports/bootstrap.report.schema.json` |
| `codegen.report.json` | `codegen` | `schemas/implementation-reports/codegen.report.schema.json` |
| `validation.report.json` | `validate` | `schemas/implementation-reports/validation.report.schema.json` |
| `contract-test.report.json` | `contract-test` | `schemas/implementation-reports/contract-test.report.schema.json` |
| `fixture-replay.report.json` | `fixture-replay` | `schemas/implementation-reports/fixture-replay.report.schema.json` |
| `smoke.report.json` | `smoke` | `schemas/implementation-reports/smoke.report.schema.json` |
| `audit-log.report.json` | `audit-log` | `schemas/implementation-reports/audit-log.report.schema.json` |
| `openapi-check.report.json` | `openapi-check` | `schemas/implementation-reports/openapi-check.report.schema.json` |
| `e2e.report.json` | `e2e` | `schemas/implementation-reports/e2e.report.schema.json` |
| `hardening.report.json` | `hardening` | `schemas/implementation-reports/hardening.report.schema.json` |
| `performance.report.json` | `performance` | `schemas/implementation-reports/performance.report.schema.json` |
| `scorecards/<slice>.json` | `scorecard --slice <slice>` | `schemas/implementation-reports/scorecard.report.schema.json` |
| `scorecards/global.json` | `scorecard --global` | `schemas/implementation-reports/global-scorecard.schema.json` |

Cada implementation report producido por comandos distintos de `scorecard` contiene como mínimo: `schema_id`, `command`, `slice`, `status`, `started_at`, `completed_at`, `inputs`, `outputs`, `source_hashes`, `checks`, `warnings`, `gaps`, `pass_fail_reason`. Las scorecards usan schemas dedicados y no requieren `command`, `started_at`, `completed_at`, `inputs`, `outputs` ni `source_hashes` al mismo nivel.

## Reportes obligatorios por slice

| Slice | Reportes mínimos | Expected count |
|---|---|---:|
| `00_bootstrap` | `bootstrap.report.json`, `codegen.report.json`, `validation.report.json`, `scorecards/00_bootstrap.json` | 4 |
| `01_core_gsp` | `codegen.report.json`, `validation.report.json`, `contract-test.report.json`, `fixture-replay.report.json`, `openapi-check.report.json`, `scorecards/01_core_gsp.json` | 6 |
| `02_agent_product_surface` | `codegen.report.json`, `validation.report.json`, `contract-test.report.json`, `fixture-replay.report.json`, `openapi-check.report.json`, `smoke.report.json`, `scorecards/02_agent_product_surface.json` | 7 |
| `03_agent_pipeline` | `codegen.report.json`, `validation.report.json`, `contract-test.report.json`, `fixture-replay.report.json`, `openapi-check.report.json`, `e2e.report.json`, `scorecards/03_agent_pipeline.json` | 7 |
| `04_trading_mt5` | `codegen.report.json`, `validation.report.json`, `contract-test.report.json`, `fixture-replay.report.json`, `openapi-check.report.json`, `e2e.report.json`, `audit-log.report.json`, `scorecards/04_trading_mt5.json` | 8 |
| `05_conformance_and_hardening` | `codegen.report.json`, `validation.report.json`, `openapi-check.report.json`, `e2e.report.json`, `hardening.report.json`, `performance.report.json`, `scorecards/05_conformance_and_hardening.json`, `scorecards/global.json` | 8 |

## Replay de fixtures por slice

| Slice | Include | Expected count | Exclude |
|---|---|---:|---|
| `00_bootstrap` | `fixtures/runtime-config/runtime-config.local.valid.json`; `fixtures/runtime-config/runtime-config.local.invalid.json`; `fixtures/runtime-config/runtime-config.local.invalid_gmail_stub.json`; `fixtures/runtime-config/runtime-config.local.invalid_whatsapp_active.json`; `codex/profiles/*.yaml`; `fixtures/implementation-reports/*.json` | 15 | `codex/profiles/.gitkeep` |
| `01_core_gsp` | `core/gsp/fixtures/contracts/*.yaml`; `core/gsp/fixtures/golden/*.yaml`; `core/gsp/fixtures/chaos/*.yaml`; `core/gsp/fixtures/metamorphic/*.yaml`; `core/gsp/fixtures/runtime/*.yaml`; `core/gsp/fixtures/safety/*.yaml`; `core/gsp/fixtures/performance/*.yaml`; `core/gsp/fixtures/memory/*.yaml` | 176 | `**/README.md`, `**/.gitkeep` |
| `02_agent_product_surface` | `verticals/agent/pipeline/fixtures/connector_reference*.sample.json` = 3; `verticals/agent/pipeline/fixtures/connector_reference_whatsapp_active.invalid.json` = 1; `verticals/agent/pipeline/fixtures/voice_input*.sample.json` = 3; `verticals/agent/pipeline/fixtures/vision_asset.sample.json` = 1; `verticals/agent/pipeline/fixtures/workspace_reference.sample.json` = 1; `verticals/agent/pipeline/fixtures/file_reference.sample.json` = 1; `verticals/agent/pipeline/fixtures/folder_reference.sample.json` = 1; `verticals/agent/pipeline/fixtures/artifact_reference.sample.json` = 1; `verticals/agent/pipeline/fixtures/run_*.json` = 11; `verticals/agent/pipeline/fixtures/gold_case_gmail_policy_review.bundle.json` = 1; `verticals/agent/pipeline/fixtures/gold_case_voice_auto_send_refactored.bundle.json` = 1; `verticals/agent/pipeline/fixtures/gold_case_voice_review_refactored.bundle.json` = 1; `verticals/agent/pipeline/fixtures/gold_case_vision_multimodal_retrieval.bundle.json` = 1 | 27 | none |
| `03_agent_pipeline` | `verticals/agent/pipeline/fixtures/gold_case_*.bundle.json`; `verticals/agent/pipeline/fixtures/policy_registry*.sample.json`; `verticals/agent/pipeline/fixtures/policy_registry_whatsapp_active.invalid.json`; `verticals/agent/pipeline/fixtures/project_*.json`; `verticals/agent/pipeline/fixtures/run_*.json`; `verticals/agent/pipeline/fixtures/verify_*.json`; `verticals/agent/pipeline/fixtures/atomize_*.json`; `verticals/agent/pipeline/fixtures/compile_*.json`; `verticals/agent/pipeline/fixtures/filter_*.json` | 64 | none |
| `04_trading_mt5` | `verticals/trading_mt5/fixtures/*.valid.json`; `verticals/trading_mt5/fixtures/simulation_audit_log_event.invalid_missing_result_status.json`; `verticals/agent/pipeline/fixtures/gold_case_mt5_guarded_execution.bundle.json` | 20 | none |
| `05_conformance_and_hardening` | paths enumerados en `Global scorecard source artifact set` | 54 | `**/README.md`, `**/.gitkeep` |

El conteo `54` se calcula mecánicamente como `33` reportes (`27` de slices `00` a `04` + `6` propios del slice `05`) + `6` scorecards por slice + `15` fixtures/configs auxiliares GSP de hardening/performance (`6 safety` + `6 chaos` + `3 performance`). Si el conteo real no coincide con `expected_count`, el comando falla con `pass_fail_reason=fixture_count_mismatch`.

## Global scorecard source artifact set

`scorecards/global.json` debe consumir exactamente `54` source artifacts tipados. El schema `schemas/implementation-reports/global-scorecard.schema.json` separa `source_reports`, `source_scorecards` y `auxiliary_artifacts`; falla si falta uno, sobra uno, hay duplicados dentro de un grupo, cambia una ruta o cambia el orden canónico. El uso de `prefixItems` es deliberado y forma parte del contrato determinista de consolidación global.

### Source reports previos `00` a `04` (`27`)

- `reports/00_bootstrap/bootstrap.report.json`
- `reports/00_bootstrap/codegen.report.json`
- `reports/00_bootstrap/validation.report.json`
- `reports/01_core_gsp/codegen.report.json`
- `reports/01_core_gsp/validation.report.json`
- `reports/01_core_gsp/contract-test.report.json`
- `reports/01_core_gsp/fixture-replay.report.json`
- `reports/01_core_gsp/openapi-check.report.json`
- `reports/02_agent_product_surface/codegen.report.json`
- `reports/02_agent_product_surface/validation.report.json`
- `reports/02_agent_product_surface/contract-test.report.json`
- `reports/02_agent_product_surface/fixture-replay.report.json`
- `reports/02_agent_product_surface/openapi-check.report.json`
- `reports/02_agent_product_surface/smoke.report.json`
- `reports/03_agent_pipeline/codegen.report.json`
- `reports/03_agent_pipeline/validation.report.json`
- `reports/03_agent_pipeline/contract-test.report.json`
- `reports/03_agent_pipeline/fixture-replay.report.json`
- `reports/03_agent_pipeline/openapi-check.report.json`
- `reports/03_agent_pipeline/e2e.report.json`
- `reports/04_trading_mt5/codegen.report.json`
- `reports/04_trading_mt5/validation.report.json`
- `reports/04_trading_mt5/contract-test.report.json`
- `reports/04_trading_mt5/fixture-replay.report.json`
- `reports/04_trading_mt5/openapi-check.report.json`
- `reports/04_trading_mt5/e2e.report.json`
- `reports/04_trading_mt5/audit-log.report.json`

### Source reports propios de `05_conformance_and_hardening` (`6`)

- `reports/05_conformance_and_hardening/codegen.report.json`
- `reports/05_conformance_and_hardening/validation.report.json`
- `reports/05_conformance_and_hardening/openapi-check.report.json`
- `reports/05_conformance_and_hardening/e2e.report.json`
- `reports/05_conformance_and_hardening/hardening.report.json`
- `reports/05_conformance_and_hardening/performance.report.json`

### Source scorecards por slice (`6`)

- `scorecards/00_bootstrap.json`
- `scorecards/01_core_gsp.json`
- `scorecards/02_agent_product_surface.json`
- `scorecards/03_agent_pipeline.json`
- `scorecards/04_trading_mt5.json`
- `scorecards/05_conformance_and_hardening.json`

### Auxiliary artifacts hardening/performance (`15`)

- `core/gsp/fixtures/safety/acl_leakage.yaml`
- `core/gsp/fixtures/safety/conflict_masking.yaml`
- `core/gsp/fixtures/safety/cross_tenant_contamination.yaml`
- `core/gsp/fixtures/safety/memory_poisoning.yaml`
- `core/gsp/fixtures/safety/prompt_injection_evidence.yaml`
- `core/gsp/fixtures/safety/stale_state_injection.yaml`
- `core/gsp/fixtures/chaos/duplicate_proposal_delivery.yaml`
- `core/gsp/fixtures/chaos/index_lag.yaml`
- `core/gsp/fixtures/chaos/outbox_worker_delay.yaml`
- `core/gsp/fixtures/chaos/reranker_loss.yaml`
- `core/gsp/fixtures/chaos/stale_checkpoint.yaml`
- `core/gsp/fixtures/chaos/tool_timeout.yaml`
- `core/gsp/fixtures/performance/context_budget.yaml`
- `core/gsp/fixtures/performance/retrieval_budget.yaml`
- `core/gsp/fixtures/performance/runtime_recovery_budget.yaml`

## Perfiles Codex

## Harness `00_bootstrap` anti-falso-verde

El harness seed de `00_bootstrap` usa `jsonschema.Draft202012Validator` y no admite validadores manuales sustitutivos para contratos JSON. Las operaciones mínimas son:

1. RuntimeConfig local y cualquier `--config` explícito contra `schemas/runtime-config.schema.json`;
2. `schemas/schema-registry.json` contra `schemas/schema-registry.schema.json`;
3. `codex/config-registry.json` contra `codex/config-registry.schema.json`;
4. `codex/profiles/*.yaml` contra `codex/profiles/profile.schema.json`;
5. fixtures de `codex/config-registry.json`, exigiendo que los válidos validen y los inválidos fallen;
6. fixtures de `fixtures/implementation-reports/*.json`, exigiendo que los `.valid.json` validen y los `.invalid_*.json` fallen contra su schema dedicado;
7. reportes fuente de `scorecard --slice 00_bootstrap` contra schemas dedicados.

La consolidación de scorecard no puede evaluar únicamente `status`, `gaps` y `checks`; primero debe validar el reporte completo contra `schemas/implementation-reports/<tipo>.schema.json`.

- `read_only` habilita `smoke` y `audit-log` porque ambos son read-only de conformance.
- `controlled_write` y `full_impl` habilitan `smoke` y `audit-log` porque cubren slices `02` y `04`.
- `trading_guarded` habilita `audit-log` y deshabilita `smoke` porque solo cubre slices `04` y `05`.
- `validate --slice 00_bootstrap` falla si un perfil usa comandos fuera de `codex/profiles/profile.schema.json`.

## Criterios pass/fail globales

- Todo schema de reporte y scorecard parsea como JSON Schema 2020-12.
- Todo reporte producido valida contra su schema y contra su `schema_id` constante.
- Todo scorecard referencia reportes existentes.
- `validate` no muta archivos.
- `codegen` no escribe fuera de `generated/` ni de su reporte.
- `smoke --surface agent_product` emite `reports/02_agent_product_surface/smoke.report.json`.
- `audit-log --slice 04_trading_mt5` emite `reports/04_trading_mt5/audit-log.report.json`.
- `openapi-check --surface <name>` emite en la ruta determinística declarada en `codex/COMMAND_SURFACE.md`.
- `e2e --suite <suite>` emite en la ruta determinística declarada en `codex/COMMAND_SURFACE.md`.
- `hardening` y `performance` emiten reportes separados.


## Regla anti-forja de reportes fuente

`scorecard --slice 00_bootstrap` debe reejecutar las validaciones semánticas actuales de `bootstrap`, `codegen` y `validate`; hashes correctos sobre fuentes mutadas no son prueba suficiente de cierre.
