> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# Benchmark and Pipeline Review for ChatGPT

Date: 2026-06-13
Project: `gsp-gemma-compiler`
Purpose: document current benchmark results and explain the implemented pipeline up to the compiler, with a detailed appendix for `graph-compiled`.

> Status note: this file is now a historical technical review. The current Gemma 4 E2B/E4B row-level benchmark dossier is `CHATGPT_APP_IMPROVEMENT_DOSSIER.md`, regenerated on 2026-06-13 after pulling `gemma4:e2b` and `gemma4:e4b`.

## Executive Summary

This project tests whether a small model answers better when it receives validated semantic packets instead of raw context or flat RAG context.

Current status:

- `raw`, `rag`, `compiled`, and `graph-compiled` modes exist.
- Contract validation and fixture replay pass against the external canonical upstream GSP source.
- `compiled` is currently the strongest mode in Spanish/mock and the strongest efficiency mode in English/Ollama.
- `rag` currently wins English/Ollama total quality and expected-claim support.
- `graph-compiled` is not yet the production winner. It is an experimental annex that proves graph construction, provenance-bearing graph retrieval, path cards, conflict cards, and graph-specific metrics. It currently needs better graph budget selection before it can beat `compiled`.

Important interpretation:

- The project does not prove yet that every GSP form improves every answer.
- It does show that deterministic semantic packaging can improve support, citation validity, workload, and answer efficiency in several conditions.
- It also exposes where the compiler is weak: coverage of expected claims, especially on hard/multi-hop questions and graph packet selection.

## Benchmark Inventory

| report | provider | model | dataset | checked rows | status | generated_at |
| --- | --- | --- | --- | ---: | --- | --- |
| `reports/metrics.json` | `ollama` | `gemma2:2b` | `examples/qa_gold_v2.json` | 96 | pass | 2026-06-09T23:59:25Z |
| `reports-es/metrics.json` | `mock` | `mock` | `examples/qa_gold_v2_es.json` | 96 | pass | 2026-06-10T00:02:11Z |
| `reports/matrix/metrics.json` | `mock` | `mock` | `examples/qa_gold_v2.json` | 96 | pass | 2026-06-09T20:40:56Z |

Note: the stored dataset paths inside older JSON reports still point to the pre-separation directory. The implementation repo was later separated into `gsp-gemma-compiler`; the report contents are still useful as benchmark records, but fresh publication reports should be regenerated from the new repo layout.

## Metric Meanings

| metric | meaning | higher is better |
| --- | --- | --- |
| `quality_score` | Overall deterministic answer quality score from relevance, support, abstention behavior, and penalties. | yes |
| `certainty_score` | Confidence quality after accounting for support and uncertainty. | yes |
| `citation_id_validity` | Whether citations refer to valid evidence IDs. | yes |
| `claim_support_rate` | Fraction of generated claims supported by supplied evidence/claim cards. | yes |
| `expected_claim_support_rate` | Fraction of gold expected claims supported by the answer. | yes |
| `unsupported_claim_rate` | Fraction of generated claims not supported by evidence. | no |
| `context_compression_ratio` | RAG input tokens divided by mode input tokens. Above 1 means the mode used fewer tokens than RAG. | yes |
| `prompt_workload_score` | Approximate burden placed on the model. Lower means less cleanup/selection burden. | no |
| `quality_per_1k_input_tokens` | Quality normalized by prompt size. | yes |
| `graph_edge_support_rate` | Fraction of graph path edges with provenance support and support hash. | yes |
| `path_coverage` | Query-term coverage by selected graph paths. | yes |
| `multi_hop_path_success` | Whether multi-hop questions received graph path cards. | yes |

## English Benchmark: Ollama Gemma 2B

Source: `reports/metrics.json`

