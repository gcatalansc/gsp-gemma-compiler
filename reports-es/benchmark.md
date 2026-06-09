# GSP-Gemma Benchmark

- Status: pass
- Provider: ollama
- Checked rows: 72

## Aggregate By Mode

| mode | input tokens | citation validity | unsupported claim rate | compression | contradictions |
| --- | ---: | ---: | ---: | ---: | ---: |
| raw | 73.083333 | 0.0 | 1.0 | 1.0 | 0.041667 |
| rag | 73.083333 | 1.0 | 0.0 | 1.0 | 0.041667 |
| compiled | 39.041667 | 0.708333 | 0.291667 | 11.263041 | 0.041667 |

## Aggregate By Category

| category | mode | citation validity | unsupported claim rate | compression | contradictions |
| --- | --- | ---: | ---: | ---: | ---: |
| contradiction | raw | 0.0 | 1.0 | 1.0 | 0.333333 |
| contradiction | rag | 1.0 | 0.0 | 1.0 | 0.333333 |
| contradiction | compiled | 0.333333 | 0.666667 | 31.355556 | 0.333333 |
| direct | raw | 0.0 | 1.0 | 1.0 | 0.0 |
| direct | rag | 1.0 | 0.0 | 1.0 | 0.0 |
| direct | compiled | 0.5 | 0.5 | 15.143116 | 0.0 |
| insufficient_evidence | raw | 0.0 | 1.0 | 1.0 | 0.0 |
| insufficient_evidence | rag | 1.0 | 0.0 | 1.0 | 0.0 |
| insufficient_evidence | compiled | 1.0 | 0.0 | 2.234951 | 0.0 |
| multi_hop | raw | 0.0 | 1.0 | 1.0 | 0.0 |
| multi_hop | rag | 1.0 | 0.0 | 1.0 | 0.0 |
| multi_hop | compiled | 0.5 | 0.5 | 1.380601 | 0.0 |
| negative_constraint | raw | 0.0 | 1.0 | 1.0 | 0.0 |
| negative_constraint | rag | 1.0 | 0.0 | 1.0 | 0.0 |
| negative_constraint | compiled | 1.0 | 0.0 | 3.358801 | 0.0 |
| observability | raw | 0.0 | 1.0 | 1.0 | 0.0 |
| observability | rag | 1.0 | 0.0 | 1.0 | 0.0 |
| observability | compiled | 1.0 | 0.0 | 2.213725 | 0.0 |
| security | raw | 0.0 | 1.0 | 1.0 | 0.0 |
| security | rag | 1.0 | 0.0 | 1.0 | 0.0 |
| security | compiled | 1.0 | 0.0 | 1.262545 | 0.0 |
| version_conflict | raw | 0.0 | 1.0 | 1.0 | 0.0 |
| version_conflict | rag | 1.0 | 0.0 | 1.0 | 0.0 |
| version_conflict | compiled | 0.666667 | 0.333333 | 28.805882 | 0.0 |
