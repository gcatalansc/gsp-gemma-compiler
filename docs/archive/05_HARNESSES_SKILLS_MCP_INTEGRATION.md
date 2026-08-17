> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# GSP-Gemma Compiler — Harnesses, Skills and MCP Integration

## 1. Decision

GSP is not contrary to current harness, eval, MCP/tool or skill technologies. It is complementary.

The correct separation is:

```text
Skills / agent workflows
  = how an agent is instructed to use the system

MCP / tools / CLI / API
  = how capabilities are exposed

Harnesses / evals / conformance
  = how behavior and artifacts are tested

GSP Core
  = how evidence is retrieved, compiled, validated and projected
```

Therefore, this portfolio slice must implement GSP as a contract-first core that can be invoked by tools and validated by harnesses.

## 2. Layer responsibilities

| Layer | Responsibility | Must not do |
|---|---|---|
| Skill | Describe safe workflow for Codex/Qwen/agents | Manually invent bundles |
| MCP/tool/CLI | Expose typed commands such as retrieve, compile, validate, benchmark | Return opaque free text as canonical artifact |
| Harness | Validate schemas, fixtures, determinism, metrics and regressions | Replace semantic compilation |
| GSP core | Produce EvidenceBundle, CandidateBundle, CompilationBundle, ValidationReport, UncertaintyMap, TaskProjectionBundle | Depend on an unconstrained LLM as canonizer |
| Gemma runner | Consume projected packets and answer | Repair broken compilation silently |

## 3. Required integration contract

Every major GSP operation must produce machine-checkable artifacts:

```text
gsp.retrieve  -> EvidenceBundle
gsp.compile   -> CandidateBundle + CompilationBundle
gsp.validate  -> ValidationReport + UncertaintyMap
gsp.project   -> TaskProjectionBundle
gsp.answer    -> AnswerReport
gsp.benchmark -> BenchmarkReport + metrics.json + comparison.csv
```

The implementation must not expose only natural-language output for these operations.

## 4. Harness compatibility

The local harness must validate at least:

1. JSON Schema compliance for every bundle.
2. Fixture replay for valid/invalid examples.
3. Determinism of the compiler for identical inputs.
4. Provenance completeness.
5. No unsupported compiled claim without evidence reference.
6. Contradiction surfacing for basic `must` vs `must not` cases.
7. Benchmark comparability between `raw`, `rag` and `compiled` modes.
8. CI-safe execution with deterministic mock model provider.

Recommended commands:

```bash
python -m gspgemma validate-contracts
python -m gspgemma fixture-replay
python -m gspgemma compile --query "..."
python -m gspgemma benchmark --dataset examples/qa_gold.json --provider mock
pytest -q
ruff check .
```

## 5. Skill compatibility

A skill is allowed to instruct an assistant how to run GSP, but not to replace the deterministic pipeline.

### Correct

```text
1. Run gspgemma retrieve.
2. Run gspgemma compile.
3. Validate generated bundles.
4. If validation fails, stop and report failure.
5. Pass only TaskProjectionBundle to the answer step.
```

### Incorrect

```text
Read the corpus and generate a CompilationBundle directly from the assistant's judgement.
```

That would collapse GSP into a prompt wrapper and violate the project thesis.

## 6. MCP/tool compatibility

MCP or equivalent tool surfaces are phase-2 concerns. The MVP must implement CLI first.

When MCP is added, tools must be typed:

```text
tool: gsp.retrieve
input_schema: RetrievalRequest
output_schema: EvidenceBundle

tool: gsp.compile
input_schema: SemanticCompilationRequest
output_schema: CompilationBundle

tool: gsp.validate
input_schema: CompilationBundle
output_schema: ValidationReport

tool: gsp.project
input_schema: TaskProjectionRequest
output_schema: TaskProjectionBundle
```

An MCP tool returning only `string` is not acceptable for canonical GSP artifacts.

## 7. Conflict conditions

GSP conflicts with harnesses, tools or skills only under these conditions:

| Conflict | Why it fails |
|---|---|
| Skill manually writes bundles | Replaces deterministic compiler with assistant judgement |
| Tool has untyped string I/O | Removes contract validation and replayability |
| Harness evaluates only final prose | Hides failures in retrieval, compilation and validation |
| LLM is primary canonizer | Violates deterministic/hybrid compiler rule |
| ValidationReport failure is ignored | Allows Gemma to answer from invalid semantic state |

## 8. MVP implementation rule

For urgent portfolio delivery:

1. Build CLI first.
2. Build local harness second.
3. Add skill workflow third.
4. Add MCP only after the CLI artifacts and tests are stable.

This keeps the repo simple, demonstrable and compatible with modern agent infrastructure.
