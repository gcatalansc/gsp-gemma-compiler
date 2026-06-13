# Skill: GSP-Gemma Compiler Workflow

## Purpose

Use this skill when implementing or operating the `gsp-gemma-compiler` repository with Codex, Qwen Coder, Cursor or another coding agent.

The skill enforces the workflow. It does not replace the GSP compiler.

## Active read order

Before implementing, read:

1. root `AGENTS.md`
2. root `CODEX_HANDOFF.md`
3. `docs/10_OPERATIONAL_PRECEDENCE.md`
4. `docs/00_GSP_NON_DEGRADATION_CONTRACT.md`
5. this skill
6. `harnesses/HARNESS_CONTRACT.md`

Do not use `upstream_gsp_exact/AGENTS.md` or `upstream_gsp_exact/CODEX_HANDOFF.md` as the active scope plan. They are exact upstream reference files only.

## Core rule

Never manually synthesize canonical GSP bundles from assistant judgement. Always create them by running the repository commands and validating their outputs.

## Required workflow

1. Inspect the current phase document.
2. Implement only the requested phase.
3. Run the relevant CLI command.
4. Validate generated artifacts.
5. Run tests.
6. Update reports.
7. Do not advance to the next phase while gates fail.

## Phase gates

### Contracts

```bash
python -m gspgemma validate-contracts
python -m gspgemma fixture-replay
pytest tests/test_contracts.py -q
```

### Retrieval

```bash
python -m gspgemma ingest examples/corpus
python -m gspgemma retrieve --query "What requirements are mandatory?"
pytest tests/test_retrieval.py -q
```

### Compilation

```bash
python -m gspgemma compile --query "What requirements are mandatory?"
pytest tests/test_compiler.py -q
```

### Benchmark

```bash
python -m gspgemma benchmark --dataset examples/qa_gold.json --provider mock
pytest tests/test_evaluation.py -q
```

## Prohibited actions

- Do not implement the full Plataforma.
- Do not implement MT5.
- Do not implement connectors.
- Do not add UI before CLI/harness closure.
- Do not use an unconstrained LLM as primary canonical compiler.
- Do not ignore failed validation reports.
- Do not write generated reports by hand.

## Expected behavior on failure

If a command fails, fix the implementation or the fixture. Do not alter the spec to hide the failure unless the spec is internally inconsistent and the deviation is documented in `docs/DEVIATIONS.md`.


## current package non-degradation rules

When operating this repository:

1. Never summarize or rewrite upstream GSP contracts manually.
2. Always read from `upstream_gsp_exact/core/gsp` for schemas, ontology, fixtures and specs.
3. Never create simplified replacement schemas for public artifacts.
4. Any generated `EvidenceBundle`, `CandidateBundle`, `CompilationBundle`, `ValidationReport`, `UncertaintyMap` or `TaskProjectionBundle` must validate against upstream schemas.
5. Do not remove fields because a capability is not implemented. Use valid explicit unknown/deferred/partial/unresolved markers.
6. Do not let the final LLM or any coding assistant act as canonical compiler.
7. Before benchmark/report generation, run contract validation and fixture replay.
