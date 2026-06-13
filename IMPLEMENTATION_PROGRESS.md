# Implementation Progress

## 2026-06-12

- Corrected repository layout after mistakenly moving only `upstream_gsp_exact`.
- Specification/original package restored to:
  - `G-GSP/gsp_gemma_portfolio_slice_fix_04/gsp_gemma_portfolio_slice`
- Executable implementation remains at:
  - `G-GSP/gsp-gemma-compiler`
- The implementation repo now excludes original spec package paths:
  - `docs`
  - `harnesses`
  - `mcp`
  - `prompts`
  - `skills`
  - `upstream_gsp_exact`
  - `AGENTS.md`
  - `CODEX_HANDOFF.md`
  - `FILELIST.txt`
  - `MANIFEST.md`
- Added `tests/test_project_layout.py` to fail if the spec package is mixed back into the implementation repo.
- `gspgemma.paths` still resolves canonical upstream from the external spec package and supports `GSPGEMMA_UPSTREAM_ROOT`.
- Verification:
  - `GSPGEMMA_REPORTS_DIR=reports-ci uv run pytest -q`: pass, 66 tests.
  - `uv run ruff check .`: pass.

