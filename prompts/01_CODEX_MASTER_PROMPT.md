# Master Prompt for Codex/Qwen

Actúa como ingeniero senior de IA y software. Vas a implementar `gsp-gemma-compiler`, un slice ejecutable y reducido derivado de una plataforma GSP mayor.

Objetivo del repo:
Demostrar que un modelo pequeño tipo Gemma responde mejor cuando recibe paquetes semánticos compilados, validados y trazables en vez de contexto crudo o RAG plano.

No implementes la plataforma completa. No implementes vertical agente, trading MT5, conectores, memoria larga, auth, UI ni runtime distribuido.

Implementa un paquete Python con CLI, tests y reportes.

Arquitectura obligatoria:

raw documents
  -> ingestion
  -> retrieval
  -> EvidenceBundle
  -> deterministic candidate extraction
  -> canonical compilation
  -> validation + contradiction scan
  -> TaskProjectionBundle
  -> Gemma/mock model answer
  -> benchmark report

Restricciones críticas:

1. El compilador canónico debe ser determinista o híbrido con núcleo determinista.
2. Un LLM libre no puede ser el árbitro primario de canonización.
3. La salida debe ser validable contra JSON Schema.
4. Deben existir tres modos comparables: raw, rag, compiled.
5. Debe existir mock model provider para CI sin GPU ni API keys.
6. Cada comando mayor debe escribir reportes bajo `reports/`.
7. El proyecto debe ser ejecutable localmente con datos de ejemplo.

Stack sugerido:

- Python 3.12
- uv
- pydantic
- jsonschema
- pyyaml
- typer
- rich
- rank_bm25 or SQLite FTS5
- sentence-transformers optional for dense retrieval
- pytest
- ruff

Estructura esperada:

src/gspgemma/
  __main__.py
  cli.py
  contracts/
  ingest/
  retrieval/
  compiler/
  models/
  evaluation/

examples/
  corpus/
  qa_gold.json

reports/
tests/

Comandos mínimos:

python -m gspgemma validate-contracts
python -m gspgemma fixture-replay
python -m gspgemma ingest examples/corpus
python -m gspgemma retrieve --query "..."
python -m gspgemma compile --query "..."
python -m gspgemma answer --mode raw|rag|compiled --query "..."
python -m gspgemma benchmark --dataset examples/qa_gold.json

Primero implementa la Fase 0 y Fase 1 solamente. No avances a retrieval hasta que tests y CLI funcionen.


Restricción heredada de current package y reforzada en current package:

- Implementa compatibilidad con harnesses y skills como documentación/workflow, no como sustituto del compilador.
- Si creas una skill, debe ordenar ejecutar comandos CLI y validar reportes; no debe pedirle al agente generar bundles manualmente.
- MCP queda diferido; si se documenta, debe usar herramientas tipadas con input/output schema.
- Agrega pruebas o checks que fallen si el compilador produce frames sin provenance o si ignora contradicciones básicas.


## Mandatory non-degradation clause

You must implement against `upstream_gsp_exact/core/gsp` as the canonical GSP source. Do not create reduced public schemas. Do not remove required fields from any GSP artifact. Do not reinterpret Semantic Compilation. If you need a simplified internal object, convert it into the exact upstream schema before writing reports. The benchmark is invalid unless all intermediate bundles validate against upstream schemas and relevant fixtures replay correctly.


## current package operational precedence

Before writing code, read root `AGENTS.md`, root `CODEX_HANDOFF.md`, `docs/10_OPERATIONAL_PRECEDENCE.md`, `docs/00_GSP_NON_DEGRADATION_CONTRACT.md`, `skills/gsp-gemma/SKILL.md` and `harnesses/HARNESS_CONTRACT.md`.

Treat `upstream_gsp_exact/core/gsp/**` as canonical schema/spec/ontology/fixture authority. Treat `upstream_gsp_exact/AGENTS.md` and `upstream_gsp_exact/CODEX_HANDOFF.md` as preserved upstream reference only, not as the active portfolio implementation plan.
