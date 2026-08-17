# Guia De Uso De GSP-Gemma Compiler 0.2

## Proposito

`gsp-gemma-compiler` es una capa posterior a retrieval/RAG. Recibe evidencia
recuperada, extrae afirmaciones con soporte textual, compila artefactos GSP
exactos, proyecta un paquete compacto para la tarea y llama a un modelo mock u
Ollama. No es un chatbot general, no incluye un agente autonomo y no reemplaza
los contratos canonicos externos.

## Requisitos

- Python 3.12;
- `uv` recomendado;
- snapshot canonico `gsp-spec` disponible localmente;
- Ollama solo para pruebas con un modelo real;
- sin GPU, API keys ni Ollama para el recorrido mock.

El upstream no se incluye en wheel/sdist. Se conserva externo para evitar copias
reducidas o divergentes. La release fija el tag `gsp-exact-2026.04.12` y exige
exactamente:

```text
upstream_gsp_exact/
  HASH_MANIFEST.csv
  core/gsp/schemas/
  core/gsp/fixtures/contracts/
```

## Instalacion

Desde un wheel local:

```powershell
uv tool install .\dist\gsp_gemma_compiler-0.2.0-py3-none-any.whl
gspgemma --help
```

Para desarrollo desde el repositorio:

```powershell
uv sync --frozen
uv run gspgemma --help
```

Sin instalacion persistente:

```powershell
uvx --from .\dist\gsp_gemma_compiler-0.2.0-py3-none-any.whl gspgemma --help
```

