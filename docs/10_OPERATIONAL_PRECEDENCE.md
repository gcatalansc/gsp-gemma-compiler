# Operational Precedence — current package

## Purpose

This document closes the residual P2 observation from the `current package` re-audit: the exact upstream root files `upstream_gsp_exact/AGENTS.md` and `upstream_gsp_exact/CODEX_HANDOFF.md` mention the broader Plataforma because they are preserved byte-for-byte from `canonical upstream platform package`.

They remain preserved for hash equivalence, but they are **not** the active operational instructions for this portfolio slice.

## Two-plane authority model

### Plane A — GSP semantic/canonical authority

The following upstream paths are canonical and read-only. They are resolved from the external `upstream_gsp_exact` package, not from a vendored copy inside `gsp-gemma-compiler/`:

```text
upstream_gsp_exact/core/gsp/schemas/
upstream_gsp_exact/core/gsp/spec/
upstream_gsp_exact/core/gsp/ontology/
upstream_gsp_exact/core/gsp/fixtures/
upstream_gsp_exact/core/gsp/openapi/
```

They define the contracts that must not degrade.

### Plane B — Slice operational authority

The following local files define how Codex/Qwen must implement this modular portfolio slice:

```text
AGENTS.md
CODEX_HANDOFF.md
README.md
docs/10_OPERATIONAL_PRECEDENCE.md
docs/00_GSP_NON_DEGRADATION_CONTRACT.md
skills/gsp-gemma/SKILL.md
harnesses/HARNESS_CONTRACT.md
prompts/01_CODEX_MASTER_PROMPT.md
prompts/02_PHASE_PROMPTS.md
```

These files control implementation scope, read order, gates, command surface and non-goals.

## Explicit precedence rule

If an agent sees contradictory operational guidance:

1. For **schema/contract/semantic content**, upstream `core/gsp/**` wins.
2. For **what to implement in this slice**, root `AGENTS.md`, root `CODEX_HANDOFF.md`, this document, skill and harness win.
3. `upstream_gsp_exact/AGENTS.md` and `upstream_gsp_exact/CODEX_HANDOFF.md` must never be used to expand MVP scope.
4. Operational copies such as local `AGENTS.md`, `docs/`, `skills/`, `harnesses/`, `mcp/`, and `prompts/` may exist in this implementation repo; the canonical upstream package itself must remain external.

## Read-order rule for agents

An implementation agent must start with:

```text
AGENTS.md
CODEX_HANDOFF.md
docs/10_OPERATIONAL_PRECEDENCE.md
docs/00_GSP_NON_DEGRADATION_CONTRACT.md
skills/gsp-gemma/SKILL.md
harnesses/HARNESS_CONTRACT.md
```

Only after that should it inspect upstream contracts under `upstream_gsp_exact/core/gsp/**`.

## Non-degradation guard

This document does not permit reducing GSP. It only clarifies operational scope.

The implementation remains forbidden from:

- replacing upstream schemas with local reduced schemas;
- emitting incomplete public GSP bundles;
- omitting `UncertaintyMap`;
- degrading provenance;
- reducing epistemic states;
- using a free LLM as canonical compiler;
- bypassing fixture replay before benchmark.

## Closure of P2-01

The P2 risk is closed because the package now provides active root-level operational instructions that supersede upstream-root platform handoff files for implementation scope while preserving upstream byte-for-byte integrity.
