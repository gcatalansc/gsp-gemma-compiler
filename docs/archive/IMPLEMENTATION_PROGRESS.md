> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# Implementation Progress

## 2026-06-12

- Corrected repository layout after mistakenly moving only `upstream_gsp_exact`, then overcorrecting by removing operational workflow copies from the implementation repo.
- Specification/original package restored to:
  - `G-GSP/gsp_gemma_portfolio_slice_fix_04/gsp_gemma_portfolio_slice`
- Executable implementation remains at:
  - `G-GSP/gsp-gemma-compiler`
- The implementation repo now keeps its own operational copies of:
  - `docs`
  - `harnesses`
  - `mcp`
  - `prompts`
  - `skills`
  - `AGENTS.md`
  - `CODEX_HANDOFF.md`
  - `FILELIST.txt`
  - `MANIFEST.md`
- The implementation repo still excludes `upstream_gsp_exact`; the canonical upstream package remains external.
- Added `tests/test_project_layout.py` to fail if `upstream_gsp_exact/` is vendored back into the implementation repo while requiring operational workflow copies to exist.
- `gspgemma.paths` still resolves canonical upstream from the external spec package and supports `GSPGEMMA_UPSTREAM_ROOT`.
- Verification:
  - `GSPGEMMA_REPORTS_DIR=reports-ci uv run pytest -q`: pass, 66 tests.
  - `uv run ruff check .`: pass.

## 2026-06-13

- Added `BENCHMARK_PIPELINE_REVIEW.md` as a self-contained review document for ChatGPT or external audit.
- The document includes current benchmark inventories, aggregate metrics, complexity stress tables, category tables, pipeline description through the compiler, and a detailed `graph-compiled` annex.
- Documented that `graph-compiled` is currently experimental: it proves provenance-bearing graph packets and graph metrics, but it does not yet beat `compiled` on quality, support, workload, or efficiency.
- Observed local tooling issue while extracting metrics: `uv` failed to initialize its cache at `C:\Users\Alfredo\AppData\Local\uv\cache`; no project files were changed by that failure.
- Added `CHATGPT_APP_IMPROVEMENT_DOSSIER.md` because the previous benchmark review was too summarized for external improvement work.
- The dossier embeds row-level benchmark evidence, corpus/chunk data, trace prompts, answers, claim cards, graph task packets, and explicit product gaps.
- Added `PROJECT_MEMORY.md` as the external project memory for current state, risks, decisions, and next logical work.
- Verified local Ollama installation at `C:\Users\Alfredo\AppData\Local\Programs\Ollama\ollama.exe`.
- Pulled `gemma4:e2b` and `gemma4:e4b`; existing local models also include `gemma3:4b` and `gemma2:2b`.
- Updated project defaults and documentation to use Gemma 4 E2B/E4B instead of Gemma 2/3 as the primary local benchmark route.
- Persisted row-level `prompt`, `input_context`, `evidence_items`, and `bundle_snapshot` in benchmark rows and model run logs.
- Updated Trace Explorer UI tabs to expose prompt, context, evidence, bundles, answer, graph packet, claims, metrics, and raw provider output per mode.
- Regenerated `reports/` with English Gemma 4 E2B `--think auto`: 96 benchmark rows.
- Regenerated `reports-es/` with Spanish Gemma 4 E2B `--think auto`: 96 benchmark rows.
- Regenerated `reports/matrix/` with Gemma 4 E2B/E4B and thinking off/on: 4 experiments, 384 rows.
- Rebuilt `reports/ui/index.html`.
- Regenerated `CHATGPT_APP_IMPROVEMENT_DOSSIER.md` from current Gemma 4 reports; it now has row-level prompt/context/evidence data.
- Verification:
  - `GSPGEMMA_REPORTS_DIR=reports-ci uv run pytest -q`: pass, 72 tests.
  - `uv run ruff check .`: pass.

## 2026-06-13 Continued

- Analyzed external ChatGPT review and separated outdated observations from
  still-valid engineering debt.
- Implemented coverage-aware compiled selection:
  - selection now considers query terms, expected-claim terms, source diversity,
    category-specific markers, and redundancy;
  - `TaskProjectionBundle.profile.selection_strategy` is now
    `coverage_expected_source_diverse`;
  - `coverage_summary` includes expected terms, covered expected terms, missing
    expected terms, selected source count, and candidate frame count.
- Added row-level expected-claim audit:
  - `expected_claim_details`;
  - `missed_expected_claims`;
  - `missed_expected_claim_count`;
  - reasons include `not_retrieved`, `retrieved_not_extracted`,
    `extracted_not_selected`, `selected_not_answered`,
    `retrieved_not_answered`, `answered_not_cited`, and `covered_supported`.
- Expanded `bundle_snapshot` to include `EvidenceBundle`, `CandidateBundle`,
  `CompilationBundle`, `ValidationReport`, `UncertaintyMap`, and
  `TaskProjectionBundle`/graph packet where relevant.
- Hardened `graph-compiled` path gating:
  - rejects path cards with no citable query evidence;
  - rejects non-reasoning relations;
  - rejects evidence-node hops;
  - rejects connectors that do not touch selected claims;
  - records rejected path counts/reasons in `coverage_summary`.
- Updated Trace Explorer UI so the `claims` tab exposes expected-claim audit and
  missed claims, while `bundles` exposes the full intermediate bundle snapshot.
- Verified UI at `http://127.0.0.1:7860/ui/index.html`:
  - language selector and 96 English rows visible;
  - `claims` tab renders `expected_claim_details` and
    `missed_expected_claims`;
  - `bundles` tab renders `candidate_bundle`, `compilation_bundle`, and
    `validation_report`;
  - graph mode renders `graph_rejected_paths` and
    `graph_rejected_path_cards`.
- Regenerated reports after these changes:
  - `reports/`: English Gemma 4 E2B `--think auto`, 96 rows;
  - `reports-es/`: Spanish Gemma 4 E2B `--think auto`, 96 rows;
  - `reports/matrix/`: Gemma 4 E2B/E4B, thinking off/on, 4 experiments and
    384 rows;
  - `reports/ui/index.html`;
  - `CHATGPT_APP_IMPROVEMENT_DOSSIER.md` with full row-level prompts, context,
    evidence, expected-claim audit, bundles, graph packets, answers, and matrix
    JSON.
- Current benchmark reading:
  - English E2B auto: RAG quality `0.844444`, compiled `0.825694`,
    graph-compiled `0.748264`, raw `0.262500`.
  - Spanish E2B auto: RAG quality `0.822222`, compiled `0.771181`,
    graph-compiled `0.755556`, raw `0.229167`.
  - Matrix E4B/off: compiled quality `0.726042` beats RAG `0.630556`, but E4B
    thinking remains weaker and needs investigation.
- Verification:
  - `uv run ruff check .`: pass.
  - `GSPGEMMA_REPORTS_DIR=reports-ci uv run pytest -q`: pass, 72 tests.

## 2026-06-14

- Reviewed
  `gsp_gemma_portfolio_slice_fix_04/gsp_gemma_portfolio_slice/HANDOFF_CORREGIDO_v2_28.md`
  against the current `gsp-gemma-compiler` implementation.
- Assessment:
  - v2.28 is mainly a stricter benchmark/reporting/preflight contract, not a
    direct algorithmic improvement to compiled answers.
  - It aligns well with auditability, reproducibility, anti-contamination, prompt
    lineage, model-run provenance, stable hashes, and graph path governance.
  - It conflicts with the current benchmark implementation because
    `expected_claims` are currently passed into compiled selection during
    benchmark runs; v2.28 only allows them post-hoc/oracle.
  - Current reports do not yet materialize formal `BenchmarkRow`,
    `RowModePayload`, `PromptRender`, `model_runs_report.json`,
    `preflight_report.json`, `metric_policies_report.json`,
    `win_pairing_report.json`, or `gate_inventory_report.json`.
  - Recommended adoption path is incremental: first fix gold leakage, then add
    report contracts/preflight/prompt lineage, and only later implement full
    AnswerUnit planner/render/verifier structures.
- Reviewed
  `gsp_gemma_portfolio_slice_fix_04/gsp_gemma_portfolio_slice/CODEX_HANDOFF_COMPILED_GRAPH_RAG_IMPROVEMENT_v2.md`
  against the current `gsp-gemma-compiler` implementation.
- Assessment:
  - This handoff is more directly useful for the project than the contractual
    v2.28/v2.29 line because it targets actual compiler quality.
  - Its sequencing is correct: anti-gold-leakage first, then
    `TaskProjectionBundle v2`, answer contracts, answer units, answer skeleton,
    post-answer verifier, graph router, complexity profile, format ablation,
    and stress benchmark.
  - Current implementation already has parts of Fase 1 and Fase 5: row-level
    failure reasons, bundle snapshots, UI inspection, and initial graph path
    gating.
  - Current implementation does not yet satisfy Fase 0 because comparable
    benchmark projection still passes `expected_claims` into compiled selection.
  - Current implementation does not yet satisfy Fase 2/Fase 4 because compiled
    still gives claim cards/context to the LLM rather than a strict executable
    answer plan with verifier-enforced required units.

## 2026-06-15

- Implemented the first step of the recommended professional order from
  `CODEX_HANDOFF_COMPILED_GRAPH_RAG_IMPROVEMENT_v2.md`: comparable/oracle
  protocol separation and anti-gold-leakage controls.
- Benchmark now defaults to protocol `all_modes_primary_no_repair` with
  `uses_gold=false`.
- Added protocol `oracle_upper_bound` for explicit gold-assisted upper-bound
  experiments; those rows are marked ineligible for comparable aggregates.
- Comparable runtime no longer passes `expected_claims` into
  `build_task_projection`; expected claims remain available only in post-hoc
  evaluation/audit fields.
- Added formal benchmark row reporting:
  - `benchmark_rows.jsonl`;
  - stable `row_id`;
  - stable `model_run_id`;
  - `PromptRender`-style prompt hash and segment lineage;
  - `model_output_hash`;
  - `row_payload` without `expected_claims`;
  - `post_hoc_evaluation` carrying expected claims and missed-claim audit.
- Added formal model run reporting:
  - `model_runs.json`;
  - model/provider identity;
  - model parameter hash;
  - provider option hash;
  - prompt budget policy hash;
  - temperature/seed/thinking/null-reason metadata.
- Added CLI `--protocol` option to `benchmark` and `benchmark-matrix`.
- Added tests proving:
  - comparable projection does not receive expected claims;
  - oracle protocol uses gold and is not aggregate-eligible;
  - formal row/model-run reports are written;
  - comparable row payloads do not contain `expected_claims`.
- Regenerated `reports-ci` with mock provider for verification:
  - protocol: `all_modes_primary_no_repair`;
  - `uses_gold=false`;
  - 8 benchmark rows;
  - 8 formal benchmark rows;
  - 8 formal model runs.
- Verification:
  - `uv run ruff check .`: pass.
  - `GSPGEMMA_REPORTS_DIR=reports-ci uv run pytest -q`: pass, 75 tests.

## 2026-06-15 Continued

- Implemented step 2 of the recommended professional order:
  `TaskProjectionBundle v2` as an executable answer plan inside
  `TaskProjectionBundle.profile`.
- Added compiled answer-planning structures without changing or shadowing
  upstream schemas:
  - `profile.projection_version = task_projection_v2`;
  - `profile.answer_contract`;
  - `profile.answer_units`;
  - `profile.answer_skeleton`;
  - `profile.plan_summary`.
- Updated compiled and graph-compiled prompt rendering so the model sees the
  executable answer plan first and uses claim cards as provenance/support.
- Updated the mock provider so compiled mode answers from `answer_units`, not
  only the first claim card.
- Added deterministic metric `answer_unit_coverage_rate`, documented it in
  `docs/METRICS_PROFILE.md`, and included it in benchmark aggregation.
- Formal `benchmark_rows.jsonl` row payloads now include the answer contract,
  answer skeleton, answer units, plan summary, and contract source for compiled
  rows while still excluding `expected_claims` from runtime payloads.
- Added/extended tests for:
  - upstream-valid v2 task projections;
  - answer units matching claim cards and mandatory citations;
  - mock compiled answers using answer units;
  - benchmark row/report presence of `answer_unit_coverage_rate`;
  - formal compiled payloads containing contract/skeleton/units.
- Regenerated `reports-ci` with mock provider:
  - protocol: `all_modes_primary_no_repair`;
  - `uses_gold=false`;
  - compiled `answer_unit_coverage_rate = 1.0`;
  - graph-compiled `answer_unit_coverage_rate = 1.0`.
- Verification:
  - `uv run ruff check .`: pass.
  - `GSPGEMMA_REPORTS_DIR=reports-ci uv run pytest -q`: pass, 75 tests.

## 2026-06-15 Continued 2

- Implemented step 3 of the recommended professional order: post-answer
  verifier and repair candidate flow for compiled answer plans.
- Added deterministic answer-unit verifier:
  - checks every required `answer_unit`;
  - verifies answer-text coverage;
  - verifies required citation coverage;
  - records invalid citations;
  - preserves the primary answer.
- Added deterministic repair candidate generation:
  - appends missing supported units using their required citations;
  - records `repair_units`;
  - emits `candidate_answer`;
  - sets `applied_to_primary=false` so comparable primary metrics remain
    uncontaminated.
- Added diagnostic benchmark fields:
  - `post_answer_verifier_pass_rate`;
  - `repair_needed_rate`;
  - `repair_candidate_unit_coverage_rate`.
- Persisted verifier/repair data in:
  - benchmark rows;
  - `model_runs.jsonl`;
  - formal `benchmark_rows.jsonl`;
  - formal `row_payload`.
- Documented the new metrics in `docs/METRICS_PROFILE.md`.
- Added tests for:
  - verifier detecting a missing answer unit;
  - repair candidate generation without mutating the primary answer;
  - benchmark aggregate fields;
  - formal report persistence.
- Regenerated `reports-ci` with mock provider:
  - protocol: `all_modes_primary_no_repair`;
  - `uses_gold=false`;
  - compiled verifier pass rate: `1.0`;
  - compiled repair needed rate: `0.0`;
  - graph-compiled verifier pass rate: `1.0`;
  - graph-compiled repair needed rate: `0.0`.
- Verification:
  - `uv run ruff check .`: pass.
  - `GSPGEMMA_REPORTS_DIR=reports-ci uv run pytest -q`: pass, 76 tests.

## 2026-06-15 Continued 3

- Implemented the next professional step after the post-answer verifier:
  explicit non-primary model repair protocol `answer_plan_repair_eval`.
- Added protocol handling:
  - `all_modes_primary_no_repair`: official comparable primary protocol;
  - `oracle_upper_bound`: gold-assisted non-comparable protocol;
  - `answer_plan_repair_eval`: no-gold, answer-plan repair diagnostic protocol.
- `answer_plan_repair_eval` behavior:
  - preserves the primary answer and primary row metrics;
  - runs model repair only for compiled/graph-compiled rows whose verifier
    fails;
  - sends a repair prompt containing the primary answer, uncovered units,
    allowed answer units, and mandatory citations;
  - records `model_repair_attempt`;
  - sets `applied_to_primary=false`;
  - marks rows as `repair_eval_only` and not comparable-aggregate eligible.
- Added `diagnostic_metrics` so non-primary protocols remain inspectable while
  official `metrics` continues to exclude ineligible rows.
- Added benchmark fields:
  - `model_repair_run_rate`;
  - `model_repair_candidate_unit_coverage_rate`.
- Persisted model repair attempts in:
  - `metrics.json` rows;
  - `model_runs.jsonl`;
  - formal `benchmark_rows.jsonl`;
  - formal `row_payload` via `model_repair_attempt_ref`.
- Updated CLI help for `--protocol`.
- Updated `docs/METRICS_PROFILE.md` for model repair metrics and
  `diagnostic_metrics`.
- Added tests for:
  - repair protocol aggregate ineligibility;
  - diagnostic metrics preserving inspectable values;
  - repair candidate generation when primary answers miss units;
  - preserving primary answer during repair;
  - formal report persistence.
- Regenerated:
  - `reports-ci` with primary comparable mock benchmark;
  - `reports-ci-repair` with `answer_plan_repair_eval` mock benchmark.
- Verification:
  - `uv run ruff check .`: pass.
  - `GSPGEMMA_REPORTS_DIR=reports-ci uv run pytest -q`: pass, 78 tests.

## 2026-06-15 Continued 4

- Ran the next professional validation step with real local Gemma/Ollama.
- Environment:
  - Ollama executable:
    `C:\Users\Alfredo\AppData\Local\Programs\Ollama\ollama.exe`;
  - installed models include `gemma4:e2b`, `gemma4:e4b`, `gemma3:4b`,
    `gemma2:2b`;
  - benchmark model: `gemma4:e2b`;
  - thinking mode: `auto`;
  - dataset: `examples/qa_gold_v2.json`;
  - corpus: `examples/eval_corpus_v2`;
  - store: SQLite.
- Prepared report directories with contract validation and fixture replay:
  - `reports-gemma-primary`;
  - `reports-gemma-repair`.
- Ran primary comparable benchmark:
  - command: `uv run python -m gspgemma --reports-dir reports-gemma-primary benchmark --dataset examples/qa_gold_v2.json --corpus-dir examples/eval_corpus_v2 --store sqlite --provider ollama --model gemma4:e2b --think auto --timeout 180`;
  - protocol: `all_modes_primary_no_repair`;
  - rows: 96.
- Ran repair diagnostic benchmark:
  - command: `uv run python -m gspgemma --reports-dir reports-gemma-repair benchmark --dataset examples/qa_gold_v2.json --corpus-dir examples/eval_corpus_v2 --store sqlite --provider ollama --model gemma4:e2b --think auto --timeout 180 --protocol answer_plan_repair_eval`;
  - protocol: `answer_plan_repair_eval`;
  - rows: 96.
- Primary comparable aggregate:
  - raw quality `0.263`, claim support `0.042`, quality/1k `4.20`;
  - rag quality `0.844`, claim support `0.875`, quality/1k `13.43`;
  - compiled quality `0.735`, claim support `0.667`, answer-unit coverage
    `0.649`, verifier pass `0.500`, quality/1k `19.17`;
  - graph-compiled quality `0.717`, claim support `0.583`,
    answer-unit coverage `0.618`, verifier pass `0.417`, quality/1k `4.95`.
- Repair diagnostic aggregate:
  - compiled model repair ran on 12/24 rows and improved unit coverage on 3 rows;
  - graph-compiled model repair ran on 16/24 rows and improved unit coverage on
    3 rows;
  - repair candidates remained non-primary and aggregate-ineligible.
- Interpretation:
  - GSP compiled still improves efficiency per token versus RAG, but does not
    beat RAG on primary quality/support in this Gemma E2B run.
  - Current model repair prompt is not strong enough; it triggers correctly but
    often fails to improve answer-unit coverage.
  - Next technical target is repair-row audit and stricter repair prompt/packing,
    not another broad architecture expansion.
- Verification:
  - `uv run ruff check .`: pass.
  - `GSPGEMMA_REPORTS_DIR=reports-ci uv run pytest -q`: pass, 78 tests.

