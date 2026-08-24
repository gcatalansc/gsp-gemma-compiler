# GSP-ORG-030: Workspace, GSP Spec 0.3.0 And Compiler v0.3.1

**Goal:** Leave `G-GSP` with two active authorities, publish a cohesive GSP
specification 0.3.0, align compiler v0.3.1 to that exact release, and archive
legacy and bulky evidence without rewriting published history.

**Architecture:** `gsp-spec` is the sole semantic and contractual authority;
`gsp-gemma-compiler` is the sole implementation authority. RAG supplies
evidence but cannot grant authority or choose an action. Agentic execution is
compiled deterministically from task, evidence, state, tools and authority,
then constrained by a fail-closed finalizer.

**Terminal status:** Set `GSP_ORG_V030_V031_DONE=true` only after G0 through G3
pass. Any failed gate records `NOT_READY` and stops the next gate.

## G0 — Inventory And Protection

- Capture clean repository states, current commits and published tags.
- Hash frozen v0.2.0 and v0.3.0 evidence before and after all work.
- Build SHA-256 manifests for every tree that will be moved.
- Reject offline files, unreadable paths and target collisions.

## G1 — Cohesive `gsp-spec` 0.3.0

- Evolve the complete tree from `gsp-exact-2026.04.12`, keeping that tag
  immutable.
- Publish narrative, executable schemas, fixtures and conformance for
  `agentic-action-program-v2`, `deterministic-agentic-route-v2` and
  `agentic-action-proposal.v2`.
- Integrate agentic governance into architecture, task projection, runtime,
  deterministic operators, executable contracts and conformance.
- Publish and verify tag and release `gsp-exact-2026.08.23`.

## G2 — Compiler v0.3.1 Alignment

- Start with RED tests for canonical schema consumption and fail-closed
  upstream discovery.
- Remove the legacy portfolio fallback and load public agentic schemas from the
  locked registry.
- Lock the new exact spec release and publish compiler v0.3.1 without changing
  v0.3.0 behavior.
- Reproduce the 21-scenario/42-row development suite in a separate run, keep
  held-out disabled, and freeze only compact sanitized evidence.

## G3 — Physical Reorganization

- Move GSP history, research, old outputs and release caches into sibling
  `G-GSP-Archive` without deleting them.
- Move `kernel10_fix_56_cerrada` into the G-Writer reference archive.
- Leave the active root with `README.md`, `gsp-spec/` and
  `gsp-gemma-compiler/`, excluding hidden OneDrive metadata.
- Verify manifests, byte counts, active references and clean repositories after
  every move.

## Agentic Invariants

- `clarify`, `abstain` and `escalate` have no actions and must cite typed
  decision bases.
- `clarify` cites missing state; `abstain` cites a prohibition or authority
  limit; `escalate` cites an authority limit.
- `act` has exactly one action; `plan` has at least two; neither carries a
  no-action decision basis.
- The model cannot widen the compiled route. Every finalizer intervention is
  visible and validated.
- The release remains engineering evidence in a deterministic simulator, not
  held-out, scientific, cross-model or production-autonomy evidence.
