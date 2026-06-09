# GSP-Gemma Benchmark

- Status: pass
- Provider: ollama
- Checked rows: 72

## Aggregate By Mode

| mode | input tokens | citation IDs | claim support | unsupported | compression | contradictions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 73.083333 | 0.0 | 0.0 | 1.0 | 1.0 | 0.041667 |
| rag | 73.083333 | 1.0 | 0.75 | 0.25 | 1.0 | 0.041667 |
| compiled | 38.916667 | 0.916667 | 0.6875 | 0.3125 | 2.151376 | 0.041667 |

## Aggregate By Category

| category | mode | citation IDs | claim support | unsupported | compression | contradictions |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| contradiction | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.333333 |
| contradiction | rag | 1.0 | 0.666667 | 0.333333 | 1.0 | 0.333333 |
| contradiction | compiled | 0.666667 | 0.666667 | 0.333333 | 3.072713 | 0.333333 |
| direct | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |
| direct | rag | 1.0 | 0.75 | 0.25 | 1.0 | 0.0 |
| direct | compiled | 1.0 | 0.75 | 0.25 | 1.783424 | 0.0 |
| insufficient_evidence | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |
| insufficient_evidence | rag | 1.0 | 1.0 | 0.0 | 1.0 | 0.0 |
| insufficient_evidence | compiled | 1.0 | 0.666667 | 0.333333 | 1.647622 | 0.0 |
| multi_hop | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |
| multi_hop | rag | 1.0 | 0.5 | 0.5 | 1.0 | 0.0 |
| multi_hop | compiled | 0.75 | 0.375 | 0.625 | 1.530873 | 0.0 |
| negative_constraint | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |
| negative_constraint | rag | 1.0 | 0.333333 | 0.666667 | 1.0 | 0.0 |
| negative_constraint | compiled | 1.0 | 1.0 | 0.0 | 2.260399 | 0.0 |
| observability | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |
| observability | rag | 1.0 | 1.0 | 0.0 | 1.0 | 0.0 |
| observability | compiled | 1.0 | 1.0 | 0.0 | 1.794787 | 0.0 |
| security | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |
| security | rag | 1.0 | 1.0 | 0.0 | 1.0 | 0.0 |
| security | compiled | 1.0 | 0.5 | 0.5 | 1.409679 | 0.0 |
| version_conflict | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |
| version_conflict | rag | 1.0 | 1.0 | 0.0 | 1.0 | 0.0 |
| version_conflict | compiled | 1.0 | 0.666667 | 0.333333 | 3.6749 | 0.0 |