| mode | quality | certainty | citation IDs | claim support | expected support | unsupported | compression | workload | quality / 1k tokens | graph edge support | path coverage | multi-hop path |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 0.239236 | 0.152083 | 0.000000 | 0.041667 | 0.000000 | 0.958333 | 1.000000 | 1.394167 | 3.833906 | 0.000000 | 0.000000 | 0.000000 |
| rag | 0.804861 | 0.807465 | 1.000000 | 0.677083 | 0.756944 | 0.322917 | 1.000000 | 1.144167 | 12.836796 | 0.000000 | 0.000000 | 0.000000 |
| compiled | 0.763542 | 0.760417 | 1.000000 | 0.770833 | 0.437500 | 0.229167 | 1.615971 | 0.601667 | 20.488514 | 0.000000 | 0.000000 | 0.000000 |
| graph-compiled | 0.735417 | 0.733681 | 1.000000 | 0.694444 | 0.437500 | 0.305556 | 0.397598 | 1.644167 | 4.642137 | 0.861111 | 0.463134 | 0.500000 |

Interpretation:

- `rag` wins total quality: 0.804861.
- `compiled` loses quality to RAG by 0.041319, but improves claim support, unsupported-claim rate, compression, workload, and quality per 1k input tokens.
- `compiled` has the best efficiency: 20.488514 quality per 1k input tokens.
- `graph-compiled` adds graph-specific evidence (`graph_edge_support_rate=0.861111`, `path_coverage=0.463134`, `multi_hop_path_success=0.5`) but currently increases workload and reduces token efficiency.
- The graph packet is currently too large or insufficiently selective for the small model.

### English Complexity Stress

| mode | easy quality | medium quality | hard quality | medium retention | hard retention | degradation |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 0.215000 | 0.229762 | 0.290000 | 1.068660 | 1.348837 | 0.000000 |
| rag | 0.861667 | 0.776786 | 0.826667 | 0.901492 | 0.959381 | 0.017500 |
| compiled | 0.850000 | 0.791071 | 0.600000 | 0.930672 | 0.705882 | 0.125000 |
| graph-compiled | 0.875000 | 0.741071 | 0.580000 | 0.846938 | 0.662857 | 0.147500 |

Interpretation:

- `compiled` performs competitively on easy and medium questions.
- `compiled` drops materially on hard questions.
- `graph-compiled` improves easy quality over `compiled`, but worsens medium and hard quality.
- The hard-question issue is not model access alone; it is also package selection and expected-claim coverage.

### English Category Results

