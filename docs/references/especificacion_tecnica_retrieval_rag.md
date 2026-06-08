---
title: Especificación técnica canónica — módulo Retrieval / RAG
version: 1.0
status: recommended
scope: pre-micro-extractor
date: 2026-04-12
---

# Especificación técnica canónica — módulo Retrieval / RAG

## 0. Tesis

En esta arquitectura, **Retrieval / RAG** no es “un vector DB + top-k”.  
Es un **módulo de grounding** cuya función es devolver un **`EvidenceBundle` mínimo, suficiente, auditable, seguro y ordenado** para el siguiente módulo (`micro-extractor`), no para “responder” por sí mismo.

**El módulo termina antes de la compilación semántica.**  
No canoniza predicados, no resuelve ontología profunda, no decide verdad final, no construye causalidad fuerte.  
Su responsabilidad es:

1. **encontrar evidencia**,  
2. **priorizar evidencia útil**,  
3. **curar el conjunto mínimo suficiente**,  
4. **preservar provenance y confianza**,  
5. **entregar una salida robusta al `micro-extractor`**.

## 1. Base empírica resumida

La literatura fuerte converge en varios puntos:

- RAG nace como acoplamiento entre memoria paramétrica y memoria no paramétrica explícita, con ventaja en tareas intensivas en conocimiento y con necesidad de provenance [R1].
- En recuperación moderna, **sparse**, **dense** y **late-interaction / multi-vector** son complementarios; modelos como SPLADE, ColBERTv2 y BGE-M3 representan hoy familias especialmente relevantes [R2][R3][R4][R5].
- En corpora complejos, **chunking y estructura documental importan muchísimo**; fixed-size splitting como estrategia única rompe contexto. Late chunking, contextual retrieval y chunking jerárquico/multimodal muestran mejoras relevantes, aunque con trade-offs de costo [R6][R7][R8].
- Para preguntas multi-hop o comparativas, **query decomposition + reranking** mejora cobertura y precisión frente a RAG plano [R9].
- En documentos largos y estructurados, enfoques jerárquicos como **HiREC**, **TreeRAG** o enfoques graph-based mejoran recuperación respecto a top-k plano cuando la tarea exige composición o visión global [R10][R11][R12][R13].
- En benchmarks recientes, una receta muy consistente es **retrieval híbrido + reranking neural**; además, **BM25 sigue siendo fuerte** en dominios exact-match, numéricos o con tablas, y HyDE / multi-query no siempre ayudan bajo restricciones reales [R14][R15][R16].
- Más contexto no siempre es mejor: la longitud del input por sí sola puede degradar el rendimiento del LLM incluso con retrieval perfecto; por tanto, el módulo debe optimizar **smallest sufficient context**, no solo recall bruto [R17].
- La robustez no es opcional: perturbaciones del prompt, errores tipográficos y knowledge poisoning pueden afectar significativamente a RAG, incluso con ataques de un solo documento [R18][R19][R20][R21].
- Evaluar solo respuesta final es insuficiente; hay que medir retrieval, robustness y costo por separado, con marcos como RAGAs, MIRAGE y RAGPerf [R22][R23][R24].

## 2. Principios normativos

Usaré terminología RFC:

- **MUST** = obligatorio.
- **SHOULD** = recomendado fuerte.
- **MAY** = opcional.

### 2.1 Principios no negociables

1. El módulo **MUST** optimizar **recall útil bajo presupuesto**, no recall bruto sin control.
2. El módulo **MUST** preservar **provenance por evidencia**: documento, chunk, span, versión, fecha, canal de recuperación.
3. El módulo **MUST NOT** entregar al siguiente módulo una simple lista de chunks sin curación.
4. El módulo **MUST** ser **structure-aware**: títulos, secciones, tablas, páginas, captions y jerarquía documental deben preservarse.
5. El módulo **SHOULD** usar **múltiples canales de retrieval** (al menos lexical + semantic) en dominios no triviales.
6. El módulo **SHOULD** rerankear antes de empaquetar contexto.
7. El módulo **MUST** minimizar longitud final de contexto sin perder cobertura crítica.
8. El módulo **MUST** ser robusto a:
   - typos,
   - paraphrase,
   - queries conversacionales,
   - multi-hop,
   - fuentes conflictivas,
   - poisoning / prompt injection.
