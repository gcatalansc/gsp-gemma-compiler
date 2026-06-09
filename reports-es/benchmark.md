# GSP-Gemma Benchmark

- Status: pass
- Provider: ollama
- Checked rows: 72

## Aggregate By Mode

| mode | input tokens | citation IDs | claim support | unsupported | compression | contradictions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 73.083333 | 0.0 | 0.0 | 1.0 | 1.0 | 0.041667 |
| rag | 73.083333 | 1.0 | 0.75 | 0.25 | 1.0 | 0.041667 |
| compiled | 57.875 | 0.875 | 0.770833 | 0.229167 | 1.671316 | 0.041667 |

## Small Model Efficiency

| mode | supported claims / 100 tokens | quality / input token | noise filtering gain | prompt workload | direct answer | efficiency score | semantic support |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 0.0 | 0.0 | 0.0 | 1.485 | 0.916667 | 0.304542 | 0.0 |
| rag | 1.142317 | 1.03815 | 0.0 | 1.235 | 1.0 | 0.656625 | 0.0 |
| compiled | 1.933848 | 1.911203 | 0.216554 | 0.632917 | 1.0 | 0.714618 | 0.0 |

## Aggregate By Category

| category | mode | citation IDs | claim support | unsupported | compression | contradictions |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| contradiction | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.333333 |
| contradiction | rag | 1.0 | 0.666667 | 0.333333 | 1.0 | 0.333333 |
| contradiction | compiled | 0.666667 | 0.666667 | 0.333333 | 1.536356 | 0.333333 |
| direct | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |
| direct | rag | 1.0 | 0.75 | 0.25 | 1.0 | 0.0 |
| direct | compiled | 1.0 | 1.0 | 0.0 | 1.838324 | 0.0 |
| insufficient_evidence | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |
| insufficient_evidence | rag | 1.0 | 1.0 | 0.0 | 1.0 | 0.0 |
| insufficient_evidence | compiled | 1.0 | 0.666667 | 0.333333 | 0.963784 | 0.0 |
| multi_hop | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |
| multi_hop | rag | 1.0 | 0.5 | 0.5 | 1.0 | 0.0 |
| multi_hop | compiled | 0.75 | 0.375 | 0.625 | 0.765436 | 0.0 |
| negative_constraint | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |
| negative_constraint | rag | 1.0 | 0.333333 | 0.666667 | 1.0 | 0.0 |
| negative_constraint | compiled | 1.0 | 1.0 | 0.0 | 2.710584 | 0.0 |
| observability | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |
| observability | rag | 1.0 | 1.0 | 0.0 | 1.0 | 0.0 |
| observability | compiled | 1.0 | 1.0 | 0.0 | 1.996875 | 0.0 |
| security | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |
| security | rag | 1.0 | 1.0 | 0.0 | 1.0 | 0.0 |
| security | compiled | 1.0 | 1.0 | 0.0 | 1.865497 | 0.0 |
| version_conflict | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |
| version_conflict | rag | 1.0 | 1.0 | 0.0 | 1.0 | 0.0 |
| version_conflict | compiled | 0.666667 | 0.666667 | 0.333333 | 2.113208 | 0.0 |