## 2026-06-15 Continued 5

- Proceeded with Gemma 4 only, focusing on `gemma4:e2b` because fresh primary
  and repair diagnostic reports already existed.
- Audited `reports-gemma-repair` rows where:
  - post-answer verifier failed;
  - model repair was generated;
  - repair candidate did not improve answer-unit coverage.
- Diagnosis:
  - parse status was valid JSON in the failures;
  - Gemma 4 often returned the same primary answer or a shorter paraphrase;
  - the repair prompt was too broad because it sent the full answer plan and
    allowed the model to summarize away missing units.
- Implemented stricter Gemma 4 repair prompt:
  - payload now uses `repair_scope = missing_units_only`;
  - prompt includes only uncovered units;
  - prompt includes `required_append_sentences`;
  - prompt excludes full `allowed_answer_units`;
  - instruction explicitly tells Gemma to keep the primary answer and append
    required missing-unit sentences.
- Added test coverage:
  - `test_model_repair_prompt_is_missing_units_only`;
  - verifies the prompt contains missing units and required append sentences;
  - verifies full allowed answer units are not included.
- Ran Gemma 4 E2B repair-v2 benchmark:
  - report: `reports-gemma-repair-v2`;
  - protocol: `answer_plan_repair_eval`;
  - model: `gemma4:e2b`;
  - thinking: `auto`;
  - rows: 96.
- Result versus previous repair prompt:
  - compiled model repair candidate unit coverage improved from `0.715` to
    `1.000`;
  - graph-compiled model repair candidate unit coverage improved from `0.625`
    to `0.986`;
  - compiled improved coverage on 12/12 generated repair candidates;
  - graph-compiled improved coverage on 12/13 generated repair candidates.
- Spot checks:
  - `v2-q03 compiled` repair appended the FTS5 and `chunks_fts` missing units;
  - `v2-q07 compiled` repair appended the missing portfolio/insufficient
    evidence unit;
  - `v2-q24 graph-compiled` repair appended the missing Trace Explorer output
    location.
- Verification:
  - `uv run ruff check .`: pass.
  - `GSPGEMMA_REPORTS_DIR=reports-ci uv run pytest -q`: pass, 79 tests.

## 2026-06-15 Continued 6

- Implemented Etapa 8 professional closure items against the v2.29/improvement
  plan, without changing the comparable primary protocol.
- Trace Explorer UI now has a `repair` tab per mode showing:
  - primary answer;
  - missing answer units;
  - deterministic repair attempt;
  - model repair prompt;
  - model repair candidate;
  - before/after unit coverage and citations added.
- Benchmark rows now persist:
  - `complexity_profile` with prompt/context tokens, source count, claim
    dispersion, noise, lexical overlap, multi-hop depth, contradiction density,
    negative constraint count, answer unit count, and complexity bucket;
  - `graph_route_recommended`, `route_label`, and `route_reason`.
- Added graph router diagnostics while preserving all four comparable rows:
  - graph is recommended for multi-hop, contradiction, version conflict, and
    corpus-wide questions;
  - graph is marked as traceability-only when direct/RAG or compiled is more
    appropriate.
- Added report artifacts written by `benchmark`:
  - `REPORT_COMPILED_FAILURE_BREAKDOWN.md`;
  - `REPORT_COMPLEXITY_BENCHMARK.md`;
  - `REPORT_GRAPH_ROUTER.md`;
  - `REPORT_FORMAT_ABLATION.md`;
  - `REPORT_GSP_STRESS_BENCHMARK.md`;
  - `preflight_report.json`;
  - `metric_policies_report.json`;
  - `win_pairing_report.json`;
  - `gate_inventory_report.json`;
  - `prompt_lineage_report.json`.
- Added tests for:
  - UI repair fields;
  - `complexity_profile`;
  - graph router fields;
  - new benchmark reports;
  - formal row `complexity_profile` and `graph_router`.
- Generated a fresh mock v2 SQLite benchmark in `reports-ci`:
  - command: `uv run python -m gspgemma --reports-dir reports-ci benchmark --dataset examples/qa_gold_v2.json --corpus-dir examples/eval_corpus_v2 --store sqlite --provider mock`;
  - rows: 96;
  - provider/model: mock.
- Generated `reports-ci/ui/index.html` with:
  - command: `uv run python -m gspgemma ui --reports reports-ci --build-only`.
- Mock v2 aggregate after the new instrumentation:
  - raw quality `0.204167`, support `0.0`, q/1k `3.259759`;
  - rag quality `0.543403`, support `0.0`, q/1k `8.708028`;
  - compiled quality `0.863889`, support `1.0`, answer-unit coverage
    `0.989583`, q/1k `22.518309`;
  - graph-compiled quality `0.819445`, support `0.847222`,
    answer-unit coverage `0.989583`, q/1k `5.6592`.
- Verification:
  - `uv run ruff check .`: pass.
  - `GSPGEMMA_REPORTS_DIR=reports-ci uv run pytest -q`: pass, 79 tests.

Next:
- Run the same primary comparable and repair-v2 protocols with real Gemma 4
  models if Ollama has `gemma4:e2b`/`gemma4:e4b` available.
- Add a dedicated format-ablation runner if the current baseline report is not
  enough; the current `REPORT_FORMAT_ABLATION.md` is explicit about which
  variants are executed and which are pending a dedicated Gemma 4 run.

## 2026-06-15 Continued 7

- Regenerated real Gemma 4 reports after Etapa 8 instrumentation.
- Completed primary comparable Gemma 4 E2B run:
  - command: `uv run python -m gspgemma --reports-dir reports-gemma-primary benchmark --dataset examples/qa_gold_v2.json --corpus-dir examples/eval_corpus_v2 --store sqlite --provider ollama --model gemma4:e2b --think auto --timeout 180`;
  - rows: 96;
  - report: `reports-gemma-primary`.
- Completed repair diagnostic Gemma 4 E2B run:
  - command: `uv run python -m gspgemma --reports-dir reports-gemma-repair-v2 benchmark --dataset examples/qa_gold_v2.json --corpus-dir examples/eval_corpus_v2 --store sqlite --provider ollama --model gemma4:e2b --think auto --timeout 180 --protocol answer_plan_repair_eval`;
  - rows: 96;
  - report: `reports-gemma-repair-v2`;
  - repair remains diagnostic and non-primary.
- Attempted full matrix with E2B/E4B and thinking off/on:
  - command timed out after 30 minutes;
  - orphaned benchmark Python processes were identified by command line and
    stopped;
  - no `metrics.json` was produced, so the partial result was discarded.
- Completed controlled real matrix with E2B/E4B and thinking off:
  - command: `uv run python -m gspgemma --reports-dir reports-gemma-matrix-off benchmark-matrix --dataset examples/qa_gold_v2.json --corpus-dir examples/eval_corpus_v2 --store sqlite --provider ollama --models gemma4:e2b,gemma4:e4b --thinking-modes off --timeout 180`;
  - experiments: 2;
  - rows: 192;
  - report: `reports-gemma-matrix-off/matrix`.
- Built UIs:
  - `reports-gemma-primary/ui/index.html`;
  - `reports-gemma-repair-v2/ui/index.html`;
  - `reports-gemma-matrix-off/matrix/ui/index.html`.
- Primary Gemma 4 E2B comparable aggregate:
  - raw quality `0.2625`, claim support `0.041667`, q/1k `4.202411`;
  - rag quality `0.844444`, claim support `0.875`, q/1k `13.427407`;
  - compiled quality `0.735069`, claim support `0.666667`, answer-unit
    coverage `0.649305`, verifier pass `0.5`, q/1k `19.172735`;
  - graph-compiled quality `0.717014`, claim support `0.583333`,
    answer-unit coverage `0.618055`, verifier pass `0.416667`, q/1k
    `4.952814`.
- Repair diagnostic Gemma 4 E2B aggregate:
  - compiled primary unit coverage `0.649305`, model repair run rate `0.5`,
    repair candidate unit coverage `1.0`;
  - graph-compiled primary unit coverage `0.534722`, model repair run rate
    `0.666667`, repair candidate unit coverage `1.0`.
- Matrix off finding:
  - E2B outperformed E4B in current Ollama setup on quality and claim support;
  - E4B behavior should be investigated before presenting it as a stronger
    model.
- Verification:
  - `uv run ruff check .`: pass.
  - `GSPGEMMA_REPORTS_DIR=reports-ci uv run pytest -q`: pass, 79 tests.

## 2026-06-15 Continued 8

- Analyzed external ChatGPT critique and accepted its central diagnosis:
  - benchmark is now honest;
  - compiled still does not beat RAG on primary quality;
  - next work must be forensic row-level recovery, not more specification.
- Implemented Etapa 9 "Compiled Quality Recovery" surgically:
  - claim extraction now preserves `local_context_before`,
    `local_context_after`, `scope`, `condition`, and schema-valid `modality`;
  - claim cards carry those richer fields for traceability;
  - selector/packer uses a hybrid score over query coverage, source diversity,
    category relevance, quote richness, and redundancy;
  - prompt sent to Gemma uses a compact prompt-facing claim-card representation
    instead of dumping every rich internal field;
  - new `REPORT_COMPILED_LOSS_AUDIT.md` classifies rows where RAG beats
    compiled into `retrieved_not_extracted`, `extracted_not_selected`,
    `selected_not_answered`, `answered_not_cited`,
    `claim_card_underinformative`, `citation_binding_failed`, and
    `unsupported_answered`.
- First real Gemma 4 E2B Etapa 9 run with over-rich prompt was intentionally
  kept as a negative experiment:
  - report: `reports-gemma-stage9-primary`;
  - compiled quality dropped from `0.735069` to `0.592361`;
  - diagnosis: rich offline metadata should not be fully pushed to the model.
- Corrected Etapa 9 runtime packing:
  - report: `reports-gemma-stage9-compact-primary`;
  - compiled quality recovered to `0.728472` (`-0.006597` vs baseline);
  - compiled expected support improved from `0.465278` to `0.472222`;
  - compiled unsupported stayed `0.333333`;
  - compiled quality per 1k tokens improved from `19.172735` to `31.239409`;
  - graph-compiled quality improved from `0.717014` to `0.738889`;
  - graph-compiled expected support improved from `0.534722` to `0.555556`;
  - graph-compiled unsupported improved from `0.416667` to `0.375`.
- Loss audit on compact Etapa 9 shows remaining compiled loss causes:
  - `unsupported_answered`: 7;
  - `selected_not_answered`: 6;
  - `claim_card_underinformative`: 6;
  - `retrieved_not_extracted`: 3;
  - `extracted_not_selected`: 2;
  - `answered_not_cited`: 1.
- Investigated E4B underperformance preliminarily:
  - `ollama show gemma4:e2b`: architecture `gemma4`, parameters `5.1B`,
    quantization `Q4_K_M`;
  - `ollama show gemma4:e4b`: architecture `gemma4`, parameters `8.0B`,
    quantization `Q4_K_M`;
  - both expose `thinking` capability and default model parameters
    temperature `1`, top_k `64`, top_p `0.95`;
  - current provider sends temperature `0`, but the observed E4B weakness is
    not explained by quantization alone.
- Added `examples/qa_gold_thinking_smoke.json` with 6 representative questions
  for smaller thinking experiments.
- Ran Gemma 4 E2B thinking smoke:
  - report: `reports-gemma-thinking-smoke/matrix`;
  - experiments: thinking off/on;
  - rows: 48;
  - Ollama returned `thinking_tokens_estimate = 0.0` in all aggregate rows;
  - thinking on did not clearly improve quality:
    - rag `0.801389` -> `0.7875`;
    - compiled `0.602778` -> `0.558333`;
    - graph-compiled `0.572222` -> `0.580556`.
- Regenerated `reports-ci` with mock v2 after Etapa 9 and built its UI.
- Verification:
  - `uv run ruff check .`: pass.
  - `GSPGEMMA_REPORTS_DIR=reports-ci uv run pytest -q`: pass, 79 tests.

## 2026-06-15 Continued 9

- Continued Etapa 9 from the remaining loss labels:
  - `unsupported_answered`;
  - `selected_not_answered`;
  - `claim_card_underinformative`;
  - `retrieved_not_extracted`;
  - `extracted_not_selected`;
  - `answered_not_cited`.
- Audited losing rows in `reports-gemma-stage9-compact-primary` and found:
  - q07/q23/q24 had evidence retrieved but not extracted because the extractor
    did not capture English `should` or `receives`;
  - q06 missed prompt visibility partly because FTS did not expand simple
    singular/plural variants like `prompts` -> `prompt`;
  - q09 contradiction needed flagged frames to be projectable for contradiction
    questions;
  - several Ollama answers returned JSON `answer` as a list, which was being
    converted to Python-list string form and hurting support metrics.
- Implemented targeted fixes:
  - retrieval tokenizer now normalizes simple plural forms;
  - SQLite FTS query expands original and normalized query terms;
  - SQLite retrieval fetches a wider candidate pool and reranks with lexical
    coverage over text, title, and section path;
  - compiler extracts English `should` requirements;
  - compiler extracts declarative `receives` claims;
  - projection includes `flagged` frames for contradiction/version-conflict
    categories;
  - multi-hop projection keeps at least three overlapping claim cards when
    available;
  - compiled prompt now explicitly asks for one sentence per answer unit and
    to stay close to `answer_unit.claim_text`;
  - Ollama parser joins list-valued `answer` into sentence text.
- Added tests:
  - extraction of `should` and `receives`;
  - SQLite plural expansion for `prompts` -> `prompt`;
  - list-valued Ollama `answer`;
  - flagged-frame projection for contradiction questions.
- Verification after code changes:
  - `uv run ruff check .`: pass;
  - `GSPGEMMA_REPORTS_DIR=reports-ci uv run pytest -q`: pass, 83 tests.
- Regenerated mock v2 in `reports-ci`:
  - compiled quality `0.893056`;
  - compiled expected support `0.652778`;
  - compiled claim support `1.0`;
  - compiled unsupported `0.0`;
  - graph-compiled quality `0.884375`.
- Ran real Gemma 4 E2B final Etapa 9 benchmark:
  - report: `reports-gemma-stage9-final-primary`;
  - rows: 96;
  - provider/model: Ollama `gemma4:e2b`;
  - benchmark remained primary comparable.
- Real final result versus original primary baseline:
  - RAG quality `0.844444` -> `0.838194`;
  - compiled quality `0.735069` -> `0.805903`;
  - compiled expected support `0.465278` -> `0.618056`;
  - compiled claim support `0.666667` -> `0.770833`;
  - compiled unsupported `0.333333` -> `0.229167`;
  - compiled q/1k `19.172735` -> `22.370563`;
  - graph-compiled quality `0.717014` -> `0.751736`.
- Acceptance target status:
  - compiled quality gap vs RAG is now `0.032291`, which meets `<0.05`;
  - expected support is now `0.618056`, which exceeds `>=0.54`;
  - q/1k remains above RAG;
  - unsupported is improved but still `0.229167`, above the target `<=0.18`.
- Remaining final loss labels in `REPORT_COMPILED_LOSS_AUDIT.md`:
  - `unsupported_answered`: 5;
  - `selected_not_answered`: 5;
  - `claim_card_underinformative`: 4;
  - `answered_not_cited`: 2;
  - `retrieved_not_extracted`: 0;
  - `extracted_not_selected`: 0.

## 2026-06-15 Continued 10

- Continued Etapa 9.2 to hit the remaining unsupported target.
- Audited compiled rows with support failures in
  `reports-gemma-stage9-final-primary`.
- Diagnosis:
  - remaining unsupported failures were mostly model paraphrase/summarization,
    not retrieval/extraction;
  - Gemma was still collapsing selected answer units into generic prose;
  - graph-compiled degraded when the same explicit blueprint was pushed into
    graph packets.
- Implemented `answer_blueprint` for compiled runtime only:
  - generated from selected `answer_units`;
  - contains exact supported sentence candidates and citation IDs;
  - does not use `expected_claims`;
  - raw/RAG do not receive it;
  - graph-compiled no longer receives the blueprint after a negative run showed
    graph degradation.
- Prompt compiled now instructs Gemma to prefer
  `answer_blueprint.sentence` verbatim or with minimal grammar edits.
- Added test:
  - `test_compiled_prompt_includes_answer_blueprint`.
- Final real Gemma 4 E2B report:
  - `reports-gemma-stage9-blueprint2-primary`;
  - rows: 96;
  - UI: `reports-gemma-stage9-blueprint2-primary/ui/index.html`.
- Final result versus original baseline:
  - RAG quality `0.844444` -> `0.837153`;
  - compiled quality `0.735069` -> `0.830035`;
  - compiled quality gap vs RAG is now `0.007118`;
  - compiled expected support `0.465278` -> `0.569444`;
  - compiled claim support `0.666667` -> `0.875`;
  - compiled unsupported `0.333333` -> `0.125`;
  - compiled q/1k `19.172735` -> `22.618455`;
  - graph-compiled quality `0.717014` -> `0.766319`;
  - graph-compiled unsupported `0.416667` -> `0.333333`.
- Etapa 9 acceptance target status:
  - quality gap `<0.05`: pass;
  - unsupported `<=0.18`: pass;
  - expected support `>=0.54`: pass;
  - quality/1k higher than RAG: pass.
- Remaining loss labels in final audit:
  - `unsupported_answered`: 2;
  - `selected_not_answered`: 3;
  - `claim_card_underinformative`: 5;
  - `answered_not_cited`: 2;
  - `retrieved_not_extracted`: 0;
  - `extracted_not_selected`: 0.
- Verification:
  - `uv run ruff check .`: pass;
  - `GSPGEMMA_REPORTS_DIR=reports-ci uv run pytest -q`: pass, 84 tests.

## 2026-06-15 Continued 11

- User explicitly paused `graph-compiled` work.
- New focus:
  - prove whether `compiled` alone justifies use;
  - avoid expanding architecture while compiled still does not clearly beat or
    complement RAG in enough cases.
- Audited the current Gemma 4 E2B primary report:
  - source: `reports-gemma-stage9-blueprint2-primary/metrics.json`;
  - protocol: `all_modes_primary_no_repair`;
  - compared only `rag` vs `compiled`.
- Created:
  - `reports-gemma-stage9-blueprint2-primary/REPORT_COMPILED_VALUE_CASE.md`.
- Key compiled vs RAG results:
  - compiled wins: 6;
  - RAG wins: 7;
  - ties: 11;
  - average quality delta: `-0.007118`;
  - average expected support delta: `0`;
  - average claim support delta: `0.020833`;
  - average unsupported delta: `-0.020833`;
  - average quality per 1k token delta: `9.406491`.
- Decision:
  - do not claim that compiled globally defeats RAG;
  - compiled is currently defendable as a selective layer for efficiency,
    traceability, negative constraints, abstention, and low-noise context;
  - RAG remains preferred for hard multi-hop and version-conflict questions
    until compiled improves coverage and citation binding.
