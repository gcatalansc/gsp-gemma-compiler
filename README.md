# GSP-Gemma Compiler

Executable implementation repo for the GSP-Gemma portfolio slice, derived from the canonical GSP contracts.

The goal is to demonstrate that a small Gemma-class model, or the CI-safe mock provider in this repository, can answer more traceably when raw context is first converted into validated semantic packets.

This is not the full Plataforma and not a generic RAG chatbot. It is a deterministic semantic-compilation slice with upstream schema validation, fixture replay, reports, tests, and a benchmark comparing `raw`, `rag`, `compiled`, and `graph-compiled` modes.

![Trace Explorer dashboard](docs/assets/trace-explorer-desktop.png)
![Trace Explorer Spanish dashboard](docs/assets/trace-explorer-bilingual-es.png)

## Pipeline

```text
raw documents
  -> ingestion
  -> retrieval
  -> EvidenceBundle
  -> deterministic candidate extraction
  -> canonical compilation
  -> ValidationReport + UncertaintyMap
  -> TaskProjectionBundle
  -> Gemma/mock answer
  -> benchmark report
```

## Canon Preservation

This repo intentionally contains operational copies of implementation workflow files such as `AGENTS.md`, `CODEX_HANDOFF.md`, `docs/`, `skills/`, `harnesses/`, `mcp/`, and `prompts/`. Those copies are part of the executable implementation workflow.

The original specification package is conserved separately at:

```text
../gsp_gemma_portfolio_slice_fix_04/gsp_gemma_portfolio_slice/
```

The canonical GSP source is preserved byte-for-byte in that external package under:

```text
upstream_gsp_exact/core/gsp/
```

The slice does not copy or reduce public schemas. It reads upstream schemas and fixtures from the external `upstream_gsp_exact` package, verifies the upstream hash manifest, and validates emitted GSP artifacts against the exact upstream contracts.

If the upstream package is stored somewhere else, set:

```bash
GSPGEMMA_UPSTREAM_ROOT=/absolute/path/to/upstream_gsp_exact
```

Operational scope is controlled by:

```text
AGENTS.md
CODEX_HANDOFF.md
docs/10_OPERATIONAL_PRECEDENCE.md
docs/00_GSP_NON_DEGRADATION_CONTRACT.md
skills/gsp-gemma/SKILL.md
harnesses/HARNESS_CONTRACT.md
```

The preserved files under the external `upstream_gsp_exact/AGENTS.md` and `upstream_gsp_exact/CODEX_HANDOFF.md` are upstream reference only. They are not the active implementation plan for this portfolio slice.

## Scope

Implemented:

- upstream hash verification;
- schema registry validation;
- contract fixture replay;
- Markdown/TXT ingestion;
- deterministic lexical retrieval;
- upstream-valid `EvidenceBundle`;
- deterministic candidate extraction for modal requirements;
- upstream-valid `CandidateBundle`, `CompilationBundle`, `ValidationReport`, and `UncertaintyMap`;
- provenance and basic contradiction guards;
- upstream-valid `TaskProjectionBundle`;
- compiled claim cards with supporting quotes, evidence IDs, and support hashes;
- offline graph index with provenance-backed nodes, edges, and compact graph task packets;
- CI-safe mock answer provider;
- Ollama local model provider for recruiter demos;
- SQLite FTS5 local RAG store;
- benchmark reports for `raw`, `rag`, `compiled`, and `graph-compiled`;
- pytest and ruff gates.

Out of scope:

- full Plataforma runtime;
- MT5 or trading vertical;
- external connectors;
- long-term memory;
- auth;
- distributed runtime;
- MCP server implementation.

## Setup

Use `uv` as the primary bootstrap:

```bash
uv sync
```

All commands below also work as `python -m gspgemma ...` when the virtual environment is active.

Reports default to `reports/`. Set `GSPGEMMA_REPORTS_DIR` to write command outputs somewhere else, or pass the global `--reports-dir` option before a subcommand for a single CLI invocation.

`upstream_gsp_exact/` must not be vendored into this implementation repo. Keep the spec package conserved separately and point to it with `GSPGEMMA_UPSTREAM_ROOT` if needed.

For a real local model demo, install Ollama and pull `gemma2:2b`. See `docs/LOCAL_MODEL_SETUP.md`.

## Demo Commands

Run the contract gates first:

```bash
uv run python -m gspgemma --help
uv run python -m gspgemma verify-upstream-hashes
uv run python -m gspgemma validate-contracts --schema-root upstream_gsp_exact/core/gsp/schemas
uv run python -m gspgemma fixture-replay --fixtures upstream_gsp_exact/core/gsp/fixtures/contracts
```

Run the executable pipeline on the example corpus:

