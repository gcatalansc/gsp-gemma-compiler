# GSP-Gemma Harness Contract

## Purpose

The harness proves that the implementation is not a prompt wrapper. It validates artifacts, fixtures, determinism and benchmark comparability.

## Required harness targets

```bash
python -m gspgemma validate-contracts
python -m gspgemma fixture-replay
python -m gspgemma ingest examples/corpus
python -m gspgemma retrieve --query "What requirements are mandatory?"
python -m gspgemma compile --query "What requirements are mandatory?"
python -m gspgemma answer --mode compiled --provider mock --query "What requirements are mandatory?"
python -m gspgemma benchmark --dataset examples/qa_gold.json --provider mock
pytest -q
ruff check .
```

## Required reports

```text
reports/contracts_validation.json
reports/fixture_replay.json
reports/corpus_index.json
reports/evidence_bundle.json
reports/candidate_bundle.json
reports/compilation_bundle.json
reports/validation_report.json
reports/uncertainty_map.json
reports/task_projection_bundle.json
reports/answers_raw.json
reports/answers_rag.json
reports/answers_compiled.json
reports/metrics.json
reports/comparison.csv
reports/benchmark.md
```

## Pass/fail rules

A build fails if:

1. Any required schema fails validation.
2. A valid fixture is rejected.
3. An invalid fixture is accepted.
4. The same compile input produces different canonical frames.
5. A compiled frame lacks provenance.
6. A contradiction fixture does not surface a contradiction.
7. Benchmark cannot run with mock provider.
8. `compiled` mode is not directly comparable to `raw` and `rag` modes.

## Non-goals

The harness does not measure the full Plataforma. It measures only the GSP-Gemma portfolio slice.


## current package non-degradation requirements

The harness must treat `upstream_gsp_exact/core/gsp` as read-only canonical input.

Mandatory checks:

1. Hash check against `upstream_gsp_exact/HASH_MANIFEST.csv`.
2. Schema registry check.
3. JSON Schema validation for all emitted bundles.
4. Fixture replay for every upstream valid/invalid contract fixture relevant to:
   - RetrievalRequest
   - EvidenceBundle
   - SemanticCompilationRequest
   - CandidateBundle
   - CompilationBundle
   - ValidationReport
   - UncertaintyMap
   - TaskProjectionRequest
   - TaskProjectionBundle
5. Degradation scan: fail if local public schemas shadow upstream schemas with fewer fields.
6. Report gating: benchmark cannot run unless contract validation passes.

Exit codes:

- `0`: all non-degradation checks pass.
- `1`: schema/fixture/hash degradation detected.
- `2`: benchmark attempted without validated bundles.
