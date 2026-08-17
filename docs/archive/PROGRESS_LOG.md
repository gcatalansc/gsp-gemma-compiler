> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# Progress Log

Persistent external memory for this project. Update this file whenever project state changes materially and before any context-compaction handoff.

## 2026-06-08

### Current Status

- Repository initialized at `gsp_gemma_portfolio_slice`.
- Current branch: `master`.
- Latest completed commit before eval corpus v2 hardening work: `3bce4e0 feat: surface query db and prompt audit path`.
- Working tree was clean before eval corpus v2 hardening work.
- This file is now the persistent external memory for project progress and must be updated before context compaction or handoff.
- Phase 0/1 is implemented: Python package scaffold, CLI, upstream hash verification, schema validation, contract fixture replay, non-degradation guards, tests, sample examples, and generated reports.
- Phases 2-5 are implemented: ingestion, retrieval, deterministic compilation, projection, mock answers, and benchmark reports.
- Local demo hardening is implemented: SQLite FTS5 retrieval, Ollama provider support, portfolio corpus/dataset, local model setup docs, demo script, and `model_runs.jsonl`.
- Publishability hardening is implemented: GitHub Actions CI now runs contract gates, portfolio mock benchmark, tests, and lint without Ollama/API keys.
- Demo observability is implemented: corpus inspection, single-query trace reports, benchmark trace pages, and navigable HTML index.
- Interactive Trace Explorer UI is implemented and generated under `reports/ui/index.html`.
- Portfolio evaluation corpus v2 is implemented and is now the main demo dataset.
- All required CLI commands are executable locally with `uv run python -m gspgemma ...`.

### Verified Gates

- `uv run python -m gspgemma --help`: pass.
- `uv run python -m gspgemma verify-upstream-hashes`: pass.
- `uv run python -m gspgemma validate-contracts`: pass.
- `uv run python -m gspgemma fixture-replay`: pass.
- `uv run pytest -q`: pass, 38 tests.
- `uv run ruff check .`: pass.

### Generated Reports

- `reports/upstream_hashes.json`: pass, 283 checked, 0 failed.
- `reports/contracts_validation.json`: pass, 31 checked, 0 failed.
- `reports/fixture_replay.json`: pass, 140 checked, 0 failed.

### Important Constraints

- Treat `upstream_gsp_exact/core/gsp/**` as canonical and read-only.
- Do not create reduced public schemas or shadow upstream schemas.
- Do not implement retrieval before Phase 0/1 gates remain green.
- Benchmark remains invalid unless contract validation and fixture replay pass.
- Any future compiler output must validate against upstream schemas and fail if frames lack provenance or contradictions are not surfaced.

### Next Work

- Next hardening: repository publication polish, including remote setup, project description, and GitHub Actions verification after push.
- Keep future MCP/skills material as workflow documentation only; do not let it substitute compiler-produced bundles.

### Phase 2 Update

- Markdown/TXT ingestion is implemented through `gspgemma.ingest.pipeline`.
- Deterministic lexical retrieval is implemented through `gspgemma.retrieval.pipeline`.
- `python -m gspgemma ingest examples/corpus` now writes `reports/corpus_index.json`.
- `python -m gspgemma retrieve --query "What must pass before benchmark execution?"` now writes an upstream-valid `reports/evidence_bundle.json`.
- Remaining Phase 0/1 stubs: `compile`, `project`, `answer`, and `benchmark`.
- Verification after Phase 2: upstream hashes pass, contract validation passes, fixture replay passes, ingest/retrieve pass, `pytest -q` passes with 14 tests, and `ruff check .` passes.

### Phase 3 Update

- Deterministic candidate extraction and canonical compilation are implemented through `gspgemma.compiler.pipeline`.
- `python -m gspgemma compile --query "What must pass before benchmark execution?"` now writes:
  - `reports/candidate_bundle.json`
  - `reports/compilation_bundle.json`
  - `reports/validation_report.json`
  - `reports/uncertainty_map.json`
- The compiler uses deterministic modal-pattern extraction for `must` / `must not`, local-only canonical entities, typed `requirement` frames, structured provenance, validation state, and a basic contradiction scan for opposite polarity requirements with the same normalized key.
- Remaining stubs: `project`, `answer`, and `benchmark`.
- Verification after Phase 3: upstream hashes pass, contract validation passes, fixture replay passes, ingest/retrieve/compile pass, `pytest -q` passes with 17 tests, and `ruff check .` passes.

### Phase 4 Update

- Task projection is implemented through `gspgemma.projection.pipeline`.
- Mock answer provider is implemented through `gspgemma.models.mock`.
- `python -m gspgemma project --query "What must pass before benchmark execution?"` now writes upstream-valid `reports/task_projection_bundle.json`.
- `python -m gspgemma answer --mode raw|rag|compiled --provider mock --query "What must pass before benchmark execution?"` now writes:
  - `reports/answers_raw.json`
  - `reports/answers_rag.json`
  - `reports/answers_compiled.json`
