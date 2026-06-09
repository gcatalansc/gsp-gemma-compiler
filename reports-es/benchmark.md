# GSP-Gemma Benchmark

- Status: pass
- Provider: mock
- Model: mock
- Thinking: off
- Checked rows: 96

## Executive Interpretation

- Compiled quality delta vs RAG: 0.321875.
- Graph-compiled quality delta vs compiled: -0.219722.
- Compiled hard-complexity retention delta vs RAG: 0.170471.
- Graph-compiled hard-retention delta vs compiled: -0.242846.
- Compiled workload: 0.632917; compression: 1.671316; support per 100 input tokens: 2.316908.
- Graph path coverage: 0.433968; edge support: 0.916667; quality per 1k tokens: 7.035011.

## GSP Scope Overview

| dimension | raw | rag | compiled | graph-compiled | graph delta |
| --- | ---: | ---: | ---: | ---: | ---: |
| quality | 0.204167 | 0.53125 | 0.853125 | 0.633403 | -0.219722 |
| certainty | 0.13125 | 0.558333 | 0.851042 | 0.744236 | -0.106806 |
| small-model efficiency | n/a | n/a | 0.817743 | 0.520675 | n/a |
| thinking overhead | n/a | n/a | 0.0 | n/a | n/a |
| graph path coverage | n/a | n/a | n/a | 0.433968 | n/a |

## Aggregate By Mode

| mode | quality | certainty | input tokens | citation IDs | claim support | unsupported | compression | workload | contradictions | thinking overhead |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 0.204167 | 0.13125 | 73.083333 | 0.0 | 0.0 | 1.0 | 1.0 | 1.485 | 0.041667 | 0.0 |
| rag | 0.53125 | 0.558333 | 73.083333 | 1.0 | 0.0 | 1.0 | 1.0 | 1.235 | 0.041667 | 0.0 |
| compiled | 0.853125 | 0.851042 | 57.875 | 1.0 | 1.0 | 0.0 | 1.671316 | 0.632917 | 0.041667 | 0.0 |
| graph-compiled | 0.633403 | 0.744236 | 91.25 | 1.0 | 0.675 | 0.325 | 0.806839 | 0.936667 | 0.041667 | 0.0 |

## Complexity Stress Test

| mode | easy quality | medium quality | hard quality | medium retention | hard retention | degradation rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 0.21 | 0.203571 | 0.2 | 0.969386 | 0.952381 | 0.005 |
| rag | 0.585 | 0.535119 | 0.466667 | 0.914733 | 0.797721 | 0.059166 |
| compiled | 0.838333 | 0.873214 | 0.811667 | 1.041608 | 0.968192 | 0.013333 |
| graph-compiled | 0.723333 | 0.640119 | 0.524667 | 0.884958 | 0.725346 | 0.099333 |

## Aggregate By Difficulty

| difficulty | mode | quality | certainty | claim support | expected support | workload |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| easy | raw | 0.21 | 0.15 | 0.0 | 0.0 | 1.434 |
| easy | rag | 0.585 | 0.625 | 0.0 | 0.9 | 1.184 |
| easy | compiled | 0.838333 | 0.858333 | 1.0 | 0.433333 | 0.438 |
| easy | graph-compiled | 0.723333 | 0.849333 | 0.76 | 0.733333 | 0.912 |
| medium | raw | 0.203571 | 0.128571 | 0.0 | 0.0 | 1.488571 |
| medium | rag | 0.535119 | 0.560119 | 0.0 | 0.726191 | 1.238571 |
| medium | compiled | 0.873214 | 0.8625 | 1.0 | 0.535714 | 0.675714 |
| medium | graph-compiled | 0.640119 | 0.746548 | 0.685714 | 0.511905 | 0.936429 |
| hard | raw | 0.2 | 0.12 | 0.0 | 0.0 | 1.526 |
| hard | rag | 0.466667 | 0.486667 | 0.0 | 0.466667 | 1.276 |
| hard | compiled | 0.811667 | 0.811667 | 1.0 | 0.366667 | 0.708 |
| hard | graph-compiled | 0.524667 | 0.632667 | 0.56 | 0.266667 | 0.962 |

## Aggregate By Category

