> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# Compiled Prompt Compaction Decision

Date: 2026-07-14

## Decision

Keep `legacy` as the release default. Retain `compact` as an explicit ablation via
`--compiled-prompt-style compact`.

## Evidence

Gemma 4 E2B, three noisy-natural questions, RAG/compiled, thinking off:

| compiled prompt | quality | content | support | unsupported | prompt tokens | total tokens | pipeline ms | quality/1k total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| legacy | 0.769498 | 0.665324 | 0.962963 | 0.037037 | 1898.67 | 2175.00 | 8429.25 | 0.358261 |
| compact-v2 | 0.699822 | 0.560623 | 0.958333 | 0.041667 | 721.33 | 970.33 | 7450.93 | 0.726352 |

Compact-v2 removes the repeated slot/unit/blueprint/card/binding representations.
Each fact appears once as a citation-bound answer unit. It preserves support and
roughly doubles measured token efficiency, but the deterministic evaluator gives
lower direct-answer/content scores because two outputs use prose instead of bullets.

## Promotion Gate

Promote compact only when a blind human review shows no material preference loss
and a 20-question run keeps:

- quality within 0.02 of legacy;
- claim support >= 0.93;
- unsupported <= 0.08;
- total provider tokens at least 35% lower than legacy.
