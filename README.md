# GSP-Gemma Compiler

A job-focused implementation slice derived from the Plataforma/GSP canon.

**Goal:** demonstrate that small Gemma-class models answer more faithfully when noisy retrieved context is transformed into validated, provenance-rich semantic packets before generation.

This is not a generic RAG chatbot. It is a deterministic semantic compilation pipeline for small LLM augmentation.

## Thesis

Small language models fail more often when they must retrieve, clean, deduplicate, normalize, verify, and synthesize noisy evidence in one pass.

GSP-Gemma externalizes those steps:

```text
raw documents
  -> retrieval
  -> EvidenceBundle
  -> deterministic semantic compilation
  -> CompilationBundle + ValidationReport + UncertaintyMap
  -> TaskProjectionBundle
  -> Gemma answer
  -> benchmark report
```

## Canon preservation

The authoritative GSP module is preserved here:

```text
upstream_gsp_exact/core/gsp/
```

Hash proof:

```text
upstream_gsp_exact/HASH_MANIFEST.csv
upstream_gsp_exact/HASH_MANIFEST.md
```

The local slice is allowed to be smaller operationally, but it is not allowed to be smaller semantically. Any implementation artifact must validate against the exact upstream schemas and fixtures.

## Operational precedence

This package separates two authority planes:

1. **Semantic/contractual authority:** `upstream_gsp_exact/core/gsp/**`.
2. **Slice operational authority:** root `AGENTS.md`, root `CODEX_HANDOFF.md`, `docs/10_OPERATIONAL_PRECEDENCE.md`, `skills/gsp-gemma/SKILL.md`, and `harnesses/HARNESS_CONTRACT.md`.

The upstream root handoff files are retained only to preserve upstream equivalence. They are not the active implementation plan for this portfolio slice.

## Revision-reference policy

Internal package documentation must avoid package-revision labels. Traceability is handled by the external ZIP filename and external audit artifacts, not by mutable labels inside normative docs.

This prevents stale internal references from reappearing during future corrections.

See:

```text
docs/REFERENCE_POLICY.md
```

## GSP + harnesses + skills + MCP/tools

GSP-Gemma is designed to coexist with modern agent infrastructure:

- **Harnesses** validate bundles, fixtures, determinism, reports and benchmarks.
- **Skills** instruct Codex/Qwen/agents how to operate the workflow safely.
- **MCP/tools** may later expose `retrieve`, `compile`, `validate`, `project` and `benchmark` as typed capabilities.

These layers are complementary. They must not replace the deterministic semantic compiler.

## Portfolio scope

This repository intentionally implements only the minimum viable slice needed for a strong GitHub portfolio:

- contract validation from the exact GSP canon;
- document ingestion for Markdown/TXT first;
- hybrid retrieval baseline;
- deterministic evidence-to-claims compiler preserving the exact upstream `CandidateBundle`, `CompilationBundle`, `ValidationReport` and `UncertaintyMap` contracts;
- validation and contradiction scan;
- compact reasoning packet for Gemma;
- benchmark comparing raw context, plain RAG, and compiled context;
- CLI, tests, reports, and README-ready metrics.

Excluded from the MVP:

- full agent vertical;
- MT5 trading vertical;
- external connectors;
- long-term memory;
- distributed runtime;
- full UI.

## Required demo commands

```bash
python -m gspgemma validate-contracts
python -m gspgemma ingest examples/corpus
python -m gspgemma retrieve --query "What safety requirements govern execution?"
python -m gspgemma compile --query "What safety requirements govern execution?"
python -m gspgemma answer --mode compiled --model gemma
python -m gspgemma benchmark --dataset examples/qa_gold.json
```

## Expected outputs

```text
reports/
  evidence_bundle.json
  candidate_bundle.json
  compilation_bundle.json
  validation_report.json
  uncertainty_map.json
  task_projection_bundle.json
  answers_raw.json
  answers_rag.json
  answers_compiled.json
  benchmark.md
  metrics.json
```

## Success criterion

The project is successful when the benchmark shows whether compiled semantic packets improve small-model factuality, citation validity, unsupported-claim rate, and context efficiency against raw-context and plain-RAG baselines.
