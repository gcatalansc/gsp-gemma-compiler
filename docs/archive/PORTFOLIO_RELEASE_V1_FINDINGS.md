> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# Portfolio Release V1 - Evidence And Claim Boundary

Date: 2026-07-14

## Supported Claim

GSP is useful as a selective safety layer after retrieval when the query requires
auditing noisy evidence, resolving current/legacy conflict, or producing a
citation-bound multi-stage answer. It is not a universal replacement for RAG.

## Canonical Result

Gemma 4 E2B over 20 natural questions and a corpus containing authoritative text,
obsolete notes, duplicates, lexical distractors, and contradictions:

| Mode | quality | content | expected support | claim support | unsupported | total tokens | pipeline ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| RAG | 0.729405 | 0.677931 | 0.314286 | 0.825000 | 0.175000 | 668.75 | 5696.99 |
| forced compiled | 0.716348 | 0.598626 | 0.271428 | 0.934975 | 0.065025 | 1573.80 | 6863.33 |
| router auto | 0.751565 | 0.651447 | 0.271428 | 0.937500 | 0.062500 | 982.85 | 5884.51 |

The router uses query features, evidence noise signals, contradiction metadata, and
the compiled sufficiency gate. It does not consume `expected_claims` or benchmark
scores.

## Interpretation

- The strongest effect is safety: unsupported claims fall by 64% relative to RAG.
- Aggregate quality rises by 0.022 with routing, not with forced compiled.
- Content-only quality remains 0.026 below RAG.
- Routing costs 47% more model tokens but only 3.3% more total latency in this run.
- Earlier token-efficiency claims based on projected context tokens are obsolete;
  only provider prompt/output totals are valid for release claims.

## What A Recruiter Should Inspect

1. `release_rows.jsonl`: query, evidence, prompt, answer, citations, metrics, and selector decisions.
2. `REPORT_ROUTER_RELEASE_EVALUATION.md`: every routing decision and reason.
3. `prompt_lineage_report.json`: prompt lineage and hashes.
4. Human A/B review output once two technical reviewers complete it.
5. Exact upstream contract, fixture, provenance, and contradiction gates.

## Limitations

- One model family is canonical in this release: Gemma 4 E2B.
- Thinking mode timed out at 180 seconds during the current smoke; the release uses thinking off.
- The deterministic content evaluator is lexical and remains a diagnostic proxy.
- Human review and independent expected-claims review are not yet complete.
- Graph-compiled is paused.
