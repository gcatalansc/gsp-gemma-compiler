# GSP-Gemma Benchmark

- Status: pass
- Provider: ollama
- Checked rows: 72

## Aggregate By Mode

| mode | input tokens | citation IDs | claim support | unsupported | compression | contradictions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 63.583333 | 0.0 | 0.041667 | 0.958333 | 1.0 | 0.083333 |
| rag | 63.583333 | 1.0 | 0.677083 | 0.322917 | 1.0 | 0.083333 |
| compiled | 54.333333 | 1.0 | 0.770833 | 0.229167 | 1.615971 | 0.083333 |

## Small Model Efficiency

| mode | supported claims / 100 tokens | quality / input token | noise filtering gain | prompt workload | direct answer | efficiency score | semantic support |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| raw | 0.0 | 0.071839 | 0.0 | 1.394167 | 0.958333 | 0.329729 | 0.0 |
| rag | 1.199902 | 1.072619 | 0.0 | 1.144167 | 0.958333 | 0.621917 | 0.0 |
| compiled | 2.058037 | 2.117033 | 0.142314 | 0.601667 | 1.0 | 0.712632 | 0.0 |

## Aggregate By Category

| category | mode | citation IDs | claim support | unsupported | compression | contradictions |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| contradiction | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.666667 |
| contradiction | rag | 1.0 | 0.416667 | 0.583333 | 1.0 | 0.666667 |
| contradiction | compiled | 1.0 | 0.666667 | 0.333333 | 1.214803 | 0.666667 |
| direct | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |
| direct | rag | 1.0 | 1.0 | 0.0 | 1.0 | 0.0 |
| direct | compiled | 1.0 | 1.0 | 0.0 | 2.283763 | 0.0 |
| insufficient_evidence | raw | 0.0 | 0.333333 | 0.666667 | 1.0 | 0.0 |
| insufficient_evidence | rag | 1.0 | 1.0 | 0.0 | 1.0 | 0.0 |
| insufficient_evidence | compiled | 1.0 | 1.0 | 0.0 | 1.580314 | 0.0 |
| multi_hop | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |
| multi_hop | rag | 1.0 | 0.25 | 0.75 | 1.0 | 0.0 |
| multi_hop | compiled | 1.0 | 0.5 | 0.5 | 1.069414 | 0.0 |
| negative_constraint | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |
| negative_constraint | rag | 1.0 | 0.333333 | 0.666667 | 1.0 | 0.0 |
| negative_constraint | compiled | 1.0 | 0.666667 | 0.333333 | 2.538762 | 0.0 |
| observability | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |
| observability | rag | 1.0 | 0.5 | 0.5 | 1.0 | 0.0 |
| observability | compiled | 1.0 | 0.25 | 0.75 | 1.565848 | 0.0 |
| security | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |
| security | rag | 1.0 | 1.0 | 0.0 | 1.0 | 0.0 |
| security | compiled | 1.0 | 1.0 | 0.0 | 1.948246 | 0.0 |
| version_conflict | raw | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |
| version_conflict | rag | 1.0 | 1.0 | 0.0 | 1.0 | 0.0 |
| version_conflict | compiled | 1.0 | 1.0 | 0.0 | 0.780256 | 0.0 |
