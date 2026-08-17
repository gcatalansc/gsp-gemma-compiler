# Benchmark Metrics Profile

This profile defines the deterministic metrics emitted by `python -m gspgemma benchmark`.

The benchmark compares four modes:

- `raw`: mock answer over unstructured context with no structured citations.
- `rag`: mock answer over retrieved evidence items with evidence citations.
- `compiled`: mock answer over `TaskProjectionBundle` mandatory citations after deterministic semantic compilation.
- `graph-compiled`: mock answer over a compact Graph Task Packet projected from an offline semantic graph.

Reports are written to:

```text
reports/metrics.json
reports/comparison.csv
reports/benchmark.md
reports/model_runs.jsonl
reports/corpus_inspection.html
reports/trace.html
reports/benchmark_traces/
reports/index.html
reports/ui/index.html
```

The report root can be overridden with `GSPGEMMA_REPORTS_DIR` or the global CLI option `--reports-dir`.
The Spanish demo writes the same report family under `reports-es/` and can be loaded
from `reports/ui/index.html` through the language selector.

## Metrics

### input_token_count (legacy context estimate)

Estimated input token count for the mode.

- `raw` and `rag`: tokens in retrieved evidence text.
- `compiled`: tokens in projected injected blocks.
- `graph-compiled`: tokens in graph-projected injected blocks.

The estimator is intentionally deterministic and local: whitespace token count with a lower bound of 1.
It must not be used for release token-efficiency claims because it excludes instructions,
output contracts, and provider serialization.

### prompt_token_count / output_token_count / total_model_token_count

Provider-reported token counts from Ollama (`prompt_eval_count` and `eval_count`).
For the mock provider, the same fields use a deterministic whitespace estimate.
`total_model_token_count` is their sum and is the release denominator for token efficiency.

### pipeline stage latency

Every row persists retrieval, compilation, projection, generation, finalization,
evaluation, and total pipeline milliseconds. RAG has zero compilation/projection cost;
compiled includes those deterministic stages.

### quality_per_1k_total_model_tokens

`quality_score / total_model_token_count * 1000`. This replaces the old projected-context
ratio in release claims. `quality_per_1k_input_tokens` remains legacy compatibility only.

### citation_validity

Whether answer citations resolve to retrieved evidence IDs.

- `1.0`: all emitted citations exist in the `EvidenceBundle`.
- `0.0`: no citations were emitted or at least one citation does not resolve.

This makes `raw` directly comparable to `rag`, `compiled`, and `graph-compiled` without
relying on an LLM judge.

### citation_id_validity

Explicit ID-level citation validity.

- `1.0`: all emitted citation IDs exist in the retrieved `EvidenceBundle`.
- `0.0`: at least one citation is missing or no citation was emitted.

This is kept separate from claim support because a real citation ID can still fail to support
the generated sentence.

### claim_support_rate

Deterministic claim-to-citation support score.

The evaluator splits the answer into simple claims and checks whether cited evidence text, or
compiled claim cards, contains enough overlapping non-stopword terms to support each claim.
Version/model tokens containing digits must match exactly, so `gemma2:2b` is not treated as
support for `qwen2.5:3b`.
Composite claims may be supported by multiple citations when the aggregate cited text covers
the claim. This prevents a valid multi-citation answer from being penalized because no single
citation contains every term.

### unsupported_claim_rate

Deterministic proxy for unsupported answer surface.

- `0.0`: all answer claims are supported by cited evidence or compiled claim cards.
- `1.0`: no answer claim is supported.

This is intentionally local and conservative. It is not an LLM judge.

### deterministic_support_audit

Row-level explanation of the lexical support calculation. It persists every
answer claim, the deterministic supported/unsupported decision, the detected
unsupported claim list, and the separate list reported by the model. These two
lists must not be conflated: `unsupported_claims` is provider output, while
`unsupported_claim_rate` is an evaluator diagnostic.

This audit is not semantic entailment. Human-facing reports must preserve its
limitation notice and use cited-text inspection or blind human review for claims
that are valid paraphrases but fail lexical overlap.

### answer_relevance

Lexical overlap between query tokens and answer tokens.

The value is the fraction of normalized query tokens present in the answer text.

### context_compression_ratio

Raw-mode input tokens divided by mode input tokens.

- `1.0`: no compression relative to raw context.
- greater than `1.0`: fewer tokens than raw context.