9. El módulo **MUST** devolver una señal explícita de:
   - confianza de recuperación,
   - suficiencia de evidencia,
   - conflicto entre fuentes,
   - necesidad de corrective loop.
10. El módulo **MUST** aplicar ACL / permisos / scopes **antes** del ranking final, no solo después.

---

## 3. Límite exacto del módulo

### 3.1 Entradas

El módulo recibe un `RetrievalRequest`.

```yaml
RetrievalRequest:
  request_id: string
  query: string
  conversation_context: optional[list[string]]
  task_type_hint: optional[
    qa | planning | audit | compare | summarize | extract | verify
  ]
  domain_hint: optional[string]
  language: optional[string]
  modality_requirements: optional[list[text | table | image | code]]
  freshness_requirements:
    recency_sensitive: bool
    valid_from: optional[datetime]
    valid_to: optional[datetime]
  source_constraints:
    source_allowlist: optional[list[string]]
    source_denylist: optional[list[string]]
    trust_tiers: optional[list[high | medium | low]]
    acl_scope: optional[list[string]]
  budgets:
    latency_ms: int
    token_budget_out: int
    max_candidates_per_channel: int
    max_rerank_depth: int
    max_corrective_rounds: int
  retrieval_policy:
    allow_query_rewrite: bool
    allow_decomposition: bool
    allow_hyde: bool
    allow_external_live_sources: bool
```

### 3.2 Salidas

El módulo devuelve un `EvidenceBundle`.

```yaml
EvidenceBundle:
  request_id: string
  normalized_query: string
  rewritten_queries: list[string]
  subqueries: list[string]
  route_taken: list[string]
  retrieval_confidence: float
  evidence_sufficiency: enum[sufficient, partial, insufficient]
  conflicts_present: bool
  evidence_items:
    - evidence_id: string
      doc_id: string
      chunk_id: string
      source_uri: string
      title: optional[string]
      section_path: optional[list[string]]
      modality: enum[text, table, image, code]
      page: optional[int]
      span_start: optional[int]
      span_end: optional[int]
      text: string
      local_context: optional[string]
      parent_context: optional[string]
      metadata:
        created_at: optional[datetime]
        updated_at: optional[datetime]
        language: optional[string]
        trust_tier: optional[string]
        version: optional[string]
      scores:
        sparse: optional[float]
        dense: optional[float]
        multivector: optional[float]
        fusion: optional[float]
        rerank: optional[float]
        trust: optional[float]
        freshness: optional[float]
      retrieval_path:
        channels: list[string]
        matched_subqueries: list[string]
      flags:
        duplicate_group: optional[string]
        conflict_group: optional[string]
        low_trust: bool
        likely_injected: bool
  debug:
    dropped_candidates: optional[int]
    rerank_depth: optional[int]
    corrective_rounds_used: int
```

### 3.3 No-responsabilidades

El módulo **no** debe:

- responder la pregunta final;
- convertir hechos a predicados canónicos;
- hacer fusión epistemológica profunda;
- inferir causalidad como salida primaria;
- ocultar evidencia original bajo resúmenes sin trazabilidad.

---

## 4. Arquitectura normativa

## 4.1 Submódulo A — corpus modeling, parsing e indexación

### A.1 Representación documental

El sistema **MUST** mantener una representación jerárquica por documento:

```yaml
DocumentTree:
  doc
    ├─ section
    │   ├─ subsection
    │   │   ├─ block / paragraph / bullet / code block
    │   │   ├─ table
    │   │   │   ├─ caption
    │   │   │   ├─ header rows / cols
    │   │   │   └─ cells / row groups
    │   │   └─ figure
    └─ metadata
```

Cada chunk **MUST** conocer:

- `doc_id`
- `parent_id`
- `section_path`
- `page`
- `version`
- `source_uri`
- `acl_scope`
- `trust_tier`

### A.2 Chunking

**Regla principal:** fixed-size chunking puro **MUST NOT** ser la única estrategia.

El módulo **SHOULD** usar esta jerarquía de preferencia:

1. **structure-aware chunking** por títulos, subtítulos, párrafos, captions y bloques lógicos;
2. **late chunking** cuando el documento es largo y el presupuesto de embedding lo permite [R6];
3. **contextualized chunks** cuando los chunks quedan demasiado ambiguos sin contexto global [R7];
4. **multimodal / layout-aware chunking** en PDFs escaneados, tablas multi-página o documentos visualmente ricos [R8].