Referencias: [uv packages](https://docs.astral.sh/uv/guides/package/) y
[uv tools](https://docs.astral.sh/uv/concepts/tools/).

## Provision Del Upstream Exacto

Desde la release publica fijada:

```powershell
gspgemma --reports-dir .\bootstrap-reports upstream-bootstrap `
  --source https://github.com/gcatalansc/gsp-spec/releases/download/gsp-exact-2026.04.12/gsp-exact-2026.04.12.zip `
  --target C:\gsp\upstream_gsp_exact
$env:GSPGEMMA_UPSTREAM_ROOT='C:\gsp\upstream_gsp_exact'
```

Si ya existe una copia verificada:

```powershell
$env:GSPGEMMA_UPSTREAM_ROOT='C:\ruta\upstream_gsp_exact'
```

Si se distribuye como ZIP inmutable:

```powershell
gspgemma upstream-bootstrap `
  --source 'C:\descargas\upstream_gsp_exact.zip' `
  --target 'C:\gsp\upstream_gsp_exact'
$env:GSPGEMMA_UPSTREAM_ROOT='C:\gsp\upstream_gsp_exact'
```

El bootstrap compara primero el SHA256 del ZIP con `upstream.lock.json`, rechaza
ZIP traversal, exige un unico paquete y compara despues el SHA256 de
`HASH_MANIFEST.csv`. No modifica ni relicencia el upstream.

## Recorrido De Cinco Minutos Sin Modelo

```powershell
gspgemma init .\demo-gsp
gspgemma --reports-dir .\demo-reports doctor --provider mock
gspgemma --reports-dir .\demo-reports demo `
  --workspace .\demo-gsp `
  --provider mock
```

Resultados:

```text
demo-reports/
  doctor_report.json
  demo_report.json
  demo.html
  run/
    corpus.sqlite
    gsp_run.json
```

`demo.html` expone consulta, evidencia, prompt, respuesta y validacion exacta.

El caso incluido no es una busqueda factual trivial. Obliga a combinar cuatro
unidades soportadas: validacion contractual, aprobacion explicita del operador,
rollback ante un gate fallido y rechazo de una regla legacy superseded. Compruebe
en el HTML que las cuatro unidades aparecen en el prompt y que cada afirmacion de
la respuesta cita un `evidence_id` recuperado. `gspgemma init` copia un corpus de
demo aislado; las fixtures adversariales usadas por tests y benchmarks no entran en
esa base SQLite.

## Prueba Con Ollama Y Gemma 4

```powershell
ollama list
gspgemma --reports-dir .\demo-reports doctor `
  --provider ollama `
  --model gemma4:e2b

gspgemma --reports-dir .\demo-reports-ollama demo `
  --workspace .\demo-gsp `
  --provider ollama `
  --model gemma4:e2b `
  --think off `
  --timeout 180
```

`gemma4:e2b` es el modelo principal de la evidencia vigente. `gemma4:e4b` es una
comparacion secundaria; no se debe generalizar el resultado a otras familias.
El smoke de release debe ejecutarse desde el wheel, no desde `src/`, para detectar
recursos ausentes o diferencias de instalacion.

## Corpus Propio Por CLI

La ingesta soporta Markdown y TXT:

```powershell
gspgemma --reports-dir .\reports-local ingest .\mi-corpus --store sqlite
gspgemma --reports-dir .\reports-local retrieve `
  --query 'Que politica vigente reemplaza la regla anterior?' `
  --store sqlite --top-k 8
gspgemma --reports-dir .\reports-local compile `
  --query 'Que politica vigente reemplaza la regla anterior?'
gspgemma --reports-dir .\reports-local project `
  --query 'Que politica vigente reemplaza la regla anterior?'
gspgemma --reports-dir .\reports-local answer `
  --mode compiled `
  --query 'Que politica vigente reemplaza la regla anterior?' `
  --provider ollama --model gemma4:e2b
```

Para una traza RAG/compiled:

```powershell
gspgemma --reports-dir .\reports-trace trace `
  --query 'Diagnostica el conflicto y propone una secuencia verificable.' `
  --corpus-dir .\mi-corpus --store sqlite --provider mock
```

## API Publica Python

### Integracion post-RAG

```python
from gspgemma import GSPCompiler

result = GSPCompiler().compile_bundle(
    query="Which current rule supersedes the legacy rule?",
    evidence_bundle=my_exact_upstream_evidence_bundle,
)
print(result.task_projection_bundle)
print(result.validation)
```

La entrada valida primero contra `evidence.bundle`. La salida conserva
`CandidateBundle`, `CompilationBundle`, `ValidationReport`, `UncertaintyMap` y
`TaskProjectionBundle` exactos. Una entrada invalida lanza
`ContractValidationError`. La API no acepta `expected_claims` ni gold.

### Corpus local completo

```python
from pathlib import Path
from gspgemma import GSPCompiler

run = GSPCompiler().run_corpus(
    query="Plan the release gates using only supported evidence.",
    corpus_dir=Path("docs-corpus"),
    output_dir=Path("reports/run-001"),
    provider="mock",  # o "ollama"
    top_k=8,
)
print(run.answer["answer"])
print(run.report_path)
```

## Benchmark Reproducible

El benchmark se bloquea hasta que contratos y fixtures pasen en el mismo root:

```powershell
gspgemma --reports-dir .\reports-bench verify-upstream-hashes
gspgemma --reports-dir .\reports-bench validate-contracts
gspgemma --reports-dir .\reports-bench fixture-replay
gspgemma --reports-dir .\reports-bench benchmark `
  --dataset .\examples\qa_semantic_ceiling_heldout.json `
  --corpus-dir .\examples\semantic_ceiling_corpus `
  --store sqlite --provider ollama --model gemma4:e2b `
  --think off --top-k 8 --compiled-prompt-style reasoning `
  --modes rag,compiled
```

Un promedio no sustituye la inspeccion por fila. Revise `metrics.json`,
`benchmark_rows.jsonl`, prompts, evidencia, bundles y respuestas.

## Perfiles De Obligaciones

El wheel incorpora `default.yaml` y `gsp.yaml`:

```powershell
$env:GSPGEMMA_OBLIGATION_PROFILE='gsp'
# o una ruta YAML propia versionada
$env:GSPGEMMA_OBLIGATION_PROFILE='C:\perfiles\legal.yaml'
```

Los perfiles orientan obligaciones. No crean hechos, gold ni canon libre.

## Solucion De Problemas

| Sintoma | Accion |
| --- | --- |
| upstream ausente | defina `GSPGEMMA_UPSTREAM_ROOT` o use `upstream-bootstrap` |
| contrato/fixture falla | detenga benchmark y reponga el ZIP exacto |
| SQLite FTS5 falla | use Python 3.12 de `uv` y repita `doctor` |
| Ollama no responde | revise servidor, `ollama list`, modelo y `--base-url` |
| compiled omite informacion | inspeccione reasoning packet, decision log y sufficiency gate; use RAG si el paquete es insuficiente |
| citas dudosas | inspeccione quote y evidence ID; validez estructural no equivale a entailment |

## Limites

- GSP no es universalmente superior a RAG.
- El beneficio medido es particular a tareas multi-evidencia con vigencia,
  restricciones, evidencia negativa o planificacion.
- JSON Schema y citas validas no prueban correccion semantica.
- No se completo validacion humana independiente del gold; no es publicacion
  cientifica.
- `graph-compiled` es historico/experimental y no pertenece a la ruta 0.2.
