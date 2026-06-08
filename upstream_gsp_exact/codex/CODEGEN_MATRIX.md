# CODEGEN_MATRIX

## Regla general

Toda generación parte de contratos o superficies publicadas. Ningún archivo generado se usa como fuente de verdad. Todo generated tiene source contractual, ruta de salida, comando, ownership y `editable=false`.

## Matriz canónica

| Fuente contractual | Artefacto generado | Ruta de salida | Comando | Regeneración obligatoria cuando | Ownership | Editable |
|---|---|---|---|---|---|---|
| `schemas/runtime-config.schema.json` | modelo tipado RuntimeConfig y validador | `generated/contracts/runtime_config/` | `codegen --slice 00_bootstrap` | cambia el schema runtime config | `00_bootstrap` | `false` |
| `codex/profiles/profile.schema.json` | modelo tipado CodexProfile | `generated/contracts/codex_profiles/` | `codegen --slice 00_bootstrap` | cambia el schema de perfiles | `00_bootstrap` | `false` |
| `core/gsp/schemas/*.schema.json` | modelos tipados core | `generated/contracts/core_gsp/` | `codegen --slice 01_core_gsp` | cambia cualquier schema core o common | `01_core_gsp` | `false` |
| `verticals/agent/shared/schemas/*.json` | modelos tipados agent shared | `generated/contracts/agent_shared/` | `codegen --slice 02_agent_product_surface` | cambia cualquier schema shared del agente | `02_agent_product_surface` | `false` |
| `verticals/trading_mt5/schemas/*.json` | modelos tipados trading MT5 | `generated/contracts/trading_mt5/` | `codegen --slice 04_trading_mt5` | cambia cualquier schema trading MT5 | `04_trading_mt5` | `false` |
| `verticals/trading_mt5/schemas/implementation/*.schema.json` | modelos tipados MT5 implementation conformance | `generated/contracts/trading_mt5_implementation/` | `codegen --slice 04_trading_mt5` | cambia schema implementativo MT5 | `04_trading_mt5` | `false` |
| `schemas/implementation-reports/*.schema.json` | modelos tipados de reportes y scorecards | `generated/contracts/implementation_reports/` | `codegen --slice 05_conformance_and_hardening` | cambia cualquier schema de reporte | `05_conformance_and_hardening` | `false` |
| `core/gsp/openapi/gsp-control-plane.openapi.yaml` | cliente tipado GSP | `generated/clients/gsp_control_plane/` | `codegen --slice 01_core_gsp` | cambia la OpenAPI GSP | `01_core_gsp` | `false` |
| `verticals/agent/openapi/agent-product-surface.openapi.yaml` | cliente tipado agent product | `generated/clients/agent_product/` | `codegen --slice 02_agent_product_surface` | cambia la OpenAPI product surface | `02_agent_product_surface` | `false` |
| `verticals/agent/openapi/agent-pipeline-control-plane.openapi.yaml` | cliente tipado agent pipeline | `generated/clients/agent_pipeline/` | `codegen --slice 03_agent_pipeline` | cambia la OpenAPI pipeline | `03_agent_pipeline` | `false` |
| `verticals/trading_mt5/openapi/mt5-control-plane.openapi.yaml` | cliente tipado trading MT5 | `generated/clients/trading_mt5/` | `codegen --slice 04_trading_mt5` | cambia la OpenAPI trading MT5 | `04_trading_mt5` | `false` |
| `openapi/plataforma-control-plane.openapi.yaml` | bundle agregada consumible por tooling | `generated/openapi/plataforma-control-plane.bundle.yaml` | `codegen --slice 05_conformance_and_hardening` | cambia la OpenAPI agregada o alguno de sus refs | `05_conformance_and_hardening` | `false` |
| `core/gsp/fixtures/**`, `verticals/agent/pipeline/fixtures/**`, `verticals/trading_mt5/fixtures/**`, `fixtures/runtime-config/**` | índice de replay y catálogo de fixtures | `generated/fixture_index/` | `codegen --slice 05_conformance_and_hardening` | cambia cualquier fixture publicado o de conformance | `05_conformance_and_hardening` | `false` |

## Cierre específico de `00_bootstrap`

`codegen --slice 00_bootstrap` tiene exactamente dos outputs derivados obligatorios:

1. `generated/contracts/runtime_config/runtime_config.generated.py`, derivado de `schemas/runtime-config.schema.json`;
2. `generated/contracts/codex_profiles/codex_profile.generated.py`, derivado de `codex/profiles/profile.schema.json`.

El comando falla si alguno de esos outputs no existe, no contiene cabecera generated o no declara `source_of_truth`, `regen_command`, `owner_slice` y `editable: false`. El reporte `reports/00_bootstrap/codegen.report.json` no basta por sí solo para cerrar el slice.


## Outputs reportables cerrados por slice

`codegen.report.json` debe declarar exactamente estos `outputs` por slice. Ningún output generated fuera de esta tabla valida contra `schemas/implementation-reports/codegen.report.schema.json`.

| Slice | Outputs exactos en `codegen.report.json` |
|---|---|
| `00_bootstrap` | `generated/contracts/runtime_config/runtime_config.generated.py`; `generated/contracts/codex_profiles/codex_profile.generated.py`; `reports/00_bootstrap/codegen.report.json` |
| `01_core_gsp` | `generated/contracts/core_gsp/`; `generated/clients/gsp_control_plane/`; `reports/01_core_gsp/codegen.report.json` |
| `02_agent_product_surface` | `generated/contracts/agent_shared/`; `generated/clients/agent_product/`; `reports/02_agent_product_surface/codegen.report.json` |
| `03_agent_pipeline` | `generated/clients/agent_pipeline/`; `reports/03_agent_pipeline/codegen.report.json` |
| `04_trading_mt5` | `generated/contracts/trading_mt5/`; `generated/contracts/trading_mt5_implementation/`; `generated/clients/trading_mt5/`; `reports/04_trading_mt5/codegen.report.json` |
| `05_conformance_and_hardening` | `generated/contracts/implementation_reports/`; `generated/openapi/plataforma-control-plane.bundle.yaml`; `generated/fixture_index/`; `reports/05_conformance_and_hardening/codegen.report.json` |

## Reglas de stale generated

- `validate --slice <slice>` calcula hashes de fuentes y generated declarados para el slice.
- Si un generated falta o su hash de fuente no coincide, `validate` falla con `status=fail` y `pass_fail_reason=generated_stale`.
- `validate` no invoca `codegen`.
- `contract-test`, `fixture-replay` y `openapi-check` fallan con `generated_stale` si dependen de artefactos derivados no actualizados.

## Salida obligatoria de codegen

Cada ejecución de `codegen --slice <slice>` emite:

```text
reports/<slice>/codegen.report.json
```

El reporte valida contra:

```text
schemas/implementation-reports/codegen.report.schema.json
```

## Cabecera obligatoria de generated

Todo archivo generado contiene cabecera o metadato equivalente:

```text
GENERATED FILE - DO NOT EDIT MANUALLY
source_of_truth: <ruta_fuente>
regen_command: python -m tools.cli codegen --slice <slice>
owner_slice: <slice>
editable: false
```