### A.3 Recomendación práctica de chunking

#### Perfil general
- leaf chunks: 150–400 tokens, respetando fronteras semánticas;
- parent context: título + sección + 1 oración vecina o caption;
- overlap: bajo y semántico, no sliding window ciego como política principal.

#### Perfil tablas
Cada tabla **SHOULD** generar al menos:
- chunk de caption / título;
- chunks por row-group;
- chunks por cell-neighborhood textualizado;
- punteros a página y headers.

#### Perfil PDFs complejos
Para PDFs visuales o escaneados, el pipeline **SHOULD** preservar:
- regiones,
- layout,
- OCR,
- jerarquía de secciones,
- vínculos entre elementos visuales y textuales [R8].

### A.4 Índices obligatorios

El stack canónico **SHOULD** mantener, al menos, cuatro índices:

1. **Sparse lexical index**
   - baseline mínimo: BM25;
   - preferible en dominios exact-match: SPLADE / learned sparse [R2][R14].

2. **Dense single-vector index**
   - familia E5 o equivalente para single-vector fuerte [R25];
   - BGE-M3 si se desea unificar multi-idioma y múltiples funciones [R5].

3. **Multi-vector / late-interaction index** (opcional, recomendado en tier alto)
   - ColBERTv2 o equivalente [R4];
   - muy valioso cuando la relevancia depende de interacción token-token fina.

4. **Metadata / ACL / freshness index**
   - filtros por fecha, fuente, tipo, tenant, permisos, versión.

### A.5 Decisión de familias de retriever

| Necesidad | Recomendación fuerte |
|---|---|
| baseline robusto | BM25 + E5/BGE-M3 |
| exactitud terminológica / IDs / números | BM25 o SPLADE con peso alto |
| máxima calidad en texto abierto | añadir ColBERTv2 |
| multilingüe | BGE-M3 o multilingual E5 |
| un solo modelo para dense+sparse+multivector | BGE-M3 [R5] |
| corpus pequeño / local | BM25 + dense básico puede bastar |

---

## 4.2 Submódulo B — query understanding y routing

Este submódulo **MUST** decidir **cómo** recuperar, no solo **qué** recuperar.

### B.1 Normalización mínima

- lowercase / unicode normalization cuando aplique;
- conservación de entidades sensibles a forma (IDs, ticker, códigos, artículos legales);
- resolución de anáforas si hay contexto conversacional;
- language detection;
- intent / task classification;
- extraction de constraints:
  - fecha,
  - entidad,
  - comparación,
  - modalidad,
  - fuente,
  - recency,
  - precisión numérica.

### B.2 Clases de query

El router **SHOULD** clasificar, como mínimo, en:

- **exact / numeric / identifier-heavy**
- **semantic / fuzzy**
- **comparative / multi-entity**
- **multi-hop**
- **global synthesis / corpus-wide**
- **multimodal**
- **conversational**
- **multilingual / cross-lingual**

### B.3 Routing recomendado

| Tipo de consulta | Canales | Transformaciones | Política |
|---|---|---|---|
| exacta / numérica / IDs | sparse + dense | sin HyDE | priorizar lexical y table-aware retrieval |
| semántica / difusa | dense + sparse + opcional multivector | rewrite opcional | reranking fuerte |
| comparativa / multi-entidad | hybrid | decomposition | cobertura por subquery + diversidad |
| multi-hop | hybrid + opcional hierarchy/graph | decomposition obligatoria | curación por cobertura y rerank contra query original |
| global synthesis | hierarchy/graph route | intent detection | no usar flat top-k como única vía |
| multimodal | text + layout + page-region | modality routing | chunks con contexto visual |
| conversacional | rewrite + hybrid | coref resolution | registrar rewrite |
| multilingüe | multilingual retriever | opcional CrossRAG downstream | mantener idioma y provenance |

### B.4 Reescritura y descomposición

- **Conversational rewrite**: **SHOULD** activarse cuando hay anáforas, elipsis o referencias al turno anterior.
- **Question decomposition**: **SHOULD** activarse en queries comparativas o multi-hop, porque mejora cobertura y ranking cuando la evidencia está distribuida [R9].
- **HyDE**: **MAY** usarse cuando hay semantic gap fuerte y poco supervision; **SHOULD NOT** activarse por defecto en queries numéricas, exact-match o corpora dominados por tablas, donde puede no ayudar o incluso degradar [R15][R16].

