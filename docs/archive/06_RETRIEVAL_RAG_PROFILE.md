> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# GSP-Gemma Compiler — Retrieval/RAG Profile current package

> This file is an implementation profile only. Authoritative canon: `upstream_gsp_exact/core/gsp/spec/02-RETRIEVAL-RAG.md` and exact schemas under `upstream_gsp_exact/core/gsp/schemas/`.


## 1. Role inside this slice

Retrieval/RAG is not the answering module. It is the grounding module that produces an auditable `EvidenceBundle` for the `micro-extractor`.

The module ends before Semantic Compilation.

```text
Corpus
  -> structure-aware parsing
  -> candidate generation
  -> hybrid retrieval
  -> fusion
  -> curation / packing
  -> EvidenceBundle
  -> micro-extractor
```

## 2. Non-negotiable rules

1. The retriever must not return only a top-k chunk list.
2. Every evidence item must preserve source, document ID, chunk ID, section path and locator/span where available.
3. Retrieval must optimize smallest sufficient evidence, not maximum context.
4. The module must separate retrieval confidence from final answer confidence.
5. The module must support lexical retrieval in the MVP.
6. Dense retrieval may be optional in CI, but the interface must allow it.
7. Curated evidence must preserve conflict flags and low-trust flags where detectable.

## 3. MVP retrieval architecture

### 3.1 Ingestion

MVP formats:

- Markdown;
- TXT.

Preserve:

- source path;
- heading hierarchy;
- paragraph boundaries;
- chunk index;
- stable IDs.

### 3.2 Chunking

The default chunker must be structure-aware:

```text
heading -> subsection -> paragraph block -> chunk
```

Fixed-size splitting must not be the only policy.

MVP target:

- 150-450 words per chunk;
- no blind overlap unless needed;
- section headings injected as parent context.

### 3.3 Candidate generation

MVP:

- BM25 or SQLite FTS5 lexical retrieval;
- optional dense retrieval;
- deterministic fallback when dense model is unavailable.

Phase 2:

- dense embeddings via local sentence-transformer;
- optional BGE-M3/E5 family;
- optional reranker.

### 3.4 Fusion

Default MVP:

```text
RRF(candidate) = sum(1 / (k + rank_i))
```

Use RRF because it is robust without a dev set.

Phase 2 may add learned convex fusion if a representative dev set exists.

### 3.5 Evidence curation

The packer must select evidence by:

- relevance;
- coverage;
- diversity;
- source trust;
- redundancy penalty;
- token budget.

It must not concatenate top-k blindly.

## 4. EvidenceBundle minimum fields

Each evidence item must include:

```yaml
evidence_id: string
doc_id: string
chunk_id: string
source_uri: string
section_path: list[string]
text: string
scores:
  lexical: optional[float]
  dense: optional[float]
  fusion: float
retrieval_path:
  channels: list[string]
flags:
  duplicate_group: optional[string]
  conflict_group: optional[string]
  low_trust: bool
  likely_injected: bool
```

The local schema may be lighter than upstream, but the semantic meaning must remain compatible.

## 5. Corrective retrieval policy

MVP corrective retrieval is optional but the design must expose gates:

- low retrieval confidence;
- low subquery coverage;
- high redundancy;
- conflict detected;
- no evidence above threshold.

Corrective actions may include:

- query rewrite;
- decomposition;
- changed lexical/dense weights;
- higher candidate depth.

Do not activate corrective loops unconditionally.

## 6. Security / robustness minimum

The retriever must flag likely prompt injection patterns inside retrieved content. Examples:

- `ignore previous instructions`;
- `system prompt`;
- `developer message`;
- instructions addressed to the model rather than document content.

The module must preserve those chunks only as evidence if relevant, but mark them with `likely_injected: true`.

## 7. Evaluation metrics

Minimum retrieval metrics for the portfolio benchmark:

- evidence recall proxy against `relevant_sources`;
- retrieval precision@k;
- redundancy ratio;
- source coverage;
- evidence token count;
- compression ratio versus raw context.

## 8. Deferred advanced features

Do not include in MVP unless time permits:

- ColBERT-style multi-vector retrieval;
- SPLADE;
- OCR/layout-aware PDF parsing;
- table-aware retrieval;
- graph retrieval;
- learned fusion;
- LLM reranking.

These remain documented as future work.


## Non-degradation addendum

The Retrieval MVP may start with BM25 + local dense retrieval, but it must still emit the exact upstream `EvidenceBundle` schema. It may not output a plain list of chunks as its public artifact.

Required preservation:

- `normalized_query`, `rewritten_queries`, `subqueries`, `route_taken`;
- `retrieval_confidence`, `evidence_sufficiency`, `conflicts_present`;
- per-evidence provenance: document, chunk, source URI, section/page/span when available;
- per-channel scores and retrieval path;
- flags for duplicates, conflict group, low trust and likely injection;
- debug block with corrective-loop metadata.

Capabilities such as multi-vector retrieval, hierarchy route, ACL filtering or corrective retrieval may be implemented later only if their absence is explicit in reports and does not change the `EvidenceBundle` contract.