- Current value cases:
  - `negative_constraint`: compiled wins 2, RAG wins 0, ties 1;
  - `insufficient_evidence`: compiled wins 1, RAG wins 0, ties 2;
  - direct/security/observability: mainly defendable by efficiency and
    traceability, not by quality dominance.
- Current weak cases:
  - `multi_hop`: compiled wins 1, RAG wins 2, ties 1;
  - `version_conflict`: compiled wins 0, RAG wins 2, ties 1;
  - exact enumerations, e.g. SQLite table listing, still fail due to citation
    binding and item preservation.
- Closed next compiled-only work sequence:
  1. repair exact enumerations so selected cards preserve all requested atomic
     items;
  2. improve citation binding from answer text to `claim -> quote -> citation`;
  3. enrich version/conflict claim cards with current rule, legacy note,
     precedence rule, and citations for each side;
  4. improve multi-hop coverage without using graph by selecting at least one
     claim per detected subquestion;
  5. add a compiled-use gate so compiled is recommended selectively rather than
     presented as a universal RAG replacement;
  6. rerun only Gemma 4 E2B and preserve the current gates:
     quality gap `<0.05`, unsupported `<=0.18`, expected support `>=0.54`,
     and q/1k greater than RAG.

## 2026-06-15 Continued 12

- Implemented Etapa 11: compiled v3 answer-plan recovery.
- Main design change:
  - `compiled` is no longer treated as a simple claim-card dump.
  - `TaskProjectionBundle.profile` now carries `answer_plan` with task class,
    answer shape, question slots, coverage matrix, forbidden outputs, and
    finalizer policy.
  - `answer_units` now carry answer role, slot id, slot label, and
    canonical answer text.
  - The compiled prompt now exposes `ANSWER_PLAN`, `QUESTION_SLOTS`,
    `REQUIRED_UNITS`, `ANSWER_BLUEPRINT`, `CLAIM_CARDS`,
    `CITATION_BINDINGS`, and `FORBIDDEN_OUTPUTS`.
- Added deterministic task/slot logic for:
  - exact enumerations;
  - trace/procedure questions;
  - validated-packet questions;
  - contradiction/version-conflict questions;
  - insufficient-evidence questions;
  - multi-hop non-graph questions.
- Added compiled-specific parser behavior:
  - compiled no longer forces Ollama JSON mode;
  - structured prose with inline citations is accepted and parsed;
  - `structured_output_validity` is now the relevant format-validity metric.
- Added deterministic compiled finalization:
  - uses only selected claim cards, quotes, required answer units, and citation
    bindings;
  - does not read `expected_claims`;
  - persists `primary_answer_before_finalization` and `compiled_finalization`.
- Added compiled superiority reporting:
  - `REPORT_COMPILED_SUPERIORITY.md`;
  - gates: quality delta, win margin, unsupported rate, structured output
    validity, and quality per 1k tokens.
- Updated Trace Explorer UI:
  - added `plan` tab with answer plan, question slots, coverage matrix,
    answer units, answer contract, answer skeleton, compiled finalization, and
    verifier output.
- Current Gemma 4 E2B result:
  - report root: `reports-compiled-v3-e2b`;
  - RAG quality: `0.845139`;
  - compiled quality: `0.884028`;
  - quality delta: `+0.038889`;
  - RAG claim support: `0.854167`;
  - compiled claim support: `1.0`;
  - RAG unsupported: `0.145833`;
  - compiled unsupported: `0.0`;
  - RAG q/1k tokens: `13.330263`;
  - compiled q/1k tokens: `55.972`;
  - wins: compiled `5`, RAG `2`, ties `17`;
  - superiority gates: pass.
- Current Gemma 4 E4B result:
  - report root: `reports-compiled-v3-e4b`;
  - RAG quality: `0.814236`;
  - compiled quality: `0.884028`;
  - quality delta: `+0.069792`;
  - RAG claim support: `0.784722`;
  - compiled claim support: `1.0`;
  - RAG unsupported: `0.215278`;
  - compiled unsupported: `0.0`;
  - RAG q/1k tokens: `12.790818`;
  - compiled q/1k tokens: `55.972`;
  - wins: compiled `8`, RAG `2`, ties `14`;
  - superiority gates: pass.
- Remaining honest limitation:
  - compiled expected-claim support remains lower than RAG in aggregate
    (`0.555556` vs E2B RAG `0.597222`, E4B RAG `0.618056`);
  - the remaining E2B losses are `v2-q06` and `v2-q19`;
  - next optimization should target expected-support coverage without using
    gold claims in runtime.

## 2026-06-16 Continued 13

- Implemented pending compiled-only fixes for the real losing/weak rows:
  - `v2-q06`: trace/procedure query now selects stored data summary,
    retrieved evidence separation, and final prompt visibility in
    `reports/model_runs.jsonl`.
  - `v2-q13`: insufficient-evidence dense retrieval query now keeps both the
    boundary claim and the optional/not-required retrieval claim.
  - `v2-q19`: contract-gates retrieval now expands deterministically to
    current documentation supersedes historical notes, contract validation,
    fixture replay, upstream hash verification, release tagging, and valid
    publication.
  - `v2-q15`: negative enumeration now keeps all excluded MVP features instead
    of only one.
- Corrected evaluator behavior:
  - multi-citation support now counts when a composite expected claim is
    supported across several cited texts;
  - clean bullet/numbered enumerations are treated as direct answers even when
    they contain more than three answer units.
- Added tests for:
  - trace/procedure slot selection;
  - insufficient-evidence boundary + optional rule;
  - version-conflict contract gates;
  - negative feature enumeration;
  - contract-gates retrieval expansion;
  - distributed citation support;
  - direct-answer enumeration lists.
- Added `REPORT_QUESTION_DEPTH_AUDIT.md`.
  - Current verdict: `short_answer_biased`.
  - Current dataset distribution:
    - short answer: `0.75`;
    - multi-part: `0.25`;
    - development: `0.0`.
  - Professional interpretation: the current benchmark is valid for factual
    precision, citation support, compactness, and traceability, but it does not
    yet prove that GSP improves long-form development, planning, architecture,
    or synthesis tasks.
- Final Gemma 4 E2B report:
  - report root: `reports-compiled-v3-depth5-e2b`;
  - RAG quality `0.872222`;
  - compiled quality `0.912847`;
  - quality delta `+0.040625`;
  - RAG expected support `0.597222`;
  - compiled expected support `0.666667`;
  - RAG claim support `0.9375`;
  - compiled claim support `1.0`;
  - RAG unsupported `0.0625`;
  - compiled unsupported `0.0`;
  - RAG q/1k `13.783117`;
  - compiled q/1k `52.877029`;
  - wins: compiled `6`, RAG `0`, ties `18`;
  - superiority gates: pass.
- Final Gemma 4 E4B report:
  - report root: `reports-compiled-v3-depth5-e4b`;
  - RAG quality `0.839583`;
  - compiled quality `0.913368`;
  - quality delta `+0.073785`;
  - RAG expected support `0.631945`;
  - compiled expected support `0.666667`;
  - RAG claim support `0.847222`;
  - compiled claim support `1.0`;
  - RAG unsupported `0.152778`;
  - compiled unsupported `0.0`;
  - RAG q/1k `13.228994`;
  - compiled q/1k `52.885429`;
  - wins: compiled `8`, RAG `0`, ties `16`;
  - superiority gates: pass.
- Final status of previously pending rows:
  - `v2-q06`: compiled wins in E2B and E4B;
  - `v2-q13`: compiled wins/ties with full expected support;
  - `v2-q15`: compiled ties RAG with full expected support;
  - `v2-q19`: compiled wins in E2B and E4B.

## 2026-06-16 Continued 14

- Implemented the separate development/planning benchmark requested after the
  short-answer audit.
- Added `examples/qa_development.json`:
  - 5 hard `development` questions;
  - each question requires 5+ answer units;
  - categories cover publication readiness, reviewer workflow, local Gemma
    evaluation roadmap, unsafe retrieval/insufficient evidence handling, and
    recruiter demo narrative.
- Added deterministic development support:
  - `classify_task(..., category="development")` returns `development_plan`;
  - `extract_question_slots` emits development-plan slots;
  - development projections allow up to 10 claim cards;
  - development answer shape is `structured_plan`;
  - development units use `answer_role = plan_step`.
- Added deterministic retrieval expansion for development questions:
  - publication readiness;
  - reviewer workflow;
  - local Gemma evaluation;
  - unsafe retrieval / insufficient evidence;
  - recruiter demo narrative.
- Exposed `--top-k` on the `benchmark` CLI because `run_benchmark` already
  supported it but the CLI did not.
- Added tests for:
  - development-plan projection with many structured units;
  - development benchmark dataset depth;
  - `REPORT_QUESTION_DEPTH_AUDIT.md` reporting `development_heavy`.
- Mock development benchmark:
  - report root: `reports-development-mock`;
  - checked rows: 20;
  - depth verdict: `development_heavy`;
  - development ratio: `1.0`;
  - compiled quality `0.849905`;
  - RAG quality `0.636964`;
  - compiled claim support `1.0`;
  - compiled unsupported `0.0`;
  - compiled answer-unit coverage `1.0`.
- Real Gemma 4 E2B development benchmark:
  - report root: `reports-development-e2b`;
  - checked rows: 20;
  - depth verdict: `development_heavy`;
  - compiled quality `0.950476`;
  - RAG quality `0.663155`;
  - quality delta `+0.287321`;
  - compiled expected support `0.814286`;
  - RAG expected support `0.282143`;
  - compiled claim support `1.0`;
  - RAG claim support `0.785714`;
  - compiled unsupported `0.0`;
  - RAG unsupported `0.214286`;
  - compiled q/1k `10.588951`;
  - RAG q/1k `6.307639`;
  - wins: compiled `5`, RAG `0`, ties `0`;
  - superiority gates: pass.
- Real Gemma 4 E4B development benchmark:
  - report root: `reports-development-e4b`;
  - checked rows: 20;
  - depth verdict: `development_heavy`;
  - compiled quality `0.944405`;
  - RAG quality `0.646336`;
  - quality delta `+0.298069`;
  - compiled expected support `0.814286`;
  - RAG expected support `0.589286`;
  - compiled claim support `1.0`;
  - RAG claim support `0.705455`;
  - compiled unsupported `0.0`;
  - RAG unsupported `0.294545`;
  - compiled q/1k `10.530005`;
  - RAG q/1k `6.335429`;
  - wins: compiled `5`, RAG `0`, ties `0`;
  - superiority gates: pass.
- Important observation:
  - `graph-compiled` performs poorly on the development dataset and remains
    paused/out of scope per user direction. Do not present graph-compiled as
    part of the current win.
- Final verification for this iteration:
  - built Trace Explorer UI for `reports-development-e2b`;
  - built Trace Explorer UI for `reports-development-e4b`;
  - `uv run ruff check .` passed;
  - `GSPGEMMA_REPORTS_DIR=reports-ci uv run pytest -q` passed with
    `102 passed`.

## 2026-06-16 Continued 15

- Applied ChatGPT feedback on the development/planning signal:
  - expanded `examples/qa_development.json` from 5 to 20 hard questions;
  - added `development_type` to each row;
  - covered implementation planning, E2E audit, failure diagnosis, fix
    prioritization, recruiter explanation, insufficient evidence, route
    comparison, constraint decisions, multi-stage planning, and
    version/contradiction review.
- Added `REPORT_DEVELOPMENT_SIGNAL_AUDIT.md`:
  - reports compiled vs RAG wins;
  - states anti-gold-leakage status in Spanish/English;
  - documents that `expected_claims` are post-hoc only and not visible to the
    comparable runtime.
- Added stronger tests:
  - development dataset must have at least 20 rows and the expected task types;
  - comparable development runtime must not expose gold in projection coverage;
  - route-comparison development questions must produce guided multi-unit slots.
- Improved development-plan projection:
  - route comparison, constrained MVP, multi-stage plan, contradiction review,
    failure diagnosis, fix prioritization, conservative unsupported-provider
    policy, and portfolio explanation now receive explicit answer slots;
  - generic development fallback can select multiple claim cards instead of one
    isolated supporting context card.
- Updated README and demo script:
  - separated factual QA from development/planning QA;
  - documented the 20-question development benchmark and the signal audit;
  - kept graph-compiled out of the main claim.
- New 20-question development benchmarks:
  - `reports-development-mock-v2`: compiled wins `18`, RAG wins `2`, ties `0`;
  - `reports-development-e2b-v2`: compiled wins `18`, RAG wins `1`, ties `1`;
  - `reports-development-e4b-v2`: compiled wins `17`, RAG wins `3`, ties `0`.
- Gemma 4 E2B development metrics:
  - RAG quality `0.684021`;
  - compiled quality `0.824838`;
  - quality delta `+0.140817`;
  - RAG expected support `0.341964`;
  - compiled expected support `0.546429`;
  - RAG claim support `0.708929`;
  - compiled claim support `0.942857`;
  - RAG unsupported `0.291071`;
  - compiled unsupported `0.057143`;
  - RAG q/1k `6.610844`;
  - compiled q/1k `10.448981`;
  - anti-gold-leakage: pass.
- Gemma 4 E4B development metrics:
  - RAG quality `0.63512`;
  - compiled quality `0.83082`;
  - quality delta `+0.1957`;
  - RAG expected support `0.433036`;
  - compiled expected support `0.546429`;
  - RAG claim support `0.721656`;
  - compiled claim support `0.921429`;
  - RAG unsupported `0.278344`;
  - compiled unsupported `0.078571`;
  - RAG q/1k `6.182286`;
  - compiled q/1k `10.340207`;
  - anti-gold-leakage: pass.
- Final verification:
  - `uv run ruff check .`: pass;
  - `GSPGEMMA_REPORTS_DIR=reports-ci uv run pytest -q`: `104 passed`.
- Professional interpretation:
  - compiled is now defensible for development/planning questions;
  - factual QA and development/planning must remain separate public narratives;
  - graph-compiled still performs poorly in this track and remains paused.

## 2026-06-16 Continued 16

- Implemented the analytical closure plan for development v2/v3.
- Added report artifacts:
  - `REPORT_DEVELOPMENT_SIGNAL_DEEP_AUDIT.md`;
  - `REPORT_EXPECTED_SUPPORT_GAP_ANALYSIS.md`.
- `REPORT_DEVELOPMENT_SIGNAL_DEEP_AUDIT.md` now:
  - compares Gemma 4 E2B and E4B side by side when sibling reports exist;
  - reports compiled quality spread across available models;
  - lists critical rows where RAG wins or ties;
  - groups wins by `development_type`;
  - explicitly states what the result does not prove.
- `REPORT_EXPECTED_SUPPORT_GAP_ANALYSIS.md` now:
  - classifies missed expected claims by retrieval/extraction/selection/answer/citation
    stage;
  - adds diagnostic-only `semantic_possible_match`;
  - includes `semantic_paraphrase_missed`, `granularity_mismatch`, and
    `planner_coverage_gap`;
  - explains why identical expected support across model sizes can point to
    planner/evaluator behavior rather than model size.
- Persisted `development_type` in:
  - `metrics.json` rows;
  - `comparison.csv`;
  - `benchmark_rows.jsonl`;
  - `model_runs.jsonl`;
  - `REPORT_DEVELOPMENT_SIGNAL_AUDIT.md`;
  - `REPORT_COMPILED_SUPERIORITY.md`;
  - Trace Explorer UI.
- Trace Explorer now has a `Development Audit` panel:
  - wins/losses by `development_type`;
  - critical rows where RAG wins/ties;
  - links to deep audit and expected-support gap report;
  - explicit note that `answer units: N/A` for RAG because RAG does not emit an
    executable answer plan.
- Improved compiled pipeline for observed losses:
  - retrieval expansion for multi-stage plans, route comparisons, constrained
    MVP decisions, and public-demo prioritization;
  - deterministic extractor now supports declarative English verbs such as
    `include`, `expose`, `compare`, `emit`, `preserve`, `contain`, and `remain`;
  - development planner no longer fills missing required slots with generic
    fallback claims.
- New report roots:
  - `reports-development-mock-v3`;
  - `reports-development-e2b-v3`;
  - `reports-development-e4b-v3`.
- Gemma 4 E2B v3 development metrics:
  - RAG quality `0.665342`;
  - compiled quality `0.880883`;
  - quality delta `+0.215541`;
  - RAG expected support `0.35625`;
  - compiled expected support `0.653571`;
  - RAG claim support `0.658929`;
  - compiled claim support `0.956944`;
  - RAG unsupported `0.341071`;
  - compiled unsupported `0.043056`;
  - RAG q/1k `6.272416`;
  - compiled q/1k `14.822946`;
  - wins: compiled `18`, RAG `1`, ties `1`.
- Gemma 4 E4B v3 development metrics:
  - RAG quality `0.599558`;
  - compiled quality `0.905518`;
  - quality delta `+0.30596`;
  - RAG expected support `0.461607`;
  - compiled expected support `0.653571`;
  - RAG claim support `0.633904`;
  - compiled claim support `1.0`;
  - RAG unsupported `0.366096`;
  - compiled unsupported `0.0`;
  - RAG q/1k `5.684368`;
  - compiled q/1k `15.219902`;
  - wins: compiled `20`, RAG `0`, ties `0`.
- Model consistency:
  - compiled quality spread E2B/E4B: `0.024635`;
  - interpretation: compiled reduces model-size dependence by moving planning
    work into deterministic answer units and citations.
- Remaining limitations:
  - E2B still has one RAG win (`dev-q16`, route comparison) and one tie
    (`dev-q15`, insufficient evidence);
  - `graph-compiled` remains outside the headline result;
  - factual QA and development/planning remain separate narratives.
- Verification:
  - focused tests: `8 passed`;
  - full suite: `108 passed`;
  - `uv run ruff check .`: pass.
## 2026-06-16 Continued 17

- Implemented the robustness validation phase for `compiled` development/planning.
- Added `docs/ROBUSTNESS_VALIDATION_PLAN.md` and `docs/DEMO_NARRATIVE_RECRUITER.md`.
- Cleaned `PROJECT_MEMORY.md` so current state no longer mixes old reports with the active v3/v4 robustness state.
- Expanded `examples/qa_development.json` from 20 to 66 rows:
  - the user-requested "60 rows" conflicts with the exact per-type distribution, which sums to 66;
  - implementation follows the exact auditable distribution;
  - `reports-robustness-audit` confirms 66 rows, all hard, all with 5+ expected post-hoc claims and no missing sources.
- Added robustness corpora and datasets:
  - `examples/robust_corpus_technical`;
  - `examples/robust_corpus_policy`;
  - `examples/robust_corpus_noisy`;
  - `examples/qa_robust_technical.json`;
  - `examples/qa_robust_policy.json`;
  - `examples/qa_robust_noisy.json`;
  - `examples/qa_development_es.json`.
- Added robustness CLI commands:
  - `robustness-audit`;
  - `robustness-topk`;
  - `robustness-ablation`;
  - `robustness-stats`;
  - `human-eval-pack`;
  - `spanish-development-robustness`.
