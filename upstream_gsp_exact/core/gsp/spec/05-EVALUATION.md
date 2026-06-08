---
title: "05 — Framework de evaluación unificado"
scope: pipeline completo
date: 2026-04-12
---

# 05 — Framework de evaluación unificado

## 0. Principio rector

La evaluación de este pipeline **MUST** ser desacoplada por componente. Evaluar solo respuesta final es insuficiente; hay que medir retrieval, extraction, compilation, validation y costo por separado con marcos como RAGAs, MIRAGE y RAGPerf [R22][R23][R24].

Si el resultado final es incorrecto, el sistema diagnóstico debe poder determinar si el fallo fue de retrieval, reranking, packing, extracción, compilación o validación.

---

## 1. Métricas del módulo Retrieval / RAG

### 1.1 Retrieval

| Métrica | Descripción | Granularidad |
|---|---|---|
| Recall@5 / @10 / @50 | Cobertura de evidencia relevante | por query |
| MRR@10 | Posición media del primer resultado relevante | por query |
| nDCG@10 | Calidad del ranking | por query |
| answerable@k | ¿Se puede responder con los top-k? | por query |
| subquery coverage | Cobertura de subqueries descompuestas | por query multi-hop |
| source diversity | Distribución de fuentes en evidencia final | por bundle |
| rerank lift | Mejora de nDCG post-reranking vs pre-reranking | por query |
| redundancy ratio | % de items near-duplicate en el bundle final | por bundle |

### 1.2 Robustness

| Métrica | Descripción |
|---|---|
| typo robustness delta | Caída de Recall@10 con typos inyectados |
| paraphrase invariance | Varianza de resultados ante parafraseo de query |
| adversarial prefix sensitivity | Cambio de ranking ante prefijos adversarios [R18] |
| poisoning win rate | % de veces que un documento envenenado entra al top-k [R19] |
| confidence calibration error | Error entre retrieval_confidence predicha y relevancia real |

### 1.3 End-to-end (integración con downstream)

| Métrica | Framework |
|---|---|
| faithfulness / answer relevance | RAGAs [R22] |
| noise vulnerability / context acceptability | MIRAGE [R23] |
| context insensitivity / context misinterpretation | MIRAGE [R23] |

### 1.4 Systems

| Métrica | Descripción |
|---|---|
| p50/p95/p99 latency | Latencia de retrieval end-to-end |
| rerank cost | Tokens / llamadas de reranking consumidas |
| index freshness lag | Retraso entre actualización de documento e indexación |
| cache hit ratio | % de queries servidas desde caché |
| candidate depth utilization | % del budget de candidatos efectivamente usado |

### 1.5 Requisito de evaluación

El módulo **MUST** evaluarse:
1. solo como retriever (sin reranking),
2. como retriever + reranker,
3. end-to-end en pipeline completo.

RAGPerf es útil para perfilar este desacople de componentes [R24].

---

## 2. Métricas de la capa Semantic Compilation

### 2.1 `micro-extractor`

| Métrica | Descripción |
|---|---|
| mention span F1 | Precisión/recall de detección de menciones |
| type F1 | Precisión/recall de asignación de tipos |
| argument / role F1 | Precisión/recall de ensamblado de argumentos |
| schema validity rate | % de salidas que pasan validación JSON Schema |
| perturbation robustness drop | Caída de F1 bajo perturbaciones RUIE-Bench [SC5] |
| confidence calibration error | Error entre confianza predicha y corrección real |
| long-context degradation | Caída de F1 en evidencias con >N tokens de contexto |

### 2.2 `canonical compiler`

| Métrica | Descripción |
|---|---|
| entity linking accuracy | Precisión de resolución de entidades |
| false-link rate | % de links incorrectos forzados |
| false-merge rate | % de entidades distintas mergeadas incorrectamente |
| ambiguous-but-forced-link rate | % de links emitidos cuando debían ser `ambiguous` |
| alias normalization precision | Precisión en normalización de aliases |
| qualifier preservation rate | % de qualifiers preservados durante merge |
| provenance completeness | % de frames con provenance completo |
| patch reproducibility | ¿Se puede reproducir el estado actual desde el log? |
| canonical stability across reruns | Varianza de ids canónicos entre ejecuciones |

