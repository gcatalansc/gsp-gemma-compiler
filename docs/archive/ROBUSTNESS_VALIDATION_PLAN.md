> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# Robustness Validation Plan

## Objective

Demonstrate rigorously that `compiled` adds value over plain RAG for development, planning, audit, and multi-unit reasoning tasks, without claiming universal superiority.

The public claim is intentionally narrow:

- factual QA: RAG can compete or win; `compiled` contributes traceability, citations, and efficiency;
- development/planning: `compiled` converts retrieved evidence into an executable answer plan with required units, citations, restrictions, and verification.

This plan follows the same spirit as HELM's multi-metric transparency, RAGAS-style separation of retrieval/generation/faithfulness, long-context sensitivity findings from "Lost in the Middle", and published concerns about non-determinism even at temperature 0.

References:

- HELM: https://arxiv.org/abs/2211.09110
- RAGAS: https://arxiv.org/abs/2309.15217
- Lost in the Middle: https://arxiv.org/abs/2307.03172
- Non-determinism at deterministic settings: https://arxiv.org/html/2408.04667v5
- Gemma 4 model card: https://ai.google.dev/gemma/docs/core/model_card_4
- Qwen3 Ollama: https://ollama.com/library/qwen3%3A4b
- Llama 3.2 3B Ollama: https://ollama.com/library/llama3.2%3A3b
- Phi-4 Mini Ollama: https://ollama.com/library/phi4-mini

## Execution Order

The robustness work is not parallel. The execution order is contractual:

1. Closure and hygiene:
   - audit `dev-q15` and `dev-q16`;
   - clean `PROJECT_MEMORY.md`;
   - freeze the public two-track narrative;
   - keep `graph-compiled` outside the headline claim.

2. Dataset and corpus expansion:
   - stabilize the 66-row development dataset;
   - validate coverage, difficulty, source references, and near-duplicate risk;
   - keep external corpora small and inspectable.

3. Experiments:
   - top-k sensitivity;
   - compiled ablations;
   - statistical robustness;
   - cross-model generalization;
   - Spanish robustness after Spanish lexicon audit passes.

4. Human evaluation and demo:
   - create a stratified blind A/B package;
   - update Trace Explorer and recruiter narrative only after the above reports exist.

## Implementation Plan

1. Hygiene before expansion:
   - audit `dev-q15` and `dev-q16`;
   - classify each as retrieval failure, planner failure, evaluator issue, valid paraphrase miss, or legitimate RAG win;
   - clean `PROJECT_MEMORY.md` so current state points only to v3/v4 development reports;
   - keep `graph-compiled` outside the headline claim.

2. Dataset robustness:
   - expand `examples/qa_development.json`;
   - requested total was 60, but the exact requested distribution sums to 66;
   - implementation follows the exact distribution because it is auditable;
   - every row must keep `development_type`, difficulty, 5+ post-hoc `expected_claims`, and relevant sources.
   - report expected-claim distribution for the first 20 rows versus the 46 added rows so v3/v4 expected-support comparisons are not misread.

3. Corpus robustness:
   - keep `examples/eval_corpus_v2` as the primary GSP corpus;
   - add `robust_corpus_technical`, `robust_corpus_policy`, and `robust_corpus_noisy`;
   - each corpus must be small enough to inspect in Trace Explorer.

4. Sensitivity and ablations:
   - run top-k sweep for 3, 5, 8, 12, and 20;
   - run compiled ablations for answer blueprint, answer units, citation bindings, finalizer, local context, and generic slots;
   - treat `no_answer_blueprint` as a special alignment test:
     - if automatic quality falls but blind human preference does not, mark the gain as evaluator alignment;
     - if both automatic quality and blind human preference fall, mark the blueprint as genuine planning value;
   - ablations are diagnostic and must not alter the primary `compiled` mode.

5. Statistical and cross-model robustness:
   - compute paired bootstrap confidence intervals for `compiled - rag`;
   - use 1000 bootstrap iterations;
   - use a 95% confidence interval;
   - accept a strong quality claim only when the lower bound is greater than 0;
   - compute leave-one-out influence per row and inspect high-influence rows before any public claim;
   - run Gemma 4 E2B/E4B as headline;
   - optional external model families: Qwen3 4B, Llama 3.2 3B, Phi-4 Mini;
   - missing external models are skipped, not treated as failures.
   - run `robustness-v4-audit` after E2B/E4B v4 to document delta compression, all RAG wins, model-size/instruction-following interpretation, and expected-support comparability.
   - use `robustness-cross-model` for external families when `graph-compiled` is paused; it compares only RAG vs compiled so portability is not blocked by the experimental graph route.

6. Human blind evaluation:
   - generate A/B pairs without mode labels;
   - sample 30 pairs with stratification by `development_type` where the 66-row dataset is available;
   - do not select rows based on whether `compiled` wins;
   - keep the answer key separate;
   - score completeness, support, utility, clarity, citation fidelity, over-structuring, and unsupported claims.

7. Spanish robustness prerequisite:
   - run `spanish-lexicon-audit` before Spanish development robustness;
   - required Spanish markers include version/current/legacy/obsolete/replaces/prevails/deferred/unvalidated/contradiction surfaces;
   - if the lexicon audit fails, the Spanish benchmark is blocked because the result would mix extractor failure with architecture failure.

## External Corpus Advantage Criteria

`compiled` counts as maintaining advantage on an external corpus only if all are true:

