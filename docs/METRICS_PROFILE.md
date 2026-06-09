# Benchmark Metrics Profile

This profile defines the deterministic metrics emitted by `python -m gspgemma benchmark`.

The benchmark compares three modes:

- `raw`: mock answer over unstructured context with no structured citations.
- `rag`: mock answer over retrieved evidence items with evidence citations.
- `compiled`: mock answer over `TaskProjectionBundle` mandatory citations after deterministic semantic compilation.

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

### input_token_count

Estimated input token count for the mode.

- `raw` and `rag`: tokens in retrieved evidence text.
- `compiled`: tokens in projected injected blocks.

The estimator is intentionally deterministic and local: whitespace token count with a lower bound of 1.

### citation_validity

Whether answer citations resolve to retrieved evidence IDs.

- `1.0`: all emitted citations exist in the `EvidenceBundle`.
- `0.0`: no citations were emitted or at least one citation does not resolve.

This makes `raw` directly comparable to `rag` and `compiled` without relying on an LLM judge.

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

### unsupported_claim_rate

Deterministic proxy for unsupported answer surface.

- `0.0`: all answer claims are supported by cited evidence or compiled claim cards.
- `1.0`: no answer claim is supported.

This is intentionally local and conservative. It is not an LLM judge.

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

### abstention_rate

Whether the answer explicitly abstained because compiled or retrieved evidence was insufficient.

- `1.0`: answer abstained.
- `0.0`: answer attempted a substantive response.

## Aggregation

`metrics.json` stores:

- `rows`: per-question, per-mode metric records.
- `metrics`: arithmetic mean per mode for each metric.
- `checked_count`: number of benchmark rows.
- `failed_count` and `failures`: report-compatible failure fields.

`comparison.csv` stores the same row-level numeric metrics for quick inspection.

`benchmark.md` stores a compact mode-level summary for portfolio review.

`model_runs.jsonl` stores prompts, answers, citations, parse status, latency, token counts when available, and raw provider response per row.

Compiled rows also include `unsupported_claims` and `claim_cards` in benchmark traces. A claim
card is the compact compiled unit sent to the model: claim text, evidence ID, supporting quote,
source ID, support hash, and support status.

`trace.html` stores a human-auditable single-query path: stored evidence, canonical bundles, the final prompt sent to the model for each mode, model output, citations, and row metrics.

`benchmark_traces/` stores one navigable HTML/JSON trace per benchmark question. These traces explain the rows behind the aggregate metrics.

`ui/index.html` is the interactive Trace Explorer. It loads the generated report data embedded by `gspgemma ui` or by the benchmark command and provides mode tabs, prompt/answer panels, metrics, evidence inspection, and corpus chunk search.

When both `reports/` and `reports-es/` exist, `gspgemma ui --reports reports --build-only`
embeds both variants. The selector changes the benchmark rows, stored corpus chunks,
retrieved evidence, model prompts, model answers, and metric aggregates.

`metrics_by_category` groups benchmark metrics by question category when the dataset includes a `category` field. The v2 portfolio dataset uses categories such as `direct`, `multi_hop`, `contradiction`, `insufficient_evidence`, `negative_constraint`, and `version_conflict`.

The Spanish v2 dataset keeps the same category taxonomy in `examples/qa_gold_v2_es.json`
so English and Spanish runs remain comparable.