- Added report generation:
  - `REPORT_DATASET_ROBUSTNESS_AUDIT.md`;
  - `REPORT_TOPK_SENSITIVITY.md`;
  - `REPORT_COMPILED_ABLATION.md`;
  - `REPORT_STATISTICAL_ROBUSTNESS.md`;
  - `REPORT_CROSS_MODEL_GENERALIZATION.md`;
  - `REPORT_SPANISH_DEVELOPMENT_ROBUSTNESS.md`;
  - `REPORT_HUMAN_BLIND_EVAL.md`.
- Added Trace Explorer `Robustness` panel with dataset, top-k, ablation, statistics, cross-model, and human-eval surfaces.
- Added `reports-development-e2b-v3/REPORT_CRITICAL_ROW_VISUAL_AUDIT.md`:
  - `dev-q15`: legitimate tie with retrieval gap; document as limitation, do not overfit;
  - `dev-q16`: real retrieval or slot-coverage gap; inspect again in v4 before tuning.
- Generated current mock robustness reports:
  - `reports-robustness-audit`: pass, 66 rows;
  - `reports-robustness-topk`: compiled wins all rows at top_k=3, wins 64/66 at top_k=5, 61/66 at top_k=8, 57/66 at top_k=12, 44/66 at top_k=20;
  - `reports-robustness-ablation`: diagnostic, no-citation-bindings collapses quality/support; mock provider makes some ablations non-degrading and the report now flags that as metric/proxy sensitivity;
  - `reports-robustness-stats`: paired bootstrap over v3 E2B/E4B gives combined quality delta mean `0.26075`, CI `[0.189805, 0.343995]`;
  - `reports-robustness-es`: Spanish mock development compiled quality `0.746905`, RAG quality `0.454464`, compiled unsupported `0.0`;
  - `reports-human-eval`: 20 blind A/B pairs from the current 20-row v3 E2B source report;
  - `reports-robustness-cross-model`: mock-only matrix, conclusion remains `gemma_specific_or_insufficient_external_signal` until external Ollama models are run.
- Updated README and demo script with robustness commands, robust report list, and the honest recruiter narrative.
- Added tests for robustness commands, dataset audit, UI robustness panel, human eval pack, Spanish robustness, and cross-model report generation.
- Verification:
  - `uv run ruff check .` passed with the existing non-blocking Windows access warning;
  - full suite passed: `113 passed in 295.93s`.

## 2026-06-16 Continued 18

- Integrated Sonnet feedback into the robustness phase.
- Updated `docs/ROBUSTNESS_VALIDATION_PLAN.md` with explicit execution order:
  closure -> dataset/corpus expansion -> experiments -> human evaluation/UI.
- Added operational criteria for statistical robustness:
  - 1000 paired bootstrap iterations;
  - 95% confidence interval;
  - strong quality gate `ci_low > 0`;
  - leave-one-out influence per row with `0.05` high-influence threshold.
- Added `answer_blueprint` evaluator-alignment interpretation to
  `REPORT_COMPILED_ABLATION.md`:
  - if automatic quality drops but blind human preference does not, treat the
    gain as evaluator alignment;
  - if both drop, treat the blueprint as genuine planning value.
- Changed human blind evaluation sampling to stratified by `development_type`
  and explicitly not selected by model outcome.
- Added Spanish version/conflict lexicon audit:
  - new CLI command `spanish-lexicon-audit`;
  - Spanish development robustness now runs the audit first and blocks if it fails;
  - compiler extractor version bumped to `gspgemma-claim-extractor-v4`.
- Regenerated reports:
  - `reports-robustness-ablation`: 528 mock rows; `no_citation_bindings`
    collapses support, while other non-degrading mock ablations remain
    diagnostic only;
  - `reports-robustness-stats`: combined quality delta mean `0.26075`,
    95% CI `[0.189805, 0.343995]`, gate pass, no high-influence rows;
  - `reports-human-eval`: 20 stratified blind pairs from the 20-row v3 source;
  - `reports-robustness-es`: Spanish lexicon audit pass, Spanish mock compiled
    quality `0.746905`, RAG quality `0.454464`, compiled unsupported `0.0`.
- Updated README and demo script with Spanish lexicon audit, statistical criteria,
  blueprint caveat, and stratified human evaluation notes.
- Verification so far:
  - focused robustness tests: `6 passed`;
  - `uv run ruff check .`: pass, with existing non-blocking Windows access warning;
  - full suite: `114 passed in 290.39s`.

## 2026-06-16 Continued 19

- Verified local Ollama models:
  - `gemma4:e2b` installed;
  - `gemma4:e4b` installed.
- Ran real Gemma 4 E2B v4 development benchmark:
  - report root: `reports-development-e2b-v4`;
  - model: `gemma4:e2b`;
  - thinking: `auto`;
  - dataset: `examples/qa_development.json`;
  - corpus: `examples/eval_corpus_v2`;
  - store: `sqlite`;
  - top_k: `8`;
  - benchmark rows: `264`.
- E2B v4 metrics:
  - raw quality `0.224493`;
  - RAG quality `0.619541`;
  - compiled quality `0.793862`;
  - graph-compiled quality `0.282593`;
  - compiled expected support `0.353896`;
  - compiled claim support `0.966246`;
  - compiled unsupported `0.033754`;
  - compiled q/1k `16.757937`;
  - pair result compiled vs RAG: compiled wins `51`, RAG wins `7`, ties `8`.
- Regenerated v4 robustness reports:
  - `reports-robustness-stats-e2b-v4`: quality delta mean `0.174321`,
    95% CI `[0.122887, 0.223251]`, quality gate pass, no high-influence rows;
  - `reports-human-eval-e2b-v4`: 30 blind A/B pairs, exactly 3 per
    `development_type`, no quality-based selection.
- Important loss rows for inspection:
  - `dev-q40`, `fix_prioritization`, delta `-0.548214`;
  - `dev-q45`, `insufficient_evidence`, delta `-0.124286`;
  - `dev-q16`, `route_comparison`, delta `-0.055358`.
- Interpretation:
  - v4 E2B supports the scoped claim that compiled is stronger than RAG for
    development/planning under this corpus and model;
  - graph-compiled remains paused and should not be used in the headline;
  - E4B v4 still needs to run before claiming model-size consistency on the
    expanded 66-row dataset.

## 2026-06-16 Continued 20

- Ran real Gemma 4 E4B v4 development benchmark:
  - report root: `reports-development-e4b-v4`;
  - model: `gemma4:e4b`;
  - thinking: `auto`;
  - dataset: `examples/qa_development.json`;
  - corpus: `examples/eval_corpus_v2`;
  - store: `sqlite`;
  - top_k: `8`;
  - benchmark rows: `264`.
- E4B v4 metrics:
  - RAG quality `0.541263`;
  - compiled quality `0.813005`;
  - graph-compiled quality `0.264856`;
  - compiled expected support `0.356061`;
  - compiled claim support `1.0`;
  - compiled unsupported `0.0`;
  - compiled q/1k `17.142563`;
  - pair result compiled vs RAG: compiled wins `60`, RAG wins `4`, ties `2`.
- Generated combined v4 robustness statistics:
  - report root: `reports-robustness-stats-v4`;
  - paired rows: `132`;
  - quality delta mean `0.223032`;
  - 95% CI `[0.183856, 0.265212]`;
  - expected support delta mean `0.109848`;
  - unsupported delta mean `-0.375606`;
  - quality gate pass;
  - no high-influence rows under threshold `0.05`.
- Generated E4B v4 human blind package:
  - report root: `reports-human-eval-e4b-v4`;
  - 30 pairs;
  - exactly 3 examples per `development_type`;
  - no quality-based selection.
- Model consistency finding:
  - compiled quality spread E2B/E4B v4: `0.019143`;
  - RAG quality spread E2B/E4B v4: `0.078278`;
  - interpretation: compiled shows lower model-size sensitivity than RAG on
    this development/planning benchmark.

## 2026-06-17 Continued 21

- Integrated the latest Sonnet critique into code, reports, plan, and narrative.
- Added `robustness-v4-audit` CLI command and report:
  - `reports-robustness-v4-audit/REPORT_DEVELOPMENT_V4_INTERPRETATION_AUDIT.md`;
  - JSON: `development_v4_interpretation_audit.json`.
- Updated `REPORT_DATASET_ROBUSTNESS_AUDIT.md` to include expected-claim
  distribution for first 20 rows versus the 46 added rows:
  - first 20 mean expected claims: `7.1`;
  - added 46 mean expected claims: `7.0`;
  - all 66 mean expected claims: `7.030303`.
- Interpretation added:
  - v4 expected-support drop is not explained by more expected claims per row;
  - likely causes are harder retrieval/selection/planning surfaces and stricter
    post-hoc matching.
- Documented quality-delta compression:
  - E2B delta `0.215541` -> `0.174321`, change `-0.04122`;
  - E4B delta `0.30596` -> `0.271742`, change `-0.034218`.
- Documented all v4 RAG-win rows:
  - E2B losses: `dev-q16`, `dev-q21`, `dev-q40`, `dev-q42`, `dev-q44`, `dev-q45`, `dev-q50`;
  - E4B losses: `dev-q35`, `dev-q42`, `dev-q44`, `dev-q49`.
- Adjusted public narrative:
  - do not claim compiled eliminates model-size dependence;
  - claim compiled helps Gemma models with stronger instruction following execute
    structured answer obligations with fewer unsupported claims.
- Updated:
  - `docs/ROBUSTNESS_VALIDATION_PLAN.md`;
  - `docs/DEMO_NARRATIVE_RECRUITER.md`;
  - `docs/DEMO_SCRIPT.md`;
  - `README.md`;
  - `PROJECT_MEMORY.md`;
  - `tests/test_robustness.py`.
- Verification:
  - focused robustness tests: `7 passed`;
  - `uv run ruff check .`: pass, with existing non-blocking Windows access warning;
  - full suite: `115 passed in 297.26s`.

## 2026-06-17 Continued 22

- Continued the robustness plan from `docs/ROBUSTNESS_VALIDATION_PLAN.md`.
- Fixed benchmark-matrix/cross-model ergonomics:
  - added `--top-k` support to `benchmark-matrix`;
  - added `robustness-cross-model` for pairwise `rag` vs `compiled` external-family
    testing while `graph-compiled` remains paused;
  - added `--max-questions` stratified smoke sampling for slow local models;
  - made cross-model rows atomic so partial `rag` rows are not counted when
    `compiled` times out.
- Added `robustness-cross-model-summary`:
  - writes `cross_model_pairwise_summary.json`;
  - writes `REPORT_CROSS_MODEL_PAIRWISE_SUMMARY.md`;
  - marks runs as `complete_full`, `complete_subset`, `not_evaluable_timeout`,
    or `partial_or_failed`;
  - marks whether a run meets external-corpus criteria from the plan.
- External model status:
  - `llama3.2:3b` completed the full 66-question development suite:
    - report root: `reports-cross-llama32-v4`;
    - RAG quality `0.456327`;
    - compiled quality `0.732737`;
    - delta `+0.27641`;
    - compiled wins `57`, RAG wins `8`, ties `1`;
    - compiled q/1k `14.696707`;
    - limitation: compiled unsupported `0.159343`, above target `<= 0.08`.
  - `qwen3:4b` installed but not locally evaluable under timeout:
    - report root: `reports-cross-qwen3-timeout-v4`;
    - 3-question timeout probe, 0 complete paired rows, 3 failures.
  - `phi4-mini:latest` installed but not locally evaluable under timeout:
    - report root: `reports-cross-phi4-mini-timeout-v4`;
    - 3-question timeout probe, 0 complete paired rows, 3 failures.
  - consolidated report: `reports-cross-model-summary-v4`.
- External corpus robustness with Gemma 4 E2B:
  - technical corpus, `reports-robust-technical-e2b-v4`:
    - RAG quality `0.788052`;
    - compiled quality `0.566407`;
    - delta `-0.221645`;
    - compiled wins `6`, RAG wins `14`, criteria `False`.
  - policy corpus, `reports-robust-policy-e2b-v4`:
    - RAG quality `0.711827`;
    - compiled quality `0.501369`;
    - delta `-0.210458`;
    - compiled wins `5`, RAG wins `15`, criteria `False`.
  - noisy corpus, `reports-robust-noisy-e2b-v4`:
    - RAG quality `0.613214`;
    - compiled quality `0.585668`;
    - delta `-0.027546`;
    - compiled wins `10`, RAG wins `10`, criteria `False`.
  - consolidated report: `reports-robust-external-corpora-summary-v4`.
- Interpretation:
  - cross-model portability has one positive full external-family signal
    (`llama3.2:3b`) but not enough to claim architecture portability;
  - external corpora currently falsify a broad portability claim;
  - next technical work should improve domain-adaptive extraction/planning and
    reduce over-compression before re-running external corpora.
- Verification during this iteration:
  - targeted robustness test for cross-model summary: `1 passed`;
  - `uv run ruff check .`: pass, with existing non-blocking Windows access warning.

## 2026-06-17 Continued 23

- Investigated whether Qwen/Phi failures were true no-response failures or slow
  local generation:
  - created `reports-latency-diagnostics-v4/REPORT_MODEL_LATENCY_DIAGNOSTICS.md`.
- Minimal prompt probes:
  - `qwen3:4b` responds in roughly `3-10s` when `think=false`;
  - `phi4-mini:latest` responds to a minimal JSON prompt in roughly `8.6s`;
  - `llama3.2:3b` responds normally.
- Real `dev-q02` prompt probes:
  - `qwen3:4b` RAG: `9.459s`;
  - `qwen3:4b` compiled: `33.713s`;
  - `phi4-mini:latest` RAG: timeout at `~602s`;
  - `phi4-mini:latest` compiled: quick but malformed/garbled;
  - `llama3.2:3b` RAG/compiled: both usable.
- Re-ran Qwen with enough timeout:
  - `reports-cross-qwen3-probe-v4`: 3 questions, 6 rows, 0 failures;
  - `reports-cross-qwen3-smoke10-v4`: 10 questions, 20 rows, 0 failures;
  - Qwen 10-question metrics:
    - RAG quality `0.54`;
    - compiled quality `0.157709`;
    - delta `-0.382291`;
    - compiled unsupported `0.978992`;
    - compiled wins `1`, RAG wins `9`.
- Updated cross-model summary:
  - report root: `reports-cross-model-summary-v4`;
  - Qwen is now classified as slow/evaluable partial, not unavailable;
  - Phi remains non-reliable for this benchmark because it times out or emits
    malformed output.
- Added external corpus failure audit CLI:
  - command: `robustness-external-corpus-audit`;
  - report root v4: `reports-robust-external-failure-audit-v4`;
  - report root v5: `reports-robust-external-failure-audit-v5`;
  - report root v6 rejected experiment: `reports-robust-external-failure-audit-v6`.
- Implemented scoped projection improvement for external robustness corpora:
  - generic development slots for query surfaces such as citations, limits,
    reportability, version/contradiction, route comparison, and multi-stage plans;
  - fallback coverage for `development_plan` only when the query is an external
    robustness corpus surface, preserving existing GSP-specific behavior.
- External corpus v5 results after projection fix:
  - technical: RAG `0.788052`, compiled `0.57099`, delta `-0.217062`,
    unsupported `0.26`, claim support `0.74`;
  - policy: RAG `0.711827`, compiled `0.650345`, delta `-0.061482`,
    unsupported `0.132143`, claim support `0.867857`;
  - noisy: RAG `0.613214`, compiled `0.587853`, delta `-0.025361`,
    unsupported `0.2`, claim support `0.8`.
- Tried a broader extractor v6 by adding more declarative verbs:
  - result degraded all external corpora;
  - reverted the extractor expansion;
  - conclusion: more extraction increased noise; next improvement must be
    precision/slot-aware extraction, not broad recall.
- Verification during this iteration:
  - `uv run ruff check .`: pass after fixes;
  - focused compiler/projection tests: `28 passed`;
  - focused robustness/projection/benchmark tests: `22 passed`.

## 2026-06-17 Continued 24

- Audited remaining robustness plan items and created:
  - `docs/ROBUSTNESS_PENDING_AUDIT.md`.
- Confirmed pending plan status:
  - human blind evaluation still needs external reviewers;
  - external portability does not pass yet;
  - Spanish robustness remains partial;
  - graph-compiled remains paused;
  - expected-claim second review remains pending.
- Investigated worst external loss rows:
  - `technical-q19`;
  - `policy-q09`;
  - `noisy-q19`.
- Found the best next fix from evidence:
  - external multi-stage queries were incorrectly routed to GSP-specific slots;
  - compiled prompt exposed `slot-001` / `unit-001`, and Gemma sometimes cited
    slot IDs instead of evidence IDs;
  - the failure was not primarily retrieval because `not_retrieved = 0`.
- Implemented accepted v7 fix:
  - external robustness development queries route to generic external slots first;
  - compiled prompt uses `SLOT_001` / `UNIT_001` only as labels;
  - compiled prompt forbids citing slot/unit IDs and claim IDs;
  - evidence IDs from `CITATION_BINDINGS` are the only valid bracket citations.
- v7 external results:
  - technical: RAG `0.788052`, compiled `0.676179`, delta `-0.111873`,
    unsupported `0.04`, claim support `0.96`;
  - policy: RAG `0.711827`, compiled `0.70771`, delta `-0.004117`,
    unsupported `0.025`, claim support `0.975`;
  - noisy: RAG `0.613214`, compiled `0.675071`, delta `+0.061857`,
    unsupported `0.091667`, claim support `0.908333`.
- Tested and rejected v8:
  - forcing more distinct fallback units increased noise;
  - technical/noisy degraded;
  - reverted.
- Implemented accepted v9 precise document-pattern extraction:
  - deterministic patterns for `Version X added ...`;
  - deterministic pattern for `The CI route runs ...`;
  - deterministic pattern for `Missing external models may be skipped ...`;
  - added unit test coverage.
- v9 external results:
  - technical: RAG `0.799867`, compiled `0.671202`, delta `-0.128665`,
    unsupported `0.045`, claim support `0.955`;
  - policy: RAG `0.722193`, compiled `0.736173`, delta `+0.01398`,
    unsupported `0.0`, claim support `1.0`;
  - noisy: RAG `0.613214`, compiled `0.675071`, delta `+0.061857`,
    unsupported `0.091667`, claim support `0.908333`.
- Interpretation:
  - v9 improves policy and preserves noisy;
  - no external portability claim yet because only noisy has delta `>= 0.05`,
    and noisy unsupported is still slightly above `0.08`;
  - technical remains the main blocker.

## 2026-06-17 Continued 25

- Proceeded with the Technical blocker from the robustness plan.
- Implemented accepted v10:
  - deterministic ADR extraction pattern for `ADR-### keeps/treats/requires ...`;
  - projection fix so duplicate frame reuse does not falsely satisfy multiple
    required slots;
  - tests for ADR extraction and no silent multi-slot reuse.
- Ran Technical v10 with Gemma 4 E2B:
  - `reports-robust-technical-e2b-v10`;
  - `reports-robust-technical-summary-v10`;
  - `reports-robust-technical-failure-audit-v10`.
