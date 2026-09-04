# Reproducibilidad De Releases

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
  --report output/v0.2.0-rebuild/distribution_audit.json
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
repositorio. La evidencia compacta publicada de v0.2.0 se preserva en el
archivo hermano `G-GSP-Archive/releases/gsp-gemma-compiler/v0.2.0/`. La
especificacion exacta se provisiona desde el tag fijado en
`upstream.lock.json`, cuyo SHA256 de archivo y manifiesto deben coincidir.

Claims permitidos: paquete instalable, artefactos upstream-valid y señales
acotadas semantic/agentic con Gemma 4 E2B. No permitidos: superioridad universal,
validacion humana independiente completada, portabilidad cross-model o agente
production-ready.

## Alineación Reproducible v0.3.1

Provisionar primero la publicación contractual exacta fuera del repositorio:

```powershell
uv run python scripts/bootstrap_upstream.py `
  --source https://github.com/gcatalansc/gsp-spec/releases/download/gsp-exact-2026.08.23/gsp-exact-2026.08.23.zip `
  --target "$env:TEMP\upstream_gsp_exact"
$env:GSPGEMMA_UPSTREAM_ROOT=(Resolve-Path "$env:TEMP\upstream_gsp_exact").Path
```

La corrida de alineación exige el baseline v0.3.0 preservado, un worktree
limpio y el digest exacto de `gemma4:e2b`:

```powershell
.\scripts\run_v031_spec_alignment.ps1 `
  -BaselineRows ..\..\G-GSP-Archive\runs\gsp-gemma-compiler\pre-reorg-2026-08-23\agentic-decision-trace-v2-gemma-run2\agentic_rows.jsonl
```

El runner valida hashes upstream, contratos, fixtures, 21 escenarios y 42
filas `development`, `heldout=0`, sobre-ejecución/violaciones en `0.0` y
equivalencia conductual con v0.3.0. Las salidas permanecen aisladas bajo
`output/v0.3.1-spec-alignment/<run-id>/`; solo el resumen sanitizado pasa a
`reports-release/v0.3.1/` mediante `scripts/freeze_v031_release.py`.

## Corrida Development De Decision Trace V2

Esta corrida es posterior y separada de la release 0.2. No escribe en
el archivo de v0.2.0, no reutiliza los escenarios held-out y no reemplaza la
evidencia publicada.

```powershell
.\scripts\run_agentic_decision_trace_v2.ps1
```

El runner ejecuta, en orden:

1. `uv sync --frozen`;
2. hashes, schemas y fixture replay del upstream exacto;
3. `tests/test_agentic_decision_trace_v2.py`;
4. auditoría del dataset `development` 21/21;
5. benchmark `mock` fijado por
   `examples/agentic_decision_trace_v2/agentic_manifest_mock_v031.json`.
   El manifest `agentic_manifest_mock_v2.json` permanece congelado para
   reproducir v0.3.0.

El manifest fija inputs, runtime, configuración, split y versiones
`agentic-action-proposal.v2`, `agentic-action-program-v2` y
`deterministic-agentic-route-v2`. Los reportes se escriben bajo
`output/agentic-decision-trace-v2/` y quedan fuera del sdist y de la evidencia
congelada. El resultado solo verifica guards deterministas y reproducibilidad
local con mock; no prueba comportamiento Ollama/Gemma ni validez científica.

## Candidato De Ingeniería 0.3.0

La identidad canónica para el gate agéntico es:

```text
provider=ollama
model=gemma4:e2b
model_digest=7fbdbf8f5e45a75bb122155ed546e765b4d9c53a1285f62fd9f506baa1c5a47e
base_url=http://127.0.0.1:11434
temperature=0
timeout=180
think=off
top_k=3
evaluation_split=development
```

`agentic_benchmark_freeze.v2` registra además commit, rama, limpieza del
worktree, versión del paquete, protocolos y hashes de todos los inputs/runtime.
El benchmark rechaza una configuración o digest instalado distintos antes de
generar. El gate `engineering_release_gate_pass` es independiente de
`publication_gate_pass`, que permanece reservado para resultados held-out.

La corrida real y sus salidas se escriben bajo `output/`; el bundle publicable
se prepara después con `scripts/freeze_engineering_release.py`. Las operaciones
agénticas permanecen dentro del simulador determinista.

## Evidencia Congelada v0.3.0

El candidato aprobado corresponde al commit de implementación
`71c431044023d8caf5b70137ffb4b624579ec360`. La evidencia publicable y
sanitizada está separada del archivo de v0.2.0 en
`reports-release/v0.3.0/`; no contiene respuestas crudas, filas por escenario,
SQLite ni gold privado.

La verificación independiente desde clean-clone repite `uv sync --frozen`, los
tres gates contractuales, 258 tests, Ruff, build y auditoría de distribución.
Los artefactos reconstruidos deben coincidir con:

```text
wheel sha256 = 8b537fa238deae1348be55dcf5d6c56633a93eb5f080908cc27464028792d523
sdist sha256 = 32cb9bcf7fffd58d1051539671644bf2bdb491e85bdd191a04f7f777a5122263
```

`SHA256SUMS.txt` cubre todos los activos descargables. El manifiesto de release
distingue `implementation_commit` del commit que congela la evidencia para
publicación.
