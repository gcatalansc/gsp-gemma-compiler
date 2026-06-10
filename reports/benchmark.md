# GSP-Gemma Benchmark

- Status: pass
- Provider: ollama
- Model: gemma2:2b
- Thinking: off
- Checked rows: 96

## Executive Interpretation

- Compiled quality delta vs RAG: -0.041319.
- Graph-compiled quality delta vs compiled: -0.028125.
- Compiled hard-complexity retention delta vs RAG: -0.253499.
- Graph-compiled hard-retention delta vs compiled: -0.043025.
- Compiled workload: 0.601667; compression: 1.615971; support per 100 input tokens: 2.058037.
- Graph path coverage: 0.463134; edge support: 0.861111; quality per 1k tokens: 4.642137.

## GSP Scope Overview

| dimension | raw | rag | compiled | graph-compiled | graph delta |
| --- | ---: | ---: | ---: | ---: | ---: |
| quality | 0.239236 | 0.804861 | 0.763542 | 0.735417 | -0.028125 |
| certainty | 0.152083 | 0.807465 | 0.760417 | 0.733681 | -0.026736 |
| small-model efficiency | n/a | n/a | 0.712632 | 0.591682 | n/a |
| thinking overhead | n/a | n/a | 0.0 | n/a | n/a |
| graph path coverage | n/a | n/a | n/a | 0.463134 | n/a |

## Aggregate By Mode

| mode | quality | certainty | input tokens | citation IDs | claim support | unsupported | compression | workload | contradictions | thinking overhead |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 0.239236 | 0.152083 | 63.583333 | 0.0 | 0.041667 | 0.958333 | 1.0 | 1.394167 | 0.083333 | 0.0 |
| rag | 0.804861 | 0.807465 | 63.583333 | 1.0 | 0.677083 | 0.322917 | 1.0 | 1.144167 | 0.083333 | 0.0 |
| compiled | 0.763542 | 0.760417 | 54.333333 | 1.0 | 0.770833 | 0.229167 | 1.615971 | 0.601667 | 0.083333 | 0.0 |
| graph-compiled | 0.735417 | 0.733681 | 161.583333 | 1.0 | 0.694444 | 0.305556 | 0.397598 | 1.644167 | 0.083333 | 0.0 |

## Complexity Stress Test

| mode | easy quality | medium quality | hard quality | medium retention | hard retention | degradation rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 0.215 | 0.229762 | 0.29 | 1.06866 | 1.348837 | 0.0 |
| rag | 0.861667 | 0.776786 | 0.826667 | 0.901492 | 0.959381 | 0.0175 |
| compiled | 0.85 | 0.791071 | 0.6 | 0.930672 | 0.705882 | 0.125 |
| graph-compiled | 0.875 | 0.741071 | 0.58 | 0.846938 | 0.662857 | 0.1475 |

## Aggregate By Difficulty

| difficulty | mode | quality | certainty | claim support | expected support | workload |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| easy | raw | 0.215 | 0.15 | 0.0 | 0.0 | 1.38 |
| easy | rag | 0.861667 | 0.871667 | 0.8 | 0.766667 | 1.13 |
| easy | compiled | 0.85 | 0.85 | 1.0 | 0.4 | 0.484 |
| easy | graph-compiled | 0.875 | 0.875 | 1.0 | 0.5 | 1.592 |
| medium | raw | 0.229762 | 0.128571 | 0.0 | 0.0 | 1.417143 |
| medium | rag | 0.776786 | 0.78125 | 0.589286 | 0.785714 | 1.167143 |
| medium | compiled | 0.791071 | 0.771429 | 0.821429 | 0.464286 | 0.617857 |
| medium | graph-compiled | 0.741071 | 0.725595 | 0.690476 | 0.464286 | 1.656429 |
| hard | raw | 0.29 | 0.22 | 0.2 | 0.0 | 1.344 |
| hard | rag | 0.826667 | 0.816667 | 0.8 | 0.666667 | 1.094 |
| hard | compiled | 0.6 | 0.64 | 0.4 | 0.4 | 0.674 |
| hard | graph-compiled | 0.58 | 0.615 | 0.4 | 0.3 | 1.662 |

## Aggregate By Category

