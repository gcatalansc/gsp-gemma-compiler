---
title: "02 — Módulo Retrieval / RAG"
scope: pre-semantic-compilation
date: 2026-04-12
upstream: RetrievalRequest
downstream: EvidenceBundle → Semantic Compilation (03-SEMANTIC-COMPILATION.md)
---

# 02 — Módulo Retrieval / RAG

## 0. Tesis

En esta arquitectura, **Retrieval / RAG** no es "un vector DB + top-k".
Es un **módulo de grounding** cuya función es devolver un **`EvidenceBundle` mínimo, suficiente, auditable, seguro y ordenado** para el módulo de Semantic Compilation, no para "responder" por sí mismo.

**El módulo termina antes de la compilación semántica.**
No canoniza predicados, no resuelve ontología profunda, no decide verdad final, no construye causalidad fuerte.

Su responsabilidad es:

1. encontrar evidencia,
2. priorizar evidencia útil,
3. curar el conjunto mínimo suficiente,
4. preservar provenance y confianza,
5. entregar una salida robusta al downstream.

> Para los contratos formales de `RetrievalRequest` y `EvidenceBundle`, ver [`04-CONTRACTS.md`](04-CONTRACTS.md).
> Para el modelo de amenazas completo, ver [`06-SECURITY.md`](06-SECURITY.md).
> Para métricas y SLOs, ver [`05-EVALUATION.md`](05-EVALUATION.md).

---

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

---

## 2. Principios normativos

### 2.1 Principios no negociables

1. El módulo **MUST** optimizar **recall útil bajo presupuesto**, no recall bruto sin control.
2. El módulo **MUST** preservar **provenance por evidencia**: documento, chunk, span, versión, fecha, canal de recuperación.
3. El módulo **MUST NOT** entregar al downstream una simple lista de chunks sin curación.
4. El módulo **MUST** ser **structure-aware**: títulos, secciones, tablas, páginas, captions y jerarquía documental deben preservarse.
5. El módulo **SHOULD** usar **múltiples canales de retrieval** (al menos lexical + semantic) en dominios no triviales.
6. El módulo **SHOULD** rerankear antes de empaquetar contexto.
7. El módulo **MUST** minimizar longitud final de contexto sin perder cobertura crítica.
8. El módulo **MUST** ser robusto a: typos, paraphrase, queries conversacionales, multi-hop, fuentes conflictivas, poisoning / prompt injection.
9. El módulo **MUST** devolver una señal explícita de: confianza de recuperación, suficiencia de evidencia, conflicto entre fuentes, necesidad de corrective loop.
10. El módulo **MUST** aplicar ACL / permisos / scopes **antes** del ranking final, no solo después.

### 2.2 No-responsabilidades

El módulo **no** debe:

- responder la pregunta final;
- convertir hechos a predicados canónicos;
- hacer fusión epistemológica profunda;
- inferir causalidad como salida primaria;
- ocultar evidencia original bajo resúmenes sin trazabilidad.

---

## 3. Arquitectura normativa

### 3.1 Submódulo A — Corpus modeling, parsing e indexación

#### A.1 Representación documental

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

Cada chunk **MUST** conocer: `doc_id`, `parent_id`, `section_path`, `page`, `version`, `source_uri`, `acl_scope`, `trust_tier`.

#### A.2 Chunking

**Regla principal:** fixed-size chunking puro **MUST NOT** ser la única estrategia.

El módulo **SHOULD** usar esta jerarquía de preferencia:

1. **structure-aware chunking** por títulos, subtítulos, párrafos, captions y bloques lógicos;
2. **late chunking** cuando el documento es largo y el presupuesto de embedding lo permite [R6];
3. **contextualized chunks** cuando los chunks quedan demasiado ambiguos sin contexto global [R7];
4. **multimodal / layout-aware chunking** en PDFs escaneados, tablas multi-página o documentos visualmente ricos [R8].

#### A.3 Recomendación práctica de chunking

