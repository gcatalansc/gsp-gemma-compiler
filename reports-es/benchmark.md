# GSP-Gemma Benchmark

- Status: pass
- Provider: ollama
- Model: gemma2:2b
- Thinking: off
- Checked rows: 72

## Executive Interpretation

- Compiled quality delta vs RAG: -0.048264.
- Compiled hard-complexity retention delta vs RAG: -0.446525.
- Compiled workload: 0.632917; compression: 1.671316; support per 100 input tokens: 1.933848.

## GSP Scope Overview

| dimension | raw | rag | compiled | compiled delta |
| --- | ---: | ---: | ---: | ---: |
| quality | 0.210417 | 0.79375 | 0.745486 | -0.048264 |
| certainty | 0.13125 | 0.793056 | 0.730903 | -0.062153 |
| small-model efficiency | n/a | n/a | 0.714618 | n/a |
| thinking overhead | n/a | n/a | 0.0 | n/a |

## Aggregate By Mode

| mode | quality | certainty | input tokens | citation IDs | claim support | unsupported | compression | workload | contradictions | thinking overhead |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 0.210417 | 0.13125 | 73.083333 | 0.0 | 0.0 | 1.0 | 1.0 | 1.485 | 0.041667 | 0.0 |
| rag | 0.79375 | 0.793056 | 73.083333 | 1.0 | 0.75 | 0.25 | 1.0 | 1.235 | 0.041667 | 0.0 |
| compiled | 0.745486 | 0.730903 | 57.875 | 0.875 | 0.770833 | 0.229167 | 1.671316 | 0.632917 | 0.041667 | 0.0 |

## Complexity Stress Test

| mode | easy quality | medium quality | hard quality | medium retention | hard retention | degradation rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 0.24 | 0.2 | 0.21 | 0.833333 | 0.875 | 0.015 |
| rag | 0.8 | 0.816071 | 0.725 | 1.020089 | 0.90625 | 0.0375 |
| compiled | 0.848333 | 0.835714 | 0.39 | 0.985125 | 0.459725 | 0.229166 |

## Aggregate By Difficulty

| difficulty | mode | quality | certainty | claim support | expected support | workload |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| easy | raw | 0.24 | 0.15 | 0.0 | 0.0 | 1.434 |
| easy | rag | 0.8 | 0.81 | 0.6 | 0.8 | 1.184 |
| easy | compiled | 0.848333 | 0.858333 | 1.0 | 0.433333 | 0.438 |
| medium | raw | 0.2 | 0.128571 | 0.0 | 0.0 | 1.488571 |
| medium | rag | 0.816071 | 0.81131 | 0.785714 | 0.630952 | 1.238571 |
| medium | compiled | 0.835714 | 0.825 | 0.892857 | 0.535714 | 0.675714 |
| hard | raw | 0.21 | 0.12 | 0.0 | 0.0 | 1.526 |
| hard | rag | 0.725 | 0.725 | 0.8 | 0.3 | 1.276 |
| hard | compiled | 0.39 | 0.34 | 0.2 | 0.2 | 0.708 |

## Aggregate By Category

| category | mode | quality | certainty | citation IDs | claim support | expected support | unsupported | compression | workload |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| contradiction | raw | 0.2 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.596667 |
| contradiction | rag | 0.672222 | 0.716667 | 1.0 | 0.666667 | 0.333333 | 0.333333 | 1.0 | 1.346667 |
| contradiction | compiled | 0.591667 | 0.591667 | 0.666667 | 0.666667 | 0.166667 | 0.333333 | 1.536356 | 0.73 |
| direct | raw | 0.2375 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.455 |
| direct | rag | 0.8375 | 0.85 | 1.0 | 0.75 | 0.75 | 0.25 | 1.0 | 1.205 |
| direct | compiled | 0.872917 | 0.885417 | 1.0 | 1.0 | 0.541667 | 0.0 | 1.838324 | 0.49 |
| insufficient_evidence | raw | 0.216667 | 0.0 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.47 |
| insufficient_evidence | rag | 0.958333 | 0.808333 | 1.0 | 1.0 | 0.833333 | 0.0 | 1.0 | 1.22 |
| insufficient_evidence | compiled | 0.783333 | 0.65 | 1.0 | 0.666667 | 0.666667 | 0.333333 | 0.963784 | 0.9 |
| multi_hop | raw | 0.175 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.45 |
| multi_hop | rag | 0.620833 | 0.658333 | 1.0 | 0.5 | 0.333333 | 0.5 | 1.0 | 1.2 |
| multi_hop | compiled | 0.5625 | 0.5625 | 0.75 | 0.375 | 0.375 | 0.625 | 0.765436 | 0.965 |
| negative_constraint | raw | 0.233333 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.416667 |
| negative_constraint | rag | 0.725 | 0.725 | 1.0 | 0.333333 | 0.833333 | 0.666667 | 1.0 | 1.166667 |
| negative_constraint | compiled | 0.875 | 0.875 | 1.0 | 1.0 | 0.5 | 0.0 | 2.710584 | 0.336667 |
| observability | raw | 0.25 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.45 |
| observability | rag | 0.875 | 0.875 | 1.0 | 1.0 | 0.5 | 0.0 | 1.0 | 1.2 |
| observability | compiled | 0.875 | 0.875 | 1.0 | 1.0 | 0.5 | 0.0 | 1.996875 | 0.41 |
| security | raw | 0.15 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.44 |
| security | rag | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 0.0 | 1.0 | 1.19 |
| security | compiled | 0.9375 | 0.9375 | 1.0 | 1.0 | 0.75 | 0.0 | 1.865497 | 0.42 |
| version_conflict | raw | 0.216667 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.596667 |
| version_conflict | rag | 0.8 | 0.833333 | 1.0 | 1.0 | 0.333333 | 0.0 | 1.0 | 1.346667 |
| version_conflict | compiled | 0.591667 | 0.591667 | 0.666667 | 0.666667 | 0.166667 | 0.333333 | 2.113208 | 0.603333 |

## Small Model Efficiency

| mode | supported claims / 100 tokens | quality / input token | noise filtering gain | direct answer | efficiency score | semantic support |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 0.0 | 0.0 | 0.0 | 0.916667 | 0.304542 | 0.0 |
| rag | 1.142317 | 1.03815 | 0.0 | 1.0 | 0.656625 | 0.0 |
| compiled | 1.933848 | 1.911203 | 0.216554 | 1.0 | 0.714618 | 0.0 |