- The compiled answer mode uses the `TaskProjectionBundle` mandatory citations; raw/rag use the evidence bundle.
- Remaining stub: `benchmark`.
- Verification after Phase 4: upstream hashes pass, contract validation passes, fixture replay passes, ingest/retrieve/compile/project/answer pass, `pytest -q` passes with 20 tests, and `ruff check .` passes.

### Phase 5 Update

- Benchmark execution is implemented through `gspgemma.evaluation.benchmark`.
- `python -m gspgemma benchmark --dataset examples/qa_gold.json --provider mock` now compares `raw`, `rag`, and `compiled` modes using the mock provider.
- The benchmark validates all intermediate GSP bundles against upstream schemas before scoring:
  - `EvidenceBundle`
  - `CandidateBundle`
  - `CompilationBundle`
  - `ValidationReport`
  - `UncertaintyMap`
  - `TaskProjectionBundle`
- Benchmark reports are generated under `reports/`:
  - `reports/metrics.json`
  - `reports/comparison.csv`
  - `reports/benchmark.md`
- The mock provider now keeps `raw` free of structured citations while `rag` and `compiled` preserve evidence citations, so the traceability metric distinguishes the modes.
- Current fixture note: `context_compression_ratio` is equal across modes because the sample corpus is intentionally tiny; this is an example-data limitation, not a compiler shortcut.
- Verification after Phase 5: upstream hashes pass, contract validation passes, fixture replay passes, benchmark pass, `pytest -q` passes with 21 tests, and `ruff check .` passes.

### Phase 6 Update

- README was rewritten as an executable MVP runbook matching the implemented CLI.
- README now documents:
  - upstream canon preservation;
  - active operational authority files;
  - exact `uv run python -m gspgemma ...` demo commands;
  - mock-provider answer modes;
  - generated reports;
  - non-degradation rules and explicit non-goals.
- Added `tests/test_readme.py` to prevent stale documented CLI flags such as `--model gemma` from reappearing and to preserve scope/canon statements.
- Executed the full documented CLI chain:
  - upstream hash verification;
  - contract validation;
  - fixture replay;
  - ingest;
  - retrieve;
  - compile;
  - project;
  - answer for `raw`, `rag`, and `compiled`;
  - benchmark with provider `mock`.
- Verification after Phase 6: full documented CLI chain passes, `pytest -q` passes with 23 tests, and `ruff check .` passes.

### Optional Hardening Update

- Expanded `examples/corpus/sample.md` with:
  - a contradictory requirement pair for fixture replay failure behavior;
  - a non-canonical noisy paragraph that increases raw/RAG input tokens.
- Expanded `examples/qa_gold.json` from 1 question to 2 questions.
- Benchmark now reports 6 comparable rows: 2 questions times `raw`, `rag`, and `compiled`.
- Benchmark metrics now include `contradiction_cluster_count` in JSON, CSV, and Markdown reports.
- Current benchmark report shows compiled context compression greater than raw/RAG on the enriched fixture.
- Added `GSPGEMMA_REPORTS_DIR` as an environment override for report output location while preserving default `reports/`.
- Added README smoke coverage that extracts documented `uv run python -m gspgemma ...` commands and executes them through the CLI against a temporary reports directory.
- Verification after optional hardening: full documented CLI chain passes, `pytest -q` passes with 24 tests, and `ruff check .` passes.

### Reports-Dir And Metrics Profile Update

- Added global CLI option `--reports-dir` for single-invocation report directory override.
- `--reports-dir` takes precedence over `GSPGEMMA_REPORTS_DIR`; default remains `reports/`.
- Added `docs/METRICS_PROFILE.md` documenting benchmark modes, report files, row fields, aggregation, and deterministic metric definitions.
- README now references the metrics profile and documents both report-root controls.
- Added tests for:
  - `--reports-dir` writing to the requested target while overriding the environment variable;
  - README linking the metrics profile;
  - metrics profile covering all benchmark fields.
- Verification after reports-dir/profile hardening: full documented CLI chain passes, `pytest -q` passes with 26 tests, and `ruff check .` passes.

### Local LLM/RAG Portfolio Update

- Added SQLite FTS5 retrieval through `gspgemma.retrieval.sqlite_store`.
- Added `--store json|sqlite` to `ingest`, `retrieve`, and `benchmark`.
- Added Ollama provider support through `gspgemma.models.ollama`.
- Added `--provider mock|ollama`, `--model`, `--base-url`, `--temperature`, and `--timeout` to answer/benchmark flows.
- Added resilient JSON parsing for local model output, including fenced JSON and trailing comma repair.
- Added `httpx` dependency for local HTTP model providers.
- Added portfolio demo corpus under `examples/portfolio_corpus/` and dataset `examples/portfolio_qa_gold.json`.
- Added `docs/LOCAL_MODEL_SETUP.md` and `docs/DEMO_SCRIPT.md`.
- Updated benchmark reports with `latency_ms`, `valid_json_rate`, provider/model fields, prompt traces, token counts, and `reports/model_runs.jsonl`.
- Installed Ollama 0.30.6 locally via winget in this workstation.
- Pulled local models:
  - `gemma2:2b`
  - `gemma3:4b`
