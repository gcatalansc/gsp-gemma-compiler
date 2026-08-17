> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# Fast-Track Roadmap

## Target

Produce a job-ready GitHub repository as quickly as possible without pretending the full platform is implemented.

## Milestone 1 — Executable skeleton

Deliver:
- CLI;
- package structure;
- tests;
- README;
- reports directory.

Proof:

```bash
python -m gspgemma --help
pytest -q
```

## Milestone 2 — Contract and fixtures

Deliver:
- schema loader;
- validator;
- fixture replay;
- validation reports.

Proof:

```bash
python -m gspgemma validate-contracts
python -m gspgemma fixture-replay
```

## Milestone 3 — EvidenceBundle

Deliver:
- ingest markdown/txt;
- chunk corpus;
- retrieve top evidence;
- write EvidenceBundle.

Proof:

```bash
python -m gspgemma ingest examples/corpus
python -m gspgemma retrieve --query "What requirements are mandatory?"
```

## Milestone 4 — Semantic compiler

Deliver:
- CandidateBundle;
- CompilationBundle;
- ValidationReport;
- UncertaintyMap;
- contradiction scan.

Proof:

```bash
python -m gspgemma compile --query "What requirements are mandatory?"
```

## Milestone 5 — Gemma comparison

Deliver:
- raw mode;
- rag mode;
- compiled mode;
- mock provider for CI;
- optional Ollama/Gemma provider.

Proof:

```bash
python -m gspgemma answer --mode compiled --query "What requirements are mandatory?"
```

## Milestone 6 — Benchmark report

Deliver:
- dataset;
- metrics;
- comparison table;
- benchmark.md.

Proof:

```bash
python -m gspgemma benchmark --dataset examples/qa_gold.json
```



## Milestone 7 — Agent-operable workflow

Deliver:
- harness contract;
- Codex/Qwen skill;
- MCP surface draft;
- README integration section.

Proof:

```bash
python -m gspgemma benchmark --dataset examples/qa_gold.json --provider mock
pytest -q
```

Acceptance:
- An agent can follow the skill without replacing GSP semantics.
- The harness can reject forged or invalid artifacts.
- MCP is documented as future typed surface, not MVP dependency.

## Final GitHub checklist

- [ ] README explains thesis in first 10 lines.
- [ ] Quickstart runs without external API key using mock provider.
- [ ] Optional Gemma/Ollama path documented.
- [ ] Benchmark table included.
- [ ] Reports included as examples.
- [ ] Tests green.
- [ ] No claims that full Plataforma is implemented.
- [ ] Limitations documented clearly.
