> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# GSP-Gemma Compiler — MVP Technical Specification

## 1. Purpose

GSP-Gemma Compiler is a reduced implementation slice of the Plataforma/GSP canon designed for portfolio delivery. It implements only the parts needed to test one thesis:

> A small Gemma-class model produces better grounded answers when retrieved evidence is precompiled into deterministic, validated semantic packets instead of being passed as noisy raw context.

The project must remain connected to the Plataforma/GSP canon but must not attempt to materialize the whole platform.

## 2. Positioning

This is not:

- a general chatbot;
- a full agent platform;
- a trading system;
- a UI-first demo;
- a prompt wrapper around a large model.

This is:

- a contract-first semantic compiler;
- a small-model augmentation benchmark;
- a deterministic preprocessing and validation layer for grounded answering.

## 3. Normative upstream contracts — non-degrading mode

The implementation **MUST** use the exact GSP canon copied from `canonical upstream platform package` under:

```text
upstream_gsp_exact/core/gsp/
upstream_gsp_exact/spec/
```

The following are not optional examples; they are authoritative contract sources:

- `upstream_gsp_exact/core/gsp/schemas/*.schema.json`
- `upstream_gsp_exact/core/gsp/schema-registry.json` if present under the canonical schema tree
- `upstream_gsp_exact/core/gsp/spec/*.md`
- `upstream_gsp_exact/core/gsp/ontology/**`
- `upstream_gsp_exact/core/gsp/fixtures/**`
- `upstream_gsp_exact/core/gsp/openapi/**`

The project may define local adapters, but adapters **MUST NOT** mutate upstream meaning. The MVP must produce objects that validate against the exact upstream schemas, including:

- `RetrievalRequest`
- `EvidenceBundle`
- `SemanticCompilationRequest`
- `OntologySnapshot`
- `CandidateBundle`
- `CompilationBundle`
- `ValidationReport`
- `UncertaintyMap`
- `TaskProjectionRequest`
- `TaskProjectionBundle`

Local docs are profiles for implementation order only. They are not replacement specs.

## 4. MVP pipeline

```text
Corpus
  -> Ingestor
  -> Retriever
  -> EvidenceBundle
  -> CandidateExtractor
  -> CanonicalCompiler
  -> Validator
  -> PacketBuilder
  -> GemmaRunner
  -> Evaluator
```

## 5. Modules

### 5.1 Contract layer

Responsibilities:

- validate JSON/YAML objects against imported JSON Schemas;
- replay minimal valid/invalid fixtures;
- guarantee that reports are machine-checkable.

Minimum commands:

```bash
python -m gspgemma validate-contracts
python -m gspgemma fixture-replay
```

### 5.2 Ingestion layer

MVP formats:

- Markdown;
- TXT.

Deferred formats:

- PDF;
- DOCX;
- HTML;
- YouTube;
- connectors.

Responsibilities:

- load files;
- preserve source path;
- preserve section headings;
- assign stable document IDs;
- chunk by headings and paragraph boundaries.

### 5.3 Retrieval layer

The Retrieval layer **MUST** preserve `upstream_gsp_exact/core/gsp/spec/02-RETRIEVAL-RAG.md` and `upstream_gsp_exact/core/gsp/schemas/evidence.bundle.schema.json` without semantic reduction.

MVP implementation requirements:

- lexical retrieval via SQLite FTS5/BM25 or `rank_bm25`;
- dense retrieval via a local sentence-transformer-compatible embedding model;
- score fusion via reciprocal rank fusion;
- optional reranker if runtime budget allows;
- output as `EvidenceBundle`.

The project must compare at least:

- `raw_context`;
- `plain_rag`;
- `compiled_context`.

### 5.4 Candidate extraction layer

This layer is schema-driven and deterministic in the MVP. It **MUST** emit the exact upstream `CandidateBundle` shape, including all required fields. Simplified local candidate structures are allowed only as private internal helpers before final contract emission.

It extracts candidate claims from evidence using:

- modal keywords: `must`, `shall`, `required`, `should`, `may`, `must not`, `prohibited`, `forbidden`;
- heading context;
- entity-like noun phrases;
- requirement patterns;
- source spans.

Output: `CandidateBundle`.

### 5.5 Canonical compiler layer

The compiler **MUST** preserve the exact upstream Semantic Compilation canon. It must not reduce `CompilationBundle`, `OntologySnapshot`, `relations.provenance`, epistemic states, `uncertainty_map`, frame qualifiers or validation structure.

Responsibilities:

- canonicalize entities;
- canonicalize relation labels;
- deduplicate claims;
- attach provenance;
- map claims into typed frames;
- preserve confidence and uncertainty;
- produce `CompilationBundle`.

The canonical compiler must be deterministic or hybrid with deterministic core. A free LLM must not be the primary canonization authority.

### 5.6 Validation layer

Validation **MUST** emit exact upstream `ValidationReport` and `UncertaintyMap` compatible objects. Deferred advanced validators must be represented as explicit unavailable/deferred checks, not as removed contract fields.

Responsibilities:

- JSON Schema validation;
- provenance validation;
- source-span validation;
- duplicate detection;
- contradiction scan;
- missing-support detection;
- uncertainty map generation.

Output:

- `ValidationReport`;
- `UncertaintyMap`.

### 5.7 Task projection layer

Responsibilities:

- build compact task-specific reasoning packets;
- include verified claims only by default;
- include rejected/uncertain claims separately;
- enforce answer rules:
  - cite evidence IDs;
  - do not infer beyond compiled evidence;
  - acknowledge uncertainty;
  - use requested format.

Output: `TaskProjectionBundle`.

### 5.8 Gemma runner

Responsibilities:

- call local Gemma-compatible model backend;
- support a mock backend for CI;
- generate answers in three modes:
  - raw context;
  - plain RAG context;
  - compiled packet.

### 5.9 Evaluation layer

Required metrics:

- citation validity;
- unsupported claim rate;
- answer relevance;
- context compression ratio;
- latency;
- input token count;
- deterministic replay stability.

Optional metrics:

- RAGAS faithfulness;
- LLM-as-judge score;
- human review column.

## 6. CLI surface

```bash
python -m gspgemma validate-contracts
python -m gspgemma ingest <corpus_dir>
python -m gspgemma retrieve --query <query>
python -m gspgemma compile --query <query>
python -m gspgemma project --query <query>
python -m gspgemma answer --mode raw|rag|compiled --query <query>
python -m gspgemma benchmark --dataset <path>
```

## 7. Reports

Every major command must write a JSON report under `reports/` and return non-zero on invalid contracts or failed deterministic checks.

Required reports:

- `reports/evidence_bundle.json`
- `reports/candidate_bundle.json`
- `reports/compilation_bundle.json`
- `reports/validation_report.json`
- `reports/uncertainty_map.json`
- `reports/task_projection_bundle.json`
- `reports/metrics.json`
- `reports/benchmark.md`

## 8. MVP exclusions

The following are explicitly out of scope:

- full Plataforma implementation sequence;
- agent product surface;
- MT5 vertical;
- Gmail/WhatsApp/connectors;
- distributed runtime;
- auth;
- web UI;
- autonomous multi-agent loops;
- code execution tools.

## 9. Acceptance criteria

The MVP is complete when:

1. contract validation passes;
2. ingest/retrieve/compile/project/answer/benchmark commands run end-to-end;
3. raw/RAG/compiled modes are compared over a controlled dataset;
4. compiled mode produces a valid `TaskProjectionBundle`;
5. benchmark report shows concrete metrics;
6. tests cover contract validation, fixture replay, candidate extraction, contradiction detection, and benchmark report generation;
7. README includes architecture, demo commands, limitations, and metrics.


## 10. Harnesses, skills and MCP compatibility

The implementation must remain compatible with current harness/eval and agent-skill ecosystems.

### 10.1 Harness role

Harnesses validate generated artifacts. They do not replace GSP.

Required harness obligations:

- validate JSON Schema compliance;
- replay valid and invalid fixtures;
- test deterministic compiler behavior;
- validate provenance completeness;
- test contradiction surfacing;
- run `raw`, `rag` and `compiled` modes under a mock provider;
- emit machine-readable reports.

### 10.2 Skill role

Skills may package the workflow for Codex/Qwen/agentic execution. A skill must invoke CLI/tool commands and validate outputs. It must not manually synthesize `CompilationBundle` or `TaskProjectionBundle`.

### 10.3 MCP/tool role

MCP is deferred until after CLI stability. Any future MCP tool must expose typed input and output schemas. Opaque `string -> string` tools are not acceptable for canonical GSP artifacts.

### 10.4 Implementation boundary

The MVP surface is:

```text
CLI + local harness + reports + optional skill workflow
```

The future surface is:

```text
CLI + MCP/tools + skills + CI harness
```

The semantic meaning of GSP remains inside the compiler and schemas, not inside the skill text.