- Real benchmark executed with:
  - `uv run python -m gspgemma benchmark --dataset examples/portfolio_qa_gold.json --corpus-dir examples/portfolio_corpus --store sqlite --provider ollama --model gemma2:2b --timeout 180`
- Latest real benchmark summary:
  - `raw`: citation validity `0.0`, unsupported claim rate `1.0`, compression `1.0`.
  - `rag`: citation validity `1.0`, unsupported claim rate `0.0`, compression `1.0`.
  - `compiled`: citation validity `0.75`, unsupported claim rate `0.25`, compression `2.350131`.
- Verification after local LLM/RAG hardening:
  - `uv run pytest tests/test_ollama_provider.py -q`: pass, 6 tests.
  - `uv run pytest -q`: pass, 38 tests.
  - `uv run ruff check .`: pass.
  - `uv run python -m gspgemma verify-upstream-hashes`: pass.
  - `uv run python -m gspgemma validate-contracts`: pass.
  - `uv run python -m gspgemma fixture-replay`: pass.
  - `uv run python -m gspgemma ingest examples/portfolio_corpus --store sqlite`: pass, 4 documents and 24 chunks.
  - `uv run python -m gspgemma benchmark --dataset examples/portfolio_qa_gold.json --corpus-dir examples/portfolio_corpus --store sqlite --provider mock`: pass, 24 rows.
  - `uv run python -m gspgemma benchmark --dataset examples/portfolio_qa_gold.json --corpus-dir examples/portfolio_corpus --store sqlite --provider ollama --model gemma2:2b --timeout 180`: pass, 24 rows.

### CI Hardening Update

- Added `.github/workflows/ci.yml`.
- CI uses Python 3.12, `uv sync --frozen`, and `GSPGEMMA_REPORTS_DIR=reports-ci`.
- CI verifies upstream hashes, validates contracts, replays fixtures, runs the portfolio SQLite benchmark with `--provider mock`, runs tests, runs ruff, and uploads generated CI reports.
- CI intentionally does not require Ollama, GPUs, API keys, or network model calls.
- Added `tests/test_ci_workflow.py` to guard the workflow contract.
- Hardened contract report tests so they respect `GSPGEMMA_REPORTS_DIR` and do not mutate tracked `reports/` during CI-equivalent runs.
- Updated README with a CI section explaining the split between deterministic CI and local Ollama/Gemma recruiter demo.
- Added `reports-ci/` to `.gitignore`.
- Verification after CI hardening:
  - `uv run pytest -q`: pass, 39 tests.
  - `uv run ruff check .`: pass.
  - Local CI-equivalent flow with `GSPGEMMA_REPORTS_DIR=reports-ci`: pass through upstream hash verification, contract validation, fixture replay, portfolio SQLite ingest, and portfolio mock benchmark.

### Observability Hardening Update

- Added `gspgemma.observability`.
- Added CLI command:
  - `uv run python -m gspgemma inspect-corpus --corpus-dir examples/portfolio_corpus --store sqlite`
  - writes `reports/corpus_inspection.json` and `reports/corpus_inspection.html`.
- Added CLI command:
  - `uv run python -m gspgemma trace --query "What does the portfolio demo compare?" --corpus-dir examples/portfolio_corpus --store sqlite --provider mock|ollama`
  - writes `reports/trace.json` and `reports/trace.html`.
- Benchmark now writes:
  - `reports/benchmark_traces/*.json`
  - `reports/benchmark_traces/*.html`
  - `reports/index.html`
- Trace reports show retrieved chunks, canonical bundles, final prompt sent to the provider for each mode, model answer, citations, and row-level metrics.
- Benchmark trace cleanup now removes stale `.json`/`.html` files before writing new per-question traces.
- README, demo script, and metrics profile now document the auditable report artifacts.
- Latest real Ollama/Gemma benchmark after observability hardening:
  - `raw`: citation validity `0.0`, unsupported claim rate `1.0`, compression `1.0`.
  - `rag`: citation validity `1.0`, unsupported claim rate `0.0`, compression `1.0`.
  - `compiled`: citation validity `0.75`, unsupported claim rate `0.25`, compression `2.350131`.
- Verification after observability hardening:
  - `uv run pytest -q`: pass, 42 tests.
  - `uv run ruff check .`: pass.
  - `uv run python -m gspgemma benchmark --dataset examples/portfolio_qa_gold.json --corpus-dir examples/portfolio_corpus --store sqlite --provider ollama --model gemma2:2b --timeout 180`: pass, 24 rows.

### Interactive UI And README Polish Update

- Added `gspgemma.ui`.
- Added CLI command:
  - `uv run python -m gspgemma ui --reports reports --port 7860`
  - `--build-only` writes assets without starting a server.
