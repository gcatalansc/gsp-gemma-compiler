# GSP-Gemma Benchmark Matrix

- Status: pass
- Provider: ollama
- Checked rows: 144
- Skipped experiments: 4

## GSP Scope By Experiment

| experiment | quality compiled | certainty compiled | hard retention compiled | thinking overhead | thinking quality gain |
| --- | ---: | ---: | ---: | ---: | ---: |
| gemma2_2b__think_off | 0.763542 | 0.760417 | 0.705882 | 0.0 | 0.0 |
| gemma3_4b__think_off | 0.786806 | 0.787153 | 0.758824 | 0.0 | 0.0 |

## Skipped

| model | think | reason |
| --- | --- | --- |
| gemma2:2b | on | model is not marked thinking-capable |
| gemma3:4b | on | model is not marked thinking-capable |
| gemma4:e2b | * | model gemma4:e2b is not installed in Ollama |
| gemma4:e4b | * | model gemma4:e4b is not installed in Ollama |
