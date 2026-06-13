# AGENTS.md — GSP-Gemma Compiler Slice

## Purpose

This file is the **active operational instruction** for Codex/Qwen/Cursor or any coding agent working on this repository.

This repository is a modular implementation slice of GSP for the `GSP-Gemma Compiler` portfolio project. It is not the full Plataforma implementation.

## Critical distinction: semantic authority vs operational authority

### Semantic/canonical authority

The implementation repo keeps operational copies of workflow files (`AGENTS.md`, `CODEX_HANDOFF.md`, `docs/`, `skills/`, `harnesses/`, `mcp/`, and `prompts/`). The original specification package remains conserved separately.

The canonical GSP contracts, schemas, fixtures, ontology, OpenAPI surfaces and module specs are preserved byte-for-byte in the external specification package under:

```text
upstream_gsp_exact/core/gsp/
```

By default this repo resolves that package at `../gsp_gemma_portfolio_slice_fix_04/gsp_gemma_portfolio_slice/upstream_gsp_exact`. Set `GSPGEMMA_UPSTREAM_ROOT` to point at another exact upstream package. Any generated GSP artifact must validate against the exact upstream schemas in that tree.

### Operational authority for this slice

For implementation work in this repository, read and obey these files first:

```text
AGENTS.md
CODEX_HANDOFF.md
README.md
docs/10_OPERATIONAL_PRECEDENCE.md
docs/00_GSP_NON_DEGRADATION_CONTRACT.md
skills/gsp-gemma/SKILL.md
harnesses/HARNESS_CONTRACT.md
prompts/01_CODEX_MASTER_PROMPT.md
```

The files below are preserved only as upstream historical/canonical reference and are **not** the active operational plan for this slice:

```text
upstream_gsp_exact/AGENTS.md
upstream_gsp_exact/CODEX_HANDOFF.md
```

Do not use those upstream-root files to expand this slice into the full Plataforma, agent vertical, MT5 vertical, connectors, memory subsystem, UI, auth or distributed runtime.

## Required implementation order

1. Verify upstream hashes.
2. Validate upstream schemas and fixture replay.
3. Implement CLI skeleton.
4. Implement contract validation harness.
5. Implement ingestion/retrieval only as needed to emit upstream-valid `EvidenceBundle`.
6. Implement semantic compilation only as needed to emit upstream-valid `CandidateBundle`, `CompilationBundle`, `ValidationReport` and `UncertaintyMap`.
7. Implement `TaskProjectionBundle` generation.
8. Implement Gemma/mock answer modes.
9. Run benchmark only after contract gates pass.

## Prohibited actions

- Do not vendor or modify files under `upstream_gsp_exact/` inside this implementation repo.
- Do not create reduced public schemas that shadow upstream schemas.
- Do not treat `upstream_gsp_exact/AGENTS.md` or `upstream_gsp_exact/CODEX_HANDOFF.md` as the active slice plan.
- Do not implement MT5, connectors, full agent vertical, UI, auth or distributed runtime in the portfolio MVP.
- Do not generate GSP bundles manually by assistant judgement.
- Do not use an unconstrained LLM as canonical compiler.
- Do not run benchmark if `validate-contracts` or `fixture-replay` fails.

## Required gates

```bash
python -m gspgemma verify-upstream-hashes
python -m gspgemma validate-contracts --schema-root upstream_gsp_exact/core/gsp/schemas
python -m gspgemma fixture-replay --fixtures upstream_gsp_exact/core/gsp/fixtures/contracts
pytest -q
```

Only after these pass may benchmark commands be considered valid.

## Write policy

Allowed implementation targets in the future code repo:

```text
src/gspgemma/**
tests/**
examples/**
reports/**
pyproject.toml
README.md
```

Read-only canonical targets:

```text
external upstream_gsp_exact/**
docs/references/**
```

Any change to upstream requires a new upstream package/version and a regenerated hash manifest. It must not be done as part of this slice.
