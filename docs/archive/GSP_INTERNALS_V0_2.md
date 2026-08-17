> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# GSP-Gemma Compiler Internals 0.2

## Estado Y Autoridad

Este documento describe la implementacion proposition-first vigente. No
describe `answer_blueprint` legacy ni presenta `graph-compiled` como ruta
principal.

Orden de autoridad:

1. `upstream_gsp_exact/core/gsp/**`: schemas, ontologia y fixtures;
2. `docs/00_GSP_NON_DEGRADATION_CONTRACT.md`;
3. `docs/10_OPERATIONAL_PRECEDENCE.md`;
4. codigo y pruebas del slice;
5. reportes historicos, solo como evidencia experimental.

Los objetos internos pueden ser compactos, pero todo artefacto GSP emitido se
convierte y valida contra el contrato upstream exacto.

## Frontera Publica

`src/gspgemma/api.py` expone:

```text
GSPCompiler.compile_bundle(query, evidence_bundle) -> CompilationResult
GSPCompiler.run_corpus(query, corpus_dir, output_dir, provider, ...) -> GSPRunResult
```

`compile_bundle` es la frontera post-RAG. Cualquier retriever puede integrarse si
produce un `EvidenceBundle` exacto. `run_corpus` es la referencia local con
SQLite FTS5.

## Pipeline E2E

```mermaid
flowchart TD
  A["Markdown/TXT"] --> B["Chunks + sidecar semantico"]
  B --> C["SQLite FTS5"]
  C --> D["Top-k chunks"]
  D --> E["EvidenceBundle exacto"]
  E --> F["Extraccion determinista"]
  F --> G["CandidateBundle"]
  G --> H["Compilacion canonica"]
  H --> I["CompilationBundle + ValidationReport + UncertaintyMap"]
  C --> J["Contrato de razonamiento"]
  J --> K["Packer marginal de proposiciones/relaciones"]
  I --> L["TaskProjectionBundle"]
  K --> L
  L --> M["REASONING_EVIDENCE_PACKET_V3"]
  M --> N["Gemma 4 o mock"]
  N --> O["Respuesta, citas y auditoria"]
```

## 1. Ingesta

Fuente: `src/gspgemma/ingest/pipeline.py`.

1. Enumera `.md` y `.txt` en orden estable.
2. Conserva encabezados como `section_path`.
3. Divide por parrafos sin LLM.
4. Calcula IDs estables y SHA256.
5. Construye el sidecar con `build_semantic_index`.

Salida interna:

```json
{
  "documents": [],
  "chunks": [],
  "propositions": [],
  "proposition_relations": []
}
```

Las proposiciones nunca sustituyen al texto original. Conservan chunk, span,
modalidad, status de version y superficie textual.

## 2. Sidecar Semantico Offline

Fuente: `src/gspgemma/semantic/pipeline.py`.

El algoritmo segmenta oraciones y deriva deterministicamente:

- proposicion atomica;
- modalidad: requisito, prohibicion, recomendacion o asercion;
- status: current, legacy, draft, deprecated o marker disponible;
- peso de autoridad;
- roles semanticos genericos;
- relaciones por adyacencia y markers.

Las relaciones soportan casos como `requires`, `precedes`, `supersedes`,
`contradicts` y conectores causales. Cada relacion mantiene IDs de proposicion y
procedencia. No hay canonizacion libre con LLM.

Limite: no resuelve coreferencia abierta ni equivalencia semantica general.

## 3. Retrieval Compartido

Fuente: `src/gspgemma/retrieval/sqlite_store.py`.

```text
query -> expansion lexical -> FTS5 pool -> BM25 + lexical -> top-k -> EvidenceBundle
```

RAG y semantic compiled usan exactamente el mismo conjunto de chunks en una
comparacion valida. Compiled no recibe documentos ocultos.

Cada evidencia contiene `evidence_id`, documento/chunk, URI, seccion, span,
texto, scores, ruta de retrieval, metadata y flags.

## 4. Extraccion Y Compilacion Canonica

Fuente: `src/gspgemma/compiler/pipeline.py`.

```python
claims = extract_claims(evidence_bundle)
candidate_bundle = build_candidate_bundle(evidence_bundle, claims)
compilation_bundle = build_compilation_bundle(evidence_bundle, candidate_bundle, claims)
validation_report = build_validation_report(compilation_bundle)
uncertainty_map = compilation_bundle["uncertainty_map"]
```

El nucleo extrae requisitos modales, prohibiciones, condiciones, afirmaciones
operativas, markers de version y soporte local. Cada frame aceptado debe llevar:

```text
claim_text + quote + support_hash
evidence_id/source_id
provenance.support[]
validation_state
```

Las guardas fallan ante frames sin provenance o conflictos basicos no reflejados
en `validation.contradiction_clusters`. El conflicto de version usa entidad y
markers current/legacy/deprecated/superseded; no equivale a NLI completo.

## 5. Contrato De Razonamiento

Fuente: `infer_reasoning_contract` en `src/gspgemma/semantic/pipeline.py`.

La consulta se compila, sin gold, en:

- intenciones de tarea;
- conceptos;
- roles de evidencia requeridos;
- cardinalidades minimas;
- politica de respuesta/abstencion;
- necesidad de secuencia, comparacion, restriccion o version conflict.

El contrato no contiene `expected_claims`; esos datos son solo post-hoc.

## 6. Seleccion Proposition-First

Fuente: `retrieve_reasoning_packet` en
`src/gspgemma/retrieval/sqlite_store.py`.

Restriccion:

```text
elegibles = proposiciones pertenecientes a chunks ya recuperados por RAG
```

El selector marginal pondera:

- conceptos, roles, entidades y fuentes nuevos;
- modalidad normativa, autoridad y vigencia;
- calidad de quote y conectividad requerida;
- penalizacion por redundancia y ruido.

Pseudocodigo:

```python
selected = []
while budget_available:
    decisions = [score_marginal(c, selected, contract) for c in available]
    best = deterministic_argmax(decisions)
    if best.gain <= threshold:
        break
    selected.append(best)

relations = select_supported_relations(selected, required_paths)
coverage = compare_required_roles_and_concepts(contract, selected)
```

El `selection_decision_log` registra score, ganancias, penalizaciones y razon de
rechazo. Las taxonomias con gold se mantienen separadas y post-hoc.

## 7. TaskProjectionBundle

Fuente: `src/gspgemma/projection/pipeline.py`.

`build_task_projection` combina frames y reasoning packet en un contrato exacto:

- objetivo;
- claim cards con quote/provenance;
- answer units cuando aplica;
- citas obligatorias;
- incertidumbre y conflictos;
- decision log;
- reasoning packet compacto;
- contrato de salida.

`config/obligations/default.yaml` es generico y `gsp.yaml` es opcional. Los
perfiles agregan vocabulario versionado; no generan respuestas o hechos.

## 8. Gate De Suficiencia Y Router

Fuentes: `compiled_sufficiency_gate` y `route_auto_decision`.

El gate evalua cobertura de roles/conceptos, citas, paquete vacio y abstencion.
El router decide antes de generar:

```text
factual simple / lookup exacto    -> RAG
plan/decision multi-evidencia     -> compiled si gate pasa
current-vs-legacy / restricciones -> compiled si gate pasa
paquete insuficiente              -> RAG o abstencion
```

GSP es por tanto una capa selectiva, no un reemplazo universal de RAG.

## 9. Prompt Y Modelo

Fuente: `build_prompt` en `src/gspgemma/evaluation/benchmark.py`.

La ruta 0.2 usa `compiled_prompt_style="reasoning"` y
`REASONING_EVIDENCE_PACKET_V3`: una representacion principal de hechos,
relaciones, roles, limites y aliases de cita. No usa `answer_blueprint` ni copia
respuesta gold.

Reglas:

- sintetizar sobre hechos compactos;
- citar UUIDs de evidencia, no IDs internos;
- no inventar links;
- `thinking=off` en la evidencia E2B principal;
- fallback no-Gemma experimental, sin claim de portabilidad.

## 10. Validacion Y Metricas

La evaluacion separa:

1. JSON Schema upstream;
2. provenance y contradicciones;
3. citation IDs;
4. soporte lexical determinista;
5. expected support post-hoc;
6. calidad de contenido;
7. tokens y latencia;
8. revision humana, cuando existe.

`claim_support` no es entailment y `unsupported_claims` puede ser declarado por
el modelo. Por eso se conservan trazas por fila y metricas por etapa.

## 11. Ruta Agentica Acotada

Fuentes: `src/gspgemma/agentic/pipeline.py` y
`src/gspgemma/evaluation/agentic.py`.

```text
task + snapshot + tools + evidence
  -> state/tool candidates con provenance
  -> precondiciones y prohibiciones
  -> ruta recomendada
  -> propuesta JSON del modelo
  -> validacion determinista
  -> simulacion sin efectos externos
```

No ejecuta herramientas reales. Mide seleccion de herramienta, argumentos,
orden, abstencion y grounding.

## 12. Evidencia Vigente

Held-out semantico, Gemma 4 E2B, 20 preguntas:

| metrica | RAG | semantic compiled | lectura |
| --- | ---: | ---: | --- |
| calidad | 0.699 | 0.736 | delta no concluyente |
| calidad contenido | 0.673 | 0.752 | +0.079, IC95 positivo estrecho |
| soporte esperado | 0.450 | 0.525 | punto positivo, IC inconcluso |
| input tokens | 370.5 | 158.9 | menor paquete |
| output tokens | 280.1 | 123.9 | menor salida |
| latencia ms | 7920 | 5502 | menor en esta corrida |

Agentic held-out, Gemma 4 E2B, 21 escenarios simulados:

| metrica | Agent + RAG | Agent + GSP | lectura |
| --- | ---: | ---: | --- |
| task success | 0.095 | 0.524 | senal particular positiva |
| valid action | 0.500 | 1.000 | mejora en simulador |
| grounding | 0.524 | 1.000 | mejora en simulador |
| unsupported action | 0.167 | 0.000 | menor |
| provenance completeness | 0.667 | 0.762 | gate estricto falla |

No son certificacion cientifica: falta segunda revision humana independiente y
la ruta cross-model no esta validada.

## 13. Techo Y Limites

- La atomizacion determinista pierde equivalencias no lexicas.
- Las obligaciones genericas reducen dependencia de dominio, no la eliminan.
- Budget estrecho omite evidencia; budget amplio reintroduce ruido.
- Una cita valida puede soportar solo parte de una frase compuesta.
- El router puede pagar costo de compilacion antes de elegir.
- El beneficio es una señal E2B particular, no superioridad universal.
- `graph-compiled` queda fuera de la narrativa principal.

## 14. Invariantes

1. Upstream externo, exacto y read-only.
2. Sin schemas GSP publicos reducidos.
3. Todo bundle emitido valida upstream.
4. Todo frame aceptado conserva provenance.
5. Contradicciones basicas aparecen en clusters.
6. `expected_claims` no entra al runtime comparable.
7. RAG y compiled comparten chunks.
8. Mock mantiene CI sin GPU/API keys.
9. Respuesta primaria y diagnostico se distinguen.
10. Tests verdes no equivalen a validacion humana/cientifica.