---

## 4.3 Submódulo C — candidate generation de alta cobertura

### C.1 Objetivo

El objetivo de esta fase es **cobertura alta con ruido tolerable**.

### C.2 Estrategia canónica

Para cada query (o subquery), ejecutar en paralelo:

1. sparse retrieval
2. dense retrieval
3. multi-vector retrieval (si está disponible y el presupuesto lo permite)
4. metadata-filtered retrieval
5. optional hierarchy/graph traversal en rutas globales o multi-hop

Cada canal devuelve `top_n_channel` candidatos.  
Recomendación práctica: 30–100 por canal; 100–200 solo en rutas difíciles.

### C.3 Regla de negocio crítica

La recuperación **MUST** ocurrir sobre **chunks + contexto local + jerarquía**, no sobre chunks “desnudos”.

Cada candidato **SHOULD** incluir:

- texto del chunk,
- título / sección padre,
- caption o header si aplica,
- vecinos mínimos relevantes,
- punteros a spans y página.

---

## 4.4 Submódulo D — fusión de canales

### D.1 Política general

La fusión híbrida **SHOULD** ser la política por defecto.

La evidencia actual sugiere:

- lexical y semantic son complementarios [R14][R26];
- **convex combination / learned fusion** puede superar a RRF si se dispone de un set pequeño de calibración y score normalization razonable [R26];
- **RRF** sigue siendo una opción muy robusta cuando no hay datos de ajuste o cuando los scores son heterogéneos [R14][R15].

### D.2 Regla normativa

- Si existe `dev set` representativo: **SHOULD** usarse **learned convex fusion**.
- Si no existe `dev set`: **MUST** usarse **RRF** como fallback robusto.
- La fusión **MUST** registrar por cada item:
  - score por canal,
  - score de fusión,
  - canales que lo recuperaron.

### D.3 Fórmula recomendada (cuando hay calibración)

```text
score_fused(d) =
  α * sparse_norm(d) +
  β * dense_norm(d) +
  γ * multivector_norm(d) +
  δ * trust_score(d) +
  ε * freshness_score(d)
```

Con restricciones:
- `α + β + γ + δ + ε = 1`
- `α` alto en exact/numeric;
- `β, γ` altos en semantic/multi-hop;
- `δ, ε` solo si el dominio exige trust/freshness.

---

## 4.5 Submódulo E — reranking

### E.1 Política canónica

**Reranking es obligatorio** en corpora no triviales.

La evidencia reciente favorece una arquitectura de dos etapas:
- etapa 1: candidate generation híbrida;
- etapa 2: reranking neural [R14][R15].

### E.2 Orden recomendado de robustez

1. **Cross-encoder reranker** — default estable
2. **Listwise reranker** — para top-N pequeño y máxima precisión
3. **LLM reranker** — solo como escalado o caso duro, no como default universal

### E.3 Reglas normativas

- **Cross-encoder** **SHOULD** ser el default por costo/calidad.
- **Listwise reranking** **MAY** aplicarse sobre top 20–50 si la tarea exige máxima precisión y hay presupuesto; modelos listwise han mostrado mejoras sobre RankT5 en zero-shot [R27].
- **LLM-based reranking** **SHOULD NOT** ser el default universal. La evidencia muestra buen rendimiento en algunos escenarios, pero generalización variable en queries novedosas y overhead alto [R28][R29].

### E.4 Profundidad recomendada

- rerank depth general: 30–100;
- dominios con alta ambigüedad: 100–200;
- LLM rerank: solo top pequeño y bajo gating.

### E.5 Principio clave

El reranker **MUST** puntuar contra la **query original**, no solo contra subqueries, para no perder la intención global en preguntas comparativas o multi-hop [R9].

---

## 4.6 Submódulo F — evidence curation y packing

Aquí ocurre la diferencia entre un retriever fuerte y un simple top-k concat.

### F.1 Objetivo

Construir el **conjunto mínimo suficiente** de evidencia bajo presupuesto de tokens.

### F.2 Operaciones obligatorias