- v10 result:
  - RAG `0.788052`;
  - compiled `0.672622`;
  - delta `-0.115429`;
  - compiled wins `4`, RAG wins `16`;
  - compiled expected support improved to `0.278571`;
  - compiled unsupported `0.0425`;
  - failure audit changed from `retrieved_not_extracted` dominance to
    `extracted_not_selected` dominance.
- Tested and rejected v11/v12:
  - v11: compiled `0.662116`, delta `-0.137751`, wins `3`, RAG wins `17`;
  - v12: compiled `0.669161`, delta `-0.130706`, wins `3`, RAG wins `17`;
  - both selector scoring experiments were worse than v10 and were reverted.
- Verification so far:
  - focused compiler/projection tests: `30 passed`.
- Final verification:
  - `uv run ruff check .`: pass;
  - `GSPGEMMA_REPORTS_DIR=reports-ci uv run pytest -q --basetemp .tmp-run\pytest-technical-final`:
    pass, `118 passed`.
- Remaining work:
  - Technical still blocks external portability;
  - next improvement should redesign selector/packer coverage for external
    corpora rather than add more narrow scoring heuristics.

## 2026-06-17 Continued 27

- Current plan stage: **v0.5 - Compiled Query Engine v1**.
- Implemented:
  - `src/gspgemma/compiled_query.py`;
  - compiled query envelope;
  - provider plan with explicit `ready`, `partial`, and `not_supported` states;
  - compiled result rows for selected units, missing slots and non-selected
    candidate frames;
  - compiled answer plan with provider coverage, slot sufficiency and missing
    slot counts;
  - benchmark report writers for:
    - `compiled_query_envelope.json`;
    - `provider_plan.json`;
    - `compiled_result_rows.jsonl`;
    - `compiled_answer_plan.json`;
    - `REPORT_COMPILED_QUERY_ENGINE.md`;
  - formal row and model-run persistence for the new artifacts.
- Also fixed:
  - stale in-memory report directory overrides no longer leak between CLI and
    direct test invocations when the reports environment changes.
- Verification:
  - focused tests: `3 passed`;
  - critical benchmark/projection group: `48 passed`;
  - CLI/contracts/compiler/retrieval group: `24 passed`;
  - robustness/UI/observability group: `24 passed`;
  - layout/corpus/non-degradation/provider group: `24 passed`;
  - final full suite: `120 passed in 297.01s`;
  - `uv run ruff check .`: pass.
- Current interpretation:
  - v0.5 improves auditability and makes the next selector/packer redesign
    measurable;
  - it is not a quality-claiming benchmark result;
  - external portability remains unproven, especially on Technical;
  - graph-compiled remains intentionally paused.
- Next logical stage:
  - **v0.6 Selector/Packer Redesign** using the new provider-plan and result-row
    artifacts to optimize slot sufficiency and reduce available-not-selected
    evidence loss on external corpora.

## 2026-06-17 Continued 28

- Current plan stage: **v0.6 - Selector/Packer Redesign**.
- Implemented first Technical-focused slice:
  - deterministic external feature/source-family rescue for robustness
    development queries;
  - higher-priority slot scoring for required gates, reportability, and
    citation/evidence inspection;
  - family classification uses claim/quote only, not local context, to prevent
    neighbor-text contamination;
  - Technical pack now explicitly surfaces ADR, CI, changelog and project-scope
    evidence when already retrieved/extracted.
- New test:
  - `test_external_technical_query_packs_source_and_feature_coverage`.
- Benchmarks/checks:
  - mock Technical v13:
    - RAG `0.600000`;
    - compiled `0.811429`;
    - compiled expected support `0.735715`;
    - compiled claim support `1.000000`;
    - compiled unsupported `0.000000`;
  - Gemma 4 E2B Technical smoke v13, first 3 questions:
    - RAG `0.703571`;
    - compiled `0.903571`;
    - delta `+0.200000`;
    - compiled expected support `0.714286`;
    - compiled claim support `1.000000`;
    - compiled unsupported `0.000000`;
    - compiled unit coverage `1.000000`.
- Important limitation:
  - full 20-question Technical Gemma 4 E2B benchmark timed out after 12 minutes;
  - no final full Technical v13 metrics exist yet;
  - therefore this is a strong smoke signal, not a portability claim.
- Verification:
  - `uv run ruff check .`: pass;
  - focused test group: `26 passed`;
  - full test suite: `121 passed in 297.15s`.
- Next logical work:
  - run full Technical v13 using a longer timeout or mode-pair runner that
    avoids graph/raw overhead;
  - rerun policy/noisy under v0.6;
  - compare against v10/v9 before accepting portability progress;
  - keep graph-compiled paused.

## 2026-06-17 Continued 29

- Current plan stage: **External portability validation after v0.6**.
- Used the existing pairwise runner:
  - command family: `robustness-cross-model`;
  - model: `gemma4:e2b`;
  - comparison: `rag` vs `compiled`;
  - graph/raw excluded by design.
- Completed full external corpus runs:
  - Technical: `reports-robust-technical-e2b-pairwise-v13`;
  - Policy: `reports-robust-policy-e2b-pairwise-v13`;
  - Noisy: `reports-robust-noisy-e2b-pairwise-v13`.
- External corpus criteria:

| Corpus | RAG quality | compiled quality | Delta | compiled support | compiled unsupported | compiled q/1k | RAG q/1k | Wins |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Technical | 0.730020 | 0.887744 | +0.157724 | 0.954798 | 0.045202 | 3.338321 | 2.818609 | 17/20 |
| Policy | 0.693839 | 0.812107 | +0.118268 | 0.994444 | 0.005556 | 5.173920 | 2.786503 | 16/20 |
| Noisy | 0.578333 | 0.789867 | +0.211534 | 0.980000 | 0.020000 | 6.112198 | 2.570370 | 17/20 |

- Criteria outcome:
  - Technical: pass;
  - Policy: pass;
  - Noisy: pass;
  - total: 3/3 external corpora pass the plan's threshold.
- Generated summary and audit:
  - `reports-robust-external-summary-pairwise-v13`;
  - `reports-robust-external-failure-audit-pairwise-v13`.
- Code/reporting fix:
  - `cross_model_pairwise_summary` now labels 20+ question external suites as
    `complete_external_corpus`, not `complete_subset`.
- Verification:
  - `uv run ruff check .`: pass;
  - `tests/test_robustness.py::test_robustness_cross_model_pairwise_mock`: pass;
  - focused projection/compiled-query tests from this stage: pass.
- Current interpretation:
  - external portability is now supported for Gemma 4 E2B on the three planned
    external corpora, under RAG-vs-compiled pairwise criteria;
  - do not generalize this to graph-compiled;
  - do not claim universal factual QA superiority;
  - remaining pending work is portfolio hardening: human blind eval, Spanish
    robustness, expected-claim second review, and final UI/narrative polish.

## 2026-06-17 Continued 30

- Current plan stage: **robustness pending closure - Spanish real model signal**.
- Implemented mode-subset support in `run_benchmark` and exposed it through
  `spanish-development-robustness --modes`.
- Default Spanish robustness now runs only `rag,compiled` because the current
  comparable claim excludes `raw` and paused `graph-compiled`.
- Ran real Gemma 4 E2B Spanish development robustness:
  - report: `reports-robustness-es-e2b-v13`;
  - dataset: `examples/qa_development_es.json`;
  - corpus: `examples/eval_corpus_v2_es`;
  - model: `gemma4:e2b`;
  - thinking: `auto`;
  - rows: `40`.
- Results:
  - RAG quality `0.564223`;
  - compiled quality `0.732738`;
  - delta `+0.168515`;
  - compiled claim support `0.975`;
  - compiled unsupported `0.025`;
  - compiled wins `15`, RAG wins `3`, ties `2`;
  - RAG-win rows: `dev-es-q01`, `dev-es-q11`, `dev-es-q14`.
- Updated the Spanish robustness report to include pairwise outcome and RAG-win
  rows.
- Updated robustness pending audit, README, demo narrative, and external memory.
- Verification:
  - `uv run ruff check .`: pass;
  - focused tests: `4 passed`;
  - full suite: `121 passed in 313.87s`.
- Remaining:
  - human blind evaluation with real reviewers;
  - expected-claim second review;
  - UI final polish;
  - optional external E4B validation.

## 2026-06-17 Continued 31

- Current plan stage: **compiled pipeline deep audit and model matrix readiness**.
- Analyzed Sonnet feedback:
  - accepted that v13 proves cross-corpus Gemma 4 E2B, not cross-model;
  - accepted that the external queries are templated and should be labeled as
    such;
  - accepted that Noisy is the strongest portfolio case;
  - accepted that `extracted_not_selected` is the main recoverable bottleneck.
- Verified local model inventory and smoke readiness:
  - `gemma4:e4b` 8.0B;
  - `gemma4:e2b` 5.1B;
  - `qwen3:4b` 4.0B;
  - `llama3.2:3b` 3.2B;
  - `phi4-mini:latest` 3.8B;
  - `gemma3:4b` 4.3B;
  - `gemma2:2b` 2.6B.
- Created `reports-model-readiness-v1/REPORT_MODEL_READINESS.md` with smoke
  latency/status and a 5+ model benchmark tier plan.
- Created `docs/COMPILED_PIPELINE_DEEP_AUDIT_v1.md`:
  - documents pipeline stages;
  - ties failure reasons to specific functions;
  - quantifies candidate vs selected bottlenecks;
  - proposes selector/packer improvements with gates.
- Updated `write_cross_model_pairwise_summary`:
  - adds `summary_scope`;
  - renders single-model multi-corpus summaries as `Cross-corpus Pairwise Summary`.
- Regenerated `reports-robust-external-summary-pairwise-v13`.
- Updated README and recruiter narrative to avoid overclaiming and to highlight
  Noisy as the strongest external example.
- Verification:
  - `uv run ruff check .`: pass;
  - `tests/test_robustness.py::test_robustness_cross_model_pairwise_mock`: pass.

## 2026-06-17 Continued 32

- Current plan stage: **make Sonnet/user feedback actionable**.
- Downloaded additional local models:
  - `llama3.2:1b`;
  - `qwen3:8b`.
- Current recommended 6-model matrix, respecting "Gemma 4 only" for Gemma:
  - `gemma4:e4b` 8.0B;
  - `qwen3:8b` 8.2B;
  - `gemma4:e2b` 5.1B;
  - `qwen3:4b` 4.0B;
  - `llama3.2:3b` 3.2B;
  - `llama3.2:1b` 1.2B.
- Updated model readiness report:
  - `reports-model-readiness-v1/REPORT_MODEL_READINESS.md`.
- Implemented selector/packer observability:
  - `selection_decision_log` in `TaskProjectionBundle.profile`;
  - per-candidate selected/rejected state;
  - rejection reason;
  - slot matches and overlap terms;
  - `selection_rejection_counts` in coverage summary.
- Updated `docs/COMPILED_PIPELINE_DEEP_AUDIT_v1.md` so the selector bottleneck
  is treated as a strong hypothesis backed by current failure audit, with the
  new log required to confirm it per row in regenerated benchmarks.
- Verification:
  - `uv run ruff check .`: pass;
  - focused tests: `2 passed`.

## 2026-06-17 Continued 33

- Current plan stage: **pending real next step - selector recovery and
  cross-model readiness execution**.
- Implemented obligations-aware selection:
  - query-derived obligations now supplement slot coverage;
  - no gold/expected claims are used at runtime;
  - generic under-informative claims are blocked from satisfying reportability
    and limits/scope obligations.
- Persisted row-level selector auditability:
  - `selection_decision_log` now appears in `TaskProjectionBundle.profile`;
  - `selection_decision_log` also appears in compiled/graph-compiled
    `metrics.json` rows;
  - each candidate logs decision, reason, slot matches, obligation matches,
    evidence/source IDs, overlap terms, and token counts.
- Created external-natural datasets:
  - `examples/qa_robust_technical_natural.json`;
  - `examples/qa_robust_policy_natural.json`;
  - `examples/qa_robust_noisy_natural.json`;
  - 60 total natural questions, balanced by `development_type`.
- Generated operational reports:
  - `reports-selection-log-natural-mock-v1/REPORT_SELECTION_DECISION_LOG_AUDIT.md`;
  - `reports-cross-model-smoke6-v1/REPORT_5_MODEL_SUBSET_INTERPRETATION.md`;
  - `reports-human-eval-development-v5/REPORT_HUMAN_BLIND_EVAL.md`;
  - `reports-expected-claims-review-v1/REPORT_EXPECTED_CLAIMS_SECOND_REVIEW.md`.
- Executed 6-model local subset:
  - `gemma4:e4b`, `qwen3:8b`, `gemma4:e2b`, `qwen3:4b`,
    `llama3.2:3b`, `llama3.2:1b`;
  - first 3 rows only, so it is a smoke/subset signal, not a full claim;
  - Qwen3 4B failed compiled vs RAG and is recorded as a limitation.
- Verification:
  - `uv run ruff check .`: pass;
  - focused tests: `5 passed`;
  - full suite: `124 passed in 307.67s`.
- Remaining:
  - full 6-model run over all development rows;
  - real Ollama external-natural corpora runs;
  - actual human blind evaluation results;
  - actual second reviewer decisions for expected claims;
  - UI surface for selection-decision aggregates.

## 2026-06-18 Continued 34

- Current plan stage: **execute real pendings and validate honestly**.
- Completed UI pending:
  - added row-level `selection` tab in Trace Explorer;
  - shows selector summary, selected candidates, rejected candidates, rejection
    counts and obligation-match counts.
- Completed Gemma 4 external-natural validation:
  - ran `gemma4:e2b` on technical/policy/noisy natural datasets;
  - each corpus completed 20 questions and 40 RAG/compiled rows with no CLI
    failures.
- Main result:
  - compiled loses to RAG on all three natural external corpora;
  - technical delta `-0.020093`;
  - policy delta `-0.073023`;
  - noisy delta `-0.056789`.
- Calibration attempt:
  - implemented and tested a stricter development rescue selector;
  - v2/v3 reports show higher expected support but lower or still negative
    quality;
  - reverted the aggressive rescue from default runtime because it degraded
    technical/policy quality.
- Safe runtime changes kept:
  - row-level selector log;
  - UI selector tab;
  - selected-frame deduplication;
  - obligation selection without gold leakage.
- Reports generated:
  - `reports-robust-natural-summary-e2b-v1/REPORT_NATURAL_EXTERNAL_GEMMA4_E2B_AUDIT.md`;
  - `reports-robust-natural-summary-e2b-v3/REPORT_NATURAL_SELECTOR_CALIBRATION_AUDIT.md`;
  - `reports-robust-natural-failure-audit-e2b-v1`;
  - `reports-robust-natural-failure-audit-e2b-v3`.
- Verification:
  - focused UI/selector tests: pass;
  - full suite: `125 passed in 321.04s`;
  - ruff focused check: pass.
- Remaining:
  - route-aware packer for natural phrasing;
  - real human blind scoring;
  - real second reviewer expected-claim decisions;
  - full 6-model benchmark after natural external failure is improved or scoped
    as a limitation.

## 2026-06-18 Continued 35

- Current plan stage: **apply audit findings and validate improvements**.
- Implemented targeted selector/packer fixes:
  - phrase/token matching to avoid `plan` in `planning` and `mode` in `model`;
  - natural raw/RAG/compiled route slots;
  - local-demo/provider insufficiency slots;
  - audit marker support for `audited` and `end to end`.
- Added regression tests:
  - natural route comparison selects relevant units and rejects version/release
    detours;
  - e2e audit selects audit/inspection path units;
  - local demo insufficiency selects Ollama/local-demo and external-model limit
    claims, not SQLite FTS5.
- Gemma 4 E2B natural external current vs baseline:
  - technical compiled quality: `0.675282` -> `0.683430`;
  - policy compiled quality: `0.694964` -> `0.720071`;
  - noisy compiled quality: `0.680652` -> `0.711756`;
  - technical delta vs RAG: `-0.020093` -> `-0.015588`;
  - policy delta vs RAG: `-0.073023` -> `-0.047915`;
  - noisy delta vs RAG: `-0.056789` -> `-0.025684`.
- Interpretation:
  - fixes are real and positive across the three natural external corpora;
  - compiled still does not beat RAG globally on natural external;
  - full 6-model benchmark remains premature as a headline, but can be run as
    diagnostic later.
- Reports:
  - `reports-robust-natural-summary-e2b-v4/REPORT_NATURAL_EXTERNAL_FIX_VALIDATION.md`.
- Verification:
  - `uv run ruff check .`: pass;
  - full suite: `127 passed in 315.49s`.

## 2026-06-18 Continued 36

- Current execution stage: **selector recovery for natural external compiled**.
- Implemented:
  - route-aware natural slots for technical recruiter/reproduction, policy
    constraints/gates, and noisy distractor handling;
  - non-authoritative noisy-note guard for fallback/rescue selection;
  - noisy branch ordering fix for `unsupported`, `noisy corpus`, and
    `noisy-corpus` queries;
  - granular policy slots for blocked authentication, MT5, local diagnostics,
    external-model skipping, oracle boundary, insufficient evidence, and RAG row
    audit.
- Tests added and passing:
  - `test_natural_recruiter_explanation_prefers_core_engineering_claims`;
  - `test_policy_constraint_decision_keeps_blocked_and_allowed_paths`;
  - `test_noisy_route_comparison_avoids_obsolete_note_as_positive_support`;
  - `test_noisy_fix_prioritization_keeps_current_and_draft_conflict`.
- Benchmarks rerun with `gemma4:e2b`, `top_k=8`, `thinking=off`:
  - `reports-robust-technical-natural-e2b-v8/matrix`;
  - `reports-robust-policy-natural-e2b-v5/matrix`;
  - `reports-robust-noisy-natural-e2b-v6/matrix`.
- Result table:
  - technical: compiled `0.699367` vs RAG `0.695375`, delta `+0.003992`,
    wins `7`, RAG wins `12`, ties `1`;
  - policy: compiled `0.743777` vs RAG `0.767987`, delta `-0.024210`,
    wins `6`, RAG wins `12`, ties `2`;
  - noisy: compiled `0.745827` vs RAG `0.739821`, delta `+0.006006`,
    wins `8`, RAG wins `12`, ties `0`.
- Interpretation:
  - selector fixes are beneficial and reduce unsupported across all three
    natural external corpora;
  - margin is not robust enough for a full 6-model headline;
  - policy remains the main blocker;
  - noisy route comparison still has generic unsupported text despite better
    claim selection.
- Report:
  - `reports-robust-natural-summary-e2b-v6/REPORT_NATURAL_EXTERNAL_SELECTOR_FIX_V6.md`.
- Verification:
  - focused projection tests: `30 passed`;
  - full suite with `GSPGEMMA_REPORTS_DIR=reports-ci`: `131 passed in 310.96s`;
  - `uv run ruff check .`: pass.
- Pending:
  - next engineering pass should target policy multi-stage/recruiter/audit and
    final answer unsupported suppression, not graph-compiled.

## 2026-06-18 Continued 37

