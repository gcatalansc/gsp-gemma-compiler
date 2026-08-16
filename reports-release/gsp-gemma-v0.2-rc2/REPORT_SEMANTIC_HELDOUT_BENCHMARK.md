# Held-out Semantic Benchmark

Evaluacion reservada; deltas pareados `compiled - rag`.

- Integridad: `pass`
- Modelo: `gemma4:e2b`
- Preguntas pareadas: `20`
- Bootstrap: `1000` iteraciones al 95%
- Senal de calidad de contenido: `positive`
- Lista para afirmacion publica: `True`

## Resultados Absolutos

| metrica (traduccion) | RAG | compiled | delta | IC 95% |
| --- | ---: | ---: | ---: | --- |
| `quality_score` (calidad agregada) | 0.698924 | 0.73575 | 0.036826 | [-0.065349, 0.146917] |
| `quality_content` (calidad de contenido) | 0.673217 | 0.752308 | 0.079091 | [0.003963, 0.164872] |
| `expected_claim_support_rate` (soporte de afirmaciones esperadas) | 0.45 | 0.525 | 0.075 | [-0.1, 0.241667] |
| `claim_support_rate` (soporte de afirmaciones respondidas) | 0.746667 | 0.705 | -0.041667 | [-0.218333, 0.148333] |
| `unsupported_claim_rate` (afirmaciones sin respaldo) | 0.253333 | 0.295 | 0.041667 | [-0.148333, 0.216667] |
| `quality_per_1k_input_tokens` (calidad por 1.000 tokens de entrada) | 1.905284 | 4.973382 | 3.068098 | [2.375674, 3.869973] |
| `input_token_count` (tokens de contexto de entrada) | 370.45 | 158.85 | -211.6 | [-228.7, -194.55] |
| `prompt_token_count` (tokens reales del prompt) | 828.25 | 753.1 | -75.15 | [-120.45, -28.6] |
| `output_token_count` (tokens de salida) | 280.05 | 123.85 | -156.2 | [-276.05, -58.8] |
| `pipeline_latency_ms` (latencia total de pipeline en ms) | 7919.65135 | 5501.9778 | -2417.67355 | [-4298.9078, -923.25725] |

## Victorias Por Calidad De Contenido

- compiled: `12`
- empates: `1`
- RAG: `7`

## Interpretacion

- `quality_content` excluye las ventajas estructurales de citacion de compiled.
- Una senal positiva requiere que el limite inferior del IC 95% sea mayor que cero.
- Para `unsupported`, tokens y latencia, un delta negativo favorece a compiled.
- Un resultado inconcluso se publica como limite; no se reajusta el conjunto reservado.

## Fallos De Integridad

- Ninguno.