The enriched example corpus includes non-canonical noise so `compiled` demonstrates compression while preserving citations.

### contradiction_cluster_count

Number of contradiction clusters surfaced in the validated `CompilationBundle`.

This value is copied into each mode row for the same question so benchmark comparison can include contradiction awareness without making the answer provider the contradiction judge.

### latency_ms

Elapsed provider-call time in milliseconds.

- `mock`: local mock response time.
- `ollama`: HTTP request time to the local Ollama API.

### valid_json_rate

Whether the provider returned parseable JSON with `answer` and `citations`.

- `1.0`: provider output was valid JSON.
- `0.0`: provider output was preserved as text fallback with empty citations.

For `compiled`, this field is legacy compatibility only. The v3 compiled prompt
intentionally allows structured prose with inline citations instead of forcing JSON output.
Use `structured_output_validity` to judge whether the output was accepted by the parser and
post-answer verifier.

### structured_output_validity

Whether the mode produced a parseable, auditable answer structure for benchmark scoring.

- `1.0`: JSON, structured text, or deterministic compiled finalization yielded answer text
  plus citations that can be checked.
- `0.0`: the output could not be converted into an auditable answer payload.

For `raw` and `rag`, this usually matches JSON validity. For `compiled`, it is the primary
format-validity metric because the model receives an answer plan and may return structured
text with inline citations.

### abstention_rate

Whether the answer explicitly abstained because compiled or retrieved evidence was insufficient.

- `1.0`: answer abstained.
- `0.0`: answer attempted a substantive response.

### supported_claims_per_100_input_tokens

Supported answer claims normalized by prompt size.

This is a direct efficiency metric for the GSP thesis: a small model should produce more
supported useful surface per 100 input tokens when it receives compiled claim cards instead
of unstructured chunks.

### answer_quality_per_input_token

Claim support rate divided by input tokens and scaled by 100.

This rewards answers that stay grounded while using fewer prompt tokens. It does not replace
`claim_support_rate`; it contextualizes support by prompt cost.

### noise_filtering_gain

Raw-context token reduction multiplied by deterministic claim support.

High values mean the mode removed context noise while preserving support. Negative values are
not expected in the current implementation because modes never receive more context than raw,
but a future dense retrieval path could expose that behavior.

### prompt_workload_score

Deterministic estimate of how much cleanup and structure recovery the model must perform.

The score increases with input token count, unresolved contradiction clusters, and lack of
compiled structure. Lower is better. This is a proxy for the idea that GSP should spend compute
on the final answer rather than on filtering, contradiction handling, and schema reconstruction.

### direct_answer_rate

Whether the answer is concise and starts directly with substantive content.

- `1.0`: direct answer with at most three extracted answer claims.
- `0.0`: empty, prefaced, refusal-like, or overly broad answer surface.

Clean bullet or numbered enumerations also count as direct answers even when they contain more
than three units, because enumeration questions can require four or more cited items.

### small_model_efficiency_score

Composite portfolio metric for Gemma-class local models.

It combines deterministic support, compression, valid JSON, directness, and inverse workload.
It is intentionally transparent and deterministic; it is not an LLM judge.

### semantic_support_similarity

Optional diagnostic semantic-overlap metric.

By default it is `0.0` and disabled. Set `GSPGEMMA_ENABLE_SEMANTIC_METRIC=1` to compute a local
support-term similarity between answer and cited support. This metric is secondary only and does
not replace deterministic citation validity or claim support.

### quality_score

Deterministic answer quality score. It combines claim support, expected-claim support, citation
ID validity, valid JSON, directness, unsupported-claim penalty, and extra-claim penalty.

### quality_content

Diagnostic content-quality score. It intentionally excludes `claim_support_rate` and
`unsupported_claim_rate` from the headline quality formula because those fields can be
partly guaranteed by compiled citation binding and finalization. The remaining components
are renormalized:

```text
quality_content =
  (expected_support * 0.25
   + citation_id_validity * 0.15
   + structured_output_validity * 0.10
   + direct_answer_rate * 0.10
   + (1 - extra_claim_rate) * 0.05) / 0.65
```

This is a diagnostic metric for auditing whether `compiled` improves information coverage,
not only structural support/citation mechanics.

### certainty_score

Grounded certainty proxy. It rewards supported cited answers and correct abstention behavior.
This is not probabilistic calibration; it measures whether the model had evidence-backed reasons
to be confident.

### complexity_score

