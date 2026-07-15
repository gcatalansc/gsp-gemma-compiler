# GSP-Gemma Compiler

Executable implementation repo for the GSP-Gemma portfolio slice, derived from the canonical GSP contracts.

The goal is to demonstrate that a small Gemma-class model, or the CI-safe mock provider in this repository, can answer more traceably when raw context is first converted into validated semantic packets.

This is not the full Plataforma and not a generic RAG chatbot. It is a deterministic semantic-compilation slice with upstream schema validation, fixture replay, reports, tests, and a benchmark comparing `raw`, `rag`, `compiled`, and `graph-compiled` modes.

## Current Portfolio Claim

GSP does not replace RAG universally. The current release demonstrates a narrower,
measured advantage: a deterministic router can invoke compiled packets for noisy,
obsolete, contradictory, citation-sensitive evidence and otherwise retain RAG.

Gemma 4 E2B, 20 natural noisy-corpus questions, provider-reported token counts:

| Mode | quality | content | claim support | unsupported | total tokens | pipeline ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| RAG | 0.729 | 0.678 | 0.825 | 0.175 | 668.8 | 5697.0 |
| forced compiled | 0.716 | 0.599 | 0.935 | 0.065 | 1573.8 | 6863.3 |
| router auto | 0.752 | 0.651 | 0.938 | 0.063 | 982.9 | 5884.5 |

The advantage is answer safety and traceability, not lower token use or universally
better prose. See `docs/PORTFOLIO_RELEASE_V1_FINDINGS.md`.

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
- compiled v3 answer plan with question slots, required answer units, answer skeleton,
  citation bindings, and deterministic finalization without `expected_claims`;
- compiled claim cards with supporting quotes, canonical answers, evidence IDs, source IDs,
  local context, modality, and support hashes;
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

For a real local model demo, install Ollama and pull `gemma4:e2b` and `gemma4:e4b`. See `docs/LOCAL_MODEL_SETUP.md`.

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

For one-click local human review on Windows, double-click `LAUNCH_HUMAN_REVIEW.cmd`.
It builds the blind A/B review page, starts a local server, and opens the browser.
Details: `docs/HUMAN_REVIEW_ONE_CLICK.md`.

Run the recruiter demo with SQLite RAG and Ollama:

```bash
uv run python -m gspgemma validate-contracts
uv run python -m gspgemma fixture-replay
uv run python -m gspgemma ingest examples/eval_corpus_v2 --store sqlite
uv run python -m gspgemma graph-build examples/eval_corpus_v2 --store sqlite
uv run python -m gspgemma inspect-corpus --corpus-dir examples/eval_corpus_v2 --store sqlite
uv run python -m gspgemma trace --query "How does a reviewer connect stored chunks, retrieved evidence, and final model prompts?" --corpus-dir examples/eval_corpus_v2 --store sqlite --provider ollama --model gemma4:e2b --think auto
uv run python -m gspgemma benchmark --dataset examples/qa_gold_v2.json --corpus-dir examples/eval_corpus_v2 --store sqlite --provider ollama --model gemma4:e2b --think auto
uv run python -m gspgemma benchmark-matrix --dataset examples/qa_gold_v2.json --corpus-dir examples/eval_corpus_v2 --store sqlite --provider ollama --models gemma4:e2b,gemma4:e4b --thinking-modes off,on
```

Run the development/planning benchmark separately:

```bash
uv run python -m gspgemma --reports-dir reports-development-e2b-v4 validate-contracts
uv run python -m gspgemma --reports-dir reports-development-e2b-v4 fixture-replay
uv run python -m gspgemma --reports-dir reports-development-e2b-v4 benchmark --dataset examples/qa_development.json --corpus-dir examples/eval_corpus_v2 --store sqlite --provider ollama --model gemma4:e2b --think auto --top-k 8
uv run python -m gspgemma --reports-dir reports-development-e4b-v4 validate-contracts
uv run python -m gspgemma --reports-dir reports-development-e4b-v4 fixture-replay
uv run python -m gspgemma --reports-dir reports-development-e4b-v4 benchmark --dataset examples/qa_development.json --corpus-dir examples/eval_corpus_v2 --store sqlite --provider ollama --model gemma4:e4b --think auto --top-k 8
uv run python -m gspgemma --reports-dir reports-development-e2b-v4 ui --reports reports-development-e2b-v4 --build-only
```

