# GSP-Gemma Benchmark

- Status: pass
- Provider: ollama
- Model: gemma4:e2b
- Thinking: off
- Checked rows: 40

## Executive Interpretation

- Compiled quality delta vs RAG: -0.013057.
- Graph-compiled quality delta vs compiled: -0.716348.
- Compiled hard-complexity retention delta vs RAG: 0.0.
- Graph-compiled hard-retention delta vs compiled: 0.0.
- Compiled workload: 1.1765; compression: 3.35093; support per 100 input tokens: 4.036243.
- Graph path coverage: 0.0; edge support: 0.0; quality per 1k tokens: 0.0.
- `answer_unit_coverage_rate` measures executable-plan compliance. RAG: `N/A` because RAG does not emit answer_units; the JSON legacy value remains numeric for compatibility.

## GSP Scope Overview

| dimension | raw | rag | compiled | graph-compiled | graph delta |
| --- | ---: | ---: | ---: | ---: | ---: |
| quality | 0.0 | 0.729405 | 0.716348 | 0.0 | -0.716348 |
| certainty | 0.0 | 0.767321 | 0.795098 | 0.0 | -0.795098 |
| small-model efficiency | n/a | n/a | 0.78746 | 0.0 | n/a |
| thinking overhead | n/a | n/a | 0.0 | n/a | n/a |
| graph path coverage | n/a | n/a | n/a | 0.0 | n/a |

## Aggregate By Mode

| mode | quality | certainty | input tokens | citation IDs | claim support | unsupported | compression | workload | contradictions | thinking overhead |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| rag | 0.729405 | 0.767321 | 225.0 | 1.0 | 0.825 | 0.175 | 1.0 | 2.85 | 1.0 | 0.0 |
| compiled | 0.716348 | 0.795098 | 102.65 | 1.0 | 0.934975 | 0.065025 | 3.35093 | 1.1765 | 1.0 | 0.0 |
| graph-compiled | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |

## Complexity Stress Test

| mode | easy quality | medium quality | hard quality | medium retention | hard retention | degradation rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| rag | 0.0 | 0.0 | 0.729405 | 0.0 | 0.0 | 0.0 |
| compiled | 0.0 | 0.0 | 0.716348 | 0.0 | 0.0 | 0.0 |
| graph-compiled | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |

## Aggregate By Difficulty

| difficulty | mode | quality | certainty | claim support | expected support | workload |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| hard | raw | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| hard | rag | 0.729405 | 0.767321 | 0.825 | 0.314286 | 2.85 |
| hard | compiled | 0.716348 | 0.795098 | 0.934975 | 0.271428 | 1.1765 |
| hard | graph-compiled | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |

## Aggregate By Category

| category | mode | quality | certainty | citation IDs | claim support | expected support | unsupported | compression | workload |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| development | raw | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| development | rag | 0.729405 | 0.767321 | 1.0 | 0.825 | 0.314286 | 0.175 | 1.0 | 2.85 |
| development | compiled | 0.716348 | 0.795098 | 1.0 | 0.934975 | 0.271428 | 0.065025 | 3.35093 | 1.1765 |
| development | graph-compiled | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |

## Small Model Efficiency

| mode | supported claims / 100 tokens | quality / input token | noise filtering gain | direct answer | efficiency score | semantic support |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| rag | 0.488889 | 0.366666 | 0.0 | 0.95 | 0.66625 | 0.0 |
| compiled | 4.036243 | 1.447627 | 0.525522 | 0.55 | 0.78746 | 0.0 |
| graph-compiled | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
