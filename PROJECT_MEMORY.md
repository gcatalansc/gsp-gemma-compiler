# Project Memory - Current Canonical State

Updated: 2026-07-14

Historical execution notes through 2026-07-09 are preserved in
`docs/history/PROJECT_MEMORY_HISTORY_THROUGH_2026-07-09.md`. They are not current
release claims.

## Current Objective

Demonstrate a precise, recruiter-defensible advantage for GSP over plain RAG.
The supported use case is not universal QA: it is safety-oriented routing over
noisy, obsolete, contradictory, citation-sensitive evidence.

## Canonical Implementation State

- Exact upstream GSP schemas and fixtures remain external and hash-verified.
- Human A/B evaluation is now actually blind:
  - public pack has no mode labels;
  - answer key is under `private/`;
  - the web server exposes only `review-public/`.
- CI has an external upstream bootstrap locked by the SHA256 of
  `HASH_MANIFEST.csv`; publication still requires configuring the immutable ZIP URL.
- Benchmark rows now persist provider prompt/output/total token counts and
  retrieval, compilation, projection, generation, finalization, evaluation, and
  total pipeline latency.
- `legacy` remains the default compiled prompt because it preserves measured
  quality. `compact-v2` is an experimental ablation.
- Selector logs now distinguish decision-time state/score from post-hoc diagnostics.
- Generic obligations are defined in YAML; the stable GSP profile remains default
  until the generic profile passes non-degradation gates.
- `auto` routing applies a deterministic sufficiency gate and selects compiled only
  for explicit noisy-evidence audit, conflict/version resolution, or citation-bound
  multi-stage planning.
- Graph-compiled remains paused and outside the headline claim.

## Canonical Real Benchmark

Report root: `reports-release-run-v1`

Configuration:

- dataset: `examples/qa_robust_noisy_natural.json` (20 natural questions);
- corpus: `examples/robust_corpus_noisy`;
- provider/model: Ollama `gemma4:e2b`;
- thinking: off;
- top-k: 8;
- modes: RAG and compiled;
- prompt: legacy;
- comparable protocol, no runtime gold.

| Metric | RAG | forced compiled | router auto |
| --- | ---: | ---: | ---: |
| quality | 0.729405 | 0.716348 | 0.751565 |
| content quality | 0.677931 | 0.598626 | 0.651447 |
| claim support | 0.825000 | 0.934975 | 0.937500 |
| unsupported | 0.175000 | 0.065025 | 0.062500 |
| provider total tokens | 668.75 | 1573.80 | 982.85 |
| total pipeline ms | 5696.99 | 6863.33 | 5884.51 |
| quality / 1k total tokens | 1.106964 | 0.566247 | 0.966467 |

Interpretation:

- forced compiled is not a quality or token-efficiency win;
- compiled materially improves citation support and reduces unsupported claims;
- deterministic routing preserves that safety advantage and improves aggregate
  quality over RAG, with 47% more tokens and 3.3% more latency;
- content-only quality still favors RAG, so the claim is safety/control, not richer prose.

## Prompt Compaction Ablation

Three-question Gemma 4 E2B smoke, thinking off:

| Prompt | quality | support | unsupported | total tokens | q/1k total |
| --- | ---: | ---: | ---: | ---: | ---: |
| legacy | 0.769498 | 0.962963 | 0.037037 | 2175.00 | 0.358261 |
| compact-v2 | 0.699822 | 0.958333 | 0.041667 | 970.33 | 0.726352 |

Compact-v2 cuts total tokens by 55% while preserving support, but is not promoted
because automatic quality is lower. Human blind review must decide whether the
content loss is real or partly a bullet-format evaluator effect.

## Verification

- focused core tests: 82 passed on 2026-07-14;
- full suite: `150 passed in 561.86s` on 2026-07-14;
- final `ruff check .`: pass;
- canonical contract/hash/fixture gates: pass before the real benchmark.
- frozen release: `reports-release/gsp-gemma-v1`;
- source commit: recorded exactly in `release_manifest.json`;
- release contents: 40 auditable rows, 42 hashed inputs, and 11 hashed
  result/report files;
- release manifest contains project-relative paths, excludes runtime bytecode,
  and records a clean source tree outside the release directory.

## Remaining Work - Finite

1. Configure the immutable upstream ZIP URL in GitHub (local ZIP bootstrap passed).
2. Run the 20-pair blind human review; requires the user or external reviewers.
3. Run the expected-claims second review; requires a second human reviewer.

No additional graph, corpus, or model expansion is part of this release.
