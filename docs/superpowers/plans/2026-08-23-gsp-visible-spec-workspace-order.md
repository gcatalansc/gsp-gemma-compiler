# GSP Visible Specification And Workspace Order Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use test-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Leave one visible canonical GSP 0.3.0 narrative document, separate machine contracts/conformance, and physically reduce `G-GSP` to its map plus the two active repositories.

**Architecture:** `gsp-spec/GSP_SPECIFICATION_v0.3.0.md` becomes the only active narrative authority. Machine-readable schemas/OpenAPI live under `contracts/`; fixtures and conformance live under `conformance/`; ontology and tools remain separate. Historical narrative sources, legacy portfolio, research, old runs and v0.2 evidence move without overwrite into sibling archives verified by SHA-256. Compiler v0.3.1 remains `NOT_READY` and is not published.

**Tech Stack:** Markdown, Python 3.12, pytest, JSON Schema Draft 2020-12, PowerShell, Git, SHA-256.

## Global Constraints

- Never rewrite tags `gsp-exact-2026.04.12`, `gsp-exact-2026.08.23`, `v0.2.0` or `v0.3.0`.
- Do not publish a new spec or compiler release in this objective.
- Do not delete or overwrite legacy trees; move them only to verified empty destinations.
- Keep raw benchmark rows and heavy outputs outside active repositories.
- `GSP_VISIBLE_SPEC_DONE=true` only when the final filesystem and test gates all pass.

---

### Task 1: Define The Visible Spec Contract

**Files:**
- Modify: `gsp-spec/tests/test_release_reproducibility_v030.py`
- Modify: `gsp-spec/tests/test_agentic_contracts_v030.py`

**Interfaces:**
- Consumes: existing GSP 0.3.0 narrative chapters and machine contracts.
- Produces: executable assertions for the one-document and separated-directory layout.

- [x] Add RED assertions requiring `GSP_SPECIFICATION_v0.3.0.md`, forbidding active `spec/` and `core/gsp/spec/`, and requiring `contracts/schemas`, `contracts/openapi`, `conformance/fixtures` and `ontology`.
- [x] Run `python -m pytest -q` and confirm failure on the old fragmented layout.

### Task 2: Consolidate The Narrative And Machine Layout

**Files:**
- Create: `gsp-spec/GSP_SPECIFICATION_v0.3.0.md`
- Modify: `gsp-spec/README.md`
- Modify: `gsp-spec/AGENTS.md`
- Modify: `gsp-spec/CODEX_HANDOFF.md`
- Modify: `gsp-spec/tools/spec_conformance.py`
- Modify: `gsp-spec/tools/release.py`
- Move: `gsp-spec/core/gsp/schemas/` to `gsp-spec/contracts/schemas/`
- Move: `gsp-spec/core/gsp/openapi/` to `gsp-spec/contracts/openapi/`
- Move: `gsp-spec/core/gsp/fixtures/` to `gsp-spec/conformance/fixtures/`
- Move: `gsp-spec/core/gsp/ontology/` to `gsp-spec/ontology/`
- Archive: both old narrative trees outside the active repository.

**Interfaces:**
- Consumes: ordered content from the existing narrative files without semantic rewrite.
- Produces: one canonical Markdown document and unchanged machine contract bytes at new paths.

- [x] Mechanically compose the complete ordered narrative into the canonical document with source-boundary headings.
- [x] Move machine artifacts and update registries/tool path constants without changing schema or fixture payloads.
- [x] Remove the two active narrative trees after their SHA-256 archive is written.
- [x] Regenerate the working-tree manifest and run conformance, release verification, links, Ruff and pytest.

### Task 3: Archive Workspace Legacies Without Loss

**Files:**
- Create: `../G-GSP-Archive/README.md`
- Create: `../G-GSP-Archive/MANIFEST.sha256`
- Move: `_research_archive/`, `_release_artifacts/`, `gsp_gemma_portfolio_slice_fix_04/` and compiler `output/`.
- Move: compiler `reports-release/current/` to archive release `v0.2.0/`.
- Move: `kernel10_fix_56_cerrada/` to `G-Writer/referencias/archive/`.

**Interfaces:**
- Consumes: G0 manifests and currently readable source trees.
- Produces: byte-identical archived trees and an empty ignored compiler output destination.

- [x] Verify destination absence and source readability.
- [x] Move one tree at a time with native PowerShell literal paths.
- [x] Compare source manifests with destination hashes after each move.
- [x] Refuse collisions, missing files or byte-count differences.

### Task 4: Map And Final Verification

**Files:**
- Create: `README.md` at the `G-GSP` root.
- Modify: active compiler documentation/tests only where archived paths changed.

**Interfaces:**
- Consumes: final spec and archive locations.
- Produces: a human-readable workspace map and terminal verification report.

- [x] Make the root README point directly to the single spec file and compiler README.
- [x] Run spec conformance/pytest/Ruff and compiler contracts/pytest/Ruff with the locked published upstream.
- [x] Verify old tags and frozen manifests, archive manifest, active legacy-reference scan and repository cleanliness.
- [x] Confirm the non-hidden root contains only `README.md`, `gsp-spec/` and `gsp-gemma-compiler/`.
- [x] Set `GSP_VISIBLE_SPEC_DONE=true` only if every assertion above is proven.
