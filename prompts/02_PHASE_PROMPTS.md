# Phase Prompts for Codex/Qwen

## Phase 0 — Bootstrap

Implementa el scaffold inicial de `gsp-gemma-compiler`.

Requisitos:
- Python 3.12 con `pyproject.toml` usando uv.
- Paquete bajo `src/gspgemma`.
- CLI con Typer en `src/gspgemma/cli.py`.
- Entry point `python -m gspgemma`.
- Comandos stub: validate-contracts, fixture-replay, ingest, retrieve, compile, answer, benchmark.
- Tests mínimos para confirmar que CLI responde.
- Ruff y pytest configurados.
- README inicial con tesis y quickstart.

No implementes lógica real todavía. Solo scaffold limpio y testeable.

## Phase 1 — Contract validation

Implementa la capa de contratos.

Requisitos:
- Cargar schemas JSON desde `contracts/upstream/gsp/`.
- Validar Draft 2020-12 con `jsonschema`.
- Cargar YAML/JSON fixtures.
- Implementar `validate-contracts`.
- Implementar `fixture-replay` con fixtures válidos e inválidos mínimos.
- Escribir `reports/contracts_validation.json` y `reports/fixture_replay.json`.
- Tests unitarios para schema válido, schema inválido, fixture válido, fixture inválido.

No implementes retrieval ni compilación todavía.

## Phase 2 — Ingestion + retrieval

Implementa ingesta y retrieval.

Requisitos:
- Soportar `.md` y `.txt`.
- Chunking por headings y párrafos.
- BM25 lexical retrieval.
- Dense retrieval opcional con fallback determinista si sentence-transformers no está disponible.
- RRF fusion para combinar lexical/dense.
- Generar `EvidenceBundle` compatible con el contrato local.
- Comandos `ingest` y `retrieve`.
- Reportes: `reports/corpus_index.json`, `reports/evidence_bundle.json`.
- Tests para chunking, ranking, RRF y estructura del EvidenceBundle.

## Phase 3 — Deterministic compiler

Implementa compilación semántica determinista.

Requisitos:
- Extraer candidates desde evidence con patrones normativos.
- Capturar subject, predicate, object, modality, evidence_id, source_uri, span.
- Canonicalizar entidades con reglas deterministas: lower, singularización simple, aliases config, normalización de whitespace.
- Deduplicar candidates equivalentes.
- Detectar contradicciones básicas: must vs must not, required vs prohibited.
- Generar CandidateBundle, CompilationBundle, ValidationReport y UncertaintyMap.
- Comando `compile`.
- Tests sobre claims válidos, duplicados, contradicción y unsupported claim.

## Phase 4 — Task projection + model runner

Implementa proyección de tarea y generación.

Requisitos:
- Construir TaskProjectionBundle compacto.
- Modo raw: prompt con contexto bruto.
- Modo rag: prompt con top-k chunks.
- Modo compiled: prompt con claims verificados, incertidumbres y reglas de respuesta.
- Model provider interface.
- Mock provider determinista para tests.
- Ollama provider opcional para Gemma.
- Comando `answer --mode raw|rag|compiled`.
- Reportes por modo bajo `reports/answers_<mode>.json`.

## Phase 5 — Benchmark

Implementa benchmark comparativo.

Requisitos:
- Dataset JSON con preguntas, expected_claims y relevant_sources.
- Ejecutar raw/rag/compiled por cada pregunta.
- Medir citation_validity, unsupported_claim_rate, context_compression_ratio, input_token_count y latency_ms.
- Generar `reports/metrics.json`, `reports/comparison.csv`, `reports/benchmark.md`.
- README debe mostrar tabla de resultados.
- Tests para métricas y generación de reportes.


## Phase 6 — Harnesses, skill and MCP draft

Actualiza el repo para hacerlo operable por agentes sin degradar GSP.

Requisitos:
- Crear `harnesses/HARNESS_CONTRACT.md` con comandos, reportes y pass/fail rules.
- Crear `skills/gsp-gemma/SKILL.md` con workflow para Codex/Qwen.
- Crear `mcp/MCP_SURFACE_DRAFT.md` dejando MCP como fase diferida.
- Actualizar README con la relación: skills = workflow, MCP/tools = capacidades, harnesses = validación, GSP = semántica/compilación.
- Prohibir explícitamente que una skill genere bundles manualmente.
- Tests deben seguir verdes.

Gate:
```bash
python -m gspgemma benchmark --dataset examples/qa_gold.json --provider mock
pytest -q
ruff check .
```


## Cross-phase invariant

Every phase must preserve exact upstream GSP contracts. If a generated file introduces a local public schema for a GSP artifact, reject it unless it is byte-compatible or generated directly from the upstream schema. Any missing advanced capability must be represented as explicit deferred status in upstream-compatible reports, not by deleting fields.