| category | mode | quality | certainty | claim support | expected support | unsupported | path coverage |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| contradiction | raw | 0.208333 | 0.150000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 |
| contradiction | rag | 0.691667 | 0.754167 | 0.416667 | 0.833333 | 0.583333 | 0.000000 |
| contradiction | compiled | 0.761111 | 0.786111 | 0.666667 | 0.611111 | 0.333333 | 0.000000 |
| contradiction | graph-compiled | 0.688889 | 0.722222 | 0.444444 | 0.666667 | 0.555556 | 0.466667 |
| direct | raw | 0.218750 | 0.150000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 |
| direct | rag | 0.927083 | 0.927083 | 1.000000 | 0.708333 | 0.000000 | 0.000000 |
| direct | compiled | 0.875000 | 0.875000 | 1.000000 | 0.500000 | 0.000000 | 0.000000 |
| direct | graph-compiled | 0.875000 | 0.875000 | 1.000000 | 0.500000 | 0.000000 | 0.682639 |
| insufficient_evidence | raw | 0.366667 | 0.166667 | 0.333333 | 0.000000 | 0.666667 | 0.000000 |
| insufficient_evidence | rag | 1.000000 | 0.850000 | 1.000000 | 1.000000 | 0.000000 | 0.000000 |
| insufficient_evidence | compiled | 0.875000 | 0.775000 | 1.000000 | 0.500000 | 0.000000 | 0.000000 |
| insufficient_evidence | graph-compiled | 0.875000 | 0.775000 | 1.000000 | 0.500000 | 0.000000 | 0.458333 |
| multi_hop | raw | 0.210417 | 0.150000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 |
| multi_hop | rag | 0.602083 | 0.633333 | 0.250000 | 0.583333 | 0.750000 | 0.000000 |
| multi_hop | compiled | 0.579167 | 0.579167 | 0.500000 | 0.166667 | 0.500000 | 0.000000 |
| multi_hop | graph-compiled | 0.583333 | 0.585417 | 0.458333 | 0.250000 | 0.541667 | 0.335985 |
| negative_constraint | raw | 0.216667 | 0.150000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 |
| negative_constraint | rag | 0.733333 | 0.766667 | 0.333333 | 1.000000 | 0.666667 | 0.000000 |
| negative_constraint | compiled | 0.758333 | 0.758333 | 0.666667 | 0.500000 | 0.333333 | 0.000000 |
| negative_constraint | graph-compiled | 0.708333 | 0.716667 | 0.666667 | 0.333333 | 0.333333 | 0.484127 |
| observability | raw | 0.250000 | 0.150000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 |
| observability | rag | 0.675000 | 0.700000 | 0.500000 | 0.500000 | 0.500000 | 0.000000 |
| observability | compiled | 0.437500 | 0.487500 | 0.250000 | 0.000000 | 0.750000 | 0.000000 |
| observability | graph-compiled | 0.362500 | 0.400000 | 0.000000 | 0.000000 | 1.000000 | 0.292857 |
| security | raw | 0.225000 | 0.150000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 |
| security | rag | 0.937500 | 0.937500 | 1.000000 | 0.750000 | 0.000000 | 0.000000 |
| security | compiled | 0.937500 | 0.937500 | 1.000000 | 0.750000 | 0.000000 | 0.000000 |
| security | graph-compiled | 0.850000 | 0.850000 | 0.750000 | 0.750000 | 0.250000 | 0.527778 |
| version_conflict | raw | 0.233333 | 0.150000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 |
| version_conflict | rag | 0.900000 | 0.916667 | 1.000000 | 0.666667 | 0.000000 | 0.000000 |
| version_conflict | compiled | 0.858333 | 0.875000 | 1.000000 | 0.500000 | 0.000000 | 0.000000 |
| version_conflict | graph-compiled | 0.858333 | 0.875000 | 1.000000 | 0.500000 | 0.000000 | 0.390693 |

## Spanish Benchmark: Mock Provider

Source: `reports-es/metrics.json`

| mode | quality | certainty | citation IDs | claim support | expected support | unsupported | compression | workload | quality / 1k tokens | graph edge support | path coverage | multi-hop path |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 0.204167 | 0.131250 | 0.000000 | 0.000000 | 0.000000 | 1.000000 | 1.000000 | 1.485000 | 2.831369 | 0.000000 | 0.000000 | 0.000000 |
| rag | 0.531250 | 0.558333 | 1.000000 | 0.000000 | 0.708333 | 1.000000 | 1.000000 | 1.235000 | 7.450539 | 0.000000 | 0.000000 | 0.000000 |
| compiled | 0.853125 | 0.851042 | 1.000000 | 1.000000 | 0.479167 | 0.000000 | 1.671316 | 0.632917 | 19.710646 | 0.000000 | 0.000000 | 0.000000 |
| graph-compiled | 0.744792 | 0.760069 | 1.000000 | 0.680556 | 0.562500 | 0.319444 | 0.441240 | 1.704167 | 4.508906 | 0.791667 | 0.453212 | 0.500000 |

Interpretation:

- `compiled` clearly wins Spanish/mock quality, certainty, claim support, unsupported-claim rate, compression, workload, and quality per 1k tokens.
- `rag` has higher expected-claim support than `compiled`, but its generated claims are unsupported under the deterministic support metric.
- `graph-compiled` improves expected support over `compiled` in Spanish/mock, but degrades support, workload, compression, and efficiency.

