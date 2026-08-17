> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# GSP-Gemma Compiler — Semantic Compilation Profile current package

## 1. Status

This file is an **implementation profile**, not a replacement for GSP Semantic Compilation.

Authoritative canon:

```text
upstream_gsp_exact/core/gsp/spec/03-SEMANTIC-COMPILATION.md
upstream_gsp_exact/core/gsp/schemas/semantic-compilation.request.schema.json
upstream_gsp_exact/core/gsp/schemas/ontology.snapshot.schema.json
upstream_gsp_exact/core/gsp/schemas/candidate.bundle.schema.json
upstream_gsp_exact/core/gsp/schemas/compilation.bundle.schema.json
upstream_gsp_exact/core/gsp/schemas/validation.report.schema.json
upstream_gsp_exact/core/gsp/schemas/uncertainty.map.schema.json
upstream_gsp_exact/core/gsp/ontology/**
upstream_gsp_exact/core/gsp/fixtures/contracts/*semantic-compilation*
upstream_gsp_exact/core/gsp/fixtures/contracts/*candidate_bundle*
upstream_gsp_exact/core/gsp/fixtures/contracts/*compilation_bundle*
upstream_gsp_exact/core/gsp/fixtures/contracts/*validation_report*
upstream_gsp_exact/core/gsp/fixtures/contracts/*uncertainty_map*
```

## 2. Non-degradation rule

The MVP may implement a small deterministic path, but the emitted artifacts **MUST** remain exact-contract GSP artifacts.

The implementation **MUST NOT**:

- replace the canonical schemas with simplified local schemas;
- omit required fields from `CompilationBundle`;
- omit `extractor_version`, `timestamp`, `uncertainty_map` or `patch_log`;
- collapse `relations.provenance` into plain strings;
- remove ontology snapshot references to manifest, predicate registry, SHACL, rules, RDF or PROV profile;
- remove any epistemic state allowed by the upstream schema/spec;
- remove relation types or predicates present in the upstream canon;
- present inferred/hypothesis/unsupported/conflicted material as observed;
- use a free LLM as primary canonical compiler.

## 3. Exact canonical pipeline

```text
EvidenceBundle                       # exact upstream schema
  -> micro-extractor                 # candidate producer only
  -> CandidateBundle                 # exact upstream schema
  -> canonical compiler              # deterministic/hybrid deterministic core
  -> CompilationBundle               # exact upstream schema, includes uncertainty_map
  -> ValidationReport                # exact upstream schema
  -> UncertaintyMap                  # exact upstream schema
  -> TaskProjectionBundle            # exact upstream schema
  -> Gemma/mock answer
```

## 4. MVP implementation profile

The V1 implementation may start with deterministic technical-document extraction:

- requirement markers: `must`, `shall`, `required`, `prohibited`, `must not`, `forbidden`;
- dependency markers: `depends on`, `requires`, `blocks`;
- validation markers: `validates`, `supports`, `contradicts`;
- headings, bullets, filenames, commands, schemas and endpoint references.

However, those helpers are **internal**. The public output must validate against the upstream `CandidateBundle` and `CompilationBundle` schemas.

## 5. Required contract-complete output behavior

### CandidateBundle

The extractor must emit all required upstream fields, including:

- `request_id`
- `extractor_version`
- `mentions`
- `candidate_frames`
- `candidate_relations`

Every mention must preserve `evidence_id`, text, exact span, type candidates and extractor score.

### SemanticCompilationRequest

The request must include full `OntologySnapshot`, not a reduced local object. The snapshot must reference:

- snapshot manifest;
- type hierarchy;
- predicate registry;
- relation constraints;
- alias maps;
- KB snapshot;
- SHACL shapes;
- SHACL rules;
- RDF projection profile;
- provenance profile.

### CompilationBundle

The compiler must emit all required upstream fields, including:

- `request_id`
- `extractor_version`
- `schema_version`
- `ontology_version`
- `timestamp`
- `compilation_version`
- `assumptions`
- `mentions`
- `canonical_entities`
- `frames`
- `relations`
- `validation`
- `uncertainty_map`
- `patch_log`

No field may be removed because the MVP cannot fully populate it. If a capability is not implemented, the value must be a valid explicit status, empty collection, deferred marker, unresolved item, partial validation entry or equivalent allowed by the schema.

### Relations/provenance

Relations must preserve structured provenance according to the upstream schema. Plain string provenance is prohibited in public artifacts.

### UncertaintyMap

`UncertaintyMap` is not optional. It must exist even if the MVP only reports low-complexity uncertainty categories.

## 6. Validation cascade

The MVP must implement at least:

1. JSON Schema validation against upstream schemas.
2. Required-field validation.
3. Provenance completeness validation.
4. Span/source existence validation.
5. Conservative duplicate detection.
6. Basic contradiction detection.
7. Uncertainty map generation.

Advanced engines may be deferred but not erased:

- RDF projection;
- SHACL validation;
- OWL RL inference;
- graph judge;
- programmatic graph reasoning;
- corpus-level inconsistency mining.

If deferred, each must appear in the validation/reporting surface as `not_run`, `deferred`, `not_configured` or equivalent explicit status where schema-compatible.

## 7. Compatibility with Gemma small-model augmentation

Task projection may compact the compiled context for Gemma, but compaction must happen **after** canonical CompilationBundle and ValidationReport creation. The compact packet must never be treated as the canonical compilation artifact.

## 8. Harness requirement

The following must be tested before any benchmark claim:

```bash
python -m gspgemma validate-contracts --schema-root upstream_gsp_exact/core/gsp/schemas
python -m gspgemma fixture-replay --fixtures upstream_gsp_exact/core/gsp/fixtures/contracts
python -m gspgemma compile --query "..."
python -m gspgemma validate-report reports/compilation_bundle.json
```

A benchmark result is invalid if its intermediate bundles do not validate against upstream contracts.