- Benchmark now writes `reports/ui/index.html` automatically.
- The Trace Explorer UI embeds generated reports and supports:
  - explicit audit path cards for query, DB/stored data, and prompt sent to model;
  - question selection;
  - `raw` / `rag` / `compiled` comparison;
  - tabs for prompt, answer, metrics, and raw row payload;
  - retrieved evidence inspection;
  - stored corpus chunk search;
  - report navigation links.
- README now includes:
  - a Trace Explorer screenshot;
  - a `What To Inspect` section;
  - an explicit note that compiler stages do not use hidden LLM prompts.
- Added screenshots:
  - `docs/assets/trace-explorer-desktop.png`
  - `docs/assets/trace-explorer-mobile.png`
- Generated screenshots with temporary Playwright Python dependency and cached Chromium.
- Mobile screenshot was checked for horizontal overflow; `documentElement.scrollWidth <= window.innerWidth` passed at 390 px width.
- Trace Explorer screenshot was regenerated after adding the explicit audit path and verified to show `QUERY`, `DB / STORED DATA`, `PROMPT SENT TO MODEL`, `provider=ollama`, and `rows=24`.
- Verification after interactive UI hardening:
  - `uv run pytest -q`: pass, 45 tests.
  - `uv run ruff check .`: pass.
  - Real Ollama/Gemma report regeneration passed through contracts, fixtures, ingest, inspect-corpus, trace, benchmark, and UI build.
  - Superseded by eval corpus v2 in the next update.

### Evaluation Corpus V2 Update

- Added `examples/eval_corpus_v2` with 18 documents and 108 generated chunks.
- Added `examples/qa_gold_v2.json` with 24 categorized benchmark questions.
- Categories now include:
  - `direct`
  - `multi_hop`
  - `contradiction`
  - `insufficient_evidence`
  - `negative_constraint`
  - `version_conflict`
  - `security`
  - `observability`
- Benchmark rows now include `category`, `difficulty`, `expected_claims`, and `relevant_sources`.
- Benchmark reports now include `metrics_by_category` in JSON and a category breakdown table in Markdown.
- CSV comparison now starts with `question_id,category,difficulty,mode`.
- CI now runs the mock benchmark against `examples/eval_corpus_v2` and `examples/qa_gold_v2.json`.
- README, demo script, local model setup, metrics profile, and Trace Explorer UI now point to v2 as the main portfolio demo.
- Latest real Ollama/Gemma v2 benchmark:
  - provider `ollama`
  - model `gemma2:2b`
  - 72 checked rows
  - 18 documents
  - 108 chunks
  - `raw`: citation validity `0.0`, unsupported claim rate `1.0`, compression `1.0`
  - `rag`: citation validity `1.0`, unsupported claim rate `0.0`, compression `1.0`
  - `compiled`: citation validity `0.791667`, unsupported claim rate `0.208333`, compression `10.695536`
- Trace Explorer screenshots were regenerated with v2 and verified to show `provider=ollama`, `rows=72`, and `18 documents / 108 chunks`.
- Verification after eval corpus v2 hardening:
  - `uv run pytest -q`: pass, 48 tests.
  - `uv run ruff check .`: pass.
  - Real Ollama/Gemma report regeneration passed through contracts, fixtures, ingest, inspect-corpus, trace, benchmark, UI build, and screenshot capture.

### Spanish Corpus And Bilingual UI Update

- Added Spanish portfolio corpus support with `examples/eval_corpus_v2_es`:
  - 18 documents
  - 108 chunks
- Added `examples/qa_gold_v2_es.json`:
  - 24 categorized Spanish benchmark questions
  - same category taxonomy as English v2
- Extended the deterministic compiler extractor to support Spanish modal requirements:
  - `debe`
  - `deben`
  - `no debe`
  - `debería`
  - `tiene que`
- Generated Spanish report family under `reports-es/` with local Ollama/Gemma:
  - provider `ollama`
  - model `gemma2:2b`
  - 72 checked rows
  - `raw`: citation validity `0.0`, unsupported claim rate `1.0`, compression `1.0`
  - `rag`: citation validity `1.0`, unsupported claim rate `0.0`, compression `1.0`
  - `compiled`: citation validity `0.708333`, unsupported claim rate `0.291667`, compression `11.263041`
- Updated Trace Explorer so `reports/ui/index.html` embeds English and Spanish variants when `reports-es/` exists.
- The UI now has an `English` / `Español` selector that changes:
  - selected query
  - DB/stored chunks
  - retrieved evidence
  - prompt sent to the model
  - model answer payloads
  - metrics
- Verified the local UI at `http://127.0.0.1:7860/ui/index.html` with Playwright after selecting `Español`.
- Added screenshot:
  - `docs/assets/trace-explorer-bilingual-es.png`
- Updated README, demo script, metrics profile, and local model setup docs with Spanish run commands and inspection guidance.
- Verification after Spanish/bilingual hardening:
  - `uv run pytest tests/test_compiler.py tests/test_ui.py tests/test_eval_corpus_v2.py -q`: pass, 10 tests
  - `uv run ruff check src/gspgemma/compiler/pipeline.py tests/test_compiler.py`: pass
  - Spanish mock benchmark smoke passed with 72 rows
  - Spanish Ollama/Gemma benchmark passed with 72 rows
  - `uv run python -m gspgemma ui --reports reports --build-only`: pass
  - Playwright UI check passed after selecting `Español`
  - `GSPGEMMA_REPORTS_DIR=reports-ci uv run pytest -q`: pass, 51 tests
  - `uv run ruff check .`: pass
  - `git diff --check`: pass with only CRLF normalization warnings for generated reports