Dataset-derived complexity value: `easy = 1`, `medium = 2`, `hard = 3`.

### answer_unit_coverage_rate

Compiled-plan coverage metric. For `compiled` and `graph-compiled`, it measures the fraction
of required `answer_units` from the executable `TaskProjectionBundle.profile` plan that are
either answered with a valid required citation or explicitly listed in `unsupported_claims`.
For `raw` and `rag`, the value is `0.0` because those modes do not receive a compiled answer
plan. Human-facing reports and the Trace Explorer show this as `N/A` for RAG because it is
not a neutral text-quality metric for that mode; the JSON field remains numeric for
backward-compatible aggregation.

### post_answer_verifier_pass_rate

Deterministic verifier result for compiled answer plans.

- `1.0`: every required answer unit was covered and cited, with no invalid citations.
- `0.0`: at least one required unit was missing, cited incorrectly, or the mode has no compiled
  answer plan.

In `compiled` v3, the comparable primary row may include a deterministic finalization step that
uses only selected claim cards, required units, quotes, and citations already present in the
`TaskProjectionBundle`. It does not read `expected_claims` and therefore is not an oracle repair.

### repair_needed_rate

Whether the post-answer verifier generated a deterministic repair candidate.

- `1.0`: the primary compiled answer missed at least one required unit and a candidate repair
  was produced.
- `0.0`: no repair was needed, no compiled plan existed, or repair was not possible.

The repair candidate is audit data. It is not applied to the primary comparable answer.

### repair_candidate_unit_coverage_rate

Answer-unit coverage that the deterministic repair candidate would achieve if inspected as a
separate output. This is a diagnostic upper bound for local repair, not a replacement for the
primary answer metrics.

### model_repair_run_rate

Whether the explicit non-primary model repair protocol produced a model repair candidate.

- `1.0`: protocol `answer_plan_repair_eval` generated a repair candidate for the row.
- `0.0`: model repair was not requested, was not needed, was not applicable, or could not run.

This is separate from deterministic repair and never mutates the primary answer.

### model_repair_candidate_unit_coverage_rate

Answer-unit coverage achieved by the non-primary model repair candidate. It is only meaningful
for protocol `answer_plan_repair_eval`; comparable primary protocol runs keep it at `0.0`.

### expected_claim_coverage

Fraction of dataset `expected_claims` that appear in the answer by deterministic lexical overlap.

### expected_claim_support_rate

Fraction of post-hoc dataset `expected_claims` that are both expressed in the
answer and supported by the citations emitted by the model. It is an evaluator
metric only and never enters retrieval, compilation, projection, prompts, or
runtime routing.

### expected_claim_evidence_availability_rate

Fraction of post-hoc `expected_claims` available in the evidence cited by the
answer, regardless of whether the answer actually expressed them. The gap
between evidence availability and expected support distinguishes evidence that
was present from evidence the model failed to use.

### extra_claim_rate

Fraction of answer claims that do not align with expected claims. This penalizes unsupported
or off-scope answer surface.

### abstention_correctness

Whether the model abstained only when the category expects insufficient evidence.

### thinking_enabled_rate

Whether thinking was enabled for the row. Aggregated values represent the fraction of rows with
thinking enabled.

### thinking_tokens_estimate

Whitespace-token estimate of the separated reasoning trace returned by Ollama.

### thinking_overhead_ratio

Thinking tokens divided by input tokens. Lower is better for equal quality.

### thinking_quality_gain

Quality delta between `thinking=on` and the matching `thinking=off` run for the same model,
question, and mode. It is `0.0` outside `benchmark-matrix`.

### graph_node_recall

Fraction of expected claims whose terms are covered by claim nodes selected into the Graph Task
Packet. This measures whether the offline graph helped preserve answer coverage.

### graph_edge_support_rate

Fraction of selected graph path edges that carry both `support_hash` and evidence provenance.
This should remain high; unsupported edges invalidate the GSP graph thesis.

### path_coverage

Lexical overlap between the query and selected path cards. It measures whether the runtime
subgraph includes useful traversal routes instead of isolated facts.

### multi_hop_path_success

Whether hard, contradiction, version-conflict, or multi-hop questions received at least one
selected path card.

### quality_per_1k_input_tokens

Legacy projected-context efficiency metric. Release efficiency claims use
`quality_per_1k_total_model_tokens`, because provider prompt and output tokens
capture instructions, reasoning output, and serialization overhead.