```bash
uv run python -m gspgemma ingest examples/corpus
uv run python -m gspgemma graph-build examples/corpus
uv run python -m gspgemma retrieve --query "What must pass before benchmark execution?"
uv run python -m gspgemma compile --query "What must pass before benchmark execution?"
uv run python -m gspgemma project --query "What must pass before benchmark execution?"
uv run python -m gspgemma graph-retrieve --query "What must pass before benchmark execution?"
uv run python -m gspgemma answer --mode raw --provider mock --query "What must pass before benchmark execution?"
uv run python -m gspgemma answer --mode rag --provider mock --query "What must pass before benchmark execution?"
uv run python -m gspgemma answer --mode compiled --provider mock --query "What must pass before benchmark execution?"
uv run python -m gspgemma answer --mode graph-compiled --provider mock --query "What must pass before benchmark execution?"
uv run python -m gspgemma benchmark --dataset examples/qa_gold.json --provider mock
```

Inspect what is stored and trace one query end to end:

```bash
uv run python -m gspgemma inspect-corpus --corpus-dir examples/eval_corpus_v2 --store sqlite
uv run python -m gspgemma trace --query "How does a reviewer connect stored chunks, retrieved evidence, and final model prompts?" --corpus-dir examples/eval_corpus_v2 --store sqlite --provider mock
uv run python -m gspgemma ui --reports reports --build-only
```

To serve the interactive Trace Explorer locally, run `uv run python -m gspgemma ui --reports reports --port 7860` and open `http://127.0.0.1:7860/ui/index.html`.

Run the recruiter demo with SQLite RAG and Ollama:

```bash
uv run python -m gspgemma validate-contracts
uv run python -m gspgemma fixture-replay
uv run python -m gspgemma ingest examples/eval_corpus_v2 --store sqlite
uv run python -m gspgemma graph-build examples/eval_corpus_v2 --store sqlite
uv run python -m gspgemma inspect-corpus --corpus-dir examples/eval_corpus_v2 --store sqlite
uv run python -m gspgemma trace --query "How does a reviewer connect stored chunks, retrieved evidence, and final model prompts?" --corpus-dir examples/eval_corpus_v2 --store sqlite --provider ollama --model gemma2:2b
uv run python -m gspgemma benchmark --dataset examples/qa_gold_v2.json --corpus-dir examples/eval_corpus_v2 --store sqlite --provider ollama --model gemma2:2b
uv run python -m gspgemma benchmark-matrix --dataset examples/qa_gold_v2.json --corpus-dir examples/eval_corpus_v2 --store sqlite --provider ollama --models gemma2:2b,gemma3:4b,gemma4:e2b,gemma4:e4b --thinking-modes off,on --skip-missing-models
```

Run the Spanish variant into `reports-es/`:

```bash
uv run python -m gspgemma --reports-dir reports-es validate-contracts
uv run python -m gspgemma --reports-dir reports-es fixture-replay
uv run python -m gspgemma --reports-dir reports-es ingest examples/eval_corpus_v2_es --store sqlite
uv run python -m gspgemma --reports-dir reports-es graph-build examples/eval_corpus_v2_es --store sqlite
uv run python -m gspgemma --reports-dir reports-es inspect-corpus --corpus-dir examples/eval_corpus_v2_es --store sqlite
uv run python -m gspgemma --reports-dir reports-es trace --query "¿Cómo conecta un revisor los chunks almacenados, la evidencia recuperada y los prompts finales del modelo?" --corpus-dir examples/eval_corpus_v2_es --store sqlite --provider ollama --model gemma2:2b
uv run python -m gspgemma --reports-dir reports-es benchmark --dataset examples/qa_gold_v2_es.json --corpus-dir examples/eval_corpus_v2_es --store sqlite --provider ollama --model gemma2:2b
uv run python -m gspgemma ui --reports reports --build-only
```

`reports/ui/index.html` embeds both `reports/` and `reports-es/` when both directories
exist. Use the language selector in Trace Explorer to switch between English and
Español; the selected variant changes the query, stored DB chunks, retrieved evidence,
prompt sent to the model, answer payloads, and metrics.

Run local verification:

```bash
uv run pytest -q
uv run ruff check .
```

## CI

The GitHub Actions workflow in `.github/workflows/ci.yml` is intentionally CI-safe:

- uses Python 3.12 and `uv sync --frozen`;
- verifies the upstream hash manifest;
- validates the upstream schema registry;
- replays upstream contract fixtures;
- runs the portfolio SQLite benchmark with `--provider mock`;
- runs `pytest` and `ruff`;
- uploads generated CI reports as an artifact.

It does not require Ollama, GPUs, API keys, or network model calls. The Ollama/Gemma path is reserved for the local recruiter demo.

## Reports

Major commands write reports under `reports/`:

```text
reports/upstream_hashes.json
reports/contracts_validation.json
reports/fixture_replay.json
reports/corpus_index.json
reports/evidence_bundle.json
reports/candidate_bundle.json
reports/compilation_bundle.json
reports/validation_report.json
reports/uncertainty_map.json
reports/task_projection_bundle.json
reports/graph_index.json
reports/graph_index.md
reports/graph_retrieval.json
reports/answers_raw.json
reports/answers_rag.json
reports/answers_compiled.json
reports/answers_graph-compiled.json
reports/metrics.json
reports/comparison.csv
reports/benchmark.md
reports/model_runs.jsonl
reports/corpus_inspection.json
reports/corpus_inspection.html
reports/trace.json
reports/trace.html
reports/benchmark_traces/
reports/index.html
reports/ui/index.html
```

