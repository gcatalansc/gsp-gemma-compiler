# Implementation Progress

## 2026-06-12

- Corrected repository layout after mistakenly moving only `upstream_gsp_exact`, then overcorrecting by removing operational workflow copies from the implementation repo.
- Specification/original package restored to:
  - `G-GSP/gsp_gemma_portfolio_slice_fix_04/gsp_gemma_portfolio_slice`
- Executable implementation remains at:
  - `G-GSP/gsp-gemma-compiler`
- The implementation repo now keeps its own operational copies of:
  - `docs`
  - `harnesses`
  - `mcp`
  - `prompts`
  - `skills`
  - `AGENTS.md`
  - `CODEX_HANDOFF.md`
  - `FILELIST.txt`
  - `MANIFEST.md`
- The implementation repo still excludes `upstream_gsp_exact`; the canonical upstream package remains external.
- Added `tests/test_project_layout.py` to fail if `upstream_gsp_exact/` is vendored back into the implementation repo while requiring operational workflow copies to exist.
- `gspgemma.paths` still resolves canonical upstream from the external spec package and supports `GSPGEMMA_UPSTREAM_ROOT`.
- Verification:
  - `GSPGEMMA_REPORTS_DIR=reports-ci uv run pytest -q`: pass, 66 tests.
  - `uv run ruff check .`: pass.
