> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# Architecture Decision Record — Portfolio Derivative

## Decision

Create a derivative implementation repository named `gsp-gemma-compiler` instead of implementing the full Plataforma package directly.

## Rationale

The full Plataforma package is too large for urgent job-oriented implementation. It contains core GSP, agent vertical, trading MT5 vertical, adapters, OpenAPI, fixtures, conformance, runtime and hardening surfaces.

For employment purposes, the highest-value executable slice is:

```text
Retrieval -> EvidenceBundle -> Semantic Compilation -> Validation -> TaskProjection -> Gemma answer -> Benchmark
```

This slice preserves the strongest technical thesis while avoiding unnecessary scope.

## Relationship to upstream Plataforma

The derivative repo is not a fork that mutates the canon. It is an implementation slice that treats the Plataforma/GSP contracts as upstream normative material.

Rules:

- upstream schemas are copied/imported read-only;
- local adapters are allowed only for MVP execution;
- upstream meanings are not silently changed;
- deviations are documented under `docs/DEVIATIONS.md`;
- excluded modules are explicit.

## Why not implement full slice 00 + 01 exactly?

The original sequence is correct for full platform materialization, but too heavy for an urgent portfolio project. It requires broader codegen, OpenAPI, memory, context, runtime, scorecards and exact fixture counts.

The derivative keeps the spirit of slice 01 but narrows the deliverable to the semantic compiler benchmark.

## Why not create a completely unrelated project?

A disconnected project would lose the strongest asset: the existing GSP canon. The derivative should visibly inherit the platform's contract-first philosophy while producing a smaller runnable artifact.

## MVP exclusions

- Agent vertical;
- trading MT5;
- connectors;
- memory subsystem;
- context planning beyond task projection;
- distributed runtime;
- full conformance suite;
- UI.

## Success metric

A recruiter must be able to clone the repo, run one benchmark command, and see that compiled semantic packets are measured against raw context and plain RAG for a small model.


## Additional decision — coexistence with harnesses and skills

GSP-Gemma must not position itself as a replacement for harnesses, eval frameworks, MCP/tools or skills.

Decision:

- harnesses validate GSP outputs;
- skills describe safe workflows;
- CLI/MCP expose capabilities;
- GSP produces the canonical semantic artifacts;
- Gemma consumes projected artifacts.

This prevents the portfolio slice from collapsing into a prompt-wrapper architecture.
