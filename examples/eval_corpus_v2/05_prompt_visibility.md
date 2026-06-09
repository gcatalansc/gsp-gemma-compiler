# Prompt Visibility

The final prompt sent to the model must be visible in `reports/model_runs.jsonl`.

The final prompt for a single traced query must be visible in `reports/trace.json`.

The Trace Explorer must show the selected query, stored data summary, and prompt sent to the model.

Compiler stages do not use hidden LLM prompts because ingestion, retrieval, candidate extraction, compilation, validation, and projection are deterministic code paths.

Only the final answer provider receives a prompt.

The prompt panel must allow comparing raw, rag, and compiled modes for the same query.
