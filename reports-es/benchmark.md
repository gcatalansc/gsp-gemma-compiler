# GSP-Gemma Benchmark

- Status: pass
- Provider: mock
- Model: mock
- Thinking: off
- Checked rows: 96

## Executive Interpretation

- Compiled quality delta vs RAG: 0.321875.
- Graph-compiled quality delta vs compiled: -0.108333.
- Compiled hard-complexity retention delta vs RAG: 0.170471.
- Graph-compiled hard-retention delta vs compiled: -0.224503.
- Compiled workload: 0.632917; compression: 1.671316; support per 100 input tokens: 2.316908.
- Graph path coverage: 0.453212; edge support: 0.791667; quality per 1k tokens: 4.508906.

## GSP Scope Overview

| dimension | raw | rag | compiled | graph-compiled | graph delta |
| --- | ---: | ---: | ---: | ---: | ---: |
| quality | 0.204167 | 0.53125 | 0.853125 | 0.744792 | -0.108333 |
| certainty | 0.13125 | 0.558333 | 0.851042 | 0.760069 | -0.090973 |
| small-model efficiency | n/a | n/a | 0.817743 | 0.586156 | n/a |
| thinking overhead | n/a | n/a | 0.0 | n/a | n/a |
| graph path coverage | n/a | n/a | n/a | 0.453212 | n/a |

## Aggregate By Mode

| mode | quality | certainty | input tokens | citation IDs | claim support | unsupported | compression | workload | contradictions | thinking overhead |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 0.204167 | 0.13125 | 73.083333 | 0.0 | 0.0 | 1.0 | 1.0 | 1.485 | 0.041667 | 0.0 |
| rag | 0.53125 | 0.558333 | 73.083333 | 1.0 | 0.0 | 1.0 | 1.0 | 1.235 | 0.041667 | 0.0 |
| compiled | 0.853125 | 0.851042 | 57.875 | 1.0 | 1.0 | 0.0 | 1.671316 | 0.632917 | 0.041667 | 0.0 |
| graph-compiled | 0.744792 | 0.760069 | 168.0 | 1.0 | 0.680556 | 0.319444 | 0.44124 | 1.704167 | 0.041667 | 0.0 |

## Complexity Stress Test

| mode | easy quality | medium quality | hard quality | medium retention | hard retention | degradation rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 0.21 | 0.203571 | 0.2 | 0.969386 | 0.952381 | 0.005 |
| rag | 0.585 | 0.535119 | 0.466667 | 0.914733 | 0.797721 | 0.059166 |
| compiled | 0.838333 | 0.873214 | 0.811667 | 1.041608 | 0.968192 | 0.013333 |
| graph-compiled | 0.858333 | 0.742262 | 0.638333 | 0.864772 | 0.743689 | 0.11 |

## Aggregate By Difficulty

| difficulty | mode | quality | certainty | claim support | expected support | workload |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| easy | raw | 0.21 | 0.15 | 0.0 | 0.0 | 1.434 |
| easy | rag | 0.585 | 0.625 | 0.0 | 0.9 | 1.184 |
| easy | compiled | 0.838333 | 0.858333 | 1.0 | 0.433333 | 0.438 |
| easy | graph-compiled | 0.858333 | 0.888333 | 0.8 | 0.833333 | 1.538 |
| medium | raw | 0.203571 | 0.128571 | 0.0 | 0.0 | 1.488571 |
| medium | rag | 0.535119 | 0.560119 | 0.0 | 0.726191 | 1.238571 |
| medium | compiled | 0.873214 | 0.8625 | 1.0 | 0.535714 | 0.675714 |
| medium | graph-compiled | 0.742262 | 0.754167 | 0.690476 | 0.535714 | 1.705714 |
| hard | raw | 0.2 | 0.12 | 0.0 | 0.0 | 1.526 |
| hard | rag | 0.466667 | 0.486667 | 0.0 | 0.466667 | 1.276 |
| hard | compiled | 0.811667 | 0.811667 | 1.0 | 0.366667 | 0.708 |
| hard | graph-compiled | 0.638333 | 0.648334 | 0.533333 | 0.366667 | 1.866 |

## Aggregate By Category