`examples/qa_gold_v2.json` is the factual precision benchmark. `examples/qa_development.json`
is the development benchmark: 66 hard questions classified as `development`, each with
5+ expected post-hoc claims across multiple sources. The requested robustness plan asked for
60 rows, but the exact per-type distribution sums to 66; the repository follows the exact
auditable distribution. It covers implementation planning,
end-to-end audit, failure diagnosis, fix prioritization, recruiter explanation,
insufficient evidence, route comparison, constrained decisions, multi-stage plans, and
version/contradiction review.

Keep the two narratives separate:

- factual QA: RAG can remain stronger on short direct questions;
- development/planning QA: compiled is expected to help when the model must follow
  required answer units, preserve citations, and synthesize a structured plan.

Run the Spanish variant into `reports-es/`:

```bash
uv run python -m gspgemma --reports-dir reports-es validate-contracts
uv run python -m gspgemma --reports-dir reports-es fixture-replay
uv run python -m gspgemma --reports-dir reports-es ingest examples/eval_corpus_v2_es --store sqlite
uv run python -m gspgemma --reports-dir reports-es graph-build examples/eval_corpus_v2_es --store sqlite
uv run python -m gspgemma --reports-dir reports-es inspect-corpus --corpus-dir examples/eval_corpus_v2_es --store sqlite
uv run python -m gspgemma --reports-dir reports-es trace --query "¿Cómo conecta un revisor los chunks almacenados, la evidencia recuperada y los prompts finales del modelo?" --corpus-dir examples/eval_corpus_v2_es --store sqlite --provider ollama --model gemma4:e2b --think auto
uv run python -m gspgemma --reports-dir reports-es benchmark --dataset examples/qa_gold_v2_es.json --corpus-dir examples/eval_corpus_v2_es --store sqlite --provider ollama --model gemma4:e2b --think auto
uv run python -m gspgemma ui --reports reports --build-only
```

Run robustness checks into dedicated report roots:

```bash
uv run python -m gspgemma --reports-dir reports-robustness-audit robustness-audit --dataset examples/qa_development.json --corpus-dir examples/eval_corpus_v2
uv run python -m gspgemma --reports-dir reports-robustness-topk robustness-topk --dataset examples/qa_development.json --corpus-dir examples/eval_corpus_v2 --provider mock --models mock --top-k-values 3,5,8,12,20 --store sqlite
uv run python -m gspgemma --reports-dir reports-robustness-ablation robustness-ablation --dataset examples/qa_development.json --corpus-dir examples/eval_corpus_v2 --provider mock --model mock --store sqlite --top-k 8
uv run python -m gspgemma --reports-dir reports-robustness-stats-v4 robustness-stats --reports reports-development-e2b-v4,reports-development-e4b-v4
uv run python -m gspgemma --reports-dir reports-robustness-v4-audit robustness-v4-audit --dataset examples/qa_development.json --reports reports-development-e2b-v4,reports-development-e4b-v4 --baseline-reports reports-development-e2b-v3,reports-development-e4b-v3
uv run python -m gspgemma --reports-dir reports-robustness-cross-model-pairwise robustness-cross-model --dataset examples/qa_development.json --corpus-dir examples/eval_corpus_v2 --provider ollama --models qwen3:4b,llama3.2:3b,phi4-mini:latest --top-k 8 --timeout 300 --skip-missing-models

# Partial stratified smoke when a local model is too slow for the full 66-row suite.
uv run python -m gspgemma --reports-dir reports-robustness-cross-model-smoke robustness-cross-model --dataset examples/qa_development.json --corpus-dir examples/eval_corpus_v2 --provider ollama --models qwen3:4b,phi4-mini:latest --top-k 8 --timeout 600 --max-questions 10 --skip-missing-models

uv run python -m gspgemma --reports-dir reports-cross-model-summary-v4 robustness-cross-model-summary --reports reports-cross-llama32-v4,reports-cross-qwen3-timeout-v4,reports-cross-phi4-mini-timeout-v4
uv run python -m gspgemma --reports-dir reports-human-eval-release-v1 human-eval-pack --source-report reports-release-run-v1 --sample-size 20
uv run python -m gspgemma --reports-dir reports-robustness-es spanish-lexicon-audit
uv run python -m gspgemma --reports-dir reports-robustness-es spanish-development-robustness --dataset examples/qa_development_es.json --corpus-dir examples/eval_corpus_v2_es --provider mock --store sqlite --top-k 8
```