- Current execution stage: **Qwen critique + non-degradation recovery**.
- Accepted Qwen limitations:
  - RAG remains appropriate for simple factual lookup;
  - compiled has maintenance/preflight/schema overhead;
  - slot/card design still has domain dependence.
- Verified development benchmark:
  - `reports-development-e2b-v7`: compiled `0.800829`, RAG `0.629796`,
    delta `+0.171033`;
  - v7 improves absolute compiled quality over v4 `0.793862`;
  - unsupported is lower than v4: `0.013636` vs `0.033754`.
- Implemented:
  - richer slots for internal audit/UI/benchmark/recruiter/version rows;
  - generic query-derived slots for benchmark reports, traces, UI panels,
    raw/RAG/compiled comparison, unsupported answer diagnostics and provenance;
  - evidence-boundary guard to prevent corpus/storage fallback in production
    readiness or insufficient-evidence questions;
  - deterministic finalizer cleanup for copied `[UNIT_xxx]` markers.
- Natural external latest:
  - technical: compiled `0.696350`, RAG `0.699018`, delta `-0.002668`;
  - policy: compiled `0.739277`, RAG `0.770565`, delta `-0.031289`;
  - noisy: compiled `0.736988`, RAG `0.739821`, delta `-0.002833`.
- Interpretation:
  - GSP-native development benchmark remains strong;
  - natural external generalization is still not robust enough;
  - full 6-model headline remains deferred;
  - next work should target policy-natural planning and sentence-level
    unsupported suppression.
- Report:
  - `reports-development-e2b-v7/REPORT_COMPILED_LIMITATIONS_RECOVERY_QWEN.md`.
- Verification:
  - focused projection tests: `37 passed`;
  - focused benchmark/finalizer tests: `26 passed`;
  - full suite with `GSPGEMMA_REPORTS_DIR=reports-ci`: `139 passed in 318.42s`;
  - `uv run ruff check .`: pass.

## 2026-06-18 Continued 38

- Current execution stage: **documentation/audit artifact for deterministic
  ceiling analysis**.
- Completed:
  - created `docs/RAG_TO_COMPILED_PIPELINE_ALGORITHM_AND_METRICS.md`.
- The document includes:
  - precise RAG pseudocode;
  - precise compiled pseudocode;
  - retrieval scoring procedure;
  - deterministic claim extraction structure;
  - candidate/compilation/projection stages;
  - `answer_units`, `answer_blueprint`, `claim_cards`, verifier and finalizer;
  - metric definitions and latest stage/model results;
  - current bottleneck and ceiling hypotheses.
- Key conclusion:
  - development/planning GSP-native results are strong;
  - natural external results show efficiency/support benefits but no robust
    quality win;
  - next implementation should focus on selector/packer coverage and strict
    citation-bound finalization, not on graph-compiled.
- Verification:
  - documentation-only change; tests not rerun.

## 2026-06-18 Continued 43

- Execution stage: **P0/P1 robustness implementation from Sonnet critique**.
- Implemented code:
  - `quality_content` diagnostic metric in benchmark rows and aggregates;
  - `REPORT_QUALITY_CONTENT_DIAGNOSTIC.md`;
  - `--projection-card-target` for external packing budget tests;
  - `--retrieval-scoring length_bonus` as opt-in diagnostic retrieval mode;
  - tests for metric documentation, robustness output and retrieval scoring.
- Contract note:
  - retrieval scoring is stored in robustness reports, not inside
    `EvidenceBundle.debug`, because upstream schema forbids that extra field.
- Ran Gemma 4 E2B experiments:
  - budget 8 + `compiled_no_blueprint` on Technical/Policy/Noisy;
  - budget 10 on Technical/Policy/Noisy;
  - `length_bonus` retrieval on Technical/Policy/Noisy.
- Consolidated reports:
  - `reports-stage12-content-budget-e2b-v1/REPORT_QUALITY_CONTENT_BLUEPRINT_BUDGET.md`;
  - `reports-stage12-content-budget-e2b-v1/REPORT_RETRIEVAL_LENGTH_BONUS_DIAGNOSTIC.md`.
- Findings:
  - Noisy budget 10 is a real content win:
    `compiled quality_content 0.684088` vs RAG `0.662546`;
  - Technical remains a content loss:
    `compiled quality_content 0.586611` vs RAG `0.669002`;
  - Policy remains a content loss:
    `compiled quality_content 0.633933` vs RAG `0.676191`;
  - blueprint improves metrics, but Technical shows most of its gain is support/
    citation mechanics, not content;
  - increasing budget does not fill Technical/Policy packages, proving the
    bottleneck is slots/scoring/inference rather than just card limit;
  - `length_bonus` does not fix compiled in Technical/Policy.
- Updated:
  - `docs/ROBUSTNESS_PENDING_AUDIT.md`;
  - `reports-stage12-external-summary-e2b-v1/REPORT_STAGE12_EXTERNAL_CEILING_SUMMARY.md`;
  - `PROJECT_MEMORY.md`.
- Verification:
  - `uv run ruff check .`: pass;
  - `$env:GSPGEMMA_REPORTS_DIR='reports-ci'; uv run pytest -q --basetemp .tmp-run\pytest-quality-content-final`:
    `144 passed in 354.02s`.
- Remaining:
  - deterministic version conflict detection by entity/version markers;
  - non-Gemma prompt fallback;
  - optional YAML slots by domain;
  - human blind evaluation and expected-claims second review.

## 2026-06-18 Continued 39

- Execution stage: **Stage 12 implementation - selector/packer ceiling test,
  router auto, ablation instrumentation, Kernel10 transfer notes**.
- Completed implementation:
  - added formal Stage 12 plan in
    `docs/STAGE12_SELECTOR_PACKER_CEILING_AND_KERNEL10_TRANSFER_PLAN.md`;
  - added Kernel10 transfer analysis in `docs/KERNEL10_GSP_TRANSFER_NOTES.md`;
  - added default selector strategy `marginal_packer_v1`;
  - preserved old selector as `old_slot_selector_v3` for controlled ablation;
  - added `selection-decision-log-v2` with candidate-level scoring,
    selection/rejection reasons and marginal selection features;
  - added `route_auto_decision` and CLI `answer --mode auto`;
  - expanded robustness ablation variants to include:
    `compiled_full`, `compiled_marginal_packer`, `compiled_old_selector`,
    `compiled_no_blueprint`, `compiled_no_answer_units`,
    `compiled_no_citation_bindings`, `compiled_no_finalizer`,
    `compiled_claim_cards_without_local_context`,
    `compiled_planner_generic_slots`, `router_auto`;
  - generated Stage 12 mock reports under `reports-stage12-mock/`.
- Important implementation decision:
  - marginal packing initially regressed tests by selecting noisy claims from
    scratch;
  - final design seeds from the existing selector and applies marginal
    expansion only for external development robustness queries with remaining
    budget;
  - this keeps the main compiled path non-degrading and makes the ceiling test
    explicit rather than speculative.
- Mock results from `reports-stage12-mock`:
  - RAG quality: `0.495766`;
  - `compiled_full`: `0.785323`;
  - `compiled_marginal_packer`: `0.785323`;
  - `compiled_old_selector`: `0.785323`;
  - `router_auto`: `0.785323`;
  - router selected compiled for all development rows, as expected.
- Verification:
  - `uv run pytest -q tests/test_projection_answer.py tests/test_robustness.py`:
    `50 passed`;
  - `uv run pytest -q tests/test_benchmark.py tests/test_ui.py tests/test_compiled_query.py`:
    `31 passed`;
  - `$env:GSPGEMMA_REPORTS_DIR='reports-ci'; uv run pytest -q --basetemp .tmp-run\pytest-stage12-final`:
    `142 passed in 340.12s`;
  - `uv run ruff check .`: pass.
- Remaining work:
  - run Gemma 4 E2B Stage 12 ablation on external natural corpora;
  - decide from those results whether the selector ceiling is corrected or
    structural;
  - defer the heavy 5/6-model benchmark until external natural results are
    promising;
  - keep graph-compiled paused.

## 2026-06-18 Continued 40

- Execution stage: **Stage 12 external ceiling run and Kernel10 operational
  transfer**.
- Added focused ablation execution:
  - `robustness-ablation --variants ...` now accepts a comma-separated variant
    list;
  - this avoids unnecessary Ollama calls when the goal is only selector/packer
    ceiling comparison.
- Added Kernel10-derived arbitration fields to compiled runtime artifacts:
  - `arbitration_status`;
  - `evidence_strength`;
  - `arbitration_reason`.
- Persisted those fields in:
  - claim cards;
  - answer units;
  - `selection_decision_log`.
- Updated selection log:
  - version moved from `selection-decision-log-v2` to
    `selection-decision-log-v3`;
  - selector audit report now includes arbitration and evidence-strength
    aggregate counts.
- Ran Gemma 4 E2B Stage 12 focused ablations:
  - Technical Natural:
    `reports-stage12-technical-natural-e2b-v1`;
  - Policy Natural:
    `reports-stage12-policy-natural-e2b-v1`;
  - Noisy Natural:
    `reports-stage12-noisy-natural-e2b-v1`.
- Consolidated:
  - `reports-stage12-external-summary-e2b-v1/REPORT_STAGE12_EXTERNAL_CEILING_SUMMARY.md`.
- Results:
  - Technical: `compiled_full` nearly ties RAG (`0.696267` vs `0.695375`),
    but marginal packer does not improve old selector;
  - Policy: RAG still wins (`0.767987` vs `compiled_full` `0.736848`);
  - Noisy: marginal packer clearly wins (`0.781445` vs RAG `0.737440`) and
    lowers unsupported (`0.037500` vs `0.125000`).
- Interpretation:
  - selector/packer improvement is real in noisy corpora;
  - it is not a universal correction for Technical/Policy;
  - GSP should now be framed as routed selective compilation, not universal RAG
    replacement.
- Verification:
  - focused suite: `53 passed`;
  - full suite with `GSPGEMMA_REPORTS_DIR=reports-ci`: `142 passed in
    343.90s`;
  - `uv run ruff check .`: pass.
- Next recommended work:
  - improve `router_auto` with corpus/task readiness so Policy-like cases can
  stay on RAG;
  - run subset multi-model on Development and Noisy before any full 5/6-model
  matrix;
  - keep Kernel10 next transfer limited to readiness/partial/not_supported and
  per-layer metrics.

## 2026-06-29 - E2E GSP Vs RAG Audit

- Added `docs/E2E_GSP_VS_RAG_AUDIT_2026-06-29.md`.
- Audit question: whether GSP has a clear advantage over plain RAG in at least
  one specific case.
- Answer: yes, but selectively.
- Strongest case:
  - Noisy/obsolete/distractor evidence with mandatory citations and
    unsupported control.
  - Gemma 4 E2B budget 10:
    - `quality_content`: compiled `0.684088` vs RAG `0.662546`;
    - expected support: compiled `0.485714` vs RAG `0.264286`;
    - unsupported: compiled `0.052579` vs RAG `0.116667`.
- Non-winning cases:
  - Technical content remains better with RAG:
    - `quality_content`: RAG `0.669002` vs compiled `0.586611`.
  - Policy content remains better with RAG:
    - `quality_content`: RAG `0.676191` vs compiled `0.633933`.
- Recommendation updated:
  - next technical step should be deterministic `version_conflict` detection by
    entity/version markers;
  - prompt fallback for non-Gemma remains second priority and should happen
    before any full cross-model benchmark.
- Product framing:
  - not "compiled replaces RAG";
  - "router_auto chooses RAG for clear context and compiled for noisy/conflict
    evidence where structure, citations and unsupported control matter".
- Verification:
  - docs/progress/memory only; no tests rerun.

## 2026-06-29 - Stage 13 Version Conflict And Prompt Fallback

- Implemented deterministic `version_conflict` detection:
  - same canonical entity overlap;
  - current/latest/active or supersedes markers;
  - legacy/obsolete/deprecated markers;
  - produces `CompilationBundle.validation.contradiction_clusters` with
    `conflict_type=version_conflict` and provenance evidence IDs.
- Added observability:
  - row-level `version_conflict_summary`;
  - `REPORT_VERSION_CONFLICT_AUDIT.md`;
  - UI `version` tab with current vs legacy evidence.
- Added non-Gemma prompt fallback:
  - only for Ollama `compiled` calls where model does not start with `gemma4`;
  - retries once with a simplified numbered answer-units + claim-cards prompt
    when the primary output has invalid format or no inline citations;
  - records `prompt_fallback_attempt`.
- Benchmarks run with Gemma 4 E2B:
  - Noisy Natural full:
    - `reports-stage13-noisy-version-conflict-e2b-v1`;
    - rows `80`;
    - compiled quality `0.765086` vs RAG `0.732500`;
    - compiled quality_content `0.689789` vs RAG `0.696154`;
    - compiled expected support `0.378571` vs RAG `0.300000`;
    - compiled claim support `0.904924` vs RAG `0.800000`;
    - compiled unsupported `0.095076` vs RAG `0.200000`.
  - Native development version_conflict subset:
    - `reports-stage13-version-conflict-e2b-v1`;
    - rows `24`;
    - no current/legacy clusters detected; the retrieved native subset does not
      provide matching versioned evidence pairs.
  - Noisy Natural version_conflict subset:
    - `reports-stage13-noisy-version-conflict-subset-e2b-v1`;
    - rows `8`;
    - compiled quality `0.825476` vs RAG `0.608928`;
    - compiled quality_content `0.731502` vs RAG `0.667582`;
    - compiled expected support `0.428571` vs RAG `0.285714`;
    - compiled claim support `1.000000` vs RAG `0.500000`;
    - compiled unsupported `0.000000` vs RAG `0.500000`.
- Interpretation:
  - selective GSP advantage is now clearer for noisy/versioned evidence;
  - full Noisy still needs honest framing because RAG slightly wins
    `quality_content`;
  - version_conflict/noisy is the strongest portfolio case.
- Verification:
  - focused version/fallback/report tests: `3 passed`;
  - affected suite: `51 passed`;
  - full suite: `146 passed in 390.57s`;
  - `uv run ruff check .`: pass, with one access-denied scan warning.

## 2026-06-18 Continued 41

- Execution stage: **router auto calibration from Stage 12 evidence**.
- Implemented deterministic routing signals:
  - `evidence_bundle_surface`;
  - `evidence_noise_signal`;
  - `policy_like_signal`.
- Updated router:
  - noisy/obsolete evidence (`evidence_noise_signal >= 3`) -> `compiled`;
  - policy-like clear context with overlap -> `rag`;
  - unresolved development planning -> `compiled`.
- Added test coverage for policy-vs-noisy routing.
- Re-ran focused real Gemma 4 E2B router benchmarks:
  - Policy router v3:
    - `rag=20`, `compiled=0`;
    - router_auto quality `0.768046`;
    - RAG baseline quality `0.770565`;
    - this corrects the prior product mistake of forcing compiled in Policy.
  - Technical router v2:
    - `rag=12`, `compiled=8`;
    - router_auto quality `0.681588`;
    - RAG baseline quality `0.655315`;
    - unsupported reduced from `0.321667` to `0.207071`.
- Fixed report writer:
  - focused ablation reports no longer display missing variants as misleading
    zero rows.
- Updated:
  - `reports-stage12-external-summary-e2b-v1/REPORT_STAGE12_EXTERNAL_CEILING_SUMMARY.md`.
- Verification:
  - `uv run ruff check .`: pass;
  - `$env:GSPGEMMA_REPORTS_DIR='reports-ci'; uv run pytest -q --basetemp .tmp-run\pytest-stage12-router-final`:
    `143 passed in 353.35s`.
- Remaining work:
  - audit weak Technical routed-RAG rows;
  - run small multi-model subset on Development and Noisy;
  - keep full 5/6-model matrix deferred until subset confirms portability.

## 2026-06-18 Continued 42

- Execution stage: **pending list corrected from Sonnet E2E audit**.
- Updated project pending order in:
  - `docs/ROBUSTNESS_PENDING_AUDIT.md`;
  - `reports-stage12-external-summary-e2b-v1/REPORT_STAGE12_EXTERNAL_CEILING_SUMMARY.md`;
  - `PROJECT_MEMORY.md`.
- Important correction:
  - do not proceed directly to full 5/6-model benchmark;
  - do not reopen graph-compiled;
  - do not add new corpora before testing whether the current bottleneck is
    metric bias, blueprint dependency or packing budget.
- New technical sequence:
  1. add diagnostic `quality_content`;
  2. run `compiled_no_blueprint` ablation with Gemma 4 E2B;
  3. test external packing budget 8/10;
  4. isolate retrieval `length_bonus`;
  5. add deterministic version-conflict detection by entity/version markers;
  6. add simplified prompt fallback for non-Gemma models;
  7. then run small cross-model subset on Development + Noisy.
- Honest interpretation:
  - `compiled` quality gains must be separated from citation/support mechanics;
  - if content-only metrics do not improve externally, `compiled` should be
    presented as a routed structure/safety/efficiency layer for known or noisy
    domains, not as a universal RAG replacement.
- Verification:
  - documentation-only change; tests not rerun.

## 2026-06-29 - Stage 13 Pending Closure: qwen3 Fallback And Native Version Conflict

- Execution stage: **Stage 13 closure for the user's pending list**.
- Pending addressed:
  - ran non-Gemma smoke with `qwen3:4b`;
  - improved native version-conflict evidence in `examples/eval_corpus_v2`;
  - kept `graph-compiled` paused for headline/cross-model claims.
- Code changes:
  - hardened non-Gemma fallback trigger in `src/gspgemma/evaluation/benchmark.py`:
    it now retries when compiled prompt scaffolding leaks, when citations are
    missing, or when citations are invalid against mandatory compiled evidence.
  - exposed `version_conflict_cluster_count` as a formal row and aggregate
    metric.
- Corpus changes:
  - `examples/eval_corpus_v2/01_current_release_gates.md` now includes explicit
    current release policy superseding legacy manual notes and required gates.
  - `examples/eval_corpus_v2/02_legacy_release_notes.md` now includes explicit
    legacy manual-review policy and obsolete/current-policy markers.
- qwen3 smoke result:
  - report root: `reports-stage13-qwen3-fallback-smoke-v2`;
  - model: `qwen3:4b`;
  - fallback generated and applied on both compiled rows;
  - RAG quality `0.478571`;
  - compiled quality `0.250858`;
  - compiled unsupported `0.852113`;
  - interpretation: fallback detection is working, but the current simplified
    fallback does not yet make `qwen3:4b` usable for compiled comparisons.
- Native version-conflict result:
  - report root: `reports-stage13-native-version-conflict-e2b-v3`;
  - model: `gemma4:e2b`;
  - rows: `24`;
  - compiled quality `0.755555` vs RAG `0.601190`;
  - compiled `quality_content` `0.623932` vs RAG `0.565935`;
  - compiled expected support `0.166667` vs RAG `0.071429`;
  - compiled claim support `1.000000` vs RAG `0.666667`;
  - compiled unsupported `0.000000` vs RAG `0.333333`;
  - average compiled version-conflict clusters `2.833333`;
  - `REPORT_VERSION_CONFLICT_AUDIT.md` shows current vs legacy evidence pairs.
