---
title: "Glosario canónico"
scope: pipeline completo
date: 2026-04-12
---

# Glosario canónico

Definiciones de referencia para los términos técnicos usados en esta especificación. Ordenados alfabéticamente.

---

**ACL (Access Control List)** — Lista de permisos que determina qué usuarios o roles pueden acceder a un documento o chunk. En este pipeline, los ACLs se evalúan antes del ranking final (ACL-before-rank).

**Answerability** — Estimación de si la evidencia recuperada es suficiente para responder la query. Se evalúa como parte de la evidence curation.

**CandidateBundle** — Salida del `micro-extractor`. Contiene menciones, frames candidatos y relaciones candidatas con scores de extracción. No es verdad canónica; es propuesta.

**Canonical compiler** — Submódulo de Semantic Compilation que transforma candidatos del extractor en entidades canónicas, frames tipados y relaciones validadas contra una ontología. Su núcleo es determinista.

**Chunk** — Fragmento de un documento, extraído respetando fronteras semánticas (structure-aware chunking), con metadatos de contexto jerárquico.

**Closed-world pocket** — Subconjunto de propiedades o dominios para los cuales la ausencia de evidencia se interpreta como negación (closed-world assumption), en contraste con el default open-world.

**CompilationBundle** — Salida final de la capa Semantic Compilation. Contiene entidades canónicas, frames tipados con qualifiers, relaciones, estado de validación, provenance completo y patch log.

**CompilationFeedback** — Señal opcional que la capa de compilación emite hacia el módulo de retrieval para triggear corrective retrieval (evidence gaps, baja confianza, escalación de conflictos).

**Confidence gating** — Mecanismo que activa o desactiva corrective retrieval, LLM fallback u otras acciones costosas según umbrales de confianza.

**Corrective retrieval** — Retrieval adicional disparado cuando la confianza o cobertura del primer pass es insuficiente. Gobernado por presupuesto y confianza.

**Cross-encoder reranker** — Modelo que re-puntúa pares (query, documento) conjuntamente. Default recomendado de reranking por su balance costo/calidad.

**Dense retrieval** — Retrieval basado en embeddings continuos (single-vector). Fuerte en semantic gap.

**Epistemic status** — Clasificación del estado de conocimiento de un hecho compilado o memoria: `observed`, `inferred`, `reported`, `user_stated`, `hypothesis`, `negated`, `conflicted`, `retracted`.

**EvidenceBundle** — Salida del módulo Retrieval / RAG. Conjunto curado y priorizado de evidence items con provenance, scores, flags de confianza y conflicto.

**Evidence curation** — Proceso de selección, deduplicación, cobertura y ordenamiento del conjunto de evidencia antes de empaquetarlo en el `EvidenceBundle`.

**Frame tipado** — Unidad semántica principal del `CompilationBundle`. Representación de un hecho con predicado, argumentos tipados, qualifiers, polaridad, modalidad, temporalidad, estado epistemológico y provenance.

**Fusion (hybrid)** — Combinación de scores de múltiples canales de retrieval (sparse, dense, multivector) en un solo ranking. Métodos: RRF (Reciprocal Rank Fusion) o learned convex combination.

**Graph RAG** — Enfoque que construye un grafo de conocimiento sobre el corpus para mejorar consultas globales o de síntesis.

**HyDE (Hypothetical Document Embeddings)** — Técnica que genera un documento hipotético para mejorar retrieval denso. Útil en semantic gap; puede degradar en queries exactas/numéricas.

**Late chunking** — Técnica que genera embeddings del documento completo antes de particionar, preservando contexto largo.

**Listwise reranker** — Modelo de reranking que evalúa una lista completa de documentos simultáneamente, no pares individuales.

**Micro-extractor** — Submódulo de Semantic Compilation que extrae candidatos estructurados (menciones, tipos, roles, frames) de la evidencia. Opera en múltiples pases. No canoniza.

**Multi-vector retrieval** — Retrieval basado en representaciones multi-token (late interaction). ColBERTv2 es el representante principal.

**N-ary relation** — Relación con más de dos participantes. Se modela como frame tipado, no como expansión de triples SPO.

**OntologySnapshot** — Snapshot resoluble de ontología, constraints, alias maps, KB auxiliar, shapes SHACL, reglas y perfil RDF consumido por Semantic Compilation.

**OWL 2 RL** — Perfil de OWL 2 diseñado para razonamiento escalable basado en reglas. Compatible con SHACL.

**Poisoning** — Ataque que inserta documentos fabricados o manipulados en el corpus para influir en los resultados de retrieval.

**Provenance** — Registro completo del origen de un dato: documento, chunk, span, versión, fecha, canal de recuperación, extractor. Modelado con PROV-O en la proyección RDF.

**PROV-O** — Ontología W3C para representar provenance de forma interoperable.

**Qualifier** — Metapropiedad de un frame: prioridad, estado, entorno, unidad, valor, tiempo, autoría, confianza, condición, negación, modalidad.

**Query decomposition** — Descomposición de una query compleja en subqueries más simples para mejorar cobertura de retrieval.

**RDF 1.2** — Versión actualizada del modelo de datos RDF. Añade triple terms / quoted triples y datasets con named graphs.

**Reranking** — Segunda etapa de scoring que re-puntúa candidatos de retrieval usando modelos más potentes (cross-encoder, listwise, LLM).

**RetrievalRequest** — Entrada del módulo Retrieval / RAG. Define query, constraints, budgets y políticas.

**RRF (Reciprocal Rank Fusion)** — Método de fusión de rankings que no requiere normalización de scores. Robusto como fallback.

**SemanticCompilationRequest** — Entrada de la capa Semantic Compilation. Define referencia al `EvidenceBundle`, schema, ontología, políticas y budgets.

**SHACL (Shapes Constraint Language)** — Lenguaje W3C para definir restricciones sobre grafos RDF. SHACL Core para validación; SHACL Rules para inferencia declarativa.

**Sparse retrieval** — Retrieval basado en representaciones sparse (BM25, SPLADE). Fuerte en exact-match y dominios numéricos/tabulares.

**Structure-aware chunking** — Chunking que respeta la estructura del documento: títulos, secciones, párrafos, tablas, captions.

**Trust tier** — Clasificación de confiabilidad de una fuente (`high`, `medium`, `low`). Afecta scoring de fusión y curation.

**UncertaintyMap** — Artefacto auxiliar publicado por `relation/validation` que localiza nodos, relaciones o bundles con ambigüedad, soporte débil, conflicto o incertidumbre temporal.

**Validation cascade** — Estrategia de verificación multicapa: determinista → razonamiento explícito → LLM fallback.

**ValidationReport** — Artefacto auxiliar publicado por `relation/validation` con violaciones de shape, violaciones ontológicas, clusters de contradicción, hechos inferidos y residuos no resueltos.