### Spanish Complexity Stress

| mode | easy quality | medium quality | hard quality | medium retention | hard retention | degradation |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 0.210000 | 0.203571 | 0.200000 | 0.969386 | 0.952381 | 0.005000 |
| rag | 0.585000 | 0.535119 | 0.466667 | 0.914733 | 0.797721 | 0.059166 |
| compiled | 0.838333 | 0.873214 | 0.811667 | 1.041608 | 0.968192 | 0.013333 |
| graph-compiled | 0.858333 | 0.742262 | 0.638333 | 0.864772 | 0.743689 | 0.110000 |

Interpretation:

- `compiled` is robust under rising complexity in Spanish/mock.
- `compiled` hard retention is 0.968192, much better than RAG's 0.797721.
- `graph-compiled` again improves easy quality but loses medium/hard retention.

### Spanish Category Results

| category | mode | quality | certainty | claim support | expected support | unsupported | path coverage |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| contradiction | raw | 0.200000 | 0.150000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 |
| contradiction | rag | 0.433333 | 0.483333 | 0.000000 | 0.333333 | 1.000000 | 0.000000 |
| contradiction | compiled | 0.741667 | 0.791667 | 1.000000 | 0.166667 | 0.000000 | 0.000000 |
| contradiction | graph-compiled | 0.630556 | 0.675000 | 0.666667 | 0.166667 | 0.333333 | 0.462301 |
| direct | raw | 0.212500 | 0.150000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 |
| direct | rag | 0.581250 | 0.618750 | 0.000000 | 0.875000 | 1.000000 | 0.000000 |
| direct | compiled | 0.860417 | 0.885417 | 1.000000 | 0.541667 | 0.000000 | 0.000000 |
| direct | graph-compiled | 0.822917 | 0.860417 | 0.750000 | 0.791667 | 0.250000 | 0.642460 |
| insufficient_evidence | raw | 0.200000 | 0.000000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 |
| insufficient_evidence | rag | 0.600000 | 0.500000 | 0.000000 | 1.000000 | 1.000000 | 0.000000 |
| insufficient_evidence | compiled | 0.941667 | 0.808333 | 1.000000 | 0.833333 | 0.000000 | 0.000000 |
| insufficient_evidence | graph-compiled | 0.891667 | 0.769444 | 0.888889 | 0.833333 | 0.111111 | 0.504629 |
| multi_hop | raw | 0.200000 | 0.150000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 |
| multi_hop | rag | 0.537500 | 0.587500 | 0.000000 | 0.750000 | 1.000000 | 0.000000 |
| multi_hop | compiled | 0.864583 | 0.864583 | 1.000000 | 0.458333 | 0.000000 | 0.000000 |
| multi_hop | graph-compiled | 0.747917 | 0.777083 | 0.750000 | 0.458333 | 0.250000 | 0.314015 |
| negative_constraint | raw | 0.216667 | 0.150000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 |
| negative_constraint | rag | 0.575000 | 0.608333 | 0.000000 | 0.833333 | 1.000000 | 0.000000 |
| negative_constraint | compiled | 0.875000 | 0.875000 | 1.000000 | 0.500000 | 0.000000 | 0.000000 |
| negative_constraint | graph-compiled | 0.819444 | 0.841667 | 0.666667 | 0.833333 | 0.333333 | 0.472222 |
| observability | raw | 0.200000 | 0.150000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 |
| observability | rag | 0.475000 | 0.525000 | 0.000000 | 0.500000 | 1.000000 | 0.000000 |
| observability | compiled | 0.875000 | 0.875000 | 1.000000 | 0.500000 | 0.000000 | 0.000000 |
| observability | graph-compiled | 0.608333 | 0.641667 | 0.333333 | 0.500000 | 0.666667 | 0.585714 |
| security | raw | 0.200000 | 0.150000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 |
| security | rag | 0.600000 | 0.650000 | 0.000000 | 1.000000 | 1.000000 | 0.000000 |
| security | compiled | 0.937500 | 0.937500 | 1.000000 | 0.750000 | 0.000000 | 0.000000 |
| security | graph-compiled | 0.787500 | 0.820833 | 0.666667 | 0.750000 | 0.333334 | 0.472222 |
| version_conflict | raw | 0.200000 | 0.150000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 |
| version_conflict | rag | 0.433333 | 0.483333 | 0.000000 | 0.333333 | 1.000000 | 0.000000 |
| version_conflict | compiled | 0.758333 | 0.791667 | 1.000000 | 0.166667 | 0.000000 | 0.000000 |
| version_conflict | graph-compiled | 0.591667 | 0.636111 | 0.555555 | 0.166667 | 0.444445 | 0.205952 |