### 2.3 `relation/validation`

| Métrica | Descripción |
|---|---|
| relation F1 | Precisión/recall de clasificación de relaciones |
| contradiction precision / recall | Detección de contradicciones |
| unsupported-fact surfacing rate | % de hechos sin soporte detectados |
| temporal consistency score | % de relaciones temporales consistentes |
| rule-inference precision | Precisión de hechos inferidos por reglas |
| ontology-violation recall | % de violaciones ontológicas detectadas |
| corpus inconsistency detection precision | Precisión de inconsistencias corpus-level |
| accepted-frame precision after validation | Precisión de los frames con `final_status = accepted` |

### 2.4 Pipeline end-to-end (Compilation)

| Métrica | Descripción |
|---|---|
| downstream task gain over raw RAG chunks | Mejora del LLM final con CompilationBundle vs EvidenceBundle crudo |
| token reduction toward final LLM | Reducción de tokens enviados al LLM final |
| audit completeness | ¿Todo hecho final es trazable hasta su evidencia? |
| rollback success rate | ¿Se puede revertir a un estado anterior vía patch_log? |
| unresolved ambiguity rate | % de entidades/frames que quedan sin resolución |

---

## 3. SLOs recomendados

### 3.1 Retrieval

| SLO | Perfil robusto | Perfil low-latency | Perfil máxima calidad |
|---|---|---|---|
| Recall@10 | ≥ 0.85 | ≥ 0.75 | ≥ 0.92 |
| MRR@10 | ≥ 0.65 | ≥ 0.55 | ≥ 0.75 |
| p95 latency | ≤ 800ms | ≤ 300ms | ≤ 2000ms |
| poisoning win rate | ≤ 5% | ≤ 10% | ≤ 2% |
| typo robustness delta | ≤ 10% drop | ≤ 15% drop | ≤ 5% drop |
| redundancy ratio | ≤ 15% | ≤ 20% | ≤ 10% |

### 3.2 Semantic Compilation

| SLO | Perfil robusto | Perfil low-latency | Perfil máxima calidad |
|---|---|---|---|
| mention span F1 | ≥ 0.85 | ≥ 0.80 | ≥ 0.90 |
| entity linking accuracy | ≥ 0.80 | ≥ 0.75 | ≥ 0.88 |
| false-link rate | ≤ 5% | ≤ 8% | ≤ 3% |
| schema validity rate | ≥ 0.95 | ≥ 0.90 | ≥ 0.98 |
| provenance completeness | 100% | 100% | 100% |
| contradiction recall | ≥ 0.70 | ≥ 0.60 | ≥ 0.80 |
| accepted-frame precision | ≥ 0.85 | ≥ 0.80 | ≥ 0.92 |

---

## 4. Estrategia de benchmarking

### 4.1 Datasets de evaluación recomendados

**Retrieval:**
- Corpus propios con relevance labels curados.
- Benchmarks públicos (NQ, MS MARCO, etc.) como calibración, no como métrica final de dominio.
- Sets de perturbación (typos, paraphrases, adversarial prefixes) construidos sobre el corpus propio.

**Semantic Compilation:**
- Gold annotations de extracción sobre documentos del dominio.
- RUIE-Bench para robustez del extractor [SC5].
- KGHaluBench para detección de hallucination en construcción de grafos [SC35].
- Gold relations y contradicciones anotadas sobre subsets del corpus.

### 4.2 Evaluación adversarial

Ambos módulos **MUST** evaluarse bajo condiciones adversariales:

**Retrieval:** prefijos adversarios [R18], documentos envenenados [R19], perturbaciones de query [R20][R21].

**Compilation:** entity replacement, context change, negation, paraphrase, sentence extension, typo/surface noise, schema paraphrasing, long-context degradation [SC5].

### 4.3 Frecuencia de evaluación

- **Pre-deploy:** evaluación completa offline de todos los SLOs.
- **Continua:** monitoreo de métricas de system y sampling de métricas de calidad.
- **Post-incident:** evaluación focalizada en la dimensión afectada.