### Compiled Claim Support Hardening Update

- Implemented claim-centric deterministic compilation for `compiled`.
- Extracted frames now carry claim card qualifiers:
  - `claim_id`
  - `claim_text`
  - `claim_type`
  - `evidence_id`
  - `quote`
  - `source_id`
  - `support_hash`
- Added deterministic declarative claim extraction for English and Spanish factual sentences.
- Added compact `claim_cards` to `TaskProjectionBundle.profile` while preserving exact upstream schema validity.
- Added deterministic claim-card selection by query relevance to avoid projecting every extracted sentence.
- Updated compiled prompt to require JSON with:
  - `answer`
  - `citations`
  - `unsupported_claims`
- Updated Ollama provider to request JSON output and recover JSON objects embedded in prose.
- Added support-aware benchmark metrics:
  - `citation_id_validity`
  - `claim_support_rate`
  - `abstention_rate`
- Updated Trace Explorer with a `claims` tab showing claim cards and unsupported claims.
- Added screenshot:
  - `docs/assets/trace-explorer-claims-tab.png`
- Latest real English Ollama/Gemma benchmark after claim support hardening:
  - provider `ollama`
  - model `gemma2:2b`
  - 72 checked rows
  - `raw`: citation ID validity `0.0`, claim support `0.041667`, unsupported `0.958333`, compression `1.0`, valid JSON `1.0`
  - `rag`: citation ID validity `1.0`, claim support `0.677083`, unsupported `0.322917`, compression `1.0`, valid JSON `1.0`
  - `compiled`: citation ID validity `0.958333`, claim support `0.75`, unsupported `0.25`, compression `1.809689`, valid JSON `1.0`
- Latest real Spanish Ollama/Gemma benchmark after claim support hardening:
  - provider `ollama`
  - model `gemma2:2b`
  - 72 checked rows
  - `raw`: citation ID validity `0.0`, claim support `0.0`, unsupported `1.0`, compression `1.0`, valid JSON `1.0`
  - `rag`: citation ID validity `1.0`, claim support `0.75`, unsupported `0.25`, compression `1.0`, valid JSON `1.0`
  - `compiled`: citation ID validity `0.916667`, claim support `0.6875`, unsupported `0.3125`, compression `2.151376`, valid JSON `0.958333`
- Current interpretation:
  - `compiled` now has much stronger citation ID validity and valid JSON behavior.
  - `compiled` beats RAG on claim support in English while preserving compression.
  - Spanish `compiled` is improved but still trails RAG on claim support.
  - Compression is lower than the earlier minimal compiled context because claim cards now include supporting evidence metadata instead of bare frame IDs.
- Verification after compiled claim support hardening:
  - `GSPGEMMA_REPORTS_DIR=reports-ci uv run pytest -q`: pass, 54 tests
  - `uv run ruff check .`: pass
  - `git diff --check`: pass with only CRLF normalization warnings for generated reports
  - Playwright UI check passed for the `claims` tab

### Next Technical Direction For Spanish Compiled

- Preserve this as a future implementation target:
  - add more Spanish extraction patterns;
  - select claim cards by coverage, not only relevance;
  - include one extra supporting quote per claim when the question is multi-hop;
  - add an optional semantic metric, without replacing deterministic validation.
- Product thesis to keep central:
  - GSP was designed so a small LLM spends more of its limited compute on the answer and less on cleaning data, filtering truth, resolving contradictions, and reconstructing structure.
  - Future metrics should explicitly measure this, not only citation validity and support.

### GSP Efficiency And Spanish Coverage Update

- Implemented the preserved Spanish compiled improvement plan:
  - added Spanish extraction coverage for `se almacena en`, `se guarda en`, `se escribe en`, `se muestra en`, `se genera bajo`, `no puede`, `se requiere`, `es obligatorio`, `queda`, `contiene`, `incluye`, and related operational claims;
  - fixed sentence and extraction boundaries so file paths such as `reports/corpus.sqlite` are preserved;
  - changed compiled claim-card selection from relevance-only to query-term coverage;
  - added `coverage_summary` and per-card `coverage_terms` under `TaskProjectionBundle.profile`;
  - multi-hop, contradiction, and version-conflict queries can include one `secondary_quote` from another evidence item;
  - secondary quote evidence IDs are included in mandatory citations and deterministic support checks.
- Added metrics for the original GSP thesis that a small model should spend less prompt budget on cleanup and more on supported answers:
  - `supported_claims_per_100_input_tokens`;
  - `answer_quality_per_input_token`;
  - `noise_filtering_gain`;
  - `prompt_workload_score`;
  - `direct_answer_rate`;
  - `small_model_efficiency_score`;
  - optional diagnostic `semantic_support_similarity`, disabled by default unless `GSPGEMMA_ENABLE_SEMANTIC_METRIC=1`.
