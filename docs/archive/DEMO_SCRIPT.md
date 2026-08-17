> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# Recruiter Demo Script

## Pitch

This project demonstrates a local LLM evaluation pipeline for small Gemma-class models. It compares raw context, plain RAG, compiled semantic packets, and graph-compiled packets that preserve provenance, paths, and contradictions.

## What To Run

```powershell
uv run python -m gspgemma validate-contracts
uv run python -m gspgemma fixture-replay
uv run python -m gspgemma ingest examples/eval_corpus_v2 --store sqlite
uv run python -m gspgemma graph-build examples/eval_corpus_v2 --store sqlite
uv run python -m gspgemma inspect-corpus --corpus-dir examples/eval_corpus_v2 --store sqlite
uv run python -m gspgemma trace --query "How does a reviewer connect stored chunks, retrieved evidence, and final model prompts?" --corpus-dir examples/eval_corpus_v2 --store sqlite --provider ollama --model gemma4:e2b --think auto
uv run python -m gspgemma benchmark --dataset examples/qa_gold_v2.json --corpus-dir examples/eval_corpus_v2 --store sqlite --provider ollama --model gemma4:e2b --think auto
uv run python -m gspgemma benchmark-matrix --dataset examples/qa_gold_v2.json --corpus-dir examples/eval_corpus_v2 --store sqlite --provider ollama --models gemma4:e2b,gemma4:e4b --thinking-modes off,on
uv run python -m gspgemma ui --reports reports --port 7860
```

Development/planning run:

```powershell
uv run python -m gspgemma --reports-dir reports-development-e2b-v4 validate-contracts
uv run python -m gspgemma --reports-dir reports-development-e2b-v4 fixture-replay
uv run python -m gspgemma --reports-dir reports-development-e2b-v4 benchmark --dataset examples/qa_development.json --corpus-dir examples/eval_corpus_v2 --store sqlite --provider ollama --model gemma4:e2b --think auto --top-k 8
uv run python -m gspgemma --reports-dir reports-development-e4b-v4 validate-contracts
uv run python -m gspgemma --reports-dir reports-development-e4b-v4 fixture-replay
uv run python -m gspgemma --reports-dir reports-development-e4b-v4 benchmark --dataset examples/qa_development.json --corpus-dir examples/eval_corpus_v2 --store sqlite --provider ollama --model gemma4:e4b --think auto --top-k 8
uv run python -m gspgemma --reports-dir reports-development-e2b-v4 ui --reports reports-development-e2b-v4 --build-only
```

Robustness run:

```powershell
uv run python -m gspgemma --reports-dir reports-robustness-audit robustness-audit --dataset examples/qa_development.json --corpus-dir examples/eval_corpus_v2
uv run python -m gspgemma --reports-dir reports-robustness-topk robustness-topk --dataset examples/qa_development.json --corpus-dir examples/eval_corpus_v2 --provider mock --models mock --top-k-values 3,5,8,12,20 --store sqlite
uv run python -m gspgemma --reports-dir reports-robustness-ablation robustness-ablation --dataset examples/qa_development.json --corpus-dir examples/eval_corpus_v2 --provider mock --model mock --store sqlite --top-k 8
uv run python -m gspgemma --reports-dir reports-robustness-stats-v4 robustness-stats --reports reports-development-e2b-v4,reports-development-e4b-v4
uv run python -m gspgemma --reports-dir reports-robustness-v4-audit robustness-v4-audit --dataset examples/qa_development.json --reports reports-development-e2b-v4,reports-development-e4b-v4 --baseline-reports reports-development-e2b-v3,reports-development-e4b-v3
uv run python -m gspgemma --reports-dir reports-human-eval-e2b-v4 human-eval-pack --source-report reports-development-e2b-v4 --sample-size 30
uv run python -m gspgemma --reports-dir reports-robustness-es spanish-lexicon-audit
```

Optional Spanish run:

```powershell
uv run python -m gspgemma --reports-dir reports-es validate-contracts
uv run python -m gspgemma --reports-dir reports-es fixture-replay
uv run python -m gspgemma --reports-dir reports-es ingest examples/eval_corpus_v2_es --store sqlite
uv run python -m gspgemma --reports-dir reports-es graph-build examples/eval_corpus_v2_es --store sqlite
uv run python -m gspgemma --reports-dir reports-es inspect-corpus --corpus-dir examples/eval_corpus_v2_es --store sqlite
uv run python -m gspgemma --reports-dir reports-es trace --query "¿Cómo conecta un revisor los chunks almacenados, la evidencia recuperada y los prompts finales del modelo?" --corpus-dir examples/eval_corpus_v2_es --store sqlite --provider ollama --model gemma4:e2b --think auto
uv run python -m gspgemma --reports-dir reports-es benchmark --dataset examples/qa_gold_v2_es.json --corpus-dir examples/eval_corpus_v2_es --store sqlite --provider ollama --model gemma4:e2b --think auto
uv run python -m gspgemma ui --reports reports --build-only
```

## What To Show