**Perfil general:**
- leaf chunks: 150–400 tokens, respetando fronteras semánticas;
- parent context: título + sección + 1 oración vecina o caption;
- overlap: bajo y semántico, no sliding window ciego como política principal.

**Perfil tablas:**
Cada tabla **SHOULD** generar al menos: chunk de caption/título, chunks por row-group, chunks por cell-neighborhood textualizado, punteros a página y headers.

**Perfil PDFs complejos:**
Para PDFs visuales o escaneados, el pipeline **SHOULD** preservar: regiones, layout, OCR, jerarquía de secciones, vínculos entre elementos visuales y textuales [R8].

#### A.4 Índices obligatorios

El stack canónico **SHOULD** mantener, al menos, cuatro índices:

| Índice | Baseline mínimo | Preferible | Cuándo |
|---|---|---|---|
| Sparse lexical | BM25 | SPLADE / learned sparse [R2][R14] | siempre |
| Dense single-vector | E5 [R25] | BGE-M3 [R5] | siempre |
| Multi-vector / late-interaction | ColBERTv2 [R4] | — | tier alto, interacción token-token fina |
| Metadata / ACL / freshness | filtros por fecha, fuente, tipo, tenant, permisos, versión | — | siempre |

#### A.5 Decisión de familias de retriever

| Necesidad | Recomendación fuerte |
|---|---|
| perfil robusto mínimo | BM25 + E5/BGE-M3 |
| exactitud terminológica / IDs / números | BM25 o SPLADE con peso alto |
| máxima calidad en texto abierto | añadir ColBERTv2 |
| multilingüe | BGE-M3 o multilingual E5 |
| un solo modelo para dense+sparse+multivector | BGE-M3 [R5] |
| corpus pequeño / local | BM25 + dense básico puede bastar |

---

### 3.2 Submódulo B — Query understanding y routing

Este submódulo **MUST** decidir **cómo** recuperar, no solo **qué** recuperar.

#### B.1 Normalización mínima

- lowercase / unicode normalization cuando aplique;
- conservación de entidades sensibles a forma (IDs, ticker, códigos, artículos legales);
- resolución de anáforas si hay contexto conversacional;
- language detection;
- intent / task classification;
- extraction de constraints: fecha, entidad, comparación, modalidad, fuente, recency, precisión numérica.

#### B.2 Clases de query

El router **SHOULD** clasificar, como mínimo, en:

- **exact / numeric / identifier-heavy**
- **semantic / fuzzy**
- **comparative / multi-entity**
- **multi-hop**
- **global synthesis / corpus-wide**
- **multimodal**
- **conversational**
- **multilingual / cross-lingual**

#### B.3 Routing recomendado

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

#### B.4 Reescritura y descomposición

- **Conversational rewrite**: **SHOULD** activarse cuando hay anáforas, elipsis o referencias al turno anterior.
- **Question decomposition**: **SHOULD** activarse en queries comparativas o multi-hop, porque mejora cobertura y ranking cuando la evidencia está distribuida [R9].
- **HyDE**: **MAY** usarse cuando hay semantic gap fuerte y poco supervision; **SHOULD NOT** activarse por defecto en queries numéricas, exact-match o corpora dominados por tablas, donde puede no ayudar o incluso degradar [R15][R16].

---

### 3.3 Submódulo C — Candidate generation de alta cobertura

#### C.1 Objetivo

El objetivo de esta fase es **cobertura alta con ruido tolerable**.

#### C.2 Estrategia canónica

Para cada query (o subquery), ejecutar en paralelo:

1. sparse retrieval
2. dense retrieval
3. multi-vector retrieval (si está disponible y el presupuesto lo permite)
4. metadata-filtered retrieval
5. optional hierarchy/graph traversal en rutas globales o multi-hop

Cada canal devuelve `top_n_channel` candidatos.
Recomendación práctica: 30–100 por canal; 100–200 solo en rutas difíciles.

#### C.3 Regla de negocio crítica

La recuperación **MUST** ocurrir sobre **chunks + contexto local + jerarquía**, no sobre chunks "desnudos".