The Spanish run writes the same artifact family under `reports-es/`.

Current benchmark behavior with the tiny example corpus:

- `raw` answers without structured citations.
- `rag` answers with retrieved evidence citations.
- `compiled` answers from `TaskProjectionBundle` mandatory citations.
- `graph-compiled` answers from a compact Graph Task Packet with claim cards, path cards, conflict cards, and mandatory citations.
- `compiled` carries fewer input tokens than raw/RAG by sending claim cards instead of full chunks.
- `graph-compiled` keeps the rich graph offline and sends only the query-specific subgraph packet to the model.
- `compiled` claim cards expose the claim text, supporting quote, evidence ID, source ID, and support hash.
- multi-hop `compiled` claim cards are selected by query coverage and may include a secondary supporting quote.
- `small_model_efficiency_score`, `supported_claims_per_100_input_tokens`, `noise_filtering_gain`, and `prompt_workload_score` measure whether GSP helps a small model spend less prompt budget on cleanup and more on supported answers.
- `quality_score`, `certainty_score`, `metrics_by_difficulty`, and `complexity_stress` measure whether answer quality is preserved as questions move from easy to medium and hard.
- `benchmark-matrix` can compare Gemma 2/3/4 and thinking on/off under `reports/matrix/`.
- graph metrics measure node recall, edge support, path coverage, multi-hop path success, contradiction surfacing, and quality per 1k input tokens.
- contradiction clusters are counted in `metrics.json`, `comparison.csv`, and `benchmark.md`.

The benchmark metric definitions are documented in `docs/METRICS_PROFILE.md`.
The interview walkthrough is documented in `docs/DEMO_SCRIPT.md`.

`trace.html` is the main audit artifact for one question. It shows the retrieved chunks,
canonical bundles, prompt sent to the final model for `raw`, `rag`, `compiled`, and `graph-compiled`, provider
responses, citations, and row-level metrics.

## What To Inspect

For a recruiter walkthrough, inspect these artifacts in order:

1. `reports/ui/index.html`: interactive Trace Explorer for benchmark questions, mode tabs, prompts, answers, metrics, retrieved evidence, and stored chunks.
2. `reports/corpus_inspection.html`: documents and chunks stored in the local SQLite RAG database.
3. `reports/trace.html`: one query expanded end to end across `raw`, `rag`, `compiled`, and `graph-compiled`.
4. `reports/benchmark.md`: compact benchmark summary.
5. `reports/benchmark_traces/p1.html`: one benchmark question with the final prompt and answer per mode.
6. `reports/compilation_bundle.json`: upstream-valid semantic frames, provenance, validation, and contradiction clusters.
7. `reports/graph_index.json` and `reports/graph_retrieval.json`: offline graph nodes/edges and the selected compact subgraph.

The top of the Trace Explorer has an explicit audit path:

- `Query`: the selected benchmark question or trace query.
- `DB / Stored Data`: document and chunk counts plus a link to corpus inspection.
- `Prompt Sent To Model`: the exact final prompt preview for the selected mode plus a link to `model_runs.jsonl`.
- `Claims`: the compiled claim cards and unsupported claims for the selected `compiled` row.
- `Graph`: the compact Graph Task Packet for the selected `graph-compiled` row.
- `Metrics`: support, compression, workload, direct answer rate, and small-model efficiency for each mode.
- `Complexity`: filter by category, difficulty, model, and thinking mode in Trace Explorer.

Use the `English` / `Español` selector before inspecting those cards. In Spanish mode,
the audit path shows `Consulta`, `BD / Datos Almacenados`, and `Prompt Enviado Al
Modelo`, backed by `examples/eval_corpus_v2_es`, `examples/qa_gold_v2_es.json`, and
`reports-es/`.

The compiler stages do not use hidden LLM prompts. Ingestion, retrieval, candidate extraction,
claim card compilation, validation, and projection are deterministic code paths. The visible
prompt appears only at the final answer step, and the UI shows that prompt for every mode.

The main portfolio benchmark uses `examples/eval_corpus_v2` and `examples/qa_gold_v2.json`.
That fixture contains 18 documents, more than 80 chunks, and 24 categorized questions covering
direct lookup, multi-hop, contradiction, insufficient evidence, negative constraints, version
conflicts, security, and observability.

The Spanish benchmark mirrors the same structure with `examples/eval_corpus_v2_es` and
`examples/qa_gold_v2_es.json`. The deterministic compiler includes Spanish modal-pattern
support for requirements such as `debe`, `deben`, `no debe`, and `tiene que`.

## Non-Degradation Rules

The compiler is allowed to be small, but emitted GSP artifacts must stay contractually complete:

```text
EvidenceBundle
CandidateBundle
CompilationBundle
ValidationReport
UncertaintyMap
TaskProjectionBundle
```

The implementation must not:

- modify `upstream_gsp_exact/**`;
- create reduced local public schemas that shadow upstream schemas;
- remove required fields from GSP artifacts;
- manually synthesize canonical bundles in documentation or skills;
- use an unconstrained LLM as the primary canonical compiler;
- run benchmark when contract validation or fixture replay has failed.