- `reports/benchmark.md`: concise comparison.
- `reports/comparison.csv`: row-level metrics.
- `reports/metrics.json`: complete benchmark payload.
- `reports/model_runs.jsonl`: prompts, answers, citations, latency, and raw provider responses.
- `reports/compilation_bundle.json`: upstream-valid compiled semantic frames.
- `reports/graph_index.json`: offline graph nodes and edges with provenance.
- `reports/graph_retrieval.json`: compact subgraph selected for one query.
- `reports/corpus_inspection.html`: documents and chunks stored in the local SQLite RAG DB.
- `reports/trace.html`: one query shown end to end across raw, RAG, compiled, and graph-compiled modes.
- `reports/index.html`: navigable benchmark report index with per-question traces.
- `reports/ui/index.html`: interactive Trace Explorer dashboard.
- `reports/REPORT_DEVELOPMENT_SIGNAL_AUDIT.md`: development/planning signal, compiled vs RAG wins, and anti-gold-leakage status.
- `reports/REPORT_DEVELOPMENT_SIGNAL_DEEP_AUDIT.md`: E2B/E4B consistency and critical RAG win/tie rows.
- `reports/REPORT_EXPECTED_SUPPORT_GAP_ANALYSIS.md`: expected-support gap diagnosis.
- `reports-development-e2b-v4/ui/index.html`: Trace Explorer for the Gemma 4 E2B development/planning benchmark.
- `reports-development-e4b-v4/ui/index.html`: Trace Explorer for the Gemma 4 E4B development/planning benchmark.
- `reports-robustness-audit/REPORT_DATASET_ROBUSTNESS_AUDIT.md`: 66-row development dataset audit. The requested 60 rows conflict with the exact per-type distribution, which sums to 66.
- `reports-robustness-topk/REPORT_TOPK_SENSITIVITY.md`: retrieval sensitivity by top-k.
- `reports-robustness-ablation/REPORT_COMPILED_ABLATION.md`: diagnostic component ablations for compiled, including the specific `answer_blueprint` alignment check.
- `reports-robustness-stats-v4/REPORT_STATISTICAL_ROBUSTNESS.md`: 1000-iteration paired bootstrap over `compiled - rag`, 95% CI, `ci_low > 0` gate, and leave-one-out influence.
- `reports-human-eval-e2b-v4/REPORT_HUMAN_BLIND_EVAL.md`: blinded A/B evaluation package sampled by `development_type`, not by model outcome.
- `reports-robustness-es/REPORT_SPANISH_VERSION_LEXICON_AUDIT.md`: Spanish version/conflict extractor prerequisite.
- `reports-es/`: Spanish reports with the same DB, trace, prompts, answers, and benchmark structure.
- `examples/eval_corpus_v2`: larger portfolio corpus used for the main demo.
- `examples/qa_gold_v2.json`: 24 categorized benchmark questions.
- `examples/qa_development.json`: 66 hard development/planning questions.
- `examples/qa_development_es.json`: 20 Spanish development/planning questions.
- `examples/robust_corpus_technical`, `examples/robust_corpus_policy`, and `examples/robust_corpus_noisy`: small external robustness corpora.
- `examples/eval_corpus_v2_es`: Spanish corpus used by the UI language selector.
- `examples/qa_gold_v2_es.json`: 24 Spanish categorized benchmark questions.

## Talking Points

- The compiler is deterministic; the LLM is not the canonization authority.
- All intermediate GSP artifacts validate against upstream schemas.
- SQLite FTS5 provides a local reproducible RAG store.
- `mock` keeps CI deterministic, while `ollama` proves the pipeline against a real local model.
- The benchmark tests whether compiled and graph-compiled packets improve citation validity, unsupported claim rate, path coverage, and context compression.
- Keep the narratives separate: factual QA is the precision track, while development/planning QA tests whether compiled answer units help a small model produce structured, cited plans.
- The strongest development signal is model-size consistency: compiled keeps E2B and E4B close because the deterministic planner does much of the answer-organization work.
- `answer_unit_coverage_rate` is shown as `N/A` for RAG in human-facing reports because RAG does not emit executable answer units.
- The efficiency metrics test the original GSP thesis: more supported claims per input token, less prompt workload, more direct answers, and better small-model efficiency.
- The complexity metrics test whether answer quality and certainty survive as questions move from easy to medium and hard.
- `benchmark-matrix` compares model/thinking experiments under `reports/matrix/`; install Gemma 4 with `ollama pull gemma4:e2b` and `ollama pull gemma4:e4b` when hardware allows.
- Semantic compilation does not use hidden LLM prompts; deterministic extraction and validation produce bundles before the final model call.
- Compiled mode now sends claim cards: compact claim text plus supporting quote, evidence ID, source ID, and support hash.
- Multi-hop compiled mode selects claim cards by query coverage and can attach one secondary quote when another evidence item helps connect the answer.
- Graph-compiled mode keeps the rich graph offline and sends only a small Graph Task Packet with claims, paths, conflicts, and citations.
- Graph-compiled is not the current headline result; it remains useful for future graph-specific work, but the current defensible story is compiled vs RAG on development/planning questions.
- Robustness is not "more rows for more rows"; it tests dataset breadth, retrieval sensitivity, ablations, statistical uncertainty, external model portability, Spanish behavior, and human blind preference.
- `claim_support_rate` is stricter than citation ID validity: the citation must support the generated claim, not merely exist.
- Trace Explorer has an `English` / `Español` selector. In Spanish mode, inspect `Consulta`, `BD / Datos Almacenados`, and `Prompt Enviado Al Modelo`.
- The deterministic compiler recognizes Spanish modal requirements such as `debe`, `deben`, `no debe`, and `tiene que`, and Spanish version/conflict markers such as `vigente`, `heredado`, `obsoleto`, `reemplaza`, `prevalece`, `diferido`, and `no validado`.

## Honest Limits

- The corpus is intentionally small for a portable portfolio demo.
- The evaluator is deterministic and conservative; it is not an LLM-as-judge.
- LM Studio support is deferred because Ollama is enough to prove the local model workflow.