- Updated benchmark Markdown, CSV, JSON metrics, single-query traces, benchmark traces, and Trace Explorer UI to expose the new efficiency metrics and coverage summary.
- Updated README, demo script, metrics profile, and tests so recruiter inspection includes query, DB chunks, prompt sent to model, claim cards, coverage, and efficiency metrics.
- Regenerated English and Spanish reports with Ollama `gemma2:2b`.
- Latest English Ollama/Gemma benchmark after coverage and efficiency update:
  - provider `ollama`;
  - model `gemma2:2b`;
  - 72 checked rows;
  - `raw`: citation ID validity `0.0`, claim support `0.041667`, unsupported `0.958333`, compression `1.0`, workload `1.394167`, supported claims per 100 tokens `0.0`, noise filtering gain `0.0`, small-model efficiency `0.329729`, valid JSON `1.0`;
  - `rag`: citation ID validity `1.0`, claim support `0.677083`, unsupported `0.322917`, compression `1.0`, workload `1.144167`, supported claims per 100 tokens `1.199902`, noise filtering gain `0.0`, small-model efficiency `0.621917`, valid JSON `1.0`;
  - `compiled`: citation ID validity `1.0`, claim support `0.770833`, unsupported `0.229167`, compression `1.615971`, workload `0.601667`, supported claims per 100 tokens `2.058037`, noise filtering gain `0.142314`, small-model efficiency `0.712632`, valid JSON `1.0`.
- Latest Spanish Ollama/Gemma benchmark after coverage and efficiency update:
  - provider `ollama`;
  - model `gemma2:2b`;
  - 72 checked rows;
  - `raw`: citation ID validity `0.0`, claim support `0.0`, unsupported `1.0`, compression `1.0`, workload `1.485`, supported claims per 100 tokens `0.0`, noise filtering gain `0.0`, small-model efficiency `0.304542`, valid JSON `1.0`;
  - `rag`: citation ID validity `1.0`, claim support `0.75`, unsupported `0.25`, compression `1.0`, workload `1.235`, supported claims per 100 tokens `1.142317`, noise filtering gain `0.0`, small-model efficiency `0.656625`, valid JSON `1.0`;
  - `compiled`: citation ID validity `0.875`, claim support `0.770833`, unsupported `0.229167`, compression `1.671316`, workload `0.632917`, supported claims per 100 tokens `1.933848`, noise filtering gain `0.216554`, small-model efficiency `0.714618`, valid JSON `1.0`.
- Interpretation:
  - English `compiled` now beats `rag` on citation ID validity parity, claim support, unsupported claim rate, compression, workload, supported claims per input token, noise filtering gain, and small-model efficiency.
  - Spanish `compiled` now beats `rag` on claim support parity-plus, unsupported claim rate, compression, workload, supported claims per input token, noise filtering gain, and small-model efficiency, but trails on citation ID validity because Gemma sometimes emits citation IDs less consistently in Spanish compiled mode.
  - This is now measuring the intended thesis more directly than the previous benchmark because it includes support normalized by prompt cost and explicit prompt-workload pressure.
- Verification after update:
  - `uv run python -m gspgemma verify-upstream-hashes`: pass;
  - `GSPGEMMA_REPORTS_DIR=reports-ci uv run pytest -q`: pass, 59 tests;
  - `uv run ruff check .`: pass;
  - Playwright UI check passed at `http://127.0.0.1:7860/ui/index.html` after selecting Spanish and opening compiled metrics;
  - screenshot added at `docs/assets/trace-explorer-efficiency-metrics.png`.

### Quality, Certainty, Complexity, And Thinking Update

- Implemented explicit evaluation of answer quality, certainty, and complexity degradation:
  - `quality_score`;
  - `certainty_score`;
  - `complexity_score`;
  - `expected_claim_coverage`;
  - `expected_claim_support_rate`;
  - `extra_claim_rate`;
  - `abstention_correctness`;
  - `metrics_by_difficulty`;
  - `quality_by_difficulty`;
  - `complexity_stress`;
  - `gsp_scope_overview`.
- Added Ollama thinking support:
  - CLI flags `--think off|on|auto` on `answer`, `trace`, and `benchmark`;
  - top-level Ollama payload field `think`;
  - Gemma 4 prompt prefix `<|think|>` when thinking is enabled;
  - separated `thinking`, `thinking_tokens_estimate`, `thinking_latency_ms`, and `thinking_overhead_ratio`;
  - final answer remains separate from reasoning trace.
- Added `benchmark-matrix`:
  - runs multiple model/thinking experiments;
  - writes `reports/matrix/metrics.json`, `comparison.csv`, `benchmark.md`, and `model_runs.jsonl`;
  - supports `--skip-missing-models`;
  - computes `thinking_quality_gain` against matching `think=off` baseline.
