# Progress Log

Persistent external memory for this project. Update this file whenever project state changes materially and before any context-compaction handoff.

## 2026-06-08

### Current Status

- Repository initialized at `gsp_gemma_portfolio_slice`.
- Current branch: `master`.
- Latest commit: `454aafc feat: bootstrap gsp gemma contract gates`.
- Working tree was clean before this log file was created.
- This file is now the persistent external memory for project progress and must be updated before context compaction or handoff.
- Phase 0/1 is implemented: Python package scaffold, CLI, upstream hash verification, schema validation, contract fixture replay, non-degradation guards, tests, sample examples, and generated reports.
- Retrieval, compilation, projection, answer, and benchmark commands are present as Phase 0/1 stubs and intentionally exit with code `2`.

### Verified Gates

- `uv run python -m gspgemma --help`: pass.
- `uv run python -m gspgemma verify-upstream-hashes`: pass.
- `uv run python -m gspgemma validate-contracts`: pass.
- `uv run python -m gspgemma fixture-replay`: pass.
- `uv run pytest -q`: pass, 11 tests.
- `uv run ruff check .`: pass.

### Generated Reports

- `reports/upstream_hashes.json`: pass, 283 checked, 0 failed.
- `reports/contracts_validation.json`: pass, 31 checked, 0 failed.
- `reports/fixture_replay.json`: pass, 140 checked, 0 failed.

### Important Constraints

- Treat `upstream_gsp_exact/core/gsp/**` as canonical and read-only.
- Do not create reduced public schemas or shadow upstream schemas.
- Do not implement retrieval before Phase 0/1 gates remain green.
- Benchmark remains invalid unless contract validation and fixture replay pass.
- Any future compiler output must validate against upstream schemas and fail if frames lack provenance or contradictions are not surfaced.

### Next Work

- Phase 6: README/portfolio polish and final MVP hardening.
- Document the current executable flow end-to-end: contracts, fixtures, ingest, retrieve, compile, project, answer, and benchmark.
- Keep future MCP/skills material as workflow documentation only; do not let it substitute compiler-produced bundles.

### Phase 2 Update

- Markdown/TXT ingestion is implemented through `gspgemma.ingest.pipeline`.
- Deterministic lexical retrieval is implemented through `gspgemma.retrieval.pipeline`.
- `python -m gspgemma ingest examples/corpus` now writes `reports/corpus_index.json`.
- `python -m gspgemma retrieve --query "What must pass before benchmark execution?"` now writes an upstream-valid `reports/evidence_bundle.json`.
- Remaining Phase 0/1 stubs: `compile`, `project`, `answer`, and `benchmark`.
- Verification after Phase 2: upstream hashes pass, contract validation passes, fixture replay passes, ingest/retrieve pass, `pytest -q` passes with 14 tests, and `ruff check .` passes.

### Phase 3 Update

- Deterministic candidate extraction and canonical compilation are implemented through `gspgemma.compiler.pipeline`.
- `python -m gspgemma compile --query "What must pass before benchmark execution?"` now writes:
  - `reports/candidate_bundle.json`
  - `reports/compilation_bundle.json`
  - `reports/validation_report.json`
  - `reports/uncertainty_map.json`
- The compiler uses deterministic modal-pattern extraction for `must` / `must not`, local-only canonical entities, typed `requirement` frames, structured provenance, validation state, and a basic contradiction scan for opposite polarity requirements with the same normalized key.
- Remaining stubs: `project`, `answer`, and `benchmark`.
- Verification after Phase 3: upstream hashes pass, contract validation passes, fixture replay passes, ingest/retrieve/compile pass, `pytest -q` passes with 17 tests, and `ruff check .` passes.

### Phase 4 Update

- Task projection is implemented through `gspgemma.projection.pipeline`.
- Mock answer provider is implemented through `gspgemma.models.mock`.
- `python -m gspgemma project --query "What must pass before benchmark execution?"` now writes upstream-valid `reports/task_projection_bundle.json`.
- `python -m gspgemma answer --mode raw|rag|compiled --provider mock --query "What must pass before benchmark execution?"` now writes:
  - `reports/answers_raw.json`
  - `reports/answers_rag.json`
  - `reports/answers_compiled.json`
- The compiled answer mode uses the `TaskProjectionBundle` mandatory citations; raw/rag use the evidence bundle.
- Remaining stub: `benchmark`.
- Verification after Phase 4: upstream hashes pass, contract validation passes, fixture replay passes, ingest/retrieve/compile/project/answer pass, `pytest -q` passes with 20 tests, and `ruff check .` passes.

### Phase 5 Update

- Benchmark execution is implemented through `gspgemma.evaluation.benchmark`.
- `python -m gspgemma benchmark --dataset examples/qa_gold.json --provider mock` now compares `raw`, `rag`, and `compiled` modes using the mock provider.
- The benchmark validates all intermediate GSP bundles against upstream schemas before scoring:
  - `EvidenceBundle`
  - `CandidateBundle`
  - `CompilationBundle`
  - `ValidationReport`
  - `UncertaintyMap`
  - `TaskProjectionBundle`
- Benchmark reports are generated under `reports/`:
  - `reports/metrics.json`
  - `reports/comparison.csv`
  - `reports/benchmark.md`
- The mock provider now keeps `raw` free of structured citations while `rag` and `compiled` preserve evidence citations, so the traceability metric distinguishes the modes.
- Current fixture note: `context_compression_ratio` is equal across modes because the sample corpus is intentionally tiny; this is an example-data limitation, not a compiler shortcut.
- Verification after Phase 5: upstream hashes pass, contract validation passes, fixture replay passes, benchmark pass, `pytest -q` passes with 21 tests, and `ruff check .` passes.