### hard_question_retention

Reserved row-level field for hard-question retention diagnostics. The aggregate retention view
is reported in `complexity_stress`.

### contradiction_surface_rate

Whether a graph-compiled row surfaced conflict cards when contradiction clusters exist.

## Aggregation

`metrics.json` stores:

- `rows`: per-question, per-mode metric records.
- `metrics`: arithmetic mean per mode for each metric.
- `diagnostic_metrics`: arithmetic mean per mode without comparable-eligibility filtering.
  This exists for non-primary protocols such as `answer_plan_repair_eval`; do not use it as
  the official comparable benchmark table.
- `metrics_by_difficulty`: arithmetic mean per difficulty and mode.
- `complexity_stress`: quality retention and degradation by difficulty.
- `gsp_scope_overview`: compact view of quality, certainty, complexity, efficiency, graph, and thinking.
- `checked_count`: number of benchmark rows.
- `failed_count` and `failures`: report-compatible failure fields.

`comparison.csv` stores the same row-level numeric metrics for quick inspection.

`benchmark.md` stores a compact mode-level summary for portfolio review.

`model_runs.jsonl` stores prompts, answers, citations, parse status, latency, token counts when available, and raw provider response per row.

Compiled rows also include `unsupported_claims`, `claim_cards`, `answer_plan`, and optional
`compiled_finalization` in benchmark traces. A claim card is the compact compiled unit sent to
the model: claim text, canonical answer text, evidence ID, supporting quote, source ID, support
hash, local context, scope, condition, modality, and support status.
For multi-hop, contradiction, and version-conflict questions, compiled rows may include one
`secondary_quote` per claim card plus a `coverage_summary` with query terms covered and missing.
The v3 compiled prompt sends `ANSWER_PLAN`, `QUESTION_SLOTS`, `REQUIRED_UNITS`,
`ANSWER_BLUEPRINT`, `CLAIM_CARDS`, `CITATION_BINDINGS`, and `FORBIDDEN_OUTPUTS` instead of a
plain claim dump.

Rows rendered with `compiled_prompt_style=reasoning` additionally persist a
`reasoning_packet`: proposition facts constrained to the chunks already
retrieved by RAG, generic reasoning roles and cardinalities, typed relations,
missing-support gaps, a per-candidate selection log, and short citation aliases.
Navigation-only relations can be used by the offline selector but are not
presented to the model as reasoning edges. The packet is embedded into an exact
upstream-valid `TaskProjectionBundle`; it is not a reduced public contract.

Graph-compiled rows also include `graph_task_packet`: selected claim cards, path cards,
conflict cards, mandatory citations, selected node/edge counts, and the explicit instruction
not to infer beyond the packet. The offline graph remains richer than what the LLM sees.

`trace.html` stores a human-auditable single-query path: stored evidence, canonical bundles, the final prompt sent to the model for each mode, model output, citations, and row metrics.

`benchmark_traces/` stores one navigable HTML/JSON trace per benchmark question. These traces explain the rows behind the aggregate metrics.

`ui/index.html` is the interactive Trace Explorer. It loads the generated report data embedded
by `gspgemma ui` or by the benchmark command and provides mode tabs, prompt/answer panels,
compiled plan/finalization panels, metrics, evidence inspection, and corpus chunk search.

`REPORT_QUESTION_DEPTH_AUDIT.md` classifies benchmark questions as `short_answer`,
`multi_part`, or `development` using query length, expected claim count, and expected answer
surface. It exists to disclose whether a run mainly tests compact factual precision or also
tests long-form planning and synthesis.

When both `reports/` and `reports-es/` exist, `gspgemma ui --reports reports --build-only`
embeds both variants. The selector changes the benchmark rows, stored corpus chunks,
retrieved evidence, model prompts, model answers, and metric aggregates.

`metrics_by_category` groups benchmark metrics by question category when the dataset includes a `category` field. The v2 portfolio dataset uses categories such as `direct`, `multi_hop`, `contradiction`, `insufficient_evidence`, `negative_constraint`, and `version_conflict`.

The Spanish v2 dataset keeps the same category taxonomy in `examples/qa_gold_v2_es.json`
so English and Spanish runs remain comparable.

`benchmark-matrix` writes the same metric family under `reports/matrix/` for multiple
model/thinking experiments. Gemma 4 thinking runs keep the reasoning trace separate from
the final answer and never use thinking as the primary compilation authority.
