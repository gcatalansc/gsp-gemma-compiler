# Local Model Setup

This project uses Ollama as the primary local LLM runtime for the recruiter demo.

## Install Ollama On Windows

```powershell
winget install --id Ollama.Ollama -e
```

If `winget` is unavailable, install Ollama from the official Windows installer.

## Verify The Server

```powershell
ollama --version
curl.exe http://localhost:11434/api/tags
```

Ollama should serve its local API on:

```text
http://localhost:11434
```

## Pull Models

Use Gemma 2B as the default reliable profile:

```powershell
ollama pull gemma2:2b
```

Use Gemma 3 4B as the stronger local profile if memory and speed are acceptable:

```powershell
ollama pull gemma3:4b
```

The CLI accepts any installed Ollama model through `--model`.

## Smoke Test

```powershell
curl.exe http://localhost:11434/api/generate `
  -H "Content-Type: application/json" `
  -d "{\"model\":\"gemma2:2b\",\"prompt\":\"Return JSON: {\\\"answer\\\":\\\"ok\\\",\\\"citations\\\":[]}\",\"stream\":false}"
```

## Project Commands

```powershell
uv run python -m gspgemma validate-contracts
uv run python -m gspgemma fixture-replay
uv run python -m gspgemma ingest examples/eval_corpus_v2 --store sqlite
uv run python -m gspgemma benchmark --dataset examples/qa_gold_v2.json --corpus-dir examples/eval_corpus_v2 --store sqlite --provider ollama --model gemma2:2b
```

Spanish reports:

```powershell
uv run python -m gspgemma --reports-dir reports-es ingest examples/eval_corpus_v2_es --store sqlite
uv run python -m gspgemma --reports-dir reports-es benchmark --dataset examples/qa_gold_v2_es.json --corpus-dir examples/eval_corpus_v2_es --store sqlite --provider ollama --model gemma2:2b
uv run python -m gspgemma ui --reports reports --build-only
```

Open `http://127.0.0.1:7860/ui/index.html` and select `Español` to inspect the
Spanish query, DB chunks, prompt sent to Gemma, answers, and benchmark metrics.

Keep `--provider mock` for CI and machines without Ollama.