## Matrix Benchmark: Mock, Thinking Off

Source: `reports/matrix/metrics.json`, experiment `mock__think_off`

| mode | quality | certainty | claim support | expected support | unsupported | compression | workload | quality / 1k tokens | graph edge support | path coverage | multi-hop path |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 0.204167 | 0.131250 | 0.000000 | 0.000000 | 1.000000 | 1.000000 | 1.394167 | 3.259759 | 0.000000 | 0.000000 | 0.000000 |
| rag | 0.543403 | 0.570486 | 0.000000 | 0.756944 | 1.000000 | 1.000000 | 1.144167 | 8.708028 | 0.000000 | 0.000000 | 0.000000 |
| compiled | 0.869792 | 0.861458 | 1.000000 | 0.520833 | 0.000000 | 1.615971 | 0.601667 | 22.591608 | 0.000000 | 0.000000 | 0.000000 |
| graph-compiled | 0.691389 | 0.780139 | 0.766667 | 0.597222 | 0.233333 | 0.719910 | 0.927500 | 7.854446 | 0.875000 | 0.481600 | 0.500000 |

Interpretation:

- This matrix run confirms the same pattern seen in Spanish/mock.
- `compiled` is strongest for quality, certainty, support, workload, and efficiency.
- `graph-compiled` improves expected support over `compiled` but pays for it with more unsupported claims and lower efficiency.
- Thinking mode was off in this matrix. No conclusion about Gemma thinking mode can be drawn from this run.

## Pipeline Until Compiler

The implemented pipeline is:

```mermaid
flowchart LR
  A["Raw documents"] --> B["Ingestion"]
  B --> C["Retrieval"]
  C --> D["EvidenceBundle"]
  D --> E["Deterministic candidate extraction"]
  E --> F["Canonical compilation"]
  F --> G["Validation and contradiction scan"]
  G --> H["CompilationBundle"]
```

### 1. Raw Documents

The corpus lives under `examples/corpus` or language-specific example corpora. Documents are project-like Markdown/text files describing release gates, schema requirements, benchmark requirements, UI traceability, security, contradictions, and operational notes.

The raw corpus is deliberately small but structured enough to test:

- direct lookup;
- insufficient evidence;
- version conflicts;
- contradiction handling;
- multi-hop questions;
- negative constraints;
- observability and traceability;
- security requirements.

### 2. Ingestion

Ingestion reads files from the corpus and builds a local corpus index.

Expected output:

- document records;
- chunk records;
- source URI;
- document ID;
- chunk ID;
- title;
- section path;
- span start/end;
- text;
- metadata.

The intent is to preserve enough source information so every downstream claim can be traced back to a chunk and source span.

### 3. Retrieval

Retrieval creates query-specific evidence from the indexed corpus. The current implementation supports lexical retrieval and SQLite-backed retrieval.

Retrieval output is not just text. It becomes an `EvidenceBundle`, with:

- `request_id`;
- normalized query;
- rewritten/subqueries;
- route taken;
- retrieval confidence;
- evidence sufficiency;
- conflict flag;
- evidence items;
- debug information.