Cada candidato **SHOULD** incluir: texto del chunk, título / sección padre, caption o header si aplica, vecinos mínimos relevantes, punteros a spans y página.

---

### 3.4 Submódulo D — Fusión de canales

#### D.1 Política general

La fusión híbrida **SHOULD** ser la política por defecto.

La evidencia actual sugiere:

- lexical y semantic son complementarios [R14][R26];
- **convex combination / learned fusion** puede superar a RRF si se dispone de un set pequeño de calibración y score normalization razonable [R26];
- **RRF** sigue siendo una opción muy robusta cuando no hay datos de ajuste o cuando los scores son heterogéneos [R14][R15].

#### D.2 Regla normativa

- Si existe `dev set` representativo: **SHOULD** usarse **learned convex fusion**.
- Si no existe `dev set`: **MUST** usarse **RRF** como fallback robusto.
- La fusión **MUST** registrar por cada item: score por canal, score de fusión, canales que lo recuperaron.

#### D.3 Fórmula recomendada (cuando hay calibración)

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

### 3.5 Submódulo E — Reranking

#### E.1 Política canónica

**Reranking es obligatorio** en corpora no triviales.

La evidencia reciente favorece una arquitectura de dos etapas: candidate generation híbrida → reranking neural [R14][R15].

#### E.2 Orden recomendado de robustez

1. **Cross-encoder reranker** — default estable
2. **Listwise reranker** — para top-N pequeño y máxima precisión
3. **LLM reranker** — solo como escalado o caso duro, no como default universal

#### E.3 Reglas normativas

- **Cross-encoder** **SHOULD** ser el default por costo/calidad.
- **Listwise reranking** **MAY** aplicarse sobre top 20–50 si la tarea exige máxima precisión y hay presupuesto; modelos listwise han mostrado mejoras sobre RankT5 en zero-shot [R27].
- **LLM-based reranking** **SHOULD NOT** ser el default universal. La evidencia muestra buen rendimiento en algunos escenarios, pero generalización variable en queries novedosas y overhead alto [R28][R29].

#### E.4 Profundidad recomendada

- rerank depth general: 30–100;
- dominios con alta ambigüedad: 100–200;
- LLM rerank: solo top pequeño y bajo gating.

#### E.5 Principio clave

El reranker **MUST** puntuar contra la **query original**, no solo contra subqueries, para no perder la intención global en preguntas comparativas o multi-hop [R9].

---

### 3.6 Submódulo F — Evidence curation y packing

Aquí ocurre la diferencia entre un retriever fuerte y un simple top-k concat.

#### F.1 Objetivo

Construir el **conjunto mínimo suficiente** de evidencia bajo presupuesto de tokens.

#### F.2 Operaciones obligatorias

1. deduplicación near-duplicate;
2. penalización de redundancia;
3. cobertura por subquery / entidad / hop;
4. diversidad de documentos / fuentes;
5. completitud local: headings, captions, vecinos, cell-neighborhood;
6. detección de conflicto;
7. compresión no destructiva;
8. ordenamiento final.

#### F.3 Función objetivo recomendada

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

#### F.4 Regla crítica

El evidence packer **MUST NOT** maximizar solo score de relevancia.
Debe maximizar **relevancia + cobertura + diversidad + suficiencia**.

#### F.5 Ordenamiento final

El orden final **SHOULD** seguir esta lógica:

1. primero evidencia central de mayor answerability;
2. luego complementos necesarios para completar hops;
3. luego contexto auxiliar mínimo;
4. al final evidencia conflictiva o de menor confianza marcada como tal.

Esto reduce dependencia en largos prompts y está alineado con evidencia sobre degradación por longitud [R17].

---

### 3.7 Submódulo G — Confidence gating y corrective retrieval

#### G.1 Cuándo activar corrective retrieval

Un corrective loop **SHOULD** activarse si se cumple alguno de estos criterios:

- margen de reranking bajo;
- baja coincidencia entre canales;
- cobertura incompleta de subqueries;
- evidencia conflictiva;
- answerability estimada baja;
- demasiada redundancia;
- ausencia de source consensus.

#### G.2 Corrective actions permitidas

1. query rewrite;
2. subquery decomposition;
3. cambio de pesos sparse/dense;
4. aumento de rerank depth;
5. cambio a ruta jerárquica / graph;
6. contextual retrieval;
7. complementary question generation al estilo HiREC / CRAG [R10][R30];
8. selective second-pass retrieval.

#### G.3 Regla de prudencia

Los bucles correctivos **MUST** estar **gobernados por confianza y presupuesto**.
No deben activarse siempre.

Motivo: Self-RAG y CRAG muestran utilidad de retrieval adaptativo/correctivo [R30][R31], pero en producción, multi-query fusion y recall bruto extra pueden diluirse después de reranking y truncation si no se gatean [R15].

---

## 4. Reglas por tipo de problema

### 4.1 Queries exactas / numéricas / regulatorias / financieras

**Política:** peso alto a sparse; table-aware retrieval; sin HyDE por defecto; reranking estricto; packing corto.

**Racional:** BM25 y señales lexicales siguen siendo muy fuertes en documentos con numerales, identifiers y tablas; benchmarks recientes muestran que dense-only no domina universalmente en este régimen [R14][R16].

### 4.2 Queries multi-hop / comparativas

**Política:** decomposition, recuperación por subquery, fusión del candidate pool, rerank contra query original, coverage-aware curation.

**Racional:** La evidencia suele estar fragmentada entre documentos; decomposition mejora cobertura y luego reranking filtra ruido [R9].

### 4.3 Queries globales o "temas del corpus"

**Política:** no usar flat top-k como única vía; enrutar a ruta jerárquica / graph / summary-aware.

**Racional:** GraphRAG y rutas jerárquicas mejoran consultas corpus-wide o de síntesis global [R11][R13].

### 4.4 Documentos largos, PDFs y multimodales

**Política:** layout-aware parsing; OCR + regiones; jerarquía de secciones; chunks multimodales con captions y vecinos.

**Racional:** La estructura visual e inter-página importa; MultiDocFusion muestra ganancias concretas en retrieval y QA [R8].

### 4.5 Multilingüe

**Política:** retriever multilingüe; idioma preservado en provenance; si downstream necesita un idioma pivote, hacerlo después de retrieval, no antes.

**Racional:** BGE-M3 soporta retrieval multilingüe y multi-función [R5]; CrossRAG sugiere ventajas cuando se unifica el idioma de evidencia tras recuperar [R32].

---

## 5. Interacción con Semantic Compilation

El `EvidenceBundle` que este módulo produce alimenta directamente al `micro-extractor` de la capa de Semantic Compilation (ver [`03-SEMANTIC-COMPILATION.md`](03-SEMANTIC-COMPILATION.md)).

### 5.1 Lo que Semantic Compilation espera del `EvidenceBundle`

- Evidencia ya delimitada con spans originales, secciones y metadatos de documento.
- Contexto local suficiente para que el extractor no necesite rehacer retrieval.
- Tablas linealizadas con coordenadas preservadas.
- Flags de confianza, conflicto e injection ya calculados.
- Provenance completo para que cada mención extraída sea trazable hasta su origen.

### 5.2 Señales que Semantic Compilation puede devolver al Retrieval

En una implementación con feedback loop, el módulo de Semantic Compilation **MAY** señalar al módulo de Retrieval:

- `evidence_gap`: subqueries o entidades no cubiertas;
- `low_extraction_confidence`: evidencia ambigua que podría beneficiarse de contexto adicional;
- `conflict_escalation`: conflictos que requieren fuentes adicionales para resolverse.

Estas señales **SHOULD** integrarse como inputs del corrective retrieval (submódulo G) cuando el presupuesto lo permita.

> Para el detalle completo de las referencias bibliográficas, ver [`08-REFERENCES.md`](08-REFERENCES.md).
