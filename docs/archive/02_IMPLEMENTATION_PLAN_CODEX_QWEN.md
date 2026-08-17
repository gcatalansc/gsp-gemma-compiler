> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# GSP-Gemma Compiler — Implementation Plan for Codex/Qwen current package

## Operating rule

Do not ask Codex/Qwen to implement the full platform. Ask it to implement this portfolio slice only.

The upstream Plataforma/GSP package is normative reference material. The implementation repo is a smaller executable derivative.

## Recommended repository name

`gsp-gemma-compiler`

Alternative names:

- `gemmaforge`
- `semantic-compiler-gemma`
- `small-llm-semantic-compiler`

## Phase 0 — Repo bootstrap

Goal: create a minimal Python package with CLI, tests, reports and contract directory.

Required structure:

```text
gsp-gemma-compiler/
  pyproject.toml
  README.md
  src/gspgemma/
    __init__.py
    __main__.py
    cli.py
    contracts/
    ingest/
    retrieval/
    compiler/
    models/
    evaluation/
    reports/
  contracts/upstream/gsp/
  examples/corpus/
  examples/qa_gold.json
  tests/
  reports/
```

Deliverables:

- runnable CLI;
- `pytest` configured;
- `ruff` configured;
- empty reports directory;
- sample corpus.

Gate:

```bash
python -m gspgemma --help
pytest -q
ruff check .
```


## 0. Mandatory first instruction: no GSP degradation

Before writing code, copy/read the exact upstream contracts from:

```text
upstream_gsp_exact/core/gsp/
```

The implementation must never generate simplified public schemas. All public reports must validate against upstream schemas. Local DTOs are allowed only as private internal helpers.

Required first tasks:

1. implement hash verification for `upstream_gsp_exact/HASH_MANIFEST.csv`;
2. implement schema loading from `upstream_gsp_exact/core/gsp/schemas`;
3. implement fixture replay from `upstream_gsp_exact/core/gsp/fixtures/contracts`;
4. block benchmark execution unless contracts pass.

## Phase 1 — Contract validation

Goal: import required GSP schemas and validate JSON/YAML instances.

Implement:

- `contracts/loader.py`
- `contracts/validator.py`
- `contracts/fixture_replay.py`
- CLI command `validate-contracts`
- CLI command `fixture-replay`

Use:

- `jsonschema` Draft 2020-12;
- `pyyaml` for fixtures.

Gate:

```bash
python -m gspgemma validate-contracts
python -m gspgemma fixture-replay
pytest tests/test_contracts.py -q
```

## Phase 2 — Ingestion and retrieval

Goal: load Markdown/TXT corpus and produce a valid `EvidenceBundle`.

Implement:

- `ingest/loader.py`
- `ingest/chunker.py`
- `retrieval/bm25.py`
- `retrieval/dense.py`
- `retrieval/fusion.py`
- `retrieval/pipeline.py`

Retrieval must preserve:

- `document_id`
- `chunk_id`
- `source_uri`
- `section_path`
- `text`
- `score`
- `retrieval_method`

Gate:

```bash
python -m gspgemma ingest examples/corpus
python -m gspgemma retrieve --query "What must be validated before execution?"
```

## Phase 3 — Deterministic semantic compiler

Goal: transform `EvidenceBundle` into `CandidateBundle`, `CompilationBundle`, `ValidationReport`, and `UncertaintyMap`.

Implement:

- `compiler/candidate_extractor.py`
- `compiler/canonicalizer.py`
- `compiler/provenance.py`
- `compiler/contradictions.py`
- `compiler/validator.py`
- `compiler/pipeline.py`

Candidate extraction should be deterministic in MVP. Use modal/requirement patterns and section context.

Contradiction scan MVP:

- `must X` vs `must not X`;
- `required X` vs `prohibited X`;
- duplicate incompatible modality on same normalized subject/predicate/object;
- unsupported claim if no valid evidence span.

Gate:

```bash
python -m gspgemma compile --query "What must be validated before execution?"
pytest tests/test_compiler.py -q
```

## Phase 4 — Task projection and Gemma answer modes

Goal: build compact reasoning packets and compare output modes.

Implement:

- `compiler/packet_builder.py`
- `models/gemma_runner.py`
- `models/mock_runner.py`
- `models/prompt_templates.py`

Modes:

- `raw`: send full selected raw context;
- `rag`: send top-k chunks;
- `compiled`: send compact task projection bundle.

Gemma runner must have a mock provider for CI so tests do not require GPU.

Gate:

```bash
python -m gspgemma answer --mode raw --query "..."
python -m gspgemma answer --mode rag --query "..."
python -m gspgemma answer --mode compiled --query "..."
```

## Phase 5 — Benchmark and portfolio report

Goal: produce a benchmark report showing whether compiled packets improve small-model output.

Implement:

- `evaluation/dataset.py`
- `evaluation/metrics.py`
- `evaluation/benchmark.py`
- `evaluation/report_writer.py`

Required metrics:

- citation validity;
- unsupported claim rate;
- answer relevance proxy;
- context compression ratio;
- input token count;
- latency.

Gate:

```bash
python -m gspgemma benchmark --dataset examples/qa_gold.json
```

Required outputs:

- `reports/benchmark.md`
- `reports/metrics.json`
- `reports/comparison.csv`

## Phase 6 — README polish

Goal: make the repo job-ready.

README must include:

- thesis;
- architecture diagram;
- quickstart;
- demo commands;
- sample benchmark table;
- limitations;
- design decisions;
- how this differs from normal RAG.

## Final MVP definition

The project is job-ready when a recruiter can run:

```bash
git clone <repo>
cd gsp-gemma-compiler
uv sync
python -m gspgemma benchmark --dataset examples/qa_gold.json
```

and see a generated benchmark comparing raw, RAG and compiled context.


## Phase 6 — Harness, skill and future MCP surface

Goal: make the project operable by coding agents without letting the agent replace the compiler.

Implement/document:

- `harnesses/HARNESS_CONTRACT.md`;
- `skills/gsp-gemma/SKILL.md`;
- `mcp/MCP_SURFACE_DRAFT.md`;
- README section explaining the relationship between GSP, harnesses, skills and tools.

Gate:

```bash
python -m gspgemma benchmark --dataset examples/qa_gold.json --provider mock
pytest -q
ruff check .
```

Acceptance:

- Codex/Qwen instructions tell the agent to run CLI commands, not to forge bundles manually.
- Harness reports are listed and have pass/fail rules.
- MCP remains deferred and typed.