Each evidence item includes:

- `evidence_id`;
- `doc_id`;
- `chunk_id`;
- `source_uri`;
- `title`;
- `section_path`;
- `span_start`;
- `span_end`;
- `text`;
- metadata;
- retrieval scores;
- retrieval path;
- safety flags.

This matters because the compiler does not accept anonymous text as sufficient support. It needs evidence IDs and spans.

### 4. Deterministic Candidate Extraction

The compiler extracts candidate claims from retrieved evidence using deterministic or deterministic-core logic. This satisfies the non-degradation requirement that a free-form LLM cannot be the primary canonization arbiter.

Candidate extraction identifies claim-like statements such as:

- requirements;
- locations;
- blockers;
- release gates;
- benchmark expectations;
- contradiction/version-conflict markers;
- insufficient-evidence conditions;
- Spanish and English phrasing variants.

The output is internal candidate material that is later converted into exact upstream-compatible GSP artifacts before reports are written.

### 5. Canonical Compilation

Canonical compilation converts evidence-backed candidates into a `CompilationBundle`.

Current compiler responsibilities:

- normalize claim text;
- create canonical entities;
- create frames from candidates;
- attach `provenance.support`;
- attach evidence IDs and source IDs;
- attach span information;
- compute deterministic support hashes;
- infer frame validation state;
- create relations when deterministic signals justify them;
- build contradiction clusters when conflicting frames/relations are present.

Critical invariant:

- A frame without `provenance.support` is invalid.
- A bundle that declares conflict in frames/relations but does not reflect it in `validation.contradiction_clusters` is invalid.

These guards exist because the project must demonstrate traceable semantic compilation, not just nicer prompt formatting.

### 6. Validation and Contradiction Scan

The project validates intermediate artifacts against the canonical upstream GSP schemas from:

`../gsp_gemma_portfolio_slice_fix_04/gsp_gemma_portfolio_slice/upstream_gsp_exact/core/gsp`

The implementation does not define reduced public schemas to replace upstream GSP. It uses upstream as the authority.

Validation includes:

- upstream hash verification;
- schema registry validation;
- fixture replay;
- JSON Schema validation;
- provenance guard;
- contradiction guard.

The compiler is therefore expected to produce valid GSP-shaped output, not an informal local approximation.

## Where the Current Compiler Helps

The current compiler helps most when the problem is:

- citation validity;
- removing unsupported generated claims;
- reducing model workload;
- reducing prompt token burden;
- forcing abstention when evidence is insufficient;
- making answer provenance inspectable;
- improving quality per input token.

This is visible in Spanish/mock and matrix/mock:

- `compiled` support rate reaches 1.0.
- `compiled` unsupported-claim rate reaches 0.0.
- `compiled` workload is approximately half of RAG.
- `compiled` quality per 1k tokens is more than twice RAG.

In English/Ollama, the compiler improves support and efficiency but loses total quality to RAG. The likely reason is coverage: RAG exposes more raw material, while the compiler sometimes selects too few or incomplete claim cards for harder questions.

## Where the Current Compiler Fails

Main failure modes:

- Expected-claim support is lower than RAG in English/Ollama.
- Hard-question retention drops for `compiled` and `graph-compiled`.
- Some categories, especially observability and multi-hop in English/Ollama, are under-covered.
- Graph paths are sometimes passed to the model without enough corresponding claim-card grounding.
- Graph packet selection can increase input tokens instead of reducing them.

These are engineering issues in extraction, coverage selection, and graph budget control. They do not invalidate the architecture, but they show the next real work.

## Detailed Annex: `graph-compiled`

`graph-compiled` is an experimental annex to the main compiler. Its goal is to test whether an offline semantic graph can help a small LLM reason over relationships without receiving the full graph.

The intended design is:

```mermaid
flowchart LR
  A["Corpus"] --> B["Offline graph build"]
  B --> C["Rich provenance graph in SQLite"]
  C --> D["Query-time graph retrieval"]
  D --> E["Compact Graph Task Packet"]
  E --> F["Small model answer"]
```

The principle is important:

- The offline graph may be rich and expensive to build.
- The runtime packet sent to the LLM must be small, simple, and directly useful.
- The LLM should not traverse a giant graph. It should receive a compact route through the relevant graph.

### Offline Graph Construction

Implemented in `src/gspgemma/graph/pipeline.py`.

The graph build starts from the corpus index:

1. Build a corpus-wide evidence bundle using all chunks.
2. Run `compile_evidence` over that evidence bundle.
3. Convert compiled entities, frames, evidence items, documents, and relations into graph nodes/edges.
4. Persist graph nodes, graph edges, and metadata into SQLite.
5. Write graph inspection reports.

Graph version:

`gspgemma-semantic-graph-v1`

### Graph Nodes

Current node types:

| node type | source |
| --- | --- |
| `document` | ingested document metadata |
| `evidence` | evidence items/chunks |
| `entity` | canonical entities from compilation |
| `claim` | compiled frames |

Every node must include:

- `node_id`;
- `node_type`;
- `label`;
- `text`;
- token set;
- score;
- `support_hash`;
- `provenance.support`;
- metadata.

The graph builder raises an error if a node lacks provenance support.

### Graph Edges

Current supported edge types:

- `supports`;
- `contradicts`;
- `depends_on`;
- `same_as`;
- `corefers_with`;
- `precedes`.

Current generated edge families:

| edge family | relation | meaning |
| --- | --- | --- |
| document to evidence | `supports` | Document contains/supports an evidence chunk. |
| claim to evidence | `supports` | A compiled frame is supported by an evidence item. |
| claim to entity | `depends_on` | A frame argument points to a canonical entity. |
| compilation relations | e.g. `contradicts` | Relations emitted by the compilation bundle. |
| lexical/source paths | `depends_on` | Claim-to-claim edges inferred from shared source or lexical overlap. |

Every edge must include:

- `edge_id`;
- `edge_type`;
- source node;
- target node;
- confidence;
- `support_hash`;
- `provenance.support`;
- metadata.

The graph builder raises an error if an edge lacks provenance support.

### SQLite Graph Store

The graph is persisted into:

- `graph_nodes`;
- `graph_edges`;
- `graph_metadata`.

The SQLite graph is internal implementation infrastructure. It is not currently a new upstream GSP public schema.

### Query-Time Graph Retrieval

`graph_retrieve(query, db_path, token_budget=420, max_claims=3, max_paths=3)` loads the graph and performs deterministic query-time selection.

The retrieval algorithm:

1. Normalize query tokens.
2. Activate claim/entity/concept/evidence nodes with token overlap.
3. Score activated nodes with:
   - query overlap;
   - support score;
   - simple centrality from adjacency count.
4. Select top claim nodes.
5. Rank neighboring edges around selected claims.
6. Prefer useful relation types:
   - `contradicts`;
   - `depends_on`;
   - claim targets;
   - entity/concept targets.
7. Penalize raw evidence targets in path selection.
8. Emit compact path cards.
9. Emit conflict cards for selected contradictions.
10. Trim selected content if token estimate exceeds budget.

### Graph Task Packet

The model does not receive the whole graph. It receives a compact `graph_task_packet`.

Current packet fields:

- `objective`;
- `claim_cards`;
- `path_cards`;
- `conflict_cards`;
- `activated_node_count`;
- `selected_node_count`;
- `selected_edge_count`;
- `token_estimate`;
- `instruction`.

Claim cards are intended to be the primary factual source. Path cards are connectors, not standalone evidence.

The graph prompt explicitly says:

- answer primarily from `claim_cards`;
- use `path_cards` only to connect claim cards, resolve multi-hop questions, or surface conflicts;
- every factual sentence must cite an evidence ID from mandatory citations;
- do not infer beyond the graph packet.

