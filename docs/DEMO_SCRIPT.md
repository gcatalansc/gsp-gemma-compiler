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
uv run python -m gspgemma trace --query "How does a reviewer connect stored chunks, retrieved evidence, and final model prompts?" --corpus-dir examples/eval_corpus_v2 --store sqlite --provider ollama --model gemma2:2b
uv run python -m gspgemma benchmark --dataset examples/qa_gold_v2.json --corpus-dir examples/eval_corpus_v2 --store sqlite --provider ollama --model gemma2:2b
uv run python -m gspgemma benchmark-matrix --dataset examples/qa_gold_v2.json --corpus-dir examples/eval_corpus_v2 --store sqlite --provider ollama --models gemma2:2b,gemma3:4b,gemma4:e2b,gemma4:e4b --thinking-modes off,on --skip-missing-models
uv run python -m gspgemma ui --reports reports --port 7860
```

Optional Spanish run:

```powershell
uv run python -m gspgemma --reports-dir reports-es validate-contracts
uv run python -m gspgemma --reports-dir reports-es fixture-replay
uv run python -m gspgemma --reports-dir reports-es ingest examples/eval_corpus_v2_es --store sqlite
uv run python -m gspgemma --reports-dir reports-es graph-build examples/eval_corpus_v2_es --store sqlite
uv run python -m gspgemma --reports-dir reports-es inspect-corpus --corpus-dir examples/eval_corpus_v2_es --store sqlite
uv run python -m gspgemma --reports-dir reports-es trace --query "¿Cómo conecta un revisor los chunks almacenados, la evidencia recuperada y los prompts finales del modelo?" --corpus-dir examples/eval_corpus_v2_es --store sqlite --provider ollama --model gemma2:2b
uv run python -m gspgemma --reports-dir reports-es benchmark --dataset examples/qa_gold_v2_es.json --corpus-dir examples/eval_corpus_v2_es --store sqlite --provider ollama --model gemma2:2b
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
- `reports-es/`: Spanish reports with the same DB, trace, prompts, answers, and benchmark structure.
- `examples/eval_corpus_v2`: larger portfolio corpus used for the main demo.
- `examples/qa_gold_v2.json`: 24 categorized benchmark questions.
- `examples/eval_corpus_v2_es`: Spanish corpus used by the UI language selector.
- `examples/qa_gold_v2_es.json`: 24 Spanish categorized benchmark questions.

## Talking Points

- The compiler is deterministic; the LLM is not the canonization authority.
- All intermediate GSP artifacts validate against upstream schemas.
- SQLite FTS5 provides a local reproducible RAG store.
- `mock` keeps CI deterministic, while `ollama` proves the pipeline against a real local model.
- The benchmark tests whether compiled and graph-compiled packets improve citation validity, unsupported claim rate, path coverage, and context compression.
- The efficiency metrics test the original GSP thesis: more supported claims per input token, less prompt workload, more direct answers, and better small-model efficiency.
- The complexity metrics test whether answer quality and certainty survive as questions move from easy to medium and hard.
- `benchmark-matrix` compares model/thinking experiments under `reports/matrix/`; install Gemma 4 with `ollama pull gemma4:e2b` and `ollama pull gemma4:e4b` when hardware allows.
- Semantic compilation does not use hidden LLM prompts; deterministic extraction and validation produce bundles before the final model call.
- Compiled mode now sends claim cards: compact claim text plus supporting quote, evidence ID, source ID, and support hash.
- Multi-hop compiled mode selects claim cards by query coverage and can attach one secondary quote when another evidence item helps connect the answer.
- Graph-compiled mode keeps the rich graph offline and sends only a small Graph Task Packet with claims, paths, conflicts, and citations.
- `claim_support_rate` is stricter than citation ID validity: the citation must support the generated claim, not merely exist.
- Trace Explorer has an `English` / `Español` selector. In Spanish mode, inspect `Consulta`, `BD / Datos Almacenados`, and `Prompt Enviado Al Modelo`.
- The deterministic compiler recognizes Spanish modal requirements such as `debe`, `deben`, `no debe`, and `tiene que`.

## Honest Limits

- The corpus is intentionally small for a portable portfolio demo.
- The evaluator is deterministic and conservative; it is not an LLM-as-judge.
- LM Studio support is deferred because Ollama is enough to prove the local model workflow.
