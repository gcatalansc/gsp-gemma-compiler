# Especificación Técnica De GSP-Gemma Compiler 0.2

Estado: vigente. Última verificación funcional: release 0.2.0. Idioma normativo:
español. Esta especificación describe el código ejecutable, no una arquitectura
aspiracional.

## Índice

1. Autoridad, versión y alcance
2. Tesis y frontera post-RAG
3. Arquitectura E2E y estados
4. Contratos exactos
5. Ingesta y sidecar semántico
6. Retrieval SQLite FTS5
7. EvidenceBundle
8. Extracción determinista
9. Compilación canónica
10. Provenance, incertidumbre y contradicciones
11. Contrato de razonamiento y obligaciones
12. Selector marginal y registro de decisiones
13. TaskProjectionBundle, suficiencia y router
14. Prompt, modelo y fallback
15. Verificación posterior y finalización
16. Persistencia, reportes y observabilidad
17. Ruta agéntica experimental
18. Determinismo y complejidad
19. Errores, fail-closed y seguridad
20. API, CLI y configuración
21. Matriz código, contrato y prueba
22. Límites y afirmaciones prohibidas

## 1. Autoridad, Versión Y Alcance

Existen dos autoridades complementarias:

1. [`gsp-spec`](https://github.com/gcatalansc/gsp-spec), tag
   `gsp-exact-2026.04.12`, define schemas, semántica, ontología, fixtures y
   OpenAPI. Su `HASH_MANIFEST.csv` es la autoridad byte a byte.
2. Este repositorio define qué subconjunto ejecutable implementa la versión
   0.2, cómo lo ejecuta y qué evidencia puede publicar.

`upstream.lock.json` fija repositorio, tag, commit, SHA256 del ZIP y SHA256 del
manifiesto. El bootstrap verifica ambos hashes. Si esta especificación difiere
de un schema canónico, prevalece el schema y el documento debe corregirse.

Los términos MUST, MUST NOT, SHOULD y MAY conservan el sentido de RFC 2119. En
este documento se traducen como DEBE, NO DEBE, DEBERÍA y PUEDE.

Implementado: Markdown/TXT, SQLite FTS5, bundles exactos, compilación
determinista, proyección, mock, Ollama, trazas, evaluación y simulador agéntico
sin efectos. No implementado: plataforma distribuida, memoria larga, conectores,
autenticación, MT5, ejecución autónoma ni UI de producción.

## 2. Tesis Y Frontera Post-RAG

GSP 0.2 no sustituye retrieval. Recibe evidencia recuperada y ejecuta trabajo
semántico previo para que un modelo pequeño atienda hechos, relaciones,
restricciones, vigencia y ausencia de evidencia en vez de limpiar chunks.

La frontera pública primaria es:

```python
GSPCompiler.compile_bundle(
    query: str,
    evidence_bundle: EvidenceBundle,
    category: str | None = None,
    reasoning_packet: dict | None = None,
) -> CompilationResult
```

Un retriever externo puede integrarse si produce un `EvidenceBundle` exacto.
En una comparación válida, RAG y compiled DEBEN usar los mismos chunks. Compiled
solo puede seleccionar proposiciones cuyos `chunk_id` estén en ese bundle.

Tesis medible y acotada: para consultas multi-evidencia con secuencia,
restricciones, conflicto de versión, suficiencia o decisiones, un paquete
semántico puede mejorar calidad de contenido y reducir tokens. No se presupone
ventaja en lookup factual simple.

## 3. Arquitectura E2E Y Estados

```text
archivos Markdown/TXT
  -> documentos y párrafos con spans
  -> proposiciones y relaciones offline
  -> SQLite: documents/chunks/propositions/relations + FTS5
consulta
  -> expansión léxica
  -> top-k chunks compartidos
  -> EvidenceBundle exacto
  -> extracción de claims
  -> CandidateBundle exacto
  -> CompilationBundle exacto
  -> ValidationReport + UncertaintyMap
  -> contrato de razonamiento sin gold
  -> packer de proposiciones/relaciones limitado a top-k
  -> TaskProjectionBundle exacto
  -> gate de suficiencia y router
  -> REASONING_EVIDENCE_PACKET_V3
  -> mock u Ollama
  -> respuesta, citas, métricas y trazas
```

Estados operativos relevantes:

| Objeto | Estados |
| --- | --- |
| evidencia | `sufficient`, `insufficient` |
| proposición | `current`, `legacy`, `draft`, `deprecated`, `unspecified` |
| modalidad | `required`, `prohibited`, `recommended`, `permitted`, `asserted` |
| validación | `pass`, `fail`, `partial` según contrato |
| router | `rag`, `compiled`; graph queda pausado |
| respuesta | `valid_json`, `structured_text`, `invalid_json` |
| decisión agéntica | `execute`, `plan`, `clarify`, `abstain`, `escalate` |

Una etapa no puede declarar éxito si su contrato no valida. Benchmark y demo
fallan cerrados si hash, schemas o fixtures no pasan.

## 4. Contratos Exactos

Los nombres siguientes son conceptos; las propiedades normativas viven en
`gsp-spec/core/gsp/schemas/`.

| Artefacto | Campos superiores requeridos |
| --- | --- |
| `RetrievalRequest` | `request_id`, `query`, `freshness_requirements`, `source_constraints`, `budgets`, `retrieval_policy` |
| `EvidenceBundle` | `request_id`, `normalized_query`, `rewritten_queries`, `subqueries`, `route_taken`, `retrieval_confidence`, `evidence_sufficiency`, `conflicts_present`, `evidence_items`, `debug` |
| `CandidateBundle` | `request_id`, `extractor_version`, `mentions`, `candidate_frames`, `candidate_relations` |
| `CompilationBundle` | `request_id`, `extractor_version`, `schema_version`, `ontology_version`, `timestamp`, `compilation_version`, `assumptions`, `mentions`, `canonical_entities`, `frames`, `relations`, `validation`, `uncertainty_map`, `patch_log` |
| `ValidationReport` | `request_id`, `compilation_bundle_ref`, `generated_at`, `status`, `shape_violations`, `ontology_violations`, `contradiction_clusters`, `inferred_facts`, `unresolved_items` |
| `UncertaintyMap` | `request_id`, `compilation_bundle_ref`, `generated_at`, `items` |
| `TaskProjectionBundle` | `request_id`, `task_type`, `objective`, `context_plan_ref`, `profile`, `injected_blocks`, `mandatory_citations`, `abstention_policy`, `uncertainty_notes`, `output_contract` |

`GSPCompiler.compile_bundle` valida el input y los seis outputs runtime con JSON
Schema Draft 2020-12 y `FormatChecker`. Referencias relativas se resuelven por
URI física, `$id`, nombre de archivo y alias `schema://contracts/`.

Objetos compactos internos están permitidos. Antes de cruzar una frontera
pública se convierten al schema exacto. No existen schemas públicos locales.

## 5. Ingesta Y Sidecar Semántico

Fuente: `src/gspgemma/ingest/pipeline.py` y
`src/gspgemma/semantic/pipeline.py`.

### Entrada y salida

- Entrada: directorio recursivo; solo `.md` y `.txt` UTF-8.
- Salida: `gspgemma.corpus-index.v1` con documentos, chunks, proposiciones y
  relaciones.

### Algoritmo documental

1. Enumera archivos en orden estable de `Path`.
2. `doc_id = "doc-" + sha256(relative_path)[:12]`.
3. Markdown actualiza una pila de encabezados H1-H6; TXT no interpreta títulos.
4. Una línea vacía o un encabezado cierra el párrafo.
5. El chunk es un párrafo unido con espacios, conserva `span_start/span_end` en
   offsets del archivo y recibe `chunk-NNN`.
6. El documento conserva URI absoluta, ruta relativa, título, SHA256 del texto y
   número de chunks.

No existe chunking por tokens, overlap artificial ni llamada LLM. El límite es
deliberado: tablas complejas o párrafos enormes permanecen como una unidad.

### Sidecar offline

Cada chunk se segmenta con `[^.!?\n]+(?:[.!?]+|$)`. Por oración se calcula:

- ID estable SHA256 de chunk, offset y texto;
- quote exacta y oración anterior/siguiente;
- tokens-entidad normalizados;
- status, modalidad, roles genéricos y peso de autoridad;
- `support_hash` y provenance con documento, chunk, URI y span absoluto.

Pesos de autoridad: current 1.0, unspecified 0.8, legacy 0.5, draft 0.35 y
deprecated 0.2. La clasificación usa lexicones inglés/español; no resuelve
coreferencia abierta ni equivalencia semántica general.

Relaciones offline:

- `adjacent_context` entre oraciones consecutivas, peso 0.45;
- `causes` o `precedes` solo con conectores discursivos explícitos, peso 0.95;
- `related_by_entities` cuando comparten al menos dos términos, con grado máximo
  12 por proposición;
- `version_contrast`, `supersedes`, `requires` y `contradicts` cuando markers y
  status satisfacen reglas deterministas.

El sidecar nunca reemplaza el texto: todo nodo vuelve a una quote y span.

## 6. Retrieval SQLite FTS5

Fuentes: `src/gspgemma/retrieval/pipeline.py` y
`src/gspgemma/retrieval/sqlite_store.py`.

SQLite materializa seis superficies: `documents`, `chunks`, `chunks_fts`,
`propositions`, `propositions_fts` y `proposition_relations`. La reconstrucción
elimina y crea las tablas en una transacción local.

### Recuperación de chunks

```text
query
 -> normalize/casefold
 -> expansión léxica determinista
 -> FTS query: token1 OR token2 ...
 -> pool = max(top_k * 6, 20)
 -> bm25(chunks_fts) invertido + lexical_score
 -> orden score DESC, chunk_id ASC
 -> primeros top_k
```

Score léxico por defecto:

```text
matched = suma de frecuencias de términos de consulta
coverage = términos únicos encontrados / términos únicos consultados
lexical = matched / sqrt(tokens_chunk) + coverage
hybrid = -bm25 + lexical
```

Existe `length_bonus = matched * log(1 + tokens_chunk) + coverage` como ablación,
no como default. La expansión contiene aliases generales y reglas históricas de
datasets; por ello retrieval no se presenta como retriever universal.

Empates se rompen por `chunk_id`. Si no hay coincidencias, el bundle queda
`insufficient`; no se inventa evidencia ni se amplía mediante LLM.

## 7. EvidenceBundle

Cada chunk recuperado se convierte en `evidence_item` con UUIDv5 estable sobre
consulta y chunk. Incluye documento, chunk, URI, título, sección, modalidad,
spans, texto, metadata, scores, ruta y flags.

En 0.2 los defaults son idioma `en`, trust tier `high`, versión `1`, canal
`sqlite_fts5` o `lexical`, trust 1.0 y flags de inyección en false. Estos valores
son limitaciones del slice, no una evaluación de seguridad real.

`retrieval_confidence = min(1, sum(score_sparse) / top_k)`. `debug` registra
profundidad y rondas correctivas; el slice no ejecuta reranker neuronal ni ronda
correctiva. Antes de compilar, el bundle completo valida contra upstream.

## 8. Extracción Determinista

Fuente: `src/gspgemma/compiler/pipeline.py`.

`extract_claims` recorre `evidence_items` y ventanas de oración. Reconoce
requisitos, prohibiciones, condiciones, afirmaciones operativas, scope,
versionado y relaciones superficiales. Un `ExtractedClaim` conserva:

```text
claim_id, subject, predicate, object_text, polarity
claim_text, quote, local_context_before/after
condition, claim_type, modality, qualifiers
evidence_id, doc_id, chunk_id, source_uri, span_start/end, support_hash
```

Los IDs y support hashes son estables. `claim_type` diferencia requisito,
prohibición, scope, capability, version y assertion. La modalidad no se deriva
del modelo. La condición se extrae de prefijos `if/when/unless` y equivalentes
limitados.

Errores posibles: una oración compuesta puede quedar demasiado gruesa; una
paráfrasis sin markers puede ser `assertion`; listas complejas pueden perder
granularidad. La evaluación clasifica posteriormente `retrieved_not_extracted`,
pero esa taxonomía gold nunca entra a runtime.

## 9. Compilación Canónica

```python
claims = extract_claims(evidence_bundle)
candidate = build_candidate_bundle(evidence_bundle, claims)
compilation = build_compilation_bundle(evidence_bundle, candidate, claims)
validation = build_validation_report(compilation)
uncertainty = build_uncertainty_map(compilation)
```

`CandidateBundle` materializa menciones, candidate frames y candidate relations.
`CompilationBundle` genera entidades canónicas, frames, relaciones, validación,
uncertainty map y patch log. No llama a un LLM ni usa `expected_claims`.

Todo frame aceptado conserva claim, quote, qualifiers, estado epistémico,
validation state y `provenance.support[]`. Canonización en este slice significa
normalización estable y ensamblaje schema-driven; no significa resolver toda
semántica del lenguaje natural.

## 10. Provenance, Incertidumbre Y Contradicciones

`support_for_claim` enlaza cada frame con evidencia, source, chunk, span, quote y
hash. Dos guardas adicionales son obligatorias:

1. un frame sin `provenance.support` produce `NonDegradationError`;
2. un frame/relation que declara conflicto sin `contradiction_clusters` produce
   `NonDegradationError`.

Contradicción básica compara claims normalizados con polaridad opuesta. Conflicto
de versión usa markers current/legacy/deprecated/draft, términos de entidad
compartidos y señales supersedes/replaces. Produce pares, relaciones y clusters;
no es Natural Language Inference y no trata ausencia de mención como negación.

`UncertaintyMap` registra items sin resolver y resumen. Un valor `unknown`,
`partial`, `local_only` o `unsupported` es preferible a omitir un campo. La
validación estructural no prueba verdad externa: prueba forma, trazabilidad y
consistencia con reglas implementadas.

## 11. Contrato De Razonamiento Y Obligaciones

`infer_reasoning_contract(query)` transforma la consulta, sin gold, en:

- intenciones: suficiencia, versión, diagnóstico, priorización, secuencia,
  comparación, scope, explicación o síntesis;
- conceptos normalizados;
- roles de evidencia requeridos con cardinalidad;
- política `supported_synthesis` o `bounded_abstention`;
- necesidad de path, relación, restricción o vigencia.

`config/obligations/default.yaml` contiene obligaciones genéricas: entregable,
audiencia, constraints, evidencia, criterios, incertidumbre, secuencia,
verificación, riesgos, forma, versionado y prohibiciones. `gsp.yaml` añade
vocabulario opcional del dominio del portfolio. Los perfiles solo detectan
obligaciones; no contienen respuestas.

`expected_claims` está prohibido en consulta, selector, proyección y prompt de
protocolos comparables. Solo se carga post-hoc para métricas y diagnóstico.

## 12. Selector Marginal Y Registro De Decisiones

La ruta 0.2 activa es proposition-first. Solo son candidatos las proposiciones
de chunks presentes en el `EvidenceBundle` compartido.

Para secuencias, se reserva primero el mejor path `precedes`, con hasta cinco
hechos. Después se selecciona greedy hasta `fact_limit=8`:

```text
score = 12 * nuevos_roles_requeridos
      + 3  * roles_requeridos
      + 4  * nuevos_términos_query
      + 1.5* términos_query
      + 3  * conexiones_a_seleccionados
      + 5  * nuevo_status_version
      + 1.5* nueva_fuente
      + 2  * authority_weight
      + 4  * retrieval_rank_gain
      - 5  * redundancia_Jaccard
      - 12 * presentation_only_no_solicitado
```

Se detiene si no hay candidatos, el mejor score no es positivo o no aporta rol,
término, conexión ni status nuevo. Relaciones expuestas se limitan a ambos
extremos seleccionados y `relation_limit=10`.

El `decision_log` por candidato registra score, overlap, roles, gains,
conectividad, ranking, diversidad, status, penalización y razón de rechazo. El
selector de claim cards del `TaskProjectionBundle` también registra
`selection_decision_log`; sirve para contrato/traza, mientras el prompt
`reasoning` consume principalmente el paquete proposition-first.

Salida `reasoning-evidence-packet-v3`: objetivo, obligaciones, contrato, facts,
relations, gaps y selection. Cada fact tiene alias corto E1..En y `evidence_id`
canónico; el alias nunca sustituye provenance.

## 13. TaskProjectionBundle, Suficiencia Y Router

Fuente: `src/gspgemma/projection/pipeline.py`.

`build_task_projection` combina CompilationBundle, query y reasoning packet.
Produce el contrato exacto con objetivo, task type, profile, injected blocks,
citations, abstention policy, uncertainty y output contract. El profile conserva
claim cards, answer units cuando aplican, plan, skeleton diagnóstico, decision
log y paquete de razonamiento.

El gate de suficiencia comprueba, entre otros:

- paquete no vacío y citas válidas;
- cobertura de roles y conceptos requeridos;
- unidades/slots esenciales;
- gaps y recomendación de abstención;
- compatibilidad de evidencia con la tarea.

El router `auto` usa señales de clase de tarea, overlap, ruido, policy/version y
el gate:

| Consulta | Ruta candidata |
| --- | --- |
| lookup factual o coincidencia exacta | RAG |
| planificación, auditoría o decisión multi-evidencia | compiled si suficiente |
| restricciones, prohibiciones o current-vs-legacy | compiled si suficiente |
| paquete insuficiente | RAG o abstención acotada |

El router decide antes de generación, pero después de pagar parte del coste de
compilación. Graph-compiled permanece pausado y no participa del claim público.

## 14. Prompt, Modelo Y Fallback

El estilo público 0.2 es `compiled_prompt_style="reasoning"`. Renderiza una sola
representación principal:

```text
REASONING_EVIDENCE_PACKET_V3
TASK_INTENTS
REQUIRED_EVIDENCE_ROLES / COVERED_ROLES
RESPONSE_POLICY
OBLIGATIONS
ROLE_FACT_BINDINGS
FACTS [E1..En]
RELATIONS
MISSING_SUPPORT
RULES
```

No preescribe la respuesta ni usa `answer_blueprint`. Los estilos legacy,
compact y blueprint siguen en el código para ablaciones e historia, no gobiernan
`GSPCompiler.run_corpus`.

El modelo debe responder 3-6 bullets, cada uno con alias de evidencia, cubrir
roles disponibles y declarar gaps. Tras generar, aliases E1..En se resuelven a
UUIDs de evidencia sin reescribir la prosa.

Proveedores:

- mock: determinista, CI sin GPU ni clave;
- Ollama: `/api/generate`, temperatura configurable, formato JSON cuando aplica,
  Gemma 4 E2B/E4B como pista publicada.

Thinking acepta off/on/auto; el benchmark primario congelado usa off. JSON se
parsea removiendo fences y comas finales. Si compiled entrega texto estructurado
pero no JSON, se conserva como `structured_text` y se extraen citas inline. El
fallback no-Gemma es experimental y no prueba portabilidad.

## 15. Verificación Posterior Y Finalización

La ruta comparable conserva la respuesta primaria. La evaluación calcula:

- validez de IDs y citas;
- soporte lexical de claims;
- expected support post-hoc;
- unidades cubiertas;
- claims extra o unsupported;
- parse status, tokens y latencia.

Verifier y repair pueden producir diagnósticos o candidatos reparados en
protocolos explícitos. No reemplazan silenciosamente la respuesta comparable y
no pueden usar gold en runtime. El finalizador determinista puede normalizar
estructura o aliases, pero no añadir hechos, herramientas o evidencia.

Una cita válida no prueba entailment completo. El reporte conserva respuesta
original, prompt, contexto, bundles, decisión y métricas para revisión humana.

## 16. Persistencia, Reportes Y Observabilidad

SQLite es local y reconstruible; no es memoria larga ni base multiusuario. Las
tablas contienen texto y sidecar, y FTS5 solo indexa superficies de búsqueda.

Cada comando mayor escribe JSON bajo `--reports-dir`. Benchmark añade Markdown,
CSV, JSONL, HTML y Trace Explorer. La traza por fila incluye consulta, chunks,
EvidenceBundle, CandidateBundle, CompilationBundle, ValidationReport,
UncertaintyMap, TaskProjectionBundle, reasoning packet, prompt, respuesta,
citations, verifier y métricas.

`inspect-corpus` muestra documentos/chunks almacenados. `trace` y la UI permiten
seguir query -> DB -> evidencia -> bundle -> prompt -> respuesta. Los reportes
son evidencia generada, no autoridad contractual.

## 17. Ruta Agéntica Experimental

Fuentes: `src/gspgemma/agentic/pipeline.py` y
`src/gspgemma/evaluation/agentic.py`.

Entrada: tarea, snapshot tipado, catálogo de herramientas, precondiciones,
prohibiciones y evidencia. El compilador deriva candidatos, dependencias y ruta;
el modelo propone JSON; validadores comprueban referencias, argumentos, orden y
política; un simulador actualiza una copia del estado.

No invoca herramientas reales ni muta proyectos. El held-out muestra una señal
particular, pero falla el gate estricto de provenance completo. Por ello es un
experimento separado, no la API post-RAG estable ni un agente autónomo.

## 18. Determinismo Y Complejidad

Con corpus, configuración y query iguales, IDs, orden, extracción, compilación,
packing y bundles son deterministas. Ollama no garantiza bitwise determinism aun
con temperatura 0; mock sí.

Costes aproximados:

| Etapa | Complejidad |
| --- | --- |
| lectura/chunking | O(bytes del corpus) |
| proposiciones | O(oraciones) |
| pares por entidades | potencial O(P²), limitado por entidad y grado 12 |
| FTS5 | dependiente del índice + rerank de `max(6k,20)` chunks |
| extracción | O(texto top-k) |
| contradicciones | O(F²) sobre frames recuperados |
| packer | O(B * C * S), budget B <= 8 en la ruta primaria |
| validación schema | proporcional al tamaño de cada bundle |

La compilación añade CPU antes del modelo; su valor depende de recuperar ese
coste mediante menor prompt, menor salida o mejor decisión. El router existe
porque el overhead no se justifica para toda consulta.

## 19. Errores, Fail-Closed Y Seguridad

Fallos que bloquean ejecución:

- ZIP upstream con SHA distinto, ZIP Slip, manifiesto distinto o destino dentro
  del repo;
- registry/schema inválido;
- fixture válido rechazado o inválido aceptado;
- bundle que no valida;
- frame sin provenance;
- conflicto no reflejado;
- provider/modelo no disponible en una ejecución que lo exige.

La extracción ZIP valida rutas absolutas y `..` antes de extraer. Los reportes
se aíslan por directorio. La evaluación no debe filtrar `expected_claims` al
prompt. Mock evita secretos en CI.

No implementado: sandbox de documentos hostiles, ACL multi-tenant, redacción de
PII, detector robusto de prompt injection, firma de modelos ni autorización de
herramientas. Los flags actuales no deben presentarse como protección completa.

## 20. API, CLI Y Configuración

API pública:

```text
GSPCompiler.compile_bundle -> CompilationResult
GSPCompiler.run_corpus      -> GSPRunResult + gsp_run.json
```

CLI principal:

```text
verify-upstream-hashes  validate-contracts  fixture-replay
ingest                  retrieve             compile
project                 answer               benchmark
doctor                  init                 demo
inspect-corpus          trace                ui
upstream-bootstrap
```

Variables relevantes:

| Variable | Propósito |
| --- | --- |
| `GSPGEMMA_UPSTREAM_ROOT` | root exacto ya provisionado |
| `GSPGEMMA_UPSTREAM_ARCHIVE` | override de ZIP inmutable |
| `GSPGEMMA_REPORTS_DIR` | aislamiento de reportes |
| `GSPGEMMA_OBLIGATION_PROFILE` | perfil YAML versionado |
| `GSPGEMMA_ENABLE_SEMANTIC_METRIC` | métrica semántica diagnóstica opcional |

El perfil default es genérico; perfiles de dominio añaden vocabulario, nunca
gold. El paquete requiere Python 3.12 y expone `gspgemma` mediante Typer.

## 21. Matriz Código, Contrato Y Prueba

| Capacidad | Código principal | Contrato/salida | Prueba representativa |
| --- | --- | --- | --- |
| autoridad | `upstream.py`, `contracts/hashes.py` | lock + hash report | `test_release_cli.py`, `test_ci_upstream.py` |
| schemas | `contracts/loader.py`, `validator.py` | todos los bundles | `test_contracts.py` |
| ingesta | `ingest/pipeline.py` | corpus index | `test_ingest.py` |
| retrieval | `retrieval/*.py` | EvidenceBundle | `test_retrieval.py`, `test_sqlite_retrieval.py` |
| sidecar | `semantic/pipeline.py` | propositions/relations | `test_semantic_pipeline.py` |
| compilación | `compiler/pipeline.py` | Candidate/Compilation | `test_compiler.py` |
| no degradación | `contracts/guards.py` | provenance/conflicts | `test_non_degradation.py` |
| proyección | `projection/pipeline.py` | TaskProjectionBundle | `test_projection.py` |
| API | `api.py` | CompilationResult/GSPRunResult | `test_api.py` |
| modelos | `models/mock.py`, `models/ollama.py` | answer payload | `test_models.py` |
| evaluación | `evaluation/benchmark.py` | metrics/traces | `test_evaluation.py` |
| observabilidad | `observability.py`, `ui.py` | JSON/HTML | `test_observability.py`, `test_ui.py` |
| agentic experimental | `agentic/pipeline.py` | simulated proposal | `test_agentic_pipeline.py` |

Cobertura upstream del slice: RetrievalRequest/EvidenceBundle, Semantic
Compilation, Validation/Uncertainty y TaskProjection están materializados. Los
contratos de memory, runtime distribuido, transacciones, control plane y MCP se
preservan en `gsp-spec`, pero su runtime está diferido.

## 22. Límites Y Afirmaciones Prohibidas

Límites técnicos vigentes:

- atomización y roles dependen de markers y overlap léxico;
- la expansión de retrieval contiene calibración histórica;
- budget bajo omite evidencia y alto reintroduce ruido;
- contradicción no equivale a NLI;
- citas no garantizan soporte total de una frase compuesta;
- router y perfiles no eliminan dependencia de dominio;
- solo existe evidencia principal con Gemma 4 E2B;
- evaluación humana independiente y portabilidad cross-model no están cerradas.

No se permite afirmar:

- que GSP supera universalmente a RAG;
- que los resultados son una publicación científica validada;
- que el simulador es un agente de producción;
- que graph-compiled está validado;
- que los contracts locales sustituyen `gsp-spec`;
- que un test verde demuestra verdad factual externa.

La afirmación defendible actual está en [`CURRENT_RESULTS.md`](CURRENT_RESULTS.md):
hay una señal acotada de calidad de contenido y compresión para razonamiento
multi-evidencia con Gemma 4 E2B, más una señal experimental separada en rutas
agénticas simuladas.