1. deduplicación near-duplicate;
2. penalización de redundancia;
3. cobertura por subquery / entidad / hop;
4. diversidad de documentos / fuentes;
5. completitud local:
   - headings,
   - captions,
   - vecinos,
   - cell-neighborhood;
6. detección de conflicto;
7. compresión no destructiva;
8. ordenamiento final.

### F.3 Función objetivo recomendada

```text
maximize:
  Σ relevance(i)
  + λ1 * subquery_coverage(i)
  + λ2 * entity_coverage(i)
  + λ3 * source_diversity(i)
  + λ4 * trust(i)
  - μ1 * redundancy(i,j)
  - μ2 * token_cost(i)

subject to:
  total_tokens <= B
```

### F.4 Regla crítica

El evidence packer **MUST NOT** maximizar solo score de relevancia.  
Debe maximizar **relevancia + cobertura + diversidad + suficiencia**.

### F.5 Ordenamiento final

El orden final **SHOULD** seguir esta lógica:

1. primero evidencia central de mayor answerability;
2. luego complementos necesarios para completar hops;
3. luego contexto auxiliar mínimo;
4. al final evidencia conflictiva o de menor confianza marcada como tal.

Esto reduce dependencia en largos prompts y está alineado con evidencia reciente sobre degradación por longitud [R17].

---

## 4.7 Submódulo G — confidence gating y corrective retrieval

### G.1 Cuándo activar corrective retrieval

Un corrective loop **SHOULD** activarse si se cumple alguno de estos criterios:

- margen de reranking bajo;
- baja coincidencia entre canales;
- cobertura incompleta de subqueries;
- evidencia conflictiva;
- answerability estimada baja;
- demasiada redundancia;
- ausencia de source consensus.

### G.2 Corrective actions permitidas

1. query rewrite;
2. subquery decomposition;
3. cambio de pesos sparse/dense;
4. aumento de rerank depth;
5. cambio a ruta jerárquica / graph;
6. contextual retrieval;
7. complementary question generation al estilo HiREC / CRAG [R10][R30];
8. selective second-pass retrieval.

### G.3 Regla de prudencia

Los bucles correctivos **MUST** estar **gobernados por confianza y presupuesto**.  
No deben activarse siempre.

Motivo:
- Self-RAG y CRAG muestran utilidad de retrieval adaptativo / correctivo [R30][R31];
- pero en producción, multi-query fusion y recall bruto extra pueden diluirse después de reranking y truncation si no se gatean [R15].

---

## 5. Perfiles de operación recomendados

## 5.1 Perfil “robusto canónico” (recomendado)

Este es el perfil que más se alinea con un `semantic compilation stack` serio.

```yaml
Chunking:
  strategy: structure-aware
  options:
    late_chunking_for_long_docs: true
    contextualize_ambiguous_chunks: true
    multimodal_layout_parsing_for_complex_pdfs: true

Retrieval:
  sparse: BM25 or SPLADE
  dense: BGE-M3 or E5
  multivector: ColBERTv2 (if budget allows)
  metadata_filters: enabled
  hierarchy_index: enabled

Fusion:
  default: learned_convex_if_devset_else_rrf

Reranking:
  default: cross_encoder
  escalation: listwise_on_hard_queries
  llm_rerank: gated_only

Corrective:
  query_rewrite: enabled
  decomposition: enabled_for_multi_hop
  crag_like_loop: enabled_under_low_confidence

Packing:
  objective: minimal_sufficient_evidence
  provenance: mandatory
  conflict_flags: mandatory
```

## 5.2 Perfil “low latency”

```yaml
Chunking:
  strategy: structure-aware only

Retrieval:
  sparse: BM25
  dense: E5/BGE-M3
  multivector: disabled

Fusion:
  default: RRF

Reranking:
  default: cross_encoder_top_30

Corrective:
  decomposition: only_if_router_marks_multi_hop
  crag_like_loop: disabled

Packing:
  max_evidence_items: low
```

## 5.3 Perfil “máxima calidad”

```yaml
Chunking:
  structure-aware: true
  late_chunking: true
  contextual_retrieval: true
  multimodal_layout: true

Retrieval:
  sparse: SPLADE
  dense: BGE-M3
  multivector: ColBERTv2
  hierarchy_or_graph_route: enabled

Fusion:
  learned_convex: true

Reranking:
  cross_encoder: true
  listwise_top_30: true
  llm_rerank_on_low_margin_only: true

Corrective:
  decomposition: true
  crag_like_loop: true
  hierarchical_completion: true
```

