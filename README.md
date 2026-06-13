# GSP-Gemma Compiler

Executable implementation repo for the GSP-Gemma portfolio slice.

This repo contains implementation code, tests, examples, generated reports and local tooling. The original GSP specification package is intentionally kept outside this repo at:

```text
../gsp_gemma_portfolio_slice_fix_04/gsp_gemma_portfolio_slice/
```

The canonical upstream contracts are read from:

```text
../gsp_gemma_portfolio_slice_fix_04/gsp_gemma_portfolio_slice/upstream_gsp_exact/
```

Override that location with:

```bash
GSPGEMMA_UPSTREAM_ROOT=/absolute/path/to/upstream_gsp_exact
```

## Quick Checks

```bash
uv sync
uv run python -m gspgemma verify-upstream-hashes
uv run python -m gspgemma validate-contracts --schema-root upstream_gsp_exact/core/gsp/schemas
uv run python -m gspgemma fixture-replay --fixtures upstream_gsp_exact/core/gsp/fixtures/contracts
uv run pytest -q
uv run ruff check .
```

## Demo

```bash
uv run python -m gspgemma ingest examples/eval_corpus_v2 --store sqlite
uv run python -m gspgemma graph-build examples/eval_corpus_v2 --store sqlite
uv run python -m gspgemma benchmark --dataset examples/qa_gold_v2.json --corpus-dir examples/eval_corpus_v2 --store sqlite --provider mock
uv run python -m gspgemma ui --reports reports --build-only
```