| category | mode | quality | certainty | citation IDs | claim support | expected support | unsupported | compression | workload |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| contradiction | raw | 0.208333 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.363333 |
| contradiction | rag | 0.691667 | 0.754167 | 1.0 | 0.416667 | 0.833333 | 0.583333 | 1.0 | 1.113333 |
| contradiction | compiled | 0.761111 | 0.786111 | 1.0 | 0.666667 | 0.611111 | 0.333333 | 1.214803 | 0.57 |
| contradiction | graph-compiled | 0.688889 | 0.722222 | 1.0 | 0.444444 | 0.666667 | 0.555556 | 0.353248 | 1.646667 |
| direct | raw | 0.21875 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.405 |
| direct | rag | 0.927083 | 0.927083 | 1.0 | 1.0 | 0.708333 | 0.0 | 1.0 | 1.155 |
| direct | compiled | 0.875 | 0.875 | 1.0 | 1.0 | 0.5 | 0.0 | 2.283763 | 0.5475 |
| direct | graph-compiled | 0.875 | 0.875 | 1.0 | 1.0 | 0.5 | 0.0 | 0.413925 | 1.6475 |
| insufficient_evidence | raw | 0.366667 | 0.166667 | 0.0 | 0.333333 | 0.0 | 0.666667 | 1.0 | 1.39 |
| insufficient_evidence | rag | 1.0 | 0.85 | 1.0 | 1.0 | 1.0 | 0.0 | 1.0 | 1.14 |
| insufficient_evidence | compiled | 0.875 | 0.775 | 1.0 | 1.0 | 0.5 | 0.0 | 1.580314 | 0.543333 |
| insufficient_evidence | graph-compiled | 0.875 | 0.775 | 1.0 | 1.0 | 0.5 | 0.0 | 0.417181 | 1.556667 |
| multi_hop | raw | 0.210417 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.3625 |
| multi_hop | rag | 0.602083 | 0.633333 | 1.0 | 0.25 | 0.583333 | 0.75 | 1.0 | 1.1125 |
| multi_hop | compiled | 0.579167 | 0.579167 | 1.0 | 0.5 | 0.166667 | 0.5 | 1.069414 | 0.81 |
| multi_hop | graph-compiled | 0.583333 | 0.585417 | 1.0 | 0.458333 | 0.25 | 0.541667 | 0.352733 | 1.78 |
| negative_constraint | raw | 0.216667 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.386667 |
| negative_constraint | rag | 0.733333 | 0.766667 | 1.0 | 0.333333 | 1.0 | 0.666667 | 1.0 | 1.136667 |
| negative_constraint | compiled | 0.758333 | 0.758333 | 1.0 | 0.666667 | 0.5 | 0.333333 | 2.538762 | 0.32 |
| negative_constraint | graph-compiled | 0.708333 | 0.716667 | 1.0 | 0.666667 | 0.333333 | 0.333333 | 0.42303 | 1.52 |
| observability | raw | 0.25 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.405 |
| observability | rag | 0.675 | 0.7 | 1.0 | 0.5 | 0.5 | 0.5 | 1.0 | 1.155 |
| observability | compiled | 0.4375 | 0.4875 | 1.0 | 0.25 | 0.0 | 0.75 | 1.565848 | 0.51 |
| observability | graph-compiled | 0.3625 | 0.4 | 1.0 | 0.0 | 0.0 | 1.0 | 0.420625 | 1.57 |
| security | raw | 0.225 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.405 |
| security | rag | 0.9375 | 0.9375 | 1.0 | 1.0 | 0.75 | 0.0 | 1.0 | 1.155 |
| security | compiled | 0.9375 | 0.9375 | 1.0 | 1.0 | 0.75 | 0.0 | 1.948246 | 0.39 |
| security | graph-compiled | 0.85 | 0.85 | 1.0 | 0.75 | 0.75 | 0.25 | 0.436611 | 1.52 |
| version_conflict | raw | 0.233333 | 0.15 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | 1.45 |
| version_conflict | rag | 0.9 | 0.916667 | 1.0 | 1.0 | 0.666667 | 0.0 | 1.0 | 1.2 |
| version_conflict | compiled | 0.858333 | 0.875 | 1.0 | 1.0 | 0.5 | 0.0 | 0.780256 | 0.97 |
| version_conflict | graph-compiled | 0.858333 | 0.875 | 1.0 | 1.0 | 0.5 | 0.0 | 0.393622 | 1.8 |

## Small Model Efficiency

| mode | supported claims / 100 tokens | quality / input token | noise filtering gain | direct answer | efficiency score | semantic support |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 0.0 | 0.071839 | 0.0 | 0.958333 | 0.329729 | 0.0 |
| rag | 1.199902 | 1.072619 | 0.0 | 0.958333 | 0.621917 | 0.0 |
| compiled | 2.058037 | 2.117033 | 0.142314 | 1.0 | 0.712632 | 0.0 |
| graph-compiled | 0.493737 | 0.437974 | -1.040102 | 1.0 | 0.591682 | 0.0 |
