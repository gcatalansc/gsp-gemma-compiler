> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# GSP-Gemma Compiler — Manifest

## Package purpose

This package is a job-oriented implementation slice derived from the broader Plataforma/GSP canon.

The thesis remains:

> Small Gemma-class models perform better when noisy retrieved context is transformed into compact, validated, provenance-rich semantic packets before generation.

## Canon authority

The package includes the canonical GSP upstream subset under:

```text
upstream_gsp_exact/
```

The local docs are implementation profiles only. They do not replace canon.

## Operational authority

The active implementation handoff for this slice is defined by:

- `AGENTS.md`
- `CODEX_HANDOFF.md`
- `docs/10_OPERATIONAL_PRECEDENCE.md`
- `docs/00_GSP_NON_DEGRADATION_CONTRACT.md`
- `skills/gsp-gemma/SKILL.md`
- `harnesses/HARNESS_CONTRACT.md`
- `prompts/01_CODEX_MASTER_PROMPT.md`

The upstream root handoff files are retained as canonical reference material only. They must not expand the MVP scope.

## Revision-reference policy

Internal package documents must not encode package-revision labels. Package traceability belongs to external artifact names and external audit/matrix files.

This policy is documented in:

```text
docs/REFERENCE_POLICY.md
```

## Included documentation

- `AGENTS.md` — active operational instruction for coding agents.
- `CODEX_HANDOFF.md` — active Codex/Qwen handoff for the slice.
- `README.md` — public project positioning.
- `docs/00_GSP_NON_DEGRADATION_CONTRACT.md` — anti-degradation contract.
- `docs/01_SPEC_MVP.md` — MVP specification.
- `docs/02_IMPLEMENTATION_PLAN_CODEX_QWEN.md` — implementation plan.
- `docs/03_DECISION_RECORD.md` — derivative decision record.
- `docs/04_ROADMAP_FAST_TRACK.md` — fast-track roadmap.
- `docs/05_HARNESSES_SKILLS_MCP_INTEGRATION.md` — harnesses/skills/MCP integration.
- `docs/06_RETRIEVAL_RAG_PROFILE.md` — Retrieval/RAG implementation profile.
- `docs/07_SEMANTIC_COMPILATION_PROFILE.md` — Semantic Compilation implementation profile.
- `docs/GSP_UPSTREAM_EQUIVALENCE_MATRIX.md` — upstream equivalence matrix.
- `docs/10_OPERATIONAL_PRECEDENCE.md` — operational precedence over upstream root handoff files.
- `docs/REFERENCE_POLICY.md` — policy eliminating internal revision labels.
- `docs/DEVIATIONS.md` — allowed/prohibited deviations.
- `upstream_gsp_exact/` — exact upstream GSP/canon subset.
- `upstream_gsp_exact/HASH_MANIFEST.csv` — hash proof.
- `prompts/01_CODEX_MASTER_PROMPT.md` — master implementation prompt.
- `prompts/02_PHASE_PROMPTS.md` — phase prompts.
- `skills/gsp-gemma/SKILL.md` — agent/Codex skill workflow.
- `harnesses/HARNESS_CONTRACT.md` — harness obligations.
- `mcp/MCP_SURFACE_DRAFT.md` — future MCP/tool surface.
- `docs/references/` — research/source references used to update the slice.

## Non-goals

The package excludes implementation of:

- full agent vertical;
- trading MT5 vertical;
- connectors;
- memory subsystem;
- distributed runtime;
- production UI.

These are out of portfolio MVP scope, not removed from the upstream platform canon.

## Required closure condition

A future code implementation must first pass:

```bash
python -m gspgemma verify-upstream-hashes
python -m gspgemma validate-contracts --schema-root upstream_gsp_exact/core/gsp/schemas
python -m gspgemma fixture-replay --fixtures upstream_gsp_exact/core/gsp/fixtures/contracts
```

Only then may it run:

```bash
python -m gspgemma benchmark --dataset examples/qa_gold.json
```