---

## 6. Reglas por tipo de problema

### 6.1 Queries exactas / numéricas / regulatorias / financieras

**Política recomendada**
- peso alto a sparse;
- table-aware retrieval;
- sin HyDE por defecto;
- reranking estricto;
- packing corto.

**Racional**
BM25 y señales lexicales siguen siendo muy fuertes en documentos con numerales, identifiers y tablas; benchmarks recientes muestran que dense-only no domina universalmente en este régimen [R14][R16].

### 6.2 Queries multi-hop / comparativas

**Política recomendada**
- decomposition,
- recuperación por subquery,
- fusión del candidate pool,
- rerank contra query original,
- coverage-aware curation.

**Racional**
La evidencia suele estar fragmentada entre documentos; decomposition mejora cobertura y luego reranking filtra ruido [R9].

### 6.3 Queries globales o “temas del corpus”

**Política recomendada**
- no usar flat top-k como única vía;
- enrutar a ruta jerárquica / graph / summary-aware.

**Racional**
GraphRAG y rutas jerárquicas mejoran consultas corpus-wide o de síntesis global [R11][R13].

### 6.4 Documentos largos, PDFs y multimodales

**Política recomendada**
- layout-aware parsing;
- OCR + regiones;
- jerarquía de secciones;
- chunks multimodales con captions y vecinos.

**Racional**
La estructura visual e inter-página importa; MultiDocFusion muestra ganancias concretas en retrieval y QA [R8].

### 6.5 Multilingüe

**Política recomendada**
- retriever multilingüe;
- idioma preservado en provenance;
- si downstream necesita un idioma pivote, hacerlo después de retrieval, no antes.

**Racional**
BGE-M3 soporta retrieval multilingüe y multi-función [R5]; CrossRAG sugiere ventajas cuando se unifica el idioma de evidencia tras recuperar [R32].

---

## 7. Seguridad y robustez

## 7.1 Amenazas mínimas a cubrir

El módulo **MUST** considerar al menos:

- prompt perturbation,
- query typo / paraphrase drift,
- poisoning de conocimiento,
- source spoofing,
- ACL leakage,
- stale retrieval,
- dominance de una sola fuente.

### 7.2 Controles obligatorios

1. **source integrity**
   - checksum / version / provenance;
   - quarantine de fuentes nuevas o no confiables.

2. **ACL-before-rank**
   - filtrar por permisos antes del packing final.

3. **prompt injection / likely injected flags**
   - detectar patrones tipo instrucciones embebidas en contenido.

4. **trust tiers**
   - score adicional por fuente, no solo similitud.

5. **poisoning guardrails**
   - anomalías por single-document dominance;
   - source diversity mínima;
   - conflict surfacing explícito.

6. **query robustness tests**
   - typos,
   - paraphrases,
   - adversarial prefixes.

### 7.3 Justificación

- Prefijos cortos pueden desviar respuestas factuales en RAG [R18].
- Un solo documento envenenado puede bastar para ataques stealthy [R19].
- Las perturbaciones en la query afectan de forma consistente el comportamiento de retrievers y pipelines RAG [R20][R21].

---

## 8. Evaluación, observabilidad y SLOs

## 8.1 Métricas offline mínimas

### Retrieval
- Recall@5 / @10 / @50
- MRR@10
- nDCG@10
- answerable@k
- subquery coverage
- source diversity
- rerank lift
- redundancy ratio

### Robustness
- typo robustness delta
- paraphrase invariance
- adversarial prefix sensitivity
- poisoning win rate
- confidence calibration error

### End-to-end
- faithfulness / answer relevance (RAGAs) [R22]
- noise vulnerability / context acceptability / context insensitivity / context misinterpretation (MIRAGE) [R23]

### Systems
- p50/p95/p99 latency
- rerank cost
- index freshness lag
- cache hit ratio
- candidate depth utilization

## 8.2 Requisito de evaluación

El módulo **MUST** evaluarse:
1. solo como retriever,
2. solo como retriever+reranker,
3. end-to-end en pipeline.

RAGPerf es útil para perfilar este desacople de componentes [R24].

---

## 9. Anti-patrones