The robustness plan is documented in `docs/ROBUSTNESS_VALIDATION_PLAN.md`. The recruiter
narrative is documented in `docs/DEMO_NARRATIVE_RECRUITER.md`.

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
reports/REPORT_COMPILED_SUPERIORITY.md
reports/REPORT_QUESTION_DEPTH_AUDIT.md
reports/REPORT_DEVELOPMENT_SIGNAL_AUDIT.md
reports/REPORT_DEVELOPMENT_SIGNAL_DEEP_AUDIT.md
reports/REPORT_EXPECTED_SUPPORT_GAP_ANALYSIS.md
reports/REPORT_DATASET_ROBUSTNESS_AUDIT.md
reports/REPORT_TOPK_SENSITIVITY.md
reports/REPORT_COMPILED_ABLATION.md
reports/REPORT_STATISTICAL_ROBUSTNESS.md
reports/REPORT_CROSS_MODEL_GENERALIZATION.md
reports/REPORT_HUMAN_BLIND_EVAL.md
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
- `compiled` compresses evidence text, but its full provider prompt can exceed RAG after
  instructions and answer-plan structure are included. Release claims use provider total
  tokens, not projected-context estimates.
- `graph-compiled` keeps the rich graph offline and sends only the query-specific subgraph packet to the model.
- `compiled` claim cards expose the claim text, canonical answer text, supporting quote,
  evidence ID, source ID, local context, modality, and support hash.
- multi-hop `compiled` claim cards are selected by answer-slot coverage and may include a
  secondary supporting quote.
- `structured_output_validity`, `answer_unit_coverage_rate`, and
  `post_answer_verifier_pass_rate` measure whether the final answer obeys the compiled
  answer plan. `answer_unit_coverage_rate` is `N/A` for RAG in human-facing reports
  because RAG does not emit `answer_units`; the JSON keeps `0.0` for legacy numeric
  compatibility.
- `small_model_efficiency_score`, `supported_claims_per_100_input_tokens`, `noise_filtering_gain`, and `prompt_workload_score` measure whether GSP helps a small model spend less prompt budget on cleanup and more on supported answers.
- `quality_score`, `certainty_score`, `metrics_by_difficulty`, and `complexity_stress` measure whether answer quality is preserved as questions move from easy to medium and hard.
- `REPORT_QUESTION_DEPTH_AUDIT.md` explains whether the benchmark is dominated by short factual answers or includes long-form development/planning questions.
- `REPORT_DEVELOPMENT_SIGNAL_AUDIT.md` audits development/planning questions, reports
  compiled vs RAG wins, and states whether the comparable runtime passed
  anti-gold-leakage (bloqueo de fuga de datos esperados/gold).
- `REPORT_DEVELOPMENT_SIGNAL_DEEP_AUDIT.md` compares Gemma 4 E2B/E4B consistency,
  lists critical rows where RAG wins or ties, and states what the result does not prove.
- `REPORT_EXPECTED_SUPPORT_GAP_ANALYSIS.md` explains missed expected claims by
  retrieval, extraction, selection, answer/citation, semantic paraphrase, granularity,
  and planner-gap causes.