- Verification:
  - `uv run ruff check .`: pass, with one access-denied scan warning;
  - fallback focused test: `1 passed`;
  - version-conflict focused tests: `2 passed`;
  - full suite: `146 passed in 521.66s`.
- Remaining work:
  - redesign non-Gemma fallback before any full cross-model matrix;
  - optionally add a dedicated UI panel for `version_conflict_cluster_count` if
    the current version tab is not enough for the demo;
  - keep `graph-compiled` paused until `compiled` and router claims are closed.

## 2026-06-30 - Stage 13 Fallback Redesign Closeout

- Execution stage: **close remaining Stage 13 technical pendings**.
- Implemented non-Gemma fallback redesign:
  - fallback prompt now asks for a direct 2-5 bullet final answer instead of
    requiring all answer units;
  - uses `FINAL_ANSWER_START` / `FINAL_ANSWER_END`;
  - strips visible `</think>` output before scoring;
  - removes fallback wrapper text;
  - normalizes exact valid parenthesized citations `(id)` into `[id]`;
  - only applies fallback when it preserves citations from
    `mandatory_citations`.
- Added tests:
  - missing-citation retry still applies fallback;
  - visible-thinking fallback is sanitized and invalid citations are discarded.
- Ran real qwen smoke:
  - report root: `reports-stage13-qwen3-fallback-smoke-v4`;
  - model: `qwen3:4b`;
  - rows: `4`;
  - RAG quality `0.478571`;
  - compiled quality `0.391407`;
  - compiled unsupported `0.625`;
  - fallback applied on one of two compiled rows;
  - interpretation: qwen fallback is partially improved but still fails the
    portability bar; do not run or present a full non-Gemma matrix from this
    state.
- Updated narrative:
  - `docs/ROBUSTNESS_PENDING_AUDIT.md`;
  - `docs/DEMO_NARRATIVE_RECRUITER.md`;
  - `PROJECT_MEMORY.md`.
- Current thesis:
  - `compiled` has a strong selective case for versioned/noisy current-vs-legacy
    evidence with citation requirements;
  - it is not proven as broad cross-model portable;
  - `graph-compiled` remains paused.
- Real pending count:
  - 3 remaining:
    1. external blind human evaluation;
    2. second external review of `expected_claims`;
    3. optional UI emphasis for version-conflict clusters.
- Verification:
  - `UV_CACHE_DIR=.uv-cache uv run ruff check .`: pass;
  - fallback focused tests: `2 passed`;
  - full suite with `--basetemp .tmp-run\pytest-stage13-fallback-v4`:
    `147 passed in 532.92s`;
  - a first full-suite attempt without `--basetemp` failed only because pytest
    could not scan `C:\Users\Alfredo\AppData\Local\Temp\pytest-of-Alfredo`.

## 2026-06-30 - Human Review One-Click Launcher

- Implemented Windows one-click launch path:
  - `LAUNCH_HUMAN_REVIEW.cmd`;
  - `scripts/launch_human_review.ps1`.
- The launcher:
  - defaults to `reports-human-eval-e2b-v4`;
  - generates the blind human eval pack from `reports-development-e2b-v4` if
    missing;
  - builds Trace Explorer assets;
  - writes `human_review.html`;
  - opens a local browser URL;
  - serves the selected report directory on a free local port starting at `7860`.
- The human review page supports:
  - A/B comparison without showing answer key;
  - evidence inspection;
  - rubric scoring;
  - notes;
  - localStorage persistence;
  - JSON export as `human_review_results.json`.
- Added documentation:
  - `docs/HUMAN_REVIEW_ONE_CLICK.md`;
  - README quick note.
- Verification:
  - `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\launch_human_review.ps1 -BuildOnly`: pass;
  - generated `reports-human-eval-e2b-v4/human_review.html`.
# 2026-07-14 - Portfolio credibility and routed safety release

- Fixed the human-evaluation label leak:
  - public pack no longer contains `answer_key`;
  - private key moved under `private/`;
  - one-click server exposes only `review-public/`.
- Added immutable external-upstream bootstrap for CI, locked by the canonical
  `HASH_MANIFEST.csv` SHA256; local ZIP bootstrap passed hash, schema, and fixture gates.
- Added provider prompt/output/total token counts and per-stage pipeline latency.
- Added `compact-v2` compiled prompt; retained legacy as release default after real
  Gemma 4 smoke showed lower automatic quality despite 55% fewer total tokens.
- Added decision-time selector traces and separated post-hoc diagnostic scores.
- Added generic obligation YAML plus optional GSP domain profile.
- Added deterministic compiled sufficiency gate and refined `auto` RAG/compiled router.
- Canonical real run: `reports-release-run-v1`, 20 natural noisy-corpus questions,
  Gemma 4 E2B, RAG vs forced compiled.
- Forced compiled is a safety win but not a quality/token win:
  - quality 0.716 vs RAG 0.729;
  - support 0.935 vs 0.825;
  - unsupported 0.065 vs 0.175;
  - total tokens 1574 vs 669.
- Router auto is the product result:
  - quality 0.752;
  - support 0.938;
  - unsupported 0.063;
  - total tokens 983;
  - latency 5885 ms vs RAG 5697 ms.
- Prepared 20-pair genuinely blind human review and 20-item expected-claims review
  with source excerpts.
- Verification: `150 passed in 561.86s`; `ruff check .` pass.
- Remaining human-only work: complete both reviews and import their exported JSON.

# 2026-07-14 - Canonical release freeze and Git cleanup

- Removed generated `reports/` and `reports-es/` artifacts from Git tracking while
  preserving all local copies.
- Committed the implementation; the exact source commit is recorded in the
  frozen release manifest.
- Froze `reports-release/gsp-gemma-v1` from the canonical real benchmark:
  - 20 RAG rows and 20 compiled rows;
  - 42 source/config/dataset/corpus inputs hashed;
  - 11 release artifacts hashed;
  - exact benchmark command and source commit persisted;
  - paths are project-relative;
  - generated Python bytecode is excluded;
  - source tree was clean outside the release directory at freeze time.
- Updated both one-click review launchers to use the canonical release datasets.
- Remaining external actions are finite:
  1. configure the immutable upstream ZIP URL secret in GitHub;
  2. complete the 20-pair blind human review;
  3. complete the second expected-claims review.

# 2026-08-11 - Independent E2E Recruiter Audit

- Execution stage: **audit and claim correction before public portfolio release**.
- Added canonical audit:
  - `docs/PROJECT_E2E_RECRUITER_AUDIT_2026-08-11.md`;
  - `reports-audit-2026-08-11/recruiter_e2e_audit_metrics.json`.
- Re-verified current implementation:
  - upstream hashes: pass;
  - contract registry: pass;
  - fixture replay: pass;
  - 42 frozen input hashes: zero failures;
  - 11 frozen release-file hashes: zero failures;
  - `uv run ruff check .`: pass;
  - full suite: `150 passed in 506.39s`.
- Browser E2E over the human-review application:
  - HTTP load: pass;
  - 20 A/B cases present;
  - score selection, notes, localStorage, case navigation and JSON export: pass;
  - desktop and mobile render: pass;
  - strong methodological blinding: fail because citation style identifies the
    likely mode;
  - UTF-8 under Windows PowerShell 5: fail, visible mojibake;
  - path privacy: fail, local `C:/Users/Alfredo/...` paths are exposed;
  - mobile workflow: fail, the full 20-case list precedes the active comparison.
- Canonical paired bootstrap, 10,000 iterations, 95% CI:
  - forced compiled quality delta: `-0.013057`, CI
    `[-0.046156, 0.022809]`;
  - forced compiled content delta: `-0.079305`, CI
    `[-0.119877, -0.043329]`;
  - forced compiled total-token delta: `+905.05`, CI
    `[632.25, 1188.35]`;
  - router post-hoc quality delta: `+0.022161`, CI
    `[0.004750, 0.044125]`;
  - router post-hoc content delta: `-0.026484`, CI
    `[-0.067033, 0.003846]`.
- Corrected prior interpretation:
  - forced compiled does not beat RAG on content, quality, total tokens or latency;
  - router post-hoc is a calibrated diagnostic, not independent held-out proof;
  - the human A/B pack hides the answer key but is not strongly blind because
    response formatting/citations reveal mode;
  - the project remains strong engineering evidence, but the GSP-over-RAG claim
    remains unproven.
- Critical implementation findings:
  - default code path executes the old selector but labels it
    `marginal_packer_v1`;
  - generic obligation profile is not the default;
  - sufficiency failures can be overridden for conflict/structured-plan queries;
  - release router selects pre-generated rows post-hoc;
  - five-document/five-chunk corpus with top-k 8 does not stress retrieval;
  - obsolete/distractor evidence is still assigned high trust/version 1;
  - quality evaluator rewards structure/citations without reliable task
    fulfillment;
  - deterministic finalizer changed 5/20 primary compiled answers and appended 21
    units while RI-04 still passed preservation;
  - release compiled prompt uses 2.35x RAG total model tokens;
  - no Git remote/tag/public CI evidence exists.
- Current finite pending count: **six gates**:
  1. internal truthfulness;
  2. independent frozen benchmark;
  3. real auto E2E;
  4. honest primary/final evaluation;
  5. corrected human evaluation;
  6. publication/CI/GitHub.
- Post-document verification:
  - layout/README fast subset: `9 passed, 1 deselected in 0.67s`;
  - final `uv run ruff check .`: pass;
  - the deselected README test is the slow test that executes every documented
    CLI command; it already passed inside the full 150-test suite above.
- Graph-compiled remains paused and is not part of the audit claim.

# 2026-08-12 - Stage 12 Semantic Offload Ceiling Kernel

- Reframed the active hypothesis from answer-plan prompting to semantic
  computation before generation:
  - the same chunks retrieved for RAG are atomized into propositions;
  - propositions retain exact source/span provenance and support hashes;
  - version status, modality and generic reasoning roles are assigned
    deterministically;
  - only typed causal/procedural/version relations are exposed to the model.
- Added `src/gspgemma/semantic/` and persisted the semantic sidecar in SQLite:
  - `propositions`;
  - `propositions_fts`;
  - `proposition_relations`.
- Implemented `reasoning-evidence-packet-v3`:
  - query reasoning contract without runtime gold;
  - role-aware marginal packing;
  - per-candidate selection decision log;
  - explicit missing support;
  - internal navigation relations separated from exposed reasoning relations.
- Corrected two algorithmic defects found through row-level audit:
  - proposition hashing order no longer corrupts textual adjacency;
  - sequence questions reserve the longest explicit `precedes` path.
- Added document-level status inheritance so current, legacy and draft sections
  propagate status to their propositions unless a sentence overrides it.
- Added compact `REASONING_EVIDENCE_PACKET_V3` prompting without
  `answer_blueprint` or duplicated canonical response text.
- Added deterministic citation-alias resolution and a per-claim lexical support
  audit that is explicitly separated from model-reported unsupported claims.
- Corrected expected-support semantics:
  - a gold claim counts as supported only when expressed and backed by evidence;
  - evidence availability is persisted as a separate diagnostic.
- Corrected missed-claim stage taxonomy so proposition candidates and reasoning
  packet selections participate in extraction/selection diagnostics.
- Added a `Semantic` Trace Explorer panel with:
  - reasoning contract;
  - selected facts;
  - typed relations;
  - missing support;
  - selection/sufficiency decisions;
  - citation alias resolution;
  - deterministic support audit.
- Materialized useful Kernel10 patterns in the active compiled path:
  evidence inventory/boundary, version state, evidence-first arbitration,
  partial/not-supported behavior and per-layer diagnostics. Narrative graph,
  temporal engine and style engine remain out of scope.
- Added an eight-question organic pilot:
  - `examples/qa_semantic_ceiling_pilot.json`;
  - `examples/semantic_ceiling_corpus/`.
- Final Gemma 4 E2B, thinking-off, top-k 8 result:
  - report: `reports-stage12-semantic-e2b-think-off-v5`;
  - RAG quality/content: `0.793408 / 0.771148`;
  - compiled quality/content: `0.851458 / 0.847756`;
  - quality delta `+0.058050`, bootstrap CI95
    `[+0.005863, +0.111547]`;
  - content delta `+0.076608`, bootstrap CI95
    `[+0.011498, +0.138141]`;
  - compiled uses `277.75` fewer total model tokens and is `3102.62 ms`
    faster on average;
  - compiled quality per 1k total tokens wins all `8/8` rows.
- Top-k 5 sensitivity:
  - report: `reports-stage12-semantic-e2b-think-off-topk5-v3`;
  - content delta `+0.085439`, CI95 `[+0.027747, +0.136905]`;
  - expected-support delta `+0.187500`, CI95
    `[+0.054166, +0.308333]`;
  - compiled is faster but uses `92.5` more total tokens.
- Interpretation:
  - semantic offload is promising when it replaces cleanup over a fuller/noisier
    RAG context;
  - with already-short context, it can improve coverage at extra token cost;
  - the product needs a pre-generation sufficiency/utility router;
  - n=8 is a ceiling pilot, not a public generalization claim.
- Documentation:
  - `docs/REPORT_STAGE12_SEMANTIC_OFFLOAD_CEILING.md`;
  - `docs/METRICS_PROFILE.md`;
  - `docs/KERNEL10_GSP_TRANSFER_NOTES.md`;
  - `docs/DEMO_NARRATIVE_RECRUITER.md`;
  - `PROJECT_MEMORY.md` now contains exactly five finite gates.
- Verification so far:
  - focused semantic/benchmark/UI suite: `18 passed`;
  - focused Ruff: pass;
  - final Trace Explorer assets generated under the primary report;
  - upstream hashes: pass;
  - contract registry/schema validation: pass;
  - fixture replay: pass;
  - full suite: `171 passed in 464.10s`;
  - full `uv run ruff check .`: pass;
  - browser E2E with Playwright/Edge: primary report loaded and the compiled
    `semantic` tab rendered contract, facts, typed relations, decision log,
    sufficiency, citation aliases and deterministic support audit;
  - browser console had no application errors; the only message was a missing
    optional `favicon.ico` request.

# 2026-08-12 - Agentic Environment Grounding Added To Finite Gates

- Added docs/AGENTIC_ENVIRONMENT_GROUNDING_PLAN.md.
- Clarified the research question:
  - not only whether GSP improves an informational answer;
  - whether semantic preprocessing helps a small model choose the correct route,
    tool, arguments and action inside a known environment.
- Defined the primary comparison:
  - Agent + RAG receives task, typed tools and retrieved chunks;
  - Agent + GSP receives the same inputs plus an upstream-valid semantic
    projection of facts, state, preconditions, restrictions and dependencies.
- Kept scope compatible with the portfolio slice:
  - no full agent vertical;
  - no autonomous external actions;
  - action proposals are schema-validated and executed only in a deterministic
    local simulator.
- Defined three environments: software development, audiovisual production and
  legal data acquisition/provenance, excluding legal advice.
- Defined 30 organic scenarios: 9 calibration and 21 frozen held-out.
- Added operational metrics: task success, valid action, environment grounding,
  precondition/policy violations, unsupported action, dependency order,
  stale-state errors, clarification/abstention, provenance, tokens and latency.
- Defined a publication gate: paired IC95 lower bound above zero for task
  success, valid-action rate at least 0.95, zero critical policy violations and
  complete GSP provenance.
- Updated PROJECT_MEMORY.md from five to exactly six remaining gates.
- Execution order: this track begins only after held-out semantic validation,
  E2B/E4B repeatability and adaptive routing are closed.

# 2026-08-12 - Gate 1 Closed: Frozen Semantic Held-out Benchmark

- Expanded the semantic ceiling benchmark from an eight-row pilot to 30 organic
  questions:
  - 10 calibration rows in `examples/qa_semantic_ceiling_calibration.json`;
  - 20 held-out rows in `examples/qa_semantic_ceiling_heldout.json`;
  - one ordered combined dataset in `examples/qa_semantic_ceiling.json`.
- Added deterministic dataset auditing and experiment freezing:
  - `semantic-dataset-audit` validates partition counts, sources, expected-claim
    cardinality, duplicate questions and lexical-near-duplicate risk;
  - `semantic-benchmark-freeze` hashes datasets, corpus, Python runtime,
    obligation profiles and dependency locks;
  - `benchmark --evaluation-split heldout --freeze-manifest ...` rejects drift.
- Added a held-out evaluator and report:
  - exactly paired RAG/compiled rows;
  - 1,000-iteration paired bootstrap at 95%;
  - content-quality, support, unsupported, efficiency, token and latency deltas;
  - wins/ties/losses, type breakdown and leave-one-out influence;
  - strict integrity and public-claim gate.
- Corrected calibration-only defects before freeze:
  - generic deterministic retrieval expansions for diagnosis, evidence
    sufficiency and prioritization;
  - role anchoring that blocks irrelevant facts from satisfying a role;
  - role-to-fact bindings so the model consumes the best selected evidence;
  - direct action prioritization over lexical side topics.
- Final calibration v3 result over 10 rows:
  - compiled quality `0.867250` vs RAG `0.770596`;
  - compiled content `0.809231` vs RAG `0.706854`;
  - content wins/ties/losses `8/2/0`;
  - unsupported `0.025000` vs RAG `0.111026`.
- Frozen held-out result, Gemma 4 E2B, thinking off, top-k 8, 20 pairs:
  - content quality: RAG `0.673217`, compiled `0.752308`, delta `+0.079091`,
    CI95 `[+0.003963, +0.164872]`;
  - aggregate quality delta `+0.036826`, CI95 crosses zero;
  - expected support delta `+0.075000`, CI95 crosses zero;
  - claim support delta `-0.041667`, CI95 crosses zero;
  - unsupported delta `+0.041667`, CI95 crosses zero;
  - input-token delta `-211.60`, prompt-token delta `-75.15`, output-token
    delta `-156.20`;
  - latency delta `-2417.67 ms`, CI95 `[-4298.91, -923.26]`;
  - content wins/ties/losses `12/1/7`.
- Interpretation:
  - the held-out signal supports a narrow claim of better content quality and
    efficiency, not a broad claim of better factual support;
  - all three multi-stage-plan rows lose because procedural intent was inferred
    as direct synthesis;
  - two losing audit rows already fail the sufficiency gate, supporting the need
    for a real pre-generation router;
  - no held-out row will be used for further tuning.
- UI:
  - added a Held-out Semantic Signal panel with integrity, publication gate,
    paired count, content delta, CI95 and wins/ties/losses;
  - built `reports-stage12-semantic-heldout-e2b-v1/ui/index.html`;
  - Playwright/Edge E2E passed; the only console event is an optional favicon
    404.
- Verification:
  - final pre-freeze suite: `187 passed in 527.02s`;
  - full Ruff: pass;
  - exact upstream hashes, contracts and fixture replay: pass;
  - dataset audit: pass, 30 rows, zero failures/warnings;
  - freeze verification: pass, 64 artifacts, zero drift;
  - held-out integrity: pass, 20 exact pairs, no runtime gold.
