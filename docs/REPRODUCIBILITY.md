# Reproducibilidad De La Release 0.2

## Gates

```powershell
uv sync --frozen
uv run gspgemma --reports-dir reports-ci verify-upstream-hashes
uv run gspgemma --reports-dir reports-ci validate-contracts
uv run gspgemma --reports-dir reports-ci fixture-replay
uv run pytest -q
uv run ruff check .
```

## Distribucion

```powershell
uv build --no-sources --out-dir dist
uv run python scripts/audit_distribution.py `
  --wheel dist/gsp_gemma_compiler-0.2.0-py3-none-any.whl `
  --sdist dist/gsp_gemma_compiler-0.2.0.tar.gz `
  --report reports-release/current/distribution_audit.json
```

La auditoria exige perfiles/demo/lock en wheel y rechaza temporales, directorios
private y answer keys.

## Smoke Aislado

```powershell
$wheel=(Resolve-Path 'dist/gsp_gemma_compiler-0.2.0-py3-none-any.whl').Path
uv run --no-project --with $wheel python -c `
  "import gspgemma; print(gspgemma.__version__)"
uv run --no-project --with $wheel gspgemma init .\smoke-demo
uv run --no-project --with $wheel gspgemma `
  --reports-dir .\smoke-reports doctor --provider mock
uv run --no-project --with $wheel gspgemma `
  --reports-dir .\smoke-reports demo --workspace .\smoke-demo --provider mock

uv run --no-project --with $wheel gspgemma `
  --reports-dir .\smoke-reports-gemma demo --workspace .\smoke-demo `
  --provider ollama --model gemma4:e2b --think off --timeout 180
```

## Freeze

La release registra hashes de commit/estado Git, codigo, configs, prompts,
datasets/corpus, comandos, filas, wheel/sdist y gates. Un reporte historico no
se mezcla con codigo nuevo sin declarar su procedencia.

Los binarios finales se adjuntan a GitHub Release; no se versionan dentro del
repositorio. `reports-release/current/` conserva solamente evidencia compacta y
auditable. La especificacion exacta se provisiona desde el tag fijado en
`upstream.lock.json`, cuyo SHA256 de archivo y manifiesto deben coincidir.

Claims permitidos: paquete instalable, artefactos upstream-valid y señales
acotadas semantic/agentic con Gemma 4 E2B. No permitidos: superioridad universal,
validacion humana independiente completada, portabilidad cross-model o agente
production-ready.
