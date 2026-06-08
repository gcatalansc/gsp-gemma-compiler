# GENERATED_BOUNDARIES

## Clasificación de rutas

### 1. `generated_code`

- `generated/contracts/`
- `generated/clients/`
- `generated/openapi/`
- `generated/fixture_index/`

Regla: solo `codegen --slice <slice>` escribe aquí. Ningún archivo generated se edita manualmente. En `00_bootstrap`, los outputs mínimos son `generated/contracts/runtime_config/runtime_config.generated.py` y `generated/contracts/codex_profiles/codex_profile.generated.py`.

### 2. `handwritten_code`

- `apps/`
- `libs/`
- `tools/`
- `tests/`

Regla: código handwritten permitido por slice activo. Los wrappers manuales viven aquí, nunca dentro de `generated/`.

### 3. `execution_outputs`

- `reports/`
- `scorecards/`

Regla: solo comandos canónicos producen estos archivos. No se editan manualmente. Cada archivo valida contra `schemas/implementation-reports/`.

### 4. `runtime_mutable`

- `runtime/state/`
- `runtime/artifacts/`
- `runtime/checkpoints/`

Regla: estado runtime mutable. No es fuente canónica. No contiene secretos planos.

### 5. `runtime_config`

- `runtime/config/runtime-config.local.json`

Regla: archivo semilla creado en `00_bootstrap`, validado contra `schemas/runtime-config.schema.json` y gobernado por `codex/config-registry.json`. No se trata como código handwritten.

### 6. `protected_sources`

- `schemas/`
- `openapi/`
- `codex/`
- `AGENTS.md`
- `CODEX_HANDOFF.md`
- `README.md`
- `MASTER_CANONICO.md`
- `MANIFEST.md`
- `spec/`
- `core/gsp/spec/`
- `core/gsp/schemas/`
- `core/gsp/ontology/`
- `core/gsp/openapi/`
- `core/gsp/fixtures/`
- `verticals/*/openapi/`
- `verticals/*/schemas/`
- `verticals/agent/shared/schemas/`
- `verticals/agent/pipeline/fixtures/`
- `verticals/trading_mt5/fixtures/`
- `fixtures/runtime-config/`

Regla: fuentes documentales, contractuales, schemas, OpenAPI, fixtures publicados y fixtures de conformance. Durante implementación son read-only. Las ampliaciones documentales de este paquete son fuente de verdad una vez publicadas.

## Reglas de regeneración

- Generated se borra y regenera mediante `python -m tools.cli codegen --slice <slice>`.
- `validate` es read-only y falla ante generated stale.
- Si se necesita extensión manual, se crea wrapper en `libs/`, `apps/` o `tools/`.
- Ningún import handwritten apunta a un generated cuyo origen no esté en `codex/CODEGEN_MATRIX.md`.
- Toda regeneración deja rastro en `reports/<slice>/codegen.report.json`.

## Regla de no edición manual

Todo archivo dentro de `generated/` debe contener una cabecera equivalente a:

```text
GENERATED FILE - DO NOT EDIT MANUALLY
source_of_truth: <ruta_fuente>
regen_command: python -m tools.cli codegen --slice <slice>
owner_slice: <slice>
editable: false
```

## Anti-drift

- No mover generated a rutas productivas publicadas.
- No exportar generated como canon documental.
- No editar manualmente bundles OpenAPI generadas.
- No editar manualmente reportes ni scorecards para simular cierre.
- No generar artefactos derivados fuera de `generated/`.