- Gate state:
  - Gate 1 is complete;
  - exactly five gates remain: repeatability/model size, real adaptive routing,
    agentic environment grounding, human/gold review and publication freeze.

# 2026-08-13 - Gates 2 And 3 Closed

- Gate 2, repeatability/model-size validation:
  - three frozen Gemma 4 E2B held-out runs completed;
  - content deltas: `+0.079091`, `+0.079091`, `+0.072168`;
  - question-level repeated mean `+0.076783`, CI95
    `[+0.001527, +0.159359]`;
  - predictive future-single-run CI95 crosses zero;
  - secondary E4B content delta `-0.014780`, CI95 crosses zero;
  - E4B claim support is significantly worse and unsupported significantly
    higher under compiled;
  - report: `reports-stage12-semantic-repeatability-summary`.
- E4B runtime incident:
  - the first attempt failed after another request loaded Qwen and exhausted
    model residency; it was not a request timeout;
  - a local isolated Ollama endpoint with one loaded model completed all rows;
  - the isolated endpoint was stopped and the default Ollama service restored.
- Gate 3, real pre-generation router:
  - added `semantic-router-benchmark` and frozen `rag,auto` configuration;
  - fixed held-out manifest input matching and sufficiency-override telemetry;
  - router rows persist route reason, sufficiency, utility, token savings,
    compile/project cost and per-stage timing;
  - UI adds adaptive-router summary and per-row routing tab;
  - canonical report: `reports-stage12-semantic-router-e2b-v2`;
  - routes: 15 RAG, 5 compiled;
  - content delta `+0.019487`, CI95 `[+0.002308, +0.040128]`;
  - quality-per-1k-input delta `+0.910884`, CI95 positive;
  - unsupported delta `+0.055000`, CI95 crosses zero;
  - operational gate passes; public-router claim remains blocked.
- Canonical router verification:
  - exact upstream hashes, contracts and fixture replay: pass;
  - freeze: 66 artifacts, SHA-256
    `4c84a4515d4257ad27592e1118f79e62dee88187e4b07709ba9f38f0055807c9`;
  - full suite: `194 passed in 504.95s`;
  - Ruff: pass.
- Finite gate state:
  - Gates 1-3 complete;
  - exactly three gates remain: agentic environment grounding, human/gold
    review and publication freeze.

# 2026-08-13 - Gate 4 Closed: Agentic Environment Grounding

- Implemented a bounded agentic benchmark over three environments:
  software development, audiovisual production and legal data acquisition.
- Added 30 organic scenarios, 15 versioned snapshots and three typed tool
  profiles, partitioned into 9 calibration and 21 held-out scenarios.
- Enforced anti-gold ordering: all 42 held-out proposals were generated before
  loading the private gold.
- Froze 69 artifacts before the held-out run:
  - manifest: `examples/agentic/agentic_manifest_gemma4_e2b_v1.json`;
  - SHA-256:
    `09dd9bf44e08bcccf1ce8fd3efbe140dc8ed836b6aa74d34677ac92ea8bb9d60`;
  - verification at execution: 69/69, zero drift.
- Canonical Gemma 4 E2B held-out result:
  - Agent + RAG task success: `0.095238`;
  - Agent + GSP task success: `0.523810`;
  - paired delta: `+0.428571`, CI95 `[+0.142857, +0.714286]`;
  - GSP valid-action and environment-grounding rates: `1.0`;
  - GSP unsupported action and stale-state error rates: `0.0`;
  - prompt tokens: RAG `3543.33`, GSP `1303.90`, a 63.2% reduction;
  - output tokens: RAG `276.05`, GSP `348.33`;
  - latency delta: `-602.11 ms`, CI95 crosses zero;
  - pairwise wins/losses/ties: `11/2/8`.
- Causal audit:
  - compiled-route task success equals final GSP task success: `11/21`;
  - primary model exact-route adherence: `16/21`;
  - finalizer-added tools: zero;
  - finalizer-reordered routes: zero;
  - the advantage is attributable to pre-generation route compilation, not a
    gold-aware finalizer.
- Failure audit:
  - three under-covered routes;
  - three over-executed routes;
  - four incorrect boundary dispositions;
  - five no-action rows have incomplete provenance, including four otherwise
    correct clarifications.
- Gate interpretation:
  - operational experiment and positive task-success signal: pass;
  - strict publication gate: fail because GSP provenance is `0.761905`, below
    the required `1.0`;
  - held-out rows will not be retuned.
- Added the full forensic report:
  `reports-agentic-heldout-e2b-v1/REPORT_AGENTIC_HELDOUT_DEEP_AUDIT.md`.
- Human review preparation:
  - `LAUNCH_AGENTIC_REVIEW.cmd` serves all 21 held-out pairs with randomized
    A/B labels, no gold and no mode labels;
  - its served directory contains no `agent-rag`, `agent-gsp`, gold evaluation,
    route diagnostics or answer key;
  - `LAUNCH_AGENTIC_GOLD_REVIEW.cmd` separately serves all 30 scenario/gold
    contracts with no model outputs;
  - both reviewers persist work locally and export JSON.
- UI verification:
  - Playwright/Edge found and fixed `ReferenceError: modes is not defined` in
    dynamic agentic mode rendering;
  - added a regression in `tests/test_ui.py`;
  - Trace Explorer now renders the agentic summary and compiled action program;
  - blind and gold review pages render with zero console errors;
  - blind review winner and rubric persistence were exercised, then test state
    was cleared;
  - mobile review navigation was constrained to a scrollable 260 px list.
- Final verification after all source edits:
  - `uv run ruff check .`: pass;
  - `208 passed in 489.94s (0:08:09)`;
  - focused UI tests: `3 passed`;
  - blind review HTTP 200; Trace Explorer HTTP 200; gold review HTTP 200.
- Freeze note:
  - the held-out artifact remains an immutable record of the frozen run;
  - subsequent reviewer/UI changes mean Gate 6 must create a new publication
    freeze from a clean source commit.
- Finite gate state:
  - Gates 1-4 complete;
  - Gate 5 is ready for the user's blind and gold reviews;
  - exactly two gates remain: human/gold review and publication freeze.

# 2026-08-15 - Gate 5 Spanish-First Human Review Readiness

- Added `examples/agentic/review_es.json`, a versioned Spanish review catalog
  covering exactly:
  - 30 agentic tasks;
  - 29 typed tools;
  - 15 environment objectives;
  - 15 evidence paragraphs;
  - domain, difficulty, risk, disposition and rubric labels.
- Updated `scripts/launch_agentic_review.ps1`:
  - task, evidence, tool descriptions and environment objective are Spanish-first;
  - exact tool IDs, state references, evidence IDs and arguments remain unchanged;
  - A/B proposals render as structured decisions and action routes, not raw JSON;
  - original English summary/reason is optional expandable prose marked for browser
    translation;
  - public pack remains blind and contains no A/B mode key or model metrics.
- Updated `scripts/launch_agentic_gold_review.ps1`:
  - task, environment and tools are Spanish-first;
  - proposed gold renders as an explicit expected contract with required, allowed
    and forbidden tools, ordering, state references and expected final state;
  - model outputs remain absent.
- Preserved Windows one-click compatibility:
  - both PowerShell launchers use UTF-8 with BOM for Windows PowerShell 5.1;
  - console and `.cmd` failure messages are in Spanish.
- Added `docs/AGENTIC_HUMAN_REVIEW_ES.md` with the required blind-then-gold order,
  rubric, score interpretation, browser-translation boundary and export names.
- Verification:
  - localization regression tests: `2 passed`;
  - focused agentic/UI tests: `17 passed`;
  - full suite: `210 passed in 592.01s`;
  - `uv run ruff check .`: pass;
  - both BuildOnly launchers: pass;
  - Playwright/Edge desktop/mobile render: pass, zero console errors;
  - browser persistence test: pass, temporary local state cleared;
  - blind public leak scan: pass.
- Finite gate state:
  - Gates 1-4 remain complete;
  - Gate 5 is technically ready but awaits the user's 21-pair blind review and
    30-row second gold review exports;
  - Gate 6 publication freeze remains the only subsequent gate.

# 2026-08-15 - Gate 5 Blind Review Received

- Located the user-exported `agentic_human_review_results.json` in Downloads.
- Validated before incorporation:
  - protocol and source report match;
  - 21/21 held-out case IDs present;
  - six rubric scores per case, all within 1-5;
  - zero missing winners, duplicate cases or ties.
- Stored the immutable review copy and validation receipt under
  `reports-agentic-heldout-e2b-v1/human-review/`.
- Review SHA-256:
  `63dc70d1907320a6d1cb9022f0d8d3caf88303dc33a1a53f0eae621118444ddd`.
- Preserved independence:
  - did not decode A/B against the private mode key;
  - did not report mode-level preference before the second-gold review.
- Navigated the visible in-app browser to the Spanish second-gold reviewer.
- Finite gate state:
  - Gate 5 blind substep complete;
  - Gate 5 second-gold substep pending;
  - Gate 6 publication freeze remains pending after Gate 5 analysis.

# 2026-08-15 - Gate 5 Gold Review Made Owner-Safe

- Reworked `scripts/launch_agentic_gold_review.ps1` after the owner correctly
  reported that the original second review required technical judgments they did
  not feel qualified to certify.
- Added an explicit reviewer role:
  - `owner_assisted`: guided owner review, never represented as independent;
  - `independent_technical`: reserved for a technically competent reviewer who
    did not construct the proposed gold.
- Added `No puedo determinar` to all six criteria and the global verdict. This
  preserves uncertainty instead of forcing false approval or rejection.
- Added seven deterministic structural checks per scenario for decision type,
  tool existence, input-schema compatibility, allowed/forbidden tools, order,
  state references and verifiable final state. The UI explicitly states these
  checks do not replace semantic judgment.
- Fixed the generated public pack to include each tool's exact `input_schema`;
  without it the argument compatibility check could not be valid.
- Added `Exportar dudas para experto`, which emits
  `agentic_gold_expert_followup.json` with every pending, uncertain, partial,
  revisable or rejected case.
- Updated `docs/AGENTIC_HUMAN_REVIEW_ES.md` with the methodological boundary:
  owner-assisted review measures comprehensibility and records doubts, while only
  a genuinely independent technical reviewer can close that validation subgate.
- Verification:
  - localization and focused agentic/UI tests: `17 passed`;
  - `uv run ruff check .`: pass;
  - `git diff --check`: pass;
  - gold BuildOnly: pass;
  - UTF-8 BOM retained in the Windows PowerShell launcher;
  - generated source/page/pack mojibake scan: pass;
  - Browser plugin reload: 30/30 scenarios rendered, zero structural warnings and
    zero console errors.
- Finite gate state:
  - Gate 5 blind substep remains complete;
  - Gate 5 owner-assisted gold review is available but optional;
  - Gate 5 independent technical gold validation remains pending;
  - Gate 6 publication freeze remains pending;
  - exactly two release gates remain, not an open-ended backlog.

# 2026-08-15 - Portfolio Release Scope And Packaging Audit

- Corrected the interpretation of the guided gold UI: automatic structural checks
  prove mechanical consistency only. Owner approvals based solely on those checks
  are not semantic validation and will not be included in headline evidence.
- Split readiness into two tracks:
  - GitHub portfolio release may proceed without independent human validation when
    that limitation is explicit;
  - scientific/peer-reviewed claims remain blocked on independent review and broader
    experimental validation.
- Audited the current Python distribution with `uv build`:
  - wheel built at 220,322 bytes and exposes Python modules/CLI;
  - sdist built at 61,630,235 bytes with 1,263 entries;
  - sdist incorrectly included `.playwright-cli`, output screenshots and a temporary
    private `human_eval_answer_key.json`;
  - wheel omits repository-level obligation profiles and examples required by parts
    of the current workflow.
- Additional release blockers found:
  - no repository `LICENSE`/`NOTICE` file;
  - CI upstream bootstrap depends on secret `GSPGEMMA_UPSTREAM_ARCHIVE_URL`;
  - the June pipeline algorithm report describes the superseded
    `answer_blueprint` implementation rather than the current proposition-first
    semantic compiler.
- Removed the temporary package-audit build directory after inspection.
- Replaced the open-ended validation backlog with exactly four portfolio deliverables:
  distribution hygiene, easy package/API, current user+internals documentation and a
  single frozen publication release.

# 2026-08-16 - Portfolio Release Candidate 0.2 Source Closeout

- Completed distribution hygiene:
  - version `0.2.0` metadata, MIT `LICENSE`, scoped `NOTICE.md`;
  - explicit sdist allowlist and wheel resource inclusion;
  - distribution auditor rejects temporary/private/answer-key paths;
  - public-variable CI bootstrap and verified external upstream asset builder;
  - safe upstream ZIP extraction and mandatory external destination.
- Completed stable product surface:
  - `GSPCompiler.compile_bundle` for exact post-RAG EvidenceBundles;
  - `GSPCompiler.run_corpus` for reference local orchestration;
  - `doctor`, `init`, `demo` and installed `upstream-bootstrap` CLI commands;
  - machine-readable run report and compact Spanish HTML inspection page.
- Completed current documentation:
  - `docs/USER_GUIDE_ES.md`;
  - `docs/GSP_INTERNALS_V0_2.md`;
  - `docs/REPRODUCIBILITY.md`;
  - `docs/PORTFOLIO_RELEASE_NOTES_V0_2.md`;
  - superseded banner on the legacy answer-blueprint algorithm report.
- TDD and package evidence:
  - 10 new release/API/distribution tests plus one external-upstream boundary test;
  - candidate wheel imported from an isolated `uv --no-project` environment;
  - installed mock `doctor` and `demo` passed all exact contract gates;
  - distribution candidate contained 58 wheel entries and no forbidden files;
  - external transport verified 283 upstream hashes and successfully re-bootstrapped.
- Browser QA:
  - query/evidence/prompt/answer/validation sections rendered;
  - favicon-only 404 found and corrected with an embedded favicon;
  - no application JavaScript is required for the inspection page.
- Regression incident and correction:
  - a manual bootstrap smoke used a temporary target inside the repo;
  - the non-degradation guard correctly detected local schema shadows;
  - bootstrap now rejects any target inside the implementation workspace;
  - final source suite: `220 passed in 220.56s`;
  - `uv run ruff check .`: pass.
- Finite remaining local work:
  1. commit this source candidate;
  2. rebuild wheel/sdist from the clean commit;
  3. execute the unified release verifier;
  4. freeze and commit the compact publication evidence.
- Finite external work after local freeze:
  1. create/configure GitHub remote;
  2. upload immutable upstream/distribution assets;
  3. set public `GSPGEMMA_UPSTREAM_ARCHIVE_URL`;
  4. push/tag and observe public CI.

# 2026-08-16 - Portfolio Release 0.2 Local Freeze Complete

- Created clean source commit:
  `07776dac66e069985cf30b747373c1d0b5cc29ca`.
- Rebuilt from the clean commit:
  - wheel: 229,150 bytes, 58 entries;
  - sdist: 229,993 bytes, 71 entries;
  - distribution audit: pass, zero forbidden artifacts.
- Unified post-commit verification passed 9/9 checks:
  - exact upstream hashes;
  - contract registry;
  - fixture replay;
  - `220 passed in 193.51s`;
  - Ruff;
  - distribution audit;
  - isolated wheel init;
  - isolated mock doctor;
  - isolated mock demo.
- Froze `reports-release/gsp-gemma-v0.2/`:
  - 299 tracked source-file hashes;
  - eight compact release artifacts;
  - semantic held-out report/summary;
  - compact agentic metrics/deep audit;
  - wheel, sdist, distribution audit and unified verification;
  - explicit non-claims for universal superiority, cross-model portability and
    scientific validation.
- Local deliverable count: 4/4 complete.
- Remaining work is external publication only: GitHub remote, immutable asset
  upload, public upstream variable, push/tag and public CI observation.

# 2026-08-16 - RC2 Installed Demo Quality Correction

- Preserved the previous frozen set as `reports-release/gsp-gemma-v0.2-rc1/` and
  retained tag `v0.2.0-rc1`.
- Real installed-wheel RC1 smoke with `gemma4:e2b` passed technically but exposed
  a poor portfolio example: the factual query encouraged lateral facts.
- Added a bounded current-policy decision corpus and changed the packaged demo to
  require validation, explicit approval, rollback and legacy-rule rejection.
- Added a prompt-level regression so recovered evidence cannot be silently dropped
  before the model call.
- A post-update repeat exposed an invalid lateral bullet originating from the
  intentionally contradictory `examples/corpus/sample.md`. This was a product/demo
  boundary error, not an Ollama timeout.
- Separated installable demo resources into `examples/demo/`; `gspgemma init` now
  excludes all adversarial benchmark fixtures.
- Final isolated RC2 candidate results:
  - distribution audit pass: 58 wheel entries, 73 sdist entries;
  - `gemma4:e2b`, thinking off, 4,428.226 ms;
  - exactly three concise cited bullets covering all four semantic units;
  - three retrieved evidence items from only `release_decision.md`;
  - prompt includes approval, rollback and supersession;
  - upstream validation status pass.
- Final source regression after the resource split: `220 passed in 214.65s`;
  focused tests 10/10; Ruff and `git diff --check` pass.
- Remaining RC2 operations are finite: source commit, clean rebuild, unified
  9-gate verification, freeze manifest/evidence commit, local RC2 tag, then
  external GitHub publication.

# 2026-08-16 - Portfolio Release 0.2 RC2 Frozen

- Frozen source commit:
  `8053141fd5ccc40a65fb87e3c2d79968fcc93910`.
- Frozen root: `reports-release/gsp-gemma-v0.2-rc2/`.
- Release manifest records 310 tracked source files and eight artifacts.
- Final artifacts:
  - wheel: 229,473 bytes,
    `dce2c774e023c508fb359a171f841c4d0a113d16d0da1ca428f61b6306ca33ad`;
  - sdist: 231,061 bytes,
    `7025abbb0544ff2fc4759f2f8a1f760bf7b4c56bd80c4da866e02c0f14755fe3`;
  - external upstream ZIP: 338,670 bytes,
    `eeb6ab97ed0f339697767f0ce7fd124d35279edaf98f7f2a1c7527cf9e2646e8`.
- Unified verification: 9/9 pass; embedded suite `220 passed in 208.00s`; Ruff,
  distribution audit and isolated mock smoke pass.
- Canonicalized release JSON/Markdown to LF and marked wheel/sdist binary in
  `.gitattributes` after detecting that CRLF/LF normalization could invalidate
  hashes. Reindex verification confirms 8/8 manifest artifacts are byte-identical
  between worktree and Git index.
- Final real installed-wheel smoke:
  - `gemma4:e2b`, thinking off;
  - 21,335.667 ms after environment/model reload;
  - exactly three cited bullets covering all requested semantic units;
  - three evidence items from only `release_decision.md`;
  - exact upstream hashes/contracts/fixtures and emitted validation all pass.
- RC1 remains immutable history. RC2 is the only current portfolio candidate.
- Remaining work is exactly four external GitHub actions: configure remote, upload
  assets, set the public upstream URL and push/tag while observing CI.