| category | mode | quality | certainty | citation IDs | claim support | expected support | unsupported | compression | workload |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| contradiction | raw | 0.2 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.596667 |
| contradiction | rag | 0.433333 | 0.483333 | 1.0 | 0.0 | 0.333333 | 1.0 | 1.0 | 1.346667 |
| contradiction | compiled | 0.741667 | 0.791667 | 1.0 | 1.0 | 0.166667 | 0.0 | 1.536356 | 0.73 |
| contradiction | graph-compiled | 0.551667 | 0.698333 | 1.0 | 0.733333 | 0.166667 | 0.266667 | 0.855874 | 1.006667 |
| direct | raw | 0.2125 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.455 |
| direct | rag | 0.58125 | 0.61875 | 1.0 | 0.0 | 0.875 | 1.0 | 1.0 | 1.205 |
| direct | compiled | 0.860417 | 0.885417 | 1.0 | 1.0 | 0.541667 | 0.0 | 1.838324 | 0.49 |
| direct | graph-compiled | 0.679167 | 0.811667 | 1.0 | 0.7 | 0.666667 | 0.3 | 0.800502 | 0.9075 |
| insufficient_evidence | raw | 0.2 | 0.0 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.47 |
| insufficient_evidence | rag | 0.6 | 0.5 | 1.0 | 0.0 | 1.0 | 1.0 | 1.0 | 1.22 |
| insufficient_evidence | compiled | 0.941667 | 0.808333 | 1.0 | 1.0 | 0.833333 | 0.0 | 0.963784 | 0.9 |
| insufficient_evidence | graph-compiled | 0.72 | 0.696667 | 1.0 | 0.8 | 0.666667 | 0.2 | 0.809028 | 0.923333 |
| multi_hop | raw | 0.2 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.45 |
| multi_hop | rag | 0.5375 | 0.5875 | 1.0 | 0.0 | 0.75 | 1.0 | 1.0 | 1.2 |
| multi_hop | compiled | 0.864583 | 0.864583 | 1.0 | 1.0 | 0.458333 | 0.0 | 0.765436 | 0.965 |
| multi_hop | graph-compiled | 0.64875 | 0.77375 | 1.0 | 0.8 | 0.375 | 0.2 | 0.724766 | 0.9875 |
| negative_constraint | raw | 0.216667 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.416667 |
| negative_constraint | rag | 0.575 | 0.608333 | 1.0 | 0.0 | 0.833333 | 1.0 | 1.0 | 1.166667 |
| negative_constraint | compiled | 0.875 | 0.875 | 1.0 | 1.0 | 0.5 | 0.0 | 2.710584 | 0.336667 |
| negative_constraint | graph-compiled | 0.751667 | 0.865 | 1.0 | 0.733333 | 0.833333 | 0.266667 | 0.828114 | 0.836667 |
| observability | raw | 0.2 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.45 |
| observability | rag | 0.475 | 0.525 | 1.0 | 0.0 | 0.5 | 1.0 | 1.0 | 1.2 |
| observability | compiled | 0.875 | 0.875 | 1.0 | 1.0 | 0.5 | 0.0 | 1.996875 | 0.41 |
| observability | graph-compiled | 0.58 | 0.7 | 1.0 | 0.5 | 0.5 | 0.5 | 0.722504 | 0.985 |
| security | raw | 0.2 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.44 |
| security | rag | 0.6 | 0.65 | 1.0 | 0.0 | 1.0 | 1.0 | 1.0 | 1.19 |
| security | compiled | 0.9375 | 0.9375 | 1.0 | 1.0 | 0.75 | 0.0 | 1.865497 | 0.42 |
| security | graph-compiled | 0.6725 | 0.7975 | 1.0 | 0.6 | 0.75 | 0.4 | 0.771354 | 0.915 |
| version_conflict | raw | 0.2 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.596667 |
| version_conflict | rag | 0.433333 | 0.483333 | 1.0 | 0.0 | 0.333333 | 1.0 | 1.0 | 1.346667 |
| version_conflict | compiled | 0.758333 | 0.791667 | 1.0 | 1.0 | 0.166667 | 0.0 | 2.113208 | 0.603333 |
| version_conflict | graph-compiled | 0.438333 | 0.581667 | 1.0 | 0.4 | 0.166667 | 0.6 | 0.932105 | 0.933333 |

## Small Model Efficiency

| mode | supported claims / 100 tokens | quality / input token | noise filtering gain | direct answer | efficiency score | semantic support |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 0.0 | 0.0 | 0.0 | 1.0 | 0.312875 | 0.0 |
| rag | 0.0 | 0.0 | 0.0 | 1.0 | 0.319125 | 0.0 |
| compiled | 2.316908 | 2.316908 | 0.207034 | 1.0 | 0.817743 | 0.0 |
| graph-compiled | 3.707063 | 0.741413 | -0.193027 | 0.0 | 0.520675 | 0.0 |