- Updated Trace Explorer:
  - filters by category, difficulty, model, and thinking mode;
  - metrics tab now exposes quality, certainty, complexity, expected claim support, and thinking overhead.
- Updated Markdown reports:
  - added `Executive Interpretation`;
  - added `GSP Scope Overview`;
  - added `Complexity Stress Test`;
  - added `Aggregate By Difficulty`.
- Latest English Ollama/Gemma `gemma2:2b`, thinking off:
  - 72 rows;
  - `raw`: quality `0.239236`, certainty `0.152083`, claim support `0.041667`, expected support `0.0`, efficiency `0.329729`, workload `1.394167`;
  - `rag`: quality `0.795139`, certainty `0.793576`, claim support `0.677083`, expected support `0.743056`, efficiency `0.621917`, workload `1.144167`;
  - `compiled`: quality `0.763542`, certainty `0.760417`, claim support `0.770833`, expected support `0.4375`, efficiency `0.712632`, workload `0.601667`;
  - compiled complexity stress: easy quality `0.85`, medium `0.791071`, hard `0.6`, hard retention `0.705882`, degradation rate `0.125`.
- Latest Spanish Ollama/Gemma `gemma2:2b`, thinking off:
  - 72 rows;
  - `raw`: quality `0.210417`, certainty `0.13125`, claim support `0.0`, expected support `0.0`, efficiency `0.304542`, workload `1.485`;
  - `rag`: quality `0.79375`, certainty `0.793056`, claim support `0.75`, expected support `0.597222`, efficiency `0.656625`, workload `1.235`;
  - `compiled`: quality `0.745486`, certainty `0.730903`, claim support `0.770833`, expected support `0.444444`, efficiency `0.714618`, workload `0.632917`;
  - compiled complexity stress: easy quality `0.848333`, medium `0.835714`, hard `0.39`, hard retention `0.459725`, degradation rate `0.229166`.
- Latest matrix:
  - rows `144`;
  - experiments `2`;
  - ran `gemma2:2b` thinking off and `gemma3:4b` thinking off;
  - skipped `gemma2:2b` thinking on and `gemma3:4b` thinking on because they are not marked thinking-capable;
  - skipped `gemma4:e2b` and `gemma4:e4b` because they are not installed in local Ollama;
  - `gemma2:2b compiled`: quality `0.763542`, certainty `0.760417`, efficiency `0.712632`;
  - `gemma3:4b compiled`: quality `0.786806`, certainty `0.787153`, efficiency `0.747007`.
- Interpretation:
  - The richer quality metric shows an important gap: `compiled` still wins on claim support, efficiency, compression, and workload, but RAG currently wins on aggregate quality because it covers more expected claims.
  - This means the benchmark is now stricter and better aligned with the project goal: GSP must not only make prompts smaller, it must preserve expected answer coverage under complexity.
  - The next technical target is improving compiled claim selection and prompt assembly for hard/multi-hop expected-claim coverage.
- Verification after update:
  - `GSPGEMMA_REPORTS_DIR=reports-ci uv run pytest -q`: pass, 63 tests;
  - `uv run ruff check .`: pass;
  - Playwright UI check passed with difficulty filter `hard` and compiled metrics;
  - screenshot added at `docs/assets/trace-explorer-complexity-filters.png`.

### Graph-Compiled RAG v1 Implementation

- Implemented the first GSP graph-compiled slice:
  - new `graph-compiled` benchmark/answer/trace mode;
  - new `graph-build` CLI command;
  - new `graph-retrieve` CLI command;
  - offline SQLite graph tables for provenance-backed nodes and edges;
  - compact Graph Task Packet with claim cards, path cards, conflict cards, citations, and a strict no-extra-inference instruction.
- Design decision:
  - the rich graph stays offline;
  - the LLM receives only a small query-specific packet;
  - graph artifacts remain derived from upstream-valid `CompilationBundle` and `TaskProjectionBundle`, not reduced public schemas.
- Added graph metrics:
  - `graph_node_recall`;
  - `graph_edge_support_rate`;
  - `path_coverage`;
  - `multi_hop_path_success`;
  - `quality_per_1k_input_tokens`;
  - `hard_question_retention`;
  - `contradiction_surface_rate`.
- Updated UI:
  - four modes: `raw`, `rag`, `compiled`, `graph-compiled`;
  - graph-compiled mode exposes a `graph` tab with the Graph Task Packet.
- Updated tests:
  - graph nodes/edges must carry provenance support and support hashes;
  - graph retrieval must return compact supported paths;
  - CLI graph-build/graph-retrieve/answer graph-compiled must write reports and answers.
- Verification before report regeneration:
  - `uv run ruff check src tests`: pass;
  - `GSPGEMMA_REPORTS_DIR=reports-ci uv run pytest -q`: pass, 66 tests.