1. **“Vector DB = RAG”**  
   Falso. Recuperar embeddings top-k no es una arquitectura robusta.

2. **Fixed-size chunks como única estrategia**  
   Rompe jerarquía, captions, tablas y continuidad [R6][R8].

3. **Dense-only por defecto**  
   Mala idea en dominios exact-match, numéricos o regulatorios [R14][R16].

4. **RRF siempre**  
   Si tienes set de ajuste, learned convex fusion puede ser mejor [R26].

5. **HyDE en todas las queries**  
   No; puede empeorar precisión en consultas numéricas o exactas [R15][R16].

6. **LLM reranker everywhere**  
   Costoso y no universalmente superior en queries novedosas [R28][R29].

7. **Top-k concat sin curación**  
   Aumenta ruido, redundancia y longitud; además, más contexto puede empeorar el rendimiento del LLM [R17].

8. **No registrar provenance**  
   Mata auditabilidad y dificulta depuración.

9. **No separar retrieval confidence de answer confidence**  
   Son cosas distintas.

10. **Evaluar solo answer accuracy**  
    Oculta si el fallo fue de retrieval, reranking, packing o generation [R22][R23][R24].

---

## 10. Recomendación final cerrada

### Arquitectura recomendada

```text
Corpus Parsing + Structure-Aware Chunking
        ↓
Sparse Index + Dense Index + Optional Multi-Vector Index + Metadata/ACL Index
        ↓
Query Understanding + Routing
        ↓
Parallel Candidate Generation
        ↓
Hybrid Fusion (learned CC if dev set, else RRF)
        ↓
Cross-Encoder Reranking
        ↓
Coverage/Diversity/Answerability-Aware Evidence Curation
        ↓
Confidence-Gated Corrective Retrieval
        ↓
EvidenceBundle → micro-extractor
```

### Qué considero “estado del arte robusto”
No una sola técnica, sino esta combinación:

- **structure-aware chunking** como base;
- **hybrid retrieval** como política default;
- **cross-encoder reranking** como default;
- **listwise / LLM reranking** como escalado, no como default;
- **decomposition / hierarchical / graph route** en consultas complejas;
- **minimal sufficient context** como principio de packing;
- **confidence-gated corrective loops**;
- **hardening explícito** contra perturbación, poisoning y ACL leakage.

Esa es, hoy, la especificación más potente y robusta para un módulo Retrieval / RAG que deba alimentar seriamente una capa posterior de `micro-extractor → canonical compiler → relation/validation`.

---

## 11. Referencias base