- `REPORT_DATASET_ROBUSTNESS_AUDIT.md`, `REPORT_TOPK_SENSITIVITY.md`,
  `REPORT_COMPILED_ABLATION.md`, `REPORT_STATISTICAL_ROBUSTNESS.md`,
  `REPORT_CROSS_MODEL_GENERALIZATION.md`, and `REPORT_HUMAN_BLIND_EVAL.md`
  test robustness rather than headline quality alone.
- `REPORT_DEVELOPMENT_V4_INTERPRETATION_AUDIT.md` explains why expected-support
  changed from v3 to v4, documents quality-delta compression, lists every row
  where RAG beats `compiled`, and adjusts the model-size narrative: v4 shows
  `compiled` benefits stronger instruction following; it does not prove
  independence from model size.
- `REPORT_CROSS_MODEL_PAIRWISE.md` is the recommended external-family portability
  report while `graph-compiled` is paused: it compares only RAG vs `compiled`.
- `REPORT_STATISTICAL_ROBUSTNESS.md` uses 1000 paired bootstrap iterations,
  a 95% confidence interval, `ci_low > 0` as the strong quality gate, and
  leave-one-out influence checks so the result is not explained by 2-3 rows.
- `REPORT_COMPILED_ABLATION.md` treats `compiled_no_blueprint` as a specific
  evaluator-alignment check. If automatic quality drops but blind human
  preference does not, the blueprint gain should not be presented as product value.
- `REPORT_STAGE12_CEILING_TEST.md` compares `compiled_marginal_packer`,
  `compiled_old_selector`, RAG and `router_auto` to decide whether the selector
  ceiling is correctable or structural.
- `REPORT_HUMAN_BLIND_EVAL.md` samples by `development_type`, not by whether
  `compiled` won. With the v3 20-row source it produces 20 pairs; with the v4
  66-row benchmark it can produce the intended 30-pair package.
- `REPORT_SPANISH_VERSION_LEXICON_AUDIT.md` is a prerequisite for Spanish
  development robustness. If it fails, the Spanish benchmark is blocked because
  the result would mix extractor coverage failure with architecture failure.
- `benchmark-matrix` compares Gemma 4 E2B/E4B and thinking on/off under `reports/matrix/`.
- graph metrics measure node recall, edge support, path coverage, multi-hop path success, contradiction surfacing, and quality per 1k input tokens.
- contradiction clusters are counted in `metrics.json`, `comparison.csv`, and `benchmark.md`.

The benchmark metric definitions are documented in `docs/METRICS_PROFILE.md`.
The interview walkthrough is documented in `docs/DEMO_SCRIPT.md`.

`trace.html` is the main audit artifact for one question. It shows the retrieved chunks,
canonical bundles, prompt sent to the final model for `raw`, `rag`, `compiled`, and `graph-compiled`, provider
responses, citations, and row-level metrics.

## What To Inspect

For a recruiter walkthrough, inspect these artifacts in order:

1. `reports-release/gsp-gemma-v1/release_manifest.json`: frozen code, dataset, corpus, prompt, and report hashes.
2. `reports-release/gsp-gemma-v1/release_rows.jsonl`: query, evidence, prompt, answer, citations, metrics, and selector decisions.
3. `reports-release/gsp-gemma-v1/REPORT_ROUTER_RELEASE_EVALUATION.md`: every RAG/compiled routing decision and reason.
4. `reports/ui/index.html`: interactive Trace Explorer for benchmark questions, mode tabs, prompts, answers, metrics, retrieved evidence, and stored chunks.

The remaining report directories below are historical experiments and diagnostics. They
must not be presented as the current release claim:

2. `reports/corpus_inspection.html`: documents and chunks stored in the local SQLite RAG database.
3. `reports/trace.html`: one query expanded end to end across `raw`, `rag`, `compiled`, and `graph-compiled`.
4. `reports/benchmark.md`: compact benchmark summary.
5. `reports/REPORT_COMPILED_SUPERIORITY.md`: compiled vs RAG gate table and row pairing.
6. `reports/REPORT_QUESTION_DEPTH_AUDIT.md`: evidence of whether the dataset tests short answers or development-style synthesis.
7. `reports/REPORT_DEVELOPMENT_SIGNAL_AUDIT.md`: development/planning signal, compiled vs RAG wins, and anti-gold-leakage status.
8. `reports/REPORT_DEVELOPMENT_SIGNAL_DEEP_AUDIT.md`: E2B/E4B consistency and critical RAG win/tie rows.
9. `reports/REPORT_EXPECTED_SUPPORT_GAP_ANALYSIS.md`: why expected support can trail claim support.
10. `reports-robustness-v4-audit/REPORT_DEVELOPMENT_V4_INTERPRETATION_AUDIT.md`: v4 expected-support comparability, delta compression, all RAG-win rows, and model-size/instruction-following interpretation.
11. `reports-robust-external-summary-pairwise-v13/REPORT_CROSS_MODEL_PAIRWISE_SUMMARY.md`: external Technical/Policy/Noisy corpora, Gemma 4 E2B, pairwise `rag` vs `compiled`.
12. `reports-robustness-es-e2b-v13/REPORT_SPANISH_DEVELOPMENT_ROBUSTNESS.md`: Spanish development/planning robustness with real Gemma 4 E2B.
13. `docs/COMPILED_PIPELINE_DEEP_AUDIT_v1.md`: professional audit of the compiled pipeline, bottlenecks, and non-speculative improvement plan.
14. `reports-model-readiness-v1/REPORT_MODEL_READINESS.md`: local 5+ model readiness matrix and proposed benchmark tiers.
15. `reports-robustness-*/REPORT_*.md`: dataset robustness, top-k sensitivity, ablations, statistics, and human blind evaluation.
16. `reports/benchmark_traces/p1.html`: one benchmark question with the final prompt and answer per mode.
17. `reports/compilation_bundle.json`: upstream-valid semantic frames, provenance, validation, and contradiction clusters.
18. `reports/graph_index.json` and `reports/graph_retrieval.json`: offline graph nodes/edges and the selected compact subgraph.

The top of the Trace Explorer has an explicit audit path:

- `Query`: the selected benchmark question or trace query.
- `DB / Stored Data`: document and chunk counts plus a link to corpus inspection.
- `Prompt Sent To Model`: the exact final prompt preview for the selected mode plus a link to `model_runs.jsonl`.
- `Claims`: the compiled claim cards and unsupported claims for the selected `compiled` row.
- `Plan`: the compiled answer plan, required units, skeleton, finalizer state, and verifier output.
- `Graph`: the compact Graph Task Packet for the selected `graph-compiled` row.
- `Metrics`: support, compression, workload, direct answer rate, and small-model efficiency for each mode.
- `Complexity`: filter by category, difficulty, model, and thinking mode in Trace Explorer.
- `Development Audit`: wins/losses by `development_type`, critical RAG win/tie rows,
  and links to the deep signal audit and expected-support gap analysis.
- `Robustness`: dataset size, bootstrap delta, top-k sensitivity, ablations,
  cross-model conclusion, and human-eval package status when those reports exist.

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

The development benchmark uses the same corpus with `examples/qa_development.json`. It adds
66 longer questions that require publication planning, reviewer workflow design, local Gemma
evaluation planning, unsafe evidence handling, failure diagnosis, prioritization, route
comparison, scope decisions, version/contradiction review, and recruiter-demo narrative
synthesis.

The Spanish benchmark mirrors the same structure with `examples/eval_corpus_v2_es` and
`examples/qa_gold_v2_es.json`. The deterministic compiler includes Spanish modal-pattern
support for requirements such as `debe`, `deben`, `no debe`, and `tiene que`.
The current Spanish development robustness run is `reports-robustness-es-e2b-v13`:
Gemma 4 E2B, 20 Spanish development/planning questions, pairwise `rag` vs `compiled`,
with `compiled` winning 15/20 rows.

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