### Evidence Remapping

The offline graph may reference corpus-wide evidence IDs. Query-time projection remaps those IDs into the current query `EvidenceBundle` where source spans overlap.

This is necessary because benchmark citation validity is measured against the query evidence bundle, not the global graph build.

### Graph Metrics

Graph-specific metrics are reported only for `graph-compiled`:

- `graph_edge_support_rate`;
- `path_coverage`;
- `multi_hop_path_success`;
- `graph_node_recall`;
- `contradiction_surface_rate`.

The current graph metrics show that graph evidence exists and is traceable, but the answer quality does not yet improve over `compiled`.

### Current Graph-Compiled Findings

What works:

- Graph nodes and edges carry provenance.
- Edge support rate is high.
- Path cards are generated.
- Multi-hop path cards appear in half of multi-hop cases.
- Contradiction/conflict cards can be surfaced.
- The UI/report layer can inspect graph packets.

What does not work well enough:

- The graph packet is often larger than the compiled packet.
- Path cards can increase model workload.
- Some graph-retrieved claims lack valid query evidence after remapping.
- Path coverage does not guarantee expected-claim coverage.
- The graph can introduce extra claims that reduce support rate.
- The current small model does not reliably convert path cards into better final answers.

### Professional Assessment of Graph-Compiled

The graph direction is architecturally sound, but the current implementation is not yet the correct final form.

The correct target is not "send a graph to the LLM". The correct target is:

1. Build a rich graph offline.
2. Use the graph to select better evidence and claim cards.
3. Send the LLM a small, task-shaped packet.
4. Keep path cards as routing/explanation aids, not as answer material.
5. Measure whether the packet improves quality, support, speed, and token efficiency.

The present `graph-compiled` implementation proves steps 1, 3, and part of 4. It still needs stronger step 2.

## Recommended Next Work

Priority 1: Improve compiled coverage.

- Select claim cards by expected-claim coverage, not only local relevance.
- Add more English and Spanish extraction patterns.
- Include one extra quote per claim for multi-hop queries.
- Penalize answer packets that omit required source diversity.

Priority 2: Fix graph budget selection.

- Make graph retrieval query-aware by coverage delta, not just overlap/centrality.
- Include a path only if it connects two selected claim cards or resolves a conflict.
- Do not allow path cards with empty query evidence IDs into the prompt.
- Set a stricter graph packet token budget.
- Prefer fewer, higher-confidence paths over broad adjacency.

Priority 3: Improve graph as a post-RAG layer.

- Let RAG retrieve candidate evidence first.
- Use the offline graph to expand or re-rank evidence.
- Compile the final answer packet from the graph-enhanced evidence set.
- Treat graph output as a selector and validator, not as free-form context.

Priority 4: Add richer evaluation.

- Add answer quality by complexity, support, certainty, and token efficiency in the visible UI.
- Add before/after prompt inspection for every mode.
- Add "what reached the model" panels for raw, RAG, compiled, and graph-compiled.
- Add optional semantic similarity as a secondary metric, without replacing deterministic validation.

Priority 5: Re-run publication benchmarks.

- Regenerate all reports after repo separation.
- Run Ollama/LM Studio with the intended Gemma model.
- Run mock provider for CI.
- Run Spanish and English datasets.
- Record thinking mode on/off if the selected Gemma runtime exposes it.

## Bottom Line

The current best production story is:

- RAG retrieves relevant material.
- GSP compilation turns that material into validated, cited, lower-workload claim cards.
- The small model gets less ambiguous input and produces more supportable answers.

The graph annex is promising but not finished:

- It should remain an experimental layer until it improves expected-claim coverage without increasing unsupported claims or prompt workload.
- The next implementation step should make graph retrieval act as a precise selector for better compiled packets, not as an additional context format competing with compiled.
