# GSP-Gemma Benchmark

- Status: pass
- Provider: ollama
- Checked rows: 72

## Aggregate By Mode

| mode | input tokens | citation validity | unsupported claim rate | compression | contradictions |
| --- | ---: | ---: | ---: | ---: | ---: |
| raw | 63.583333 | 0.0 | 1.0 | 1.0 | 0.083333 |
| rag | 63.583333 | 1.0 | 0.0 | 1.0 | 0.083333 |
| compiled | 27.541667 | 0.791667 | 0.208333 | 10.695536 | 0.083333 |

## Aggregate By Category

| category | mode | citation validity | unsupported claim rate | compression | contradictions |
| --- | --- | ---: | ---: | ---: | ---: |
| contradiction | raw | 0.0 | 1.0 | 1.0 | 0.666667 |
| contradiction | rag | 1.0 | 0.0 | 1.0 | 0.666667 |
| contradiction | compiled | 1.0 | 0.0 | 3.84 | 0.666667 |
| direct | raw | 0.0 | 1.0 | 1.0 | 0.0 |
| direct | rag | 1.0 | 0.0 | 1.0 | 0.0 |
| direct | compiled | 1.0 | 0.0 | 2.042904 | 0.0 |
| insufficient_evidence | raw | 0.0 | 1.0 | 1.0 | 0.0 |
| insufficient_evidence | rag | 1.0 | 0.0 | 1.0 | 0.0 |
| insufficient_evidence | compiled | 1.0 | 0.0 | 3.685029 | 0.0 |
| multi_hop | raw | 0.0 | 1.0 | 1.0 | 0.0 |
| multi_hop | rag | 1.0 | 0.0 | 1.0 | 0.0 |
| multi_hop | compiled | 0.5 | 0.5 | 15.900783 | 0.0 |
| negative_constraint | raw | 0.0 | 1.0 | 1.0 | 0.0 |
| negative_constraint | rag | 1.0 | 0.0 | 1.0 | 0.0 |
| negative_constraint | compiled | 0.666667 | 0.333333 | 1.713564 | 0.0 |
| observability | raw | 0.0 | 1.0 | 1.0 | 0.0 |
| observability | rag | 1.0 | 0.0 | 1.0 | 0.0 |
| observability | compiled | 0.5 | 0.5 | 39.34375 | 0.0 |
| security | raw | 0.0 | 1.0 | 1.0 | 0.0 |
| security | rag | 1.0 | 0.0 | 1.0 | 0.0 |
| security | compiled | 1.0 | 0.0 | 1.785294 | 0.0 |
| version_conflict | raw | 0.0 | 1.0 | 1.0 | 0.0 |
| version_conflict | rag | 1.0 | 0.0 | 1.0 | 0.0 |
| version_conflict | compiled | 0.666667 | 0.333333 | 24.981417 | 0.0 |