- [R1] Lewis et al. (2020), *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*. <https://arxiv.org/abs/2005.11401>
- [R2] Formal et al. (2021), *SPLADE v2: Sparse Lexical and Expansion Model for Information Retrieval*. <https://arxiv.org/abs/2109.10086>
- [R3] Gao et al. (2023), *Precise Zero-Shot Dense Retrieval without Relevance Labels (HyDE)*. <https://aclanthology.org/2023.acl-long.99/>
- [R4] Santhanam et al. (2022), *ColBERTv2: Effective and Efficient Retrieval via Lightweight Late Interaction*. <https://aclanthology.org/2022.naacl-main.272/>
- [R5] Chen et al. (2024), *M3-Embedding / BGE-M3*. <https://aclanthology.org/2024.findings-acl.137/>
- [R6] Günther et al. (2024), *Late Chunking: Contextual Chunk Embeddings Using Long-Context Embedding Models*. <https://arxiv.org/abs/2409.04701>
- [R7] Merola & Singh (2025), *Reconstructing Context: Evaluating Advanced Chunking Strategies for RAG*. <https://arxiv.org/abs/2504.19754>
- [R8] Shin et al. (2025), *MultiDocFusion: Hierarchical and Multimodal Chunking Pipeline for Enhanced RAG on Long Industrial Documents*. <https://aclanthology.org/2025.emnlp-main.1062/>
- [R9] Ammann et al. (2025), *Question Decomposition for Retrieval-Augmented Generation*. <https://arxiv.org/abs/2507.00355>
- [R10] Choe et al. (2025), *Hierarchical Retrieval with Evidence Curation for Open-Domain Financial Question Answering on Standardized Documents*. <https://aclanthology.org/2025.findings-acl.855/>
- [R11] Tao et al. (2025), *TreeRAG: Unleashing the Power of Hierarchical Storage for Retrieval-Augmented Generation*. <https://aclanthology.org/2025.findings-acl.20/>
- [R12] Liu et al. (2025), *HopRAG: Multi-Hop Reasoning for Logic-Aware Retrieval-Augmented Generation*. <https://aclanthology.org/2025.findings-acl.97/>
- [R13] Edge et al. (2024), *From Local to Global: A Graph RAG Approach to Query-Focused Summarization*. <https://arxiv.org/abs/2404.16130>
- [R14] Akarsu et al. (2026), *From BM25 to Corrective RAG: Benchmarking Retrieval Strategies for Text-and-Table Documents*. <https://arxiv.org/abs/2604.01733>
- [R15] Medrano et al. (2026), *Scaling Retrieval Augmented Generation with RAG Fusion: Lessons from an Industry Deployment*. <https://arxiv.org/abs/2603.02153>
- [R16] Juclà et al. (2026), *Retrieval Enhancements for RAG: Insights from a Deployed Search Feature*. <https://aclanthology.org/2026.eacl-industry.13/>
- [R17] Du et al. (2025), *Context Length Alone Hurts LLM Performance Despite Perfect Retrieval*. <https://arxiv.org/abs/2510.05381>
- [R18] Hu et al. (2024), *Prompt Perturbation in Retrieval-Augmented Generation based Large Language Models*. <https://arxiv.org/abs/2402.07179>
- [R19] Chang et al. (2025), *One Shot Dominance: Knowledge Poisoning Attack on Retrieval-Augmented Generation Systems*. <https://aclanthology.org/2025.findings-emnlp.1023/>
- [R20] Perçin et al. (2025), *Investigating the Robustness of Retrieval-Augmented Generation to Input Perturbations*. <https://aclanthology.org/2025.gem-1.38/>
- [R21] Hu et al. (2024), *Prompt Perturbation in Retrieval-Augmented Generation based Large Language Models*. <https://arxiv.org/abs/2402.07179>
- [R22] Es et al. (2024), *RAGAs: Automated Evaluation of Retrieval Augmented Generation*. <https://aclanthology.org/2024.eacl-demo.16/>
- [R23] Park et al. (2025), *MIRAGE: A Metric-Intensive Benchmark for Retrieval-Augmented Generation Evaluation*. <https://aclanthology.org/2025.findings-naacl.157/>
- [R24] Li et al. (2026), *RAGPerf: An End-to-End Benchmarking Framework for Retrieval-Augmented Generation Systems*. <https://arxiv.org/abs/2603.10765>
- [R25] Wang et al. (2022), *Text Embeddings by Weakly-Supervised Contrastive Pre-training (E5)*. <https://arxiv.org/abs/2212.03533>
- [R26] Bruch et al. (2022/2024), *An Analysis of Fusion Functions for Hybrid Retrieval*. <https://arxiv.org/abs/2210.11934>
- [R27] Yoon et al. (2024), *ListT5: Listwise Reranking with Fusion-in-Decoder Improves Zero-shot Retrieval*. <https://aclanthology.org/2024.acl-long.125/>
- [R28] Abdallah et al. (2025), *How Good are LLM-based Rerankers? An Empirical Analysis of State-of-the-Art Reranking Models*. <https://aclanthology.org/2025.findings-emnlp.305/>
- [R29] Jha et al. (2024), *Jina-ColBERT-v2: A General-Purpose Multilingual Late Interaction Retriever*. <https://aclanthology.org/2024.mrl-1.11/>
- [R30] Yan et al. (2024), *Corrective Retrieval Augmented Generation (CRAG)*. <https://arxiv.org/abs/2401.15884>
- [R31] Asai et al. (2024), *Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection*. <https://openreview.net/forum?id=hSyW5go0v8>
- [R32] Ranaldi et al. (2025/2026), *Multilingual Retrieval-Augmented Generation for Knowledge-Intensive Task / CrossRAG*. <https://arxiv.org/abs/2504.03616>

## 12. Nota de uso

Donde cito preprints 2026, los uso como **evidencia direccional**, no como consenso cerrado.  
La parte verdaderamente estable de esta spec no depende de una moda puntual, sino de una convergencia bastante clara:

**chunking con estructura + retrieval híbrido + reranking + curation + corrective loops bajo gating + seguridad + observabilidad**.
