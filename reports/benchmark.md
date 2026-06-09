# GSP-Gemma Benchmark

- Status: pass
- Provider: ollama
- Checked rows: 72

## Aggregate By Mode

| mode | input tokens | citation IDs | claim support | unsupported | compression | contradictions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 63.583333 | 0.0 | 0.041667 | 0.958333 | 1.0 | 0.083333 |
| rag | 63.583333 | 1.0 | 0.677083 | 0.322917 | 1.0 | 0.083333 |
| compiled | 37.166667 | 0.958333 | 0.75 | 0.25 | 1.809689 | 0.083333 |

## Aggregate By Category

| category | mode | citation IDs | claim support | unsupported | compression | contradictions |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| contradiction | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.666667 |
| contradiction | rag | 1.0 | 0.416667 | 0.583333 | 1.0 | 0.666667 |
| contradiction | compiled | 1.0 | 0.666667 | 0.333333 | 1.99644 | 0.666667 |
| direct | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |
| direct | rag | 1.0 | 1.0 | 0.0 | 1.0 | 0.0 |
| direct | compiled | 1.0 | 1.0 | 0.0 | 1.662441 | 0.0 |
| insufficient_evidence | raw | 0.0 | 0.333333 | 0.666667 | 1.0 | 0.0 |
| insufficient_evidence | rag | 1.0 | 1.0 | 0.0 | 1.0 | 0.0 |
| insufficient_evidence | compiled | 1.0 | 1.0 | 0.0 | 1.601805 | 0.0 |
| multi_hop | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |
| multi_hop | rag | 1.0 | 0.25 | 0.75 | 1.0 | 0.0 |
| multi_hop | compiled | 1.0 | 0.5 | 0.5 | 2.258175 | 0.0 |
| negative_constraint | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |
| negative_constraint | rag | 1.0 | 0.333333 | 0.666667 | 1.0 | 0.0 |
| negative_constraint | compiled | 1.0 | 0.333333 | 0.666667 | 1.62169 | 0.0 |
| observability | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |
| observability | rag | 1.0 | 0.5 | 0.5 | 1.0 | 0.0 |
| observability | compiled | 0.5 | 0.5 | 0.5 | 1.745967 | 0.0 |
| security | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |
| security | rag | 1.0 | 1.0 | 0.0 | 1.0 | 0.0 |
| security | compiled | 1.0 | 1.0 | 0.0 | 1.785294 | 0.0 |
| version_conflict | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |
| version_conflict | rag | 1.0 | 1.0 | 0.0 | 1.0 | 0.0 |
| version_conflict | compiled | 1.0 | 1.0 | 0.0 | 1.675912 | 0.0 |
