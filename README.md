# GSP-Gemma Compiler

Capa de compilación semántica posterior a RAG para modelos locales pequeños.
Convierte chunks recuperados en hechos, relaciones, restricciones, vigencia y
gaps trazables, y emite contratos GSP exactos antes de llamar al modelo.

No afirma que compiled reemplace universalmente a RAG. La evidencia publicada
se limita a razonamiento multi-evidencia con Gemma 4 E2B y a un simulador
agéntico experimental separado.

La última release es `v0.3.1`, un parche de alineación con la especificación
integral GSP 0.3.0. Su corrida `development` separada cubre `act`, `plan`,
`clarify`, `abstain` y `escalate` sin alterar los resultados congelados de
0.2.0 ni el comportamiento de 0.3.0.

## Navegación Principal

| Quiero... | Abrir |
| --- | --- |
| **Probar** la demo en cinco minutos | [Guía de uso en español](docs/USER_GUIDE_ES.md) |
| **Integrar** GSP después de mi RAG | [API post-RAG](docs/USER_GUIDE_ES.md#api-pública-python) |
| **Entender** el algoritmo completo | [Especificación técnica 0.2](docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md) |
| **Auditar** métricas y límites | [Resultados vigentes](docs/CURRENT_RESULTS.md), [referencia de métricas](docs/METRICS_REFERENCE.md) y [reproducibilidad](docs/REPRODUCIBILITY.md) |

El [índice documental](docs/README.md) separa documentación vigente de historia.
La especificación canónica completa está en
[`gsp-spec`](https://github.com/gcatalansc/gsp-spec), no duplicada aquí.

## Demo En Cinco Minutos

Requisitos: Python 3.12 y `uv`. No necesita GPU, API key ni Ollama.

```powershell
git clone https://github.com/gcatalansc/gsp-gemma-compiler.git
cd gsp-gemma-compiler
uv sync --frozen

uv run gspgemma --reports-dir .\bootstrap-reports upstream-bootstrap `
  --source https://github.com/gcatalansc/gsp-spec/releases/download/gsp-exact-2026.08.23/gsp-exact-2026.08.23.zip `
  --target ..\upstream_gsp_exact
$env:GSPGEMMA_UPSTREAM_ROOT=(Resolve-Path ..\upstream_gsp_exact).Path

uv run gspgemma init .\demo-gsp
uv run gspgemma --reports-dir .\demo-reports doctor --provider mock
uv run gspgemma --reports-dir .\demo-reports demo `
  --workspace .\demo-gsp --provider mock
```

Abra `demo-reports/demo.html`. Muestra consulta, evidencia, bundles exactos,
prompt enviado, respuesta y gates.

Con Gemma 4 mediante Ollama:

```powershell
uv run gspgemma --reports-dir .\demo-reports-gemma demo `
  --workspace .\demo-gsp --provider ollama --model gemma4:e2b `
  --think off --timeout 180
```

Los modelos de portfolio son `gemma4:e2b` y `gemma4:e4b`. El dataset amplio de
referencia permanece en `examples/qa_gold_v2.json` y `examples/eval_corpus_v2`
(18 documentos y 24 preguntas categorizadas).

## API Post-RAG

```python
from gspgemma import GSPCompiler

result = GSPCompiler().compile_bundle(
    query="Which current rule supersedes the legacy rule?",
    evidence_bundle=my_exact_evidence_bundle,
)

assert result.validation["status"] == "pass"
projection = result.task_projection_bundle
```

La API valida `EvidenceBundle`, `CandidateBundle`, `CompilationBundle`,
`ValidationReport`, `UncertaintyMap` y `TaskProjectionBundle` contra schemas
exactos. No acepta gold de evaluación en runtime.

## Arquitectura Ejecutada

```text
raw documents
  -> paragraphs + offline semantic sidecar
  -> SQLite FTS5 retrieval
  -> exact EvidenceBundle
  -> deterministic claim extraction
  -> exact canonical compilation
  -> provenance + contradiction + uncertainty validation
  -> reasoning contract without gold
  -> marginal proposition/relation packing
  -> exact TaskProjectionBundle
  -> sufficiency gate + RAG/compiled router
  -> compact reasoning packet
  -> Gemma 4 or mock
  -> row-level trace and benchmark report
```

RAG y compiled reciben los mismos chunks. El compilador no utiliza prompts LLM ocultos
para canonizar ni deja a un LLM libre decidir el canon.

Para tareas agénticas, GSP no se limita a envolver RAG: compila evidencia,
estado, permisos, prohibiciones, precondiciones y dependencias en una ruta
determinista antes del modelo. El modelo redacta o propone dentro de esa ruta;
el finalizador no puede ampliar su autoridad y los efectos se validan solo en
el simulador.

## Evidencia Vigente

Held-out semántico, 20 preguntas, Gemma 4 E2B, thinking off:

| Métrica | RAG | Compiled | Lectura |
| --- | ---: | ---: | --- |
| calidad agregada | 0.699 | 0.736 | delta inconcluso |
| calidad de contenido | 0.673 | 0.752 | +0.079; IC95 [+0.004,+0.165] |
| soporte esperado | 0.450 | 0.525 | delta inconcluso |
| tokens de entrada seleccionada | 370.5 | 158.9 | 57% menos |
| tokens de salida | 280.1 | 123.9 | 56% menos |
| latencia total | 7920 ms | 5502 ms | menor en esta corrida |

Victorias/empates/pérdidas por calidad de contenido: `12/1/7`. Claim support y
unsupported no mejoraron de forma concluyente. La lectura completa, incluida la
ruta agéntica y sus gates fallidos, está en [CURRENT_RESULTS](docs/CURRENT_RESULTS.md).

## Autoridad Exacta

La autoridad externa y read-only es:

```text
upstream_gsp_exact/core/gsp/
upstream_gsp_exact/core/gsp/schemas
```

The slice does not copy or reduce public schemas. El tag fijado es
`gsp-exact-2026.08.23`; `upstream.lock.json` verifica SHA256 del ZIP y del
manifiesto. Use `GSPGEMMA_UPSTREAM_ROOT` para seleccionar un root provisionado.

## Contratos Y Checks Locales

```powershell
uv run python -m gspgemma verify-upstream-hashes
uv run python -m gspgemma validate-contracts
uv run python -m gspgemma fixture-replay
uv run python -m gspgemma ingest examples/corpus
uv run python -m gspgemma retrieve --query "What must pass before benchmark execution?"
uv run python -m gspgemma compile --query "What must pass before benchmark execution?"
uv run python -m gspgemma project --query "What must pass before benchmark execution?"
uv run python -m gspgemma answer --mode compiled --provider mock --query "What must pass before benchmark execution?"
uv run python -m gspgemma benchmark --dataset examples/qa_gold.json --provider mock
uv run python -m gspgemma ui --reports reports --build-only
uv run pytest -q
uv run ruff check .
```

Use `GSPGEMMA_REPORTS_DIR` o `--reports-dir` para aislar resultados.

## Alcance Y Límites

La evidencia compacta activa vive en `reports-release/v0.3.0/` y
`reports-release/v0.3.1/`. La evidencia
congelada de v0.2.0 fue preservada fuera del repositorio en
`G-GSP-Archive/releases/gsp-gemma-compiler/v0.2.0`; no es una dependencia del
runtime ni se modifica desde este repositorio.

Incluye ingesta local, FTS5, bundles exactos, compilación determinista,
provenance, contradicciones básicas, proyección, router, mock/Ollama, trazas,
benchmarks y distribución Python.

Excluye plataforma completa, herramientas reales, MT5, conectores, memoria
larga, auth y runtime distribuido. MCP server implementation está diferida; el
contrato MCP preservado es documentación, no sustituto del compilador.
`graph-compiled` permanece pausado. La revisión humana independiente y la
portabilidad cross-model no están demostradas.

## English Summary

GSP-Gemma Compiler is an exact-contract semantic layer after RAG. It turns the
same retrieved chunks into provenance-backed facts, typed relations, constraints
and evidence gaps before a small local model generates an answer. The frozen
Gemma 4 E2B result shows a bounded content-quality and compression signal, not
universal superiority over RAG. Start with the Spanish user guide, the complete
technical specification and the current-results report linked above.

MIT licensed implementation. The canonical specification uses the licensing
policy published by `gsp-spec`; see [NOTICE](NOTICE.md).