| category | mode | quality | certainty | citation IDs | claim support | expected support | unsupported | compression | workload |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| contradiction | raw | 0.2 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.596667 |
| contradiction | rag | 0.433333 | 0.483333 | 1.0 | 0.0 | 0.333333 | 1.0 | 1.0 | 1.346667 |
| contradiction | compiled | 0.741667 | 0.791667 | 1.0 | 1.0 | 0.166667 | 0.0 | 1.536356 | 0.73 |
| contradiction | graph-compiled | 0.630556 | 0.675 | 1.0 | 0.666667 | 0.166667 | 0.333333 | 0.475363 | 1.783333 |
| direct | raw | 0.2125 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.455 |
| direct | rag | 0.58125 | 0.61875 | 1.0 | 0.0 | 0.875 | 1.0 | 1.0 | 1.205 |
| direct | compiled | 0.860417 | 0.885417 | 1.0 | 1.0 | 0.541667 | 0.0 | 1.838324 | 0.49 |
| direct | graph-compiled | 0.822917 | 0.860417 | 1.0 | 0.75 | 0.791667 | 0.25 | 0.452675 | 1.575 |
| insufficient_evidence | raw | 0.2 | 0.0 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.47 |
| insufficient_evidence | rag | 0.6 | 0.5 | 1.0 | 0.0 | 1.0 | 1.0 | 1.0 | 1.22 |
| insufficient_evidence | compiled | 0.941667 | 0.808333 | 1.0 | 1.0 | 0.833333 | 0.0 | 0.963784 | 0.9 |
| insufficient_evidence | graph-compiled | 0.891667 | 0.769444 | 1.0 | 0.888889 | 0.833333 | 0.111111 | 0.394719 | 1.893333 |
| multi_hop | raw | 0.2 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.45 |
| multi_hop | rag | 0.5375 | 0.5875 | 1.0 | 0.0 | 0.75 | 1.0 | 1.0 | 1.2 |
| multi_hop | compiled | 0.864583 | 0.864583 | 1.0 | 1.0 | 0.458333 | 0.0 | 0.765436 | 0.965 |
| multi_hop | graph-compiled | 0.747917 | 0.777083 | 1.0 | 0.75 | 0.458333 | 0.25 | 0.361522 | 1.96 |
| negative_constraint | raw | 0.216667 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.416667 |
| negative_constraint | rag | 0.575 | 0.608333 | 1.0 | 0.0 | 0.833333 | 1.0 | 1.0 | 1.166667 |
| negative_constraint | compiled | 0.875 | 0.875 | 1.0 | 1.0 | 0.5 | 0.0 | 2.710584 | 0.336667 |
| negative_constraint | graph-compiled | 0.819444 | 0.841667 | 1.0 | 0.666667 | 0.833333 | 0.333333 | 0.481204 | 1.406667 |
| observability | raw | 0.2 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.45 |
| observability | rag | 0.475 | 0.525 | 1.0 | 0.0 | 0.5 | 1.0 | 1.0 | 1.2 |
| observability | compiled | 0.875 | 0.875 | 1.0 | 1.0 | 0.5 | 0.0 | 1.996875 | 0.41 |
| observability | graph-compiled | 0.608333 | 0.641667 | 1.0 | 0.333333 | 0.5 | 0.666667 | 0.445844 | 1.6 |
| security | raw | 0.2 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.44 |
| security | rag | 0.6 | 0.65 | 1.0 | 0.0 | 1.0 | 1.0 | 1.0 | 1.19 |
| security | compiled | 0.9375 | 0.9375 | 1.0 | 1.0 | 0.75 | 0.0 | 1.865497 | 0.42 |
| security | graph-compiled | 0.7875 | 0.820833 | 1.0 | 0.666667 | 0.75 | 0.333334 | 0.440309 | 1.59 |
| version_conflict | raw | 0.2 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.596667 |
| version_conflict | rag | 0.433333 | 0.483333 | 1.0 | 0.0 | 0.333333 | 1.0 | 1.0 | 1.346667 |
| version_conflict | compiled | 0.758333 | 0.791667 | 1.0 | 1.0 | 0.166667 | 0.0 | 2.113208 | 0.603333 |
| version_conflict | graph-compiled | 0.591667 | 0.636111 | 1.0 | 0.555555 | 0.166667 | 0.444445 | 0.502272 | 1.71 |

## Small Model Efficiency

| mode | supported claims / 100 tokens | quality / input token | noise filtering gain | direct answer | efficiency score | semantic support |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 0.0 | 0.0 | 0.0 | 1.0 | 0.312875 | 0.0 |
| rag | 0.0 | 0.0 | 0.0 | 1.0 | 0.319125 | 0.0 |
| compiled | 2.316908 | 2.316908 | 0.207034 | 1.0 | 0.817743 | 0.0 |
| graph-compiled | 1.217611 | 0.40587 | -0.940169 | 1.0 | 0.586156 | 0.0 |