- Final regenerated English report:
  - provider `ollama`;
  - model `gemma2:2b`;
  - rows `96`;
  - `raw`: quality `0.239236`, certainty `0.152083`, claim support `0.041667`, expected support `0.0`, compression `1.0`, workload `1.394167`;
  - `rag`: quality `0.804861`, certainty `0.807465`, claim support `0.677083`, expected support `0.756944`, compression `1.0`, workload `1.144167`;
  - `compiled`: quality `0.763542`, certainty `0.760417`, claim support `0.770833`, expected support `0.4375`, compression `1.615971`, workload `0.601667`;
  - `graph-compiled`: quality `0.705208`, certainty `0.711458`, claim support `0.583333`, expected support `0.479167`, compression `0.71991`, workload `0.9275`, graph edge support `0.875`, path coverage `0.4816`, quality per 1k input tokens `8.092287`.
- Final regenerated Spanish report:
  - provider `mock`;
  - rows `96`;
  - `graph-compiled`: quality `0.633403`, certainty `0.744236`, claim support `0.675`, expected support `0.506944`, compression `0.806839`, workload `0.936667`, graph edge support `0.916667`, path coverage `0.433968`.
- Interpretation:
  - `graph-compiled` is now a working GSP graph layer and exposes compact graph paths with supported edges;
  - it improves expected-claim support over `compiled` in the English Ollama run (`0.479167` vs `0.4375`) but does not yet beat `compiled` in total quality, support, compression, or quality per token;
  - this is a useful v1 because it makes the next target measurable: graph paths must increase multi-hop coverage without adding enough packet overhead to reduce small-model efficiency.

### Graph-Compiled Packet Hardening Update

- Implemented the first pragmatic hardening pass for `graph-compiled` after v1 benchmark review:
  - graph retrieval now prefers claim-to-claim `depends_on` / `contradicts` paths over trivial claim-to-evidence hops;
  - graph task projection now preserves the rich compiled claim cards for audit/metrics while sending a smaller prompt-oriented `graph_task_packet`;
  - duplicate quotes are suppressed when `quote` equals `claim_text`;
  - secondary multi-hop citations from compiled claim cards are preserved;
  - the graph prompt now tells Gemma to answer from `claim_cards` first and use `path_cards` only as connectors;
  - the mock provider no longer turns graph paths into standalone unsupported answer claims.
- Added regression coverage:
  - `graph_task_packet` must preserve compiled claim support in compact form;
  - graph projection must keep prompt claim cards citable and maintain secondary quote evidence when present.
- Final regenerated English report:
  - provider `ollama`;
  - model `gemma2:2b`;
  - rows `96`;
  - `raw`: quality `0.239236`, certainty `0.152083`, claim support `0.041667`, expected support `0.0`, compression `1.0`, workload `1.394167`;
  - `rag`: quality `0.804861`, certainty `0.807465`, claim support `0.677083`, expected support `0.756944`, compression `1.0`, workload `1.144167`;
  - `compiled`: quality `0.763542`, certainty `0.760417`, claim support `0.770833`, expected support `0.4375`, compression `1.615971`, workload `0.601667`;
  - `graph-compiled`: quality `0.735417`, certainty `0.733681`, claim support `0.694444`, expected support `0.4375`, compression `0.397598`, workload `1.644167`, graph edge support `0.861111`, path coverage `0.463134`, multi-hop path success `0.5`.
- Final regenerated Spanish report:
  - provider `mock`;
  - rows `96`;
  - `graph-compiled`: quality `0.744792`, certainty `0.760069`, claim support `0.680556`, expected support `0.5625`, compression `0.44124`, workload `1.704167`, path coverage `0.453212`.
- Interpretation:
  - the hardening improves `graph-compiled` versus graph v1 on English Ollama quality (`0.735417` vs `0.705208`) and claim support (`0.694444` vs `0.583333`);
  - it still does not beat `compiled`, especially on compression and prompt workload;
  - the next technical target is a query-aware graph packet budgeter that selects fewer prompt claim cards and only keeps paths that add expected-claim coverage.

### Layout Correction After Separation Work

- Corrected the repository layout without treating operational workflow files as disposable spec-only files.
- Original/spec package remains conserved at:
  - `G-GSP/gsp_gemma_portfolio_slice_fix_04/gsp_gemma_portfolio_slice`
- Executable implementation repo remains at:
  - `G-GSP/gsp-gemma-compiler`
- The original spec folder contains the timestamp-grouped package:
  - `docs`;
  - `harnesses`;
  - `mcp`;
  - `prompts`;
  - `skills`;
  - `upstream_gsp_exact`;
  - `AGENTS.md`;
  - `CODEX_HANDOFF.md`;
  - `FILELIST.txt`;
  - `MANIFEST.md`;
  - `README.md`.
- The implementation repo also keeps its own operational copies of workflow files where they are needed:
  - `AGENTS.md`;
  - `CODEX_HANDOFF.md`;
  - `docs/`;
  - `harnesses/`;
  - `mcp/`;
  - `prompts/`;
  - `skills/`;
  - `FILELIST.txt`;
  - `MANIFEST.md`.
- The implementation repo does not vendor `upstream_gsp_exact/`; it resolves canonical upstream from the external spec package or `GSPGEMMA_UPSTREAM_ROOT`.