- quality delta `compiled - rag >= 0.05`;
- compiled unsupported claim rate `<= 0.08`;
- compiled claim support rate `>= 0.90`;
- quality per 1k input tokens remains above RAG.

The public portability claim requires meeting this criterion in at least 2 of 3 external/noisy corpora.

## Expected Claim Review

`expected_claims` remain post-hoc and must never enter runtime prompts, claim selection, TaskProjectionBundle, or model context. For portfolio-grade robustness, at least 10-15 rows should receive second-review validation of expected claims before publication. Until that happens, expected-support claims are useful but should be presented with that limitation.

## Commands

```powershell
uv run python -m gspgemma --reports-dir reports-robustness-audit robustness-audit --dataset examples/qa_development.json --corpus-dir examples/eval_corpus_v2

uv run python -m gspgemma --reports-dir reports-robustness-topk robustness-topk --dataset examples/qa_development.json --corpus-dir examples/eval_corpus_v2 --provider mock --models mock --top-k-values 3,5,8,12,20 --store sqlite

uv run python -m gspgemma --reports-dir reports-robustness-ablation robustness-ablation --dataset examples/qa_development.json --corpus-dir examples/eval_corpus_v2 --provider mock --model mock --store sqlite --top-k 8

uv run python -m gspgemma --reports-dir reports-robustness-stats-v4 robustness-stats --reports reports-development-e2b-v4,reports-development-e4b-v4

uv run python -m gspgemma --reports-dir reports-robustness-v4-audit robustness-v4-audit --dataset examples/qa_development.json --reports reports-development-e2b-v4,reports-development-e4b-v4 --baseline-reports reports-development-e2b-v3,reports-development-e4b-v3

uv run python -m gspgemma --reports-dir reports-robustness-cross-model-pairwise robustness-cross-model --dataset examples/qa_development.json --corpus-dir examples/eval_corpus_v2 --provider ollama --models qwen3:4b,llama3.2:3b,phi4-mini:latest --top-k 8 --timeout 300 --skip-missing-models

uv run python -m gspgemma --reports-dir reports-robustness-cross-model-smoke robustness-cross-model --dataset examples/qa_development.json --corpus-dir examples/eval_corpus_v2 --provider ollama --models qwen3:4b,phi4-mini:latest --top-k 8 --timeout 600 --max-questions 10 --skip-missing-models

uv run python -m gspgemma --reports-dir reports-cross-model-summary-v4 robustness-cross-model-summary --reports reports-cross-llama32-v4,reports-cross-qwen3-timeout-v4,reports-cross-phi4-mini-timeout-v4

uv run python -m gspgemma --reports-dir reports-human-eval-e2b-v4 human-eval-pack --source-report reports-development-e2b-v4 --sample-size 30

uv run python -m gspgemma --reports-dir reports-robustness-es spanish-lexicon-audit

uv run python -m gspgemma --reports-dir reports-robustness-es spanish-development-robustness --dataset examples/qa_development_es.json --corpus-dir examples/eval_corpus_v2_es --provider mock --store sqlite --top-k 8
```

Real local model commands:

```powershell
uv run python -m gspgemma --reports-dir reports-development-e2b-v4 benchmark --dataset examples/qa_development.json --corpus-dir examples/eval_corpus_v2 --store sqlite --provider ollama --model gemma4:e2b --think auto --timeout 180 --top-k 8

uv run python -m gspgemma --reports-dir reports-development-e4b-v4 benchmark --dataset examples/qa_development.json --corpus-dir examples/eval_corpus_v2 --store sqlite --provider ollama --model gemma4:e4b --think auto --timeout 180 --top-k 8

uv run python -m gspgemma --reports-dir reports-robustness-cross-model benchmark-matrix --dataset examples/qa_development.json --corpus-dir examples/eval_corpus_v2 --store sqlite --provider ollama --models gemma4:e2b,gemma4:e4b,qwen3:4b,llama3.2:3b,phi4-mini --thinking-modes off --skip-missing-models --timeout 180
```

## Acceptance Criteria

- `anti_gold_leakage` remains pass.
- `expected_claims` remain post-hoc and never enter comparable runtime prompts.
- `compiled` keeps `claim -> quote -> evidence_id -> source`.
- `graph-compiled` is not used in the headline claim.
- Statistical robustness uses 1000 bootstrap iterations, 95% confidence intervals, and `ci_low > 0` as the strong quality gate.
- Human blind evaluation is stratified by `development_type`, not selected by model outcome.
- Spanish development robustness runs only after Spanish version lexicon audit passes.
- `REPORT_DEVELOPMENT_V4_INTERPRETATION_AUDIT.md` documents expected-support comparability, quality-delta compression, all RAG wins over compiled, and the adjusted model-size/instruction-following narrative.
- `REPORT_CROSS_MODEL_PAIRWISE.md` documents external-family RAG vs compiled portability without including graph-compiled.
- `REPORT_DATASET_ROBUSTNESS_AUDIT.md`, `REPORT_TOPK_SENSITIVITY.md`, `REPORT_COMPILED_ABLATION.md`, `REPORT_STATISTICAL_ROBUSTNESS.md`, `REPORT_CROSS_MODEL_GENERALIZATION.md`, `REPORT_SPANISH_DEVELOPMENT_ROBUSTNESS.md`, and `REPORT_HUMAN_BLIND_EVAL.md` are generated.
- Trace Explorer shows a `Robustness` panel when these reports exist.
