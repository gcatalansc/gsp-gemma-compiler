# Metodología De Benchmark

El benchmark debe comparar modos raw, rag y compiled sobre el mismo conjunto de preguntas.

El modo raw recibe texto recuperado sin evidence IDs estructurados.

El modo RAG recibe texto recuperado con evidence IDs.

El modo compiled recibe el contexto TaskProjectionBundle en vez de párrafos raw completos.

Los reportes de benchmark deben incluir citation validity, unsupported claim rate, context compression ratio, contradiction cluster count, latency y valid JSON rate.

Las métricas por categoría deberían reportarse para preguntas directas, multi-hop, contradicción, evidencia insuficiente, restricción negativa y conflicto de versión.
