> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

> **Documento historico/superseded.** Describe la ruta anterior basada en
> `answer_blueprint`. La referencia vigente 0.2 es `docs/GSP_INTERNALS_V0_2.md`.

# RAG To Compiled Pipeline Algorithm And Metrics

Fecha: 2026-06-18

Objetivo del documento: transcribir con precision el procedimiento actual desde RAG hasta `compiled`, con pseudocodigo, artefactos generados, decisiones deterministas, metricas de desempeno por etapa/modelo y lectura tecnica del techo actual del compilador determinista.

Este documento esta escrito para una revision externa profunda en ChatGPT. No es una narrativa comercial. Su funcion es permitir auditar donde se estanca el proceso, si el limite es logico, si es corregible, o si el enfoque determinista tiene un techo estructural.

## Fuentes Locales Revisadas

- `src/gspgemma/retrieval/pipeline.py`
- `src/gspgemma/retrieval/sqlite_store.py`
- `src/gspgemma/compiler/pipeline.py`
- `src/gspgemma/projection/pipeline.py`
- `src/gspgemma/evaluation/benchmark.py`
- `reports-development-e2b-v7/metrics.json`
- `reports-development-e2b-v7/benchmark_rows.jsonl`
- `reports-development-e2b-v7/compiled_answer_plan.json`
- `reports-development-e4b-v4/metrics.json`
- `reports-robust-technical-natural-e2b-v10/matrix/metrics.json`
- `reports-robust-policy-natural-e2b-v7/matrix/metrics.json`
- `reports-robust-noisy-natural-e2b-v9/matrix/metrics.json`
- `reports-cross-model-smoke6-v1/REPORT_CROSS_MODEL_PAIRWISE.md`
- `reports-development-e2b-v7/REPORT_COMPILED_LIMITATIONS_RECOVERY_QWEN.md`

## Definicion Corta

`rag` y `compiled` parten de la misma evidencia recuperada. La diferencia no esta en consultar otra base, sino en que `compiled` transforma evidencia textual en una representacion ejecutable antes de llamar al modelo:

```text
query
  -> retrieval
  -> EvidenceBundle
  -> candidate extraction
  -> CandidateBundle
  -> CompilationBundle
  -> validation / contradiction scan
  -> TaskProjectionBundle
  -> answer_units + answer_blueprint + claim_cards
  -> prompt compiled
  -> model answer
  -> deterministic verifier/finalizer
  -> metrics
```

`rag` salta la parte de compilacion:

```text
query
  -> retrieval
  -> EvidenceBundle
  -> prompt with chunks/evidence text
  -> model answer
  -> metrics
```

## Pipeline General

```mermaid
flowchart TD
  A["Raw corpus files"] --> B["Ingestion / SQLite corpus store"]
  B --> C["Retrieval: lexical/SQLite FTS5 + query expansion"]
  C --> D["EvidenceBundle"]
  D --> R["RAG prompt: evidence text + IDs"]
  R --> RA["Model answer: RAG"]
  D --> E["Deterministic claim extraction"]
  E --> F["CandidateBundle"]
  F --> G["Canonical CompilationBundle"]
  G --> H["Validation + contradiction scan"]
  H --> I["TaskProjectionBundle"]
  I --> J["answer_units + answer_blueprint + claim_cards"]
  J --> K["Compiled prompt"]
  K --> L["Model answer: compiled"]
  L --> M["Answer-unit verifier + finalizer"]
  RA --> N["Benchmark metrics"]
  M --> N
```

## Artefactos Principales

| Artefacto | Modo | Funcion | Persistencia |
| --- | --- | --- | --- |
| `EvidenceBundle` | `rag`, `compiled` | Lista de evidencia recuperada con `evidence_id`, texto, fuente, scores y ruta de recuperacion. | `benchmark_rows.jsonl`, trazas, UI |
| `CandidateBundle` | `compiled` | Claims extraidos deterministicamente desde evidencia. | snapshot/trace/reportes |
| `CompilationBundle` | `compiled` | Frames canonicos con provenance, validacion, relaciones y contradicciones. | snapshot/trace/reportes |
| `TaskProjectionBundle` | `compiled` | Seleccion de cards, slots, unidades de respuesta y contrato de salida. | `compiled_answer_plan.json`, row payload, prompt lineage |
| `answer_units` | `compiled` | Lista obligatoria de unidades que el modelo debe cubrir con citas. | `compiled_answer_plan.json`, prompt |
| `answer_blueprint` | `compiled` | Frases preformateadas a partir de unidades y citas. | prompt |
| `claim_cards` | `compiled` | Claims seleccionados con quote, contexto local, scope, condition, evidence_id. | prompt/trace |
| `model_runs.jsonl` | todos | Prompt final, respuesta final, proveedor/modelo, hashes. | reportes |
| `metrics.json` | todos | Metricas agregadas y diagnosticas. | reportes |

## Algoritmo RAG

### Pseudocodigo RAG

```python
def run_rag(query, corpus, top_k, provider, model):
    normalized_query = normalize_query(query)
    retrieval_query = expanded_retrieval_query(normalized_query)
    evidence_bundle = retrieve_evidence_sqlite_or_lexical(
        query=retrieval_query,
        corpus=corpus,
        top_k=top_k,
    )

    prompt = render_rag_prompt(
        query=query,
        evidence_items=evidence_bundle.evidence_items,
        rules=[
            "Use only retrieved evidence.",
            "Return strict JSON with answer, citations, unsupported_claims.",
            "Citations must be evidence_id strings.",
        ],
    )

    raw_answer = provider.generate(model=model, prompt=prompt)
    answer = parse_or_recover_json(raw_answer)

    metrics = evaluate_answer(
        mode="rag",
        query=query,
        answer=answer,
        evidence_bundle=evidence_bundle,
        projection_bundle=None,
        expected_claims=gold_only_post_hoc,
    )

    persist_row(query, evidence_bundle, prompt, answer, metrics)
    return answer, metrics
```

### Retrieval Compartido

El retrieval es compartido por `rag` y `compiled`.

1. Normaliza la consulta a minusculas y espacios compactos.
2. Tokeniza con regex `[a-z0-9]+`.
3. Normaliza plural simple: si el token termina en `s` y longitud mayor a 4, agrega variante singular.
4. Expande consulta con reglas deterministicamente codificadas.
5. Calcula score lexical sobre chunks:

```python
matched = count(query_tokens in chunk_tokens)
coverage = unique_matched_query_terms / unique_query_terms
length_penalty = sqrt(number_of_chunk_tokens)
score = (matched / length_penalty) + coverage
```

6. Ordena por `score desc`, luego `chunk_id asc`.
7. Devuelve top-k chunks como `EvidenceBundle`.

### Que Llega Al Modelo En RAG

RAG recibe texto de evidencia recuperada casi directo. La forma tipica del prompt es:

```text
Use retrieved evidence. Do not invent citations.
Return strict JSON ONLY with exactly these keys: answer, citations, unsupported_claims.

Question:
<query>

Evidence:
[<evidence_id>] <chunk text>
[<evidence_id>] <chunk text>
...
```

RAG no recibe:

- `answer_units`;
- `answer_blueprint`;
- `claim_cards`;
- slots de pregunta;
- contrato de respuesta compilado;
- decision log de seleccion.

Por eso `answer_unit_coverage_rate` aparece como `0.0` en JSON legacy para RAG, pero debe interpretarse como `N/A` en lectura humana. RAG no produce plan ejecutable.

## Algoritmo Compiled

### Pseudocodigo Completo

```python
def run_compiled(query, corpus, top_k, provider, model, category):
    normalized_query = normalize_query(query)
    retrieval_query = expanded_retrieval_query(normalized_query)

    evidence_bundle = retrieve_evidence_sqlite_or_lexical(
        query=retrieval_query,
        corpus=corpus,
        top_k=top_k,
    )

    candidate_bundle = build_candidate_bundle(
        evidence_bundle=evidence_bundle,
        extractor_version="gspgemma-claim-extractor-v4",
    )

    compilation_bundle = build_compilation_bundle(
        candidate_bundle=candidate_bundle,
        compilation_version="gspgemma-deterministic-compiler-v2",
    )

    validation_report = validate_compilation_bundle(
        compilation_bundle=compilation_bundle,
        rules=[
            "every frame must have provenance.support",
            "contradictions must be represented in validation.contradiction_clusters",
            "flag contradicted frames",
        ],
    )

    projection_bundle = build_task_projection(
        compilation_bundle=compilation_bundle,
        query=query,
        category=category,
        expected_claims=None,  # gold blocked in runtime comparable
    )

    prompt = compiled_prompt_context(projection_bundle)

    raw_answer = provider.generate(model=model, prompt=prompt)
    answer = parse_or_recover_json(raw_answer)

    finalized_answer = finalize_compiled_answer(
        answer=answer,
        projection_bundle=projection_bundle,
    )

    metrics = evaluate_answer(
        mode="compiled",
        query=query,
        answer=finalized_answer,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
        expected_claims=gold_only_post_hoc,
    )

    persist_row(
        query=query,
        evidence_bundle=evidence_bundle,
        candidate_bundle=candidate_bundle,
        compilation_bundle=compilation_bundle,
        projection_bundle=projection_bundle,
        prompt=prompt,
        answer=finalized_answer,
        metrics=metrics,
    )
    return finalized_answer, metrics
```

## Etapa 1: EvidenceBundle

`EvidenceBundle` contiene:

- `request_id`;
- `query.original`;
- `query.normalized_query`;
- `query.rewritten_queries`;
- `route_taken`;
- `confidence.retrieval_confidence`;
- `confidence.sufficiency`;
- `conflicts_present`;
- `evidence_items[]`.

Cada `evidence_item` contiene:

- `evidence_id`;
- `doc_id`;
- `chunk_id`;
- `source_uri`;
- `title`;
- `section`;
- `span`;
- `text`;
- `metadata.language`;
- `metadata.trust_tier`;
- `scores.sparse`;
- `scores.fusion`;
- `scores.trust`;
- `retrieval_path.channels`;
- `flags.low_trust`;
- `flags.likely_injected`.

### Observacion Tecnica

La recuperacion actual es lexical/FTS5 con expansion manual. Esto es determinista y auditable, pero su techo depende de vocabulario. Cuando la pregunta natural no comparte superficie lexical suficiente con el corpus, la expansion manual debe cubrir el puente semantico.

## Etapa 2: Extraccion Determinista De Claims

El extractor usa patrones deterministas, no un LLM libre.

### Familias De Patrones

1. `REQUIREMENT_PATTERNS`
   - Ingles: `must`, `should`, `must not`, etc.
   - Espanol: `debe`, `deberia`, `tiene que`, `es obligatorio`, `se requiere`, `no puede`, etc.

2. `DECLARATIVE_PATTERNS`
   - Ingles: `is`, `are`, `stores`, `writes`, `shows`, `uses`, `validates`, `requires`, `replaces`, `supersedes`, `receives`, `includes`, `exposes`, `compares`, `emits`, `preserves`, `contains`, `remains`.
   - Espanol: equivalentes parciales.

3. `DOCUMENT_PATTERN_CLAIMS`
   - Ejemplos: `ADR-NNN keeps...`, `Version X.Y added...`, `The CI route runs...`, `Missing external models may be skipped...`.

### Estructura De `ExtractedClaim`

Cada claim extraido produce:

- `candidate_id`;
- `evidence_id`;
- `source_id`;
- `text`;
- `span_start`;
- `span_end`;
- `subject`;
- `predicate`;
- `object_text`;
- `claim_type`;
- `quote`;
- `local_context_before`;
- `local_context_after`;
- `scope`;
- `condition`;
- `support_hash`;
- `polarity`;
- `confidence`.

### Tipos De Claim

```python
def claim_type_for(subject, predicate, object_text):
    if requirement or must_not:
        return "requirement" or "negative_constraint"
    if model/provider terms:
        return "model_config"
    if version/current/legacy/obsolete/supersedes:
        return "version_policy"
    if report/reports:
        return "location"
    return "fact"
```

### Techo De Esta Etapa

El extractor funciona bien cuando los documentos contienen frases declarativas claras o normativas. Falla o empobrece cuando:

- la evidencia esta distribuida en parrafos largos sin verbos patron;
- hay relaciones implicitas no expresadas como claim atomico;
- la respuesta necesita sintetizar varias frases que no se extraen como una unidad;
- las preguntas usan lenguaje natural externo no previsto;
- Espanol usa marcadores fuera del lexicon actual.

## Etapa 3: CandidateBundle

`CandidateBundle` representa lo extraido en forma de candidatos:

- `mentions`;
- `candidate_frames`;
- `qualifiers`;
- `provenance.support`;
- `extraction_score`.

Cada frame candidato retiene:

- claim text;
- quote;
- evidence span;
- polarity;
- modality;
- support hash;
- local context;
- scope;
- condition.

### Punto Critico

En benchmarks externos naturales se observo que muchas perdidas no vienen de retrieval ni de generacion final, sino de evidencia extraida que no se selecciona para el plan. Esto sugiere que el cuello de botella dominante actual es selector/packer, no necesariamente retrieval. Pero ese diagnostico debe seguir validandose fila por fila porque en corpus naturales finales RAG empata o gana por margen pequeno.

## Etapa 4: CompilationBundle

`CompilationBundle` convierte candidates en frames canonicos:

- `canonical_entities`;
- `frames`;
- `relations`;
- `validation`;
- `uncertainty_map`;
- `provenance`.

### Reglas Deterministas

1. Cada frame debe tener `provenance.support`.
2. Cada frame debe apuntar a `evidence_id`.
3. Frames contradictorios se marcan como `flagged`.
4. Contradicciones se expresan como relaciones `contradicts`.
5. Si hay contradicciones, `validation.status = partial`.
6. Si no hay contradicciones, `validation.status = pass`.

### Contradiccion Basica

La contradiccion se detecta cuando dos claims comparten forma normalizada:

```text
normalized(subject) + "|" + normalized(predicate) + "|" + normalized(object)
```

y tienen polaridad distinta.

### Techo De Esta Etapa

La contradiccion actual es basica. Detecta conflictos directos de polaridad, no necesariamente:

- contradicciones semanticas por parafrasis;
- incompatibilidades temporales complejas;
- conflictos de version si no comparten superficie lexical;
- excepciones condicionadas.

## Etapa 5: TaskProjectionBundle

Esta es la etapa central de `compiled`. Convierte frames validados en un paquete de tarea ejecutable para el LLM.

### Clasificacion De Tarea

```python
def classify_task(query, category):
    if category == "development" or markers(plan/design/audit/roadmap):
        return "development_plan"
    if insufficient_evidence markers:
        return "insufficient_evidence"
    if negative_constraint markers:
        return "negative_constraint"
    if version/conflict markers:
        return "version_conflict" or "contradiction"
    if exact/list markers:
        return "exact_enumeration"
    return "direct_lookup"
```

### Extraccion De Slots

`extract_question_slots(query, category)` intenta deducir que unidades debe cubrir la respuesta:

- slots especificos para preguntas conocidas del benchmark GSP;
- slots para corpora externos naturales;
- slots genericos para:
  - ingestion/storage/indexing;
  - benchmark/reportes;
  - prompts/model_runs;
  - UI/trace explorer;
  - unsupported claims;
  - raw/RAG/compiled;
  - version/contradiction/legacy;
  - provenance/citations;
  - CI/release gates;
  - insufficient evidence.

### Evidence Boundary Guard

`is_evidence_boundary_query()` bloquea rescates laterales cuando la pregunta exige reconocer evidencia insuficiente o limites:

- `insufficient`;
- `conservative`;
- `refuse`;
- `no authority`;
- `does not prove`;
- `production readiness`;
- `unsupported provider`.

Esto se agrego porque las mejoras de seleccion metian claims de storage/FTS en preguntas donde la respuesta correcta era limitarse.

### Obligations

Para `development_plan`, `obligations_for_query()` agrega obligaciones derivadas de la pregunta:

- `citation_binding`;
- `limits_scope`;
- `reportability`;
- `validation_gates`;
- `runtime_boundary`;
- `mode_comparison`;
- `current_vs_legacy`;
- `contradiction_handling`;
- `negative_constraints`;
- `implementation_sequence`;
- `failure_diagnosis`;
- `human_or_reviewer_inspection`;
- `model_portability`.

### Seleccion De Claims

La seleccion actual no es solo top-score. Es un selector determinista por slots y obligaciones:

```python
def select_pairs_for_answer_plan(candidate_pairs, query, category, limit):
    task_class = classify_task(query, category)
    slots = extract_question_slots(query, category)
    obligations = obligations_for_query(query, category)

    selected = []

    for slot in slots:
        slot_candidates = [
            pair for pair in candidate_pairs
            if card_covers_slot(pair.card, slot)
        ]
        ranked = sort_by_slot_card_score(slot_candidates, slot, query)
        if ranked:
            selected.append(first_not_already_selected(ranked))
            mark_slot_covered(slot)
        else:
            mark_slot_missing(slot)

    if task_class == "development_plan" and len(selected) < limit:
        for missing_obligation in obligations_not_covered(selected):
            candidates = [
                pair for pair in candidate_pairs
                if missing_obligation in card_obligations(pair.card)
                and card_has_sufficient_obligation_detail(pair.card)
            ]
            selected.append(best_candidate(candidates))

    if exact_negative_constraints:
        add_missing_negative_constraint_cards()

    if external_development_query and not evidence_boundary:
        add_external_source_family_rescue()

    if uncovered_slots and not evidence_boundary:
        add_fallback_coverage_cards()

    return selected, answer_plan
```

### `selection_decision_log`

El selector persiste un log:

- selected count;
- rejected count;
- rejection counts;
- selected cards;
- slots cubiertos;
- candidates disponibles no seleccionados;
- limite aplicado.

Esto es clave para auditar si un fallo viene de:

- evidencia no recuperada;
- evidencia recuperada pero no extraida;
- extraida pero no seleccionada;
- seleccionada pero no respondida;
- respondida pero no citada.

## Etapa 6: Prompt Compiled

`compiled_prompt_context(projection_bundle)` renderiza el prompt estructurado:

```text
ANSWER_PLAN
TASK_CLASS: development_plan
ANSWER_SHAPE: plan_or_audit

QUESTION_SLOTS:
- SLOT_001: <slot label> required=True

REQUIRED_UNITS:
- UNIT_001 role=<role> slot=<slot_label> answer=<canonical_answer> citation_ids=[<evidence_id>]

ANSWER_BLUEPRINT:
- <canonical_answer>. [<evidence_id>]

CLAIM_CARDS:
- claim_id=<claim_id>
  claim_text=<claim_text>
  quote=<quote>
  evidence_id=<evidence_id>
  condition=<condition>
  local_context_before=<...>
  local_context_after=<...>

MANDATORY_CITATIONS:
- <evidence_id>

RULES:
- Use only CLAIM_CARDS and REQUIRED_UNITS.
- Every factual sentence must cite an evidence_id from MANDATORY_CITATIONS.
- Cover every REQUIRED_UNIT or put unsupported in unsupported_claims.
- Do not introduce external facts.
```

### Diferencia Central Frente A RAG

RAG le entrega al modelo texto para leer. `compiled` le entrega:

- que responder;
- en que orden;
- con que cita;
- que no debe inventar;
- que hacer si falta evidencia;
- cuales unidades son obligatorias.

Por eso la hipotesis fuerte de GSP no es "menos tokens siempre", sino "menos carga cognitiva de planificacion cuando la pregunta requiere desarrollo, auditoria, restricciones o decision multiunidad".

## Etapa 7: Verifier Y Finalizer

Despues de la respuesta del modelo:

1. Se remueven marcadores internos `UNIT_n` si el modelo los filtro en la respuesta.
2. `verify_answer_units()` revisa:
   - unidades requeridas;
   - si el texto cubre cada unidad;
   - si tiene citation id obligatorio;
   - si la unidad fue declarada explicitamente como unsupported.
3. Si faltan unidades, `build_repair_attempt()` crea una reparacion determinista sin gold:
   - usa solo unidades seleccionadas;
   - agrega frases faltantes con citas;
   - no usa `expected_claims`.
4. `finalize_compiled_answer()` puede aplicar esa reparacion al texto final.

### Riesgo Actual

El finalizer mejora cobertura de unidades, pero puede favorecer metricas de forma. Por eso las corridas comparables deben distinguir:

- respuesta primaria comparable;
- reparacion determinista sin gold;
- evaluacion diagnostica no comparable si se usa repair protocol especial.

## Metricas

### Quality Score

La metrica agregada principal es:

```python
quality_score =
    claim_support_rate * 0.30
  + expected_claim_support_rate * 0.25
  + citation_id_validity * 0.15
  + valid_json_rate * 0.10
  + direct_answer_rate * 0.10
  + (1 - unsupported_claim_rate) * 0.05
  + (1 - extra_claim_rate) * 0.05
```

### Metricas Clave

| Metrica | Interpretacion |
| --- | --- |
| `quality_score` | Metrica compuesta principal. |
| `expected_claim_support_rate` | Claims esperados post-hoc soportados por respuesta+citas. No se usa en runtime comparable. |
| `claim_support_rate` | Proporcion de claims de la respuesta soportados por evidencia citada. |
| `unsupported_claim_rate` | Proporcion de afirmaciones de respuesta sin soporte. |
| `citation_id_validity` | Validez de citations como IDs reales. |
| `answer_unit_coverage_rate` | Cobertura del plan ejecutable; para RAG debe leerse como `N/A`. |
| `post_answer_verifier_pass_rate` | Si el verifier de unidades pasa. |
| `input_token_count` | Tokens estimados de entrada. |
| `quality_per_1k_input_tokens` | Calidad por 1000 tokens de input. |
| `context_compression_ratio` | Relacion de compresion contextual. |
| `prompt_workload_score` | Carga estimada que queda al modelo. Menor es mejor. |
| `small_model_efficiency_score` | Score compuesto de soporte, compresion, validez y workload. |
| `noise_filtering_gain` | Ganancia estimada por filtrar ruido frente al contexto recuperado. |

## Resultados Principales: Development GSP

Dataset: `examples/qa_development.json`, 66 preguntas, `top_k=8`, Ollama, Gemma 4.

### Gemma 4 E2B - `reports-development-e2b-v7`

| modo | quality | expected support | claim support | unsupported | tokens input | quality/1k | answer units | verifier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| RAG | 0.629796 | 0.207522 | 0.683749 | 0.316251 | 103.393939 | 6.143480 | N/A | N/A |
| compiled | 0.800829 | 0.362554 | 0.986364 | 0.013636 | 57.318182 | 20.408797 | 1.000000 | 1.000000 |

Pairwise:

| compiled wins | RAG wins | ties |
| ---: | ---: | ---: |
| 47 | 11 | 8 |

Lectura:

- `compiled` gana calidad agregada por +0.171033.
- `compiled` reduce unsupported de 0.316251 a 0.013636.
- `compiled` mejora claim support de 0.683749 a 0.986364.
- `compiled` usa menos tokens input estimados y obtiene mas calidad por 1k tokens.
- RAG sigue recuperando texto util, pero no fuerza cobertura ni citas obligatorias.

### Gemma 4 E4B - `reports-development-e4b-v4`

| modo | quality | expected support | claim support | unsupported | tokens input | quality/1k | answer units | verifier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| RAG | 0.541263 | 0.276245 | 0.562478 | 0.437522 | 103.393939 | 5.286180 | N/A | N/A |
| compiled | 0.813005 | 0.356061 | 1.000000 | 0.000000 | 61.045455 | 17.142563 | 1.000000 | 1.000000 |

Pairwise:

| compiled wins | RAG wins | ties |
| ---: | ---: | ---: |
| 60 | 4 | 2 |

Lectura:

- E4B se beneficia mas de `compiled` que E2B en wins y calidad absoluta.
- La narrativa correcta ya no es solo "compiled reduce dependencia del tamano del modelo"; los datos sugieren tambien que `compiled` beneficia a modelos con mejor instruction following.
- E4B RAG cae por debajo de E2B RAG, lo que puede indicar sensibilidad al contexto no estructurado, cuantizacion o variacion del proveedor local.

## Metricas Por Etapa: Development GSP

### Gemma 4 E2B v7

| etapa/metrica | RAG | compiled |
| --- | ---: | ---: |
| retrieved sources promedio | 8.000000 | 8.000000 |
| context tokens promedio | 107.393939 | 600.151515 |
| prompt tokens promedio | 165.666667 | 472.242424 |
| selected claims promedio | 3.727273 | 3.727273 |
| answer units promedio | 0.000000 | 3.727273 |
| lexical overlap query-source | 0.449088 | 0.449088 |
| negative constraints promedio | 1.469697 | 1.469697 |
| noise ratio promedio | 0.000000 | 0.450959 |
| prompt workload score | 1.538485 | 0.627727 |
| context compression ratio | 1.000000 | 2.725085 |
| small model efficiency | 0.599528 | 0.836779 |
| noise filtering gain | 0.000000 | 0.440530 |

Plan compiled:

| metrica del plan | valor |
| --- | ---: |
| selected_unit_count promedio | 3.727273 |
| mandatory_citations promedio | 3.727273 |
| missing_required_slots promedio | 3.378788 |
| available_not_selected promedio | 3.969697 |
| slot_sufficiency_rate | 0.559882 |
| provider_coverage_rate | 0.965909 |

Interpretacion:

- `compiled` no siempre cubre todos los slots deducidos (`slot_sufficiency_rate` 0.559882), pero las unidades que selecciona quedan muy bien soportadas.
- El techo inmediato esta en elevar cobertura de slots sin reintroducir ruido.
- `available_not_selected` cercano a 4 por fila indica margen de mejora en selector/packer.

### Gemma 4 E4B v4

| etapa/metrica | RAG | compiled |
| --- | ---: | ---: |
| retrieved sources promedio | 8.000000 | 8.000000 |
| context tokens promedio | 107.393939 | 626.590909 |
| prompt tokens promedio | 165.666667 | 451.060606 |
| selected claims promedio | 3.984848 | 3.984848 |
| answer units promedio | 0.000000 | 3.984848 |
| lexical overlap query-source | 0.449088 | 0.449088 |
| negative constraints promedio | 1.378788 | 1.378788 |
| noise ratio promedio | 0.000000 | 0.416618 |
| prompt workload score | 1.538485 | 0.665000 |
| context compression ratio | 1.000000 | 2.224262 |
| small model efficiency | 0.507835 | 0.836989 |
| noise filtering gain | 0.000000 | 0.412275 |

Interpretacion:

- E4B convierte mejor el plan en respuesta final.
- RAG con E4B muestra peor soporte y mas unsupported que E2B en esta corrida, lo que obliga a no asumir monotonicidad por tamano.

## Resultados En Corpora Naturales Externos

Modelo: Gemma 4 E2B, `top_k=8`, preguntas naturales externas, `graph-compiled` pausado.

### Technical Natural - `reports-robust-technical-natural-e2b-v10`

| modo | quality | expected support | claim support | unsupported | tokens input | quality/1k | answer units | verifier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| RAG | 0.699018 | 0.414286 | 0.754762 | 0.245238 | 259.000000 | 2.698910 | N/A | N/A |
| compiled | 0.696350 | 0.192857 | 0.900152 | 0.099848 | 106.500000 | 8.454030 | 1.000000 | 1.000000 |

Pairwise:

| compiled wins | RAG wins | ties |
| ---: | ---: | ---: |
| 6 | 13 | 1 |

Plan compiled:

| metrica | valor |
| --- | ---: |
| selected_unit_count | 3.700000 |
| mandatory_citations | 2.400000 |
| missing_required_slots | 1.850000 |
| available_not_selected | 18.300000 |
| slot_sufficiency_rate | 0.695962 |
| provider_coverage_rate | 0.943750 |

Lectura:

- `compiled` mejora soporte y eficiencia, pero pierde calidad por expected support.
- El selector deja muchos candidatos sin seleccionar (`available_not_selected` 18.3), lo que apunta a packer/selector.

### Policy Natural - `reports-robust-policy-natural-e2b-v7`

| modo | quality | expected support | claim support | unsupported | tokens input | quality/1k | answer units | verifier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| RAG | 0.770565 | 0.321429 | 0.945833 | 0.054167 | 237.850000 | 3.297468 | N/A | N/A |
| compiled | 0.739277 | 0.292857 | 0.945833 | 0.054167 | 87.950000 | 10.080848 | 1.000000 | 1.000000 |

Pairwise:

| compiled wins | RAG wins | ties |
| ---: | ---: | ---: |
| 5 | 14 | 1 |

Plan compiled:

| metrica | valor |
| --- | ---: |
| selected_unit_count | 3.250000 |
| mandatory_citations | 2.400000 |
| missing_required_slots | 1.950000 |
| available_not_selected | 17.500000 |
| slot_sufficiency_rate | 0.698452 |
| provider_coverage_rate | 0.893750 |

Lectura:

- Policy natural es el bloqueo mas claro para tesis portable.
- RAG ya tiene buen soporte; `compiled` no aporta suficiente cobertura adicional.
- Hay eficiencia, pero no superioridad de calidad.

### Noisy Natural - `reports-robust-noisy-natural-e2b-v9`

| modo | quality | expected support | claim support | unsupported | tokens input | quality/1k | answer units | verifier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| RAG | 0.739821 | 0.264286 | 0.883333 | 0.116667 | 225.000000 | 3.288095 | N/A | N/A |
| compiled | 0.736988 | 0.328571 | 0.948690 | 0.051310 | 103.200000 | 8.676518 | 1.000000 | 1.000000 |

Pairwise:

| compiled wins | RAG wins | ties |
| ---: | ---: | ---: |
| 8 | 11 | 1 |

Plan compiled:

| metrica | valor |
| --- | ---: |
| selected_unit_count | 4.250000 |
| mandatory_citations | 3.050000 |
| missing_required_slots | 2.500000 |
| available_not_selected | 10.050000 |
| slot_sufficiency_rate | 0.636349 |
| provider_coverage_rate | 0.887500 |

Lectura:

- Noisy natural queda practicamente empatado en quality, pero `compiled` mejora expected support, claim support, unsupported y eficiencia.
- Esto sugiere valor real de filtrado de ruido, aunque no alcanza aun victoria global en calidad.

## Cross-Model Smoke Test

Reporte: `reports-cross-model-smoke6-v1/REPORT_CROSS_MODEL_PAIRWISE.md`.

Importante: esta corrida usa solo 3 preguntas (`max_questions=3`). Es diagnostica, no concluyente.

| model | rows reportadas | RAG quality | compiled quality | delta | compiled unsupported | compiled wins | RAG wins | ties |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| gemma4:e4b | 6 | 0.813572 | 0.947222 | 0.133650 | 0.000000 | 3 | 0 | 0 |
| qwen3:8b | 6 | 0.804524 | 0.830555 | 0.026031 | 0.333333 | 2 | 1 | 0 |
| gemma4:e2b | 6 | 0.782143 | 0.810714 | 0.028571 | 0.097222 | 2 | 1 | 0 |
| qwen3:4b | 6 | 0.186111 | 0.113091 | -0.073020 | 1.000000 | 0 | 3 | 0 |
| llama3.2:3b | 6 | 0.645238 | 0.880556 | 0.235318 | 0.000000 | 2 | 1 | 0 |
| llama3.2:1b | 6 | 0.216667 | 0.771320 | 0.554653 | 0.395959 | 3 | 0 | 0 |

Lectura:

- No hay todavia prueba fuerte cross-model.
- Hay senal positiva en Gemma 4 E4B, Llama 3.2 3B y Llama 3.2 1B, pero el dataset es demasiado pequeno.
- Qwen3 4B falla fuerte en soporte/citas.
- Qwen3 8B mejora quality, pero con unsupported alto.
- Antes de declarar portabilidad, se necesita corrida completa o subconjunto estratificado mayor.

## Diagnostico Del Estancamiento

### Lo Que Ya Funciona

1. En `development/planning` GSP nativo, `compiled` supera a RAG de forma clara con Gemma 4 E2B/E4B.
2. `compiled` reduce unsupported drasticamente.
3. `compiled` mejora calidad por 1k tokens.
4. El verifier/finalizer logra cobertura completa de unidades seleccionadas.
5. La trazabilidad claim -> quote -> evidence_id -> source esta presente.
6. La arquitectura evita usar `expected_claims` en runtime comparable.

### Donde Se Estanca

1. **Cobertura esperada baja frente a soporte de claims**
   - E2B v7: expected support 0.362554 vs claim support 0.986364.
   - Esto significa que lo que responde `compiled` suele estar bien soportado, pero no cubre todos los claims esperados.

2. **Slot sufficiency incompleto**
   - E2B v7: 0.559882.
   - Externos naturales: 0.636-0.698.
   - El plan no logra llenar todos los slots que el propio sistema cree necesarios.

3. **Mucho candidato disponible no seleccionado en externos**
   - Technical: 18.3 candidatos no seleccionados promedio.
   - Policy: 17.5.
   - Noisy: 10.05.
   - Esto apoya la hipotesis de cuello de botella en selector/packer.

4. **Preguntas naturales externas no templated**
   - RAG empata o gana en los tres corpora naturales finales.
   - `compiled` gana eficiencia y soporte, pero no calidad global.

5. **Dependencia de dominio**
   - Los slots y obligaciones siguen codificados en Python.
   - Aunque hay slots genericos, el sistema aun depende de vocabulario y reglas locales.

6. **Overhead de mantenimiento**
   - GSP compiled requiere schemas, policies, reportes, preflight y trazabilidad.
   - No es plug-and-play.

7. **Factual simple**
   - Para preguntas cortas de lookup, RAG puede ser suficiente y mas directo.
   - Usar compiled siempre puede introducir overhead sin mejora.

## Hipotesis Sobre El Techo Del Algoritmo Determinista

### Techo Bueno

El enfoque determinista puede ser muy fuerte cuando:

- el corpus contiene frases declarativas o normativas claras;
- la pregunta exige plan, decision, auditoria, restricciones o multiples unidades;
- la respuesta correcta puede descomponerse en slots;
- las citas obligatorias importan;
- el riesgo de alucinacion debe minimizarse;
- el ruido lexical de RAG perjudica al modelo.

En este regimen, `compiled` convierte evidencia en instrucciones ejecutables. El LLM pequeno no necesita descubrir la estructura desde cero.

### Techo Malo

El enfoque determinista se vuelve fragil cuando:

- la pregunta usa lenguaje natural no previsto;
- el dominio requiere relaciones semanticas no codificadas;
- la evidencia no tiene forma de claim atomico;
- los slots correctos no se pueden deducir por reglas;
- hay demasiados candidatos relevantes y el packer debe optimizar cobertura global;
- el evaluador exige granularidad mas fina que las unidades seleccionadas;
- RAG ya tiene suficiente contexto y el modelo puede responder bien sin plan.

### Limite Logico Principal

El techo actual no parece estar en la idea de compilar evidencia, sino en esta cadena:

```text
slot inference -> claim selection -> packing budget -> answer unit coverage
```

Si una afirmacion:

1. fue recuperada;
2. fue extraida;
3. pero no fue seleccionada;

entonces el modelo nunca la vera en el prompt compiled. El LLM no puede recuperar una unidad que el compilador descarto. Eso pone el limite real en el selector/packer.

## Preguntas Que ChatGPT Deberia Auditar

1. El selector actual maximiza cobertura de slots, pero no optimiza globalmente expected-like coverage sin usar gold. Que heuristica no-gold podria aproximar mejor cobertura?
2. La etapa de slots debe seguir siendo codigo Python o moverse a YAML versionado por dominio/tipo de tarea?
3. `answer_blueprint` esta ayudando al modelo o alineando demasiado la metrica automatica?
4. El finalizer deberia eliminar oraciones no ligadas a citation binding?
5. Debe existir un router obligatorio que use RAG para factual simple y compiled para development/planning?
6. El extractor regex tiene techo demasiado bajo para dominios nuevos? Se necesita un extractor hibrido con nucleo determinista?
7. Es mejor seleccionar mas claims con menor contexto o menos claims con quote + contexto local?
8. La metrica `expected_claim_support_rate` penaliza parafrasis validas o detecta cobertura real insuficiente?
9. Los corpus naturales externos fallan por selector/packer o porque RAG ya es suficientemente fuerte?
10. El sistema debe optimizar para calidad global o para soporte/seguridad/eficiencia?

## Recomendaciones Tecnicas Derivadas

1. **Selector/packer por cobertura marginal**
   - Seleccionar claims por ganancia marginal de slots, entidades, restricciones, fuentes y modalidad.
   - Penalizar redundancia.
   - Mantener quote obligatorio.

2. **Decision log mas accionable**
   - Persistir para cada candidato: score, slot matches, obligation matches, motivo exacto de rechazo.

3. **Slot schema versionado**
   - Mover patrones de slots/obligaciones a YAML auditable.
   - Permitir tests por dominio sin editar Python.

4. **Finalizer de citation binding estricto**
   - Toda frase factual sin citation binding debe:
     - eliminarse;
     - reescribirse con cita valida;
     - o moverse a `unsupported_claims`.

5. **Router publico**
   - Direct lookup/factual simple -> RAG.
   - Development/planning/audit/constraints/noisy -> compiled.
   - Insufficient evidence -> compiled solo si boundary guard esta activo.

6. **Ablacion obligatoria**
   - compiled full;
   - sin `answer_blueprint`;
   - sin `answer_units`;
   - sin local context;
   - sin finalizer;
   - selector viejo vs selector por cobertura marginal.

7. **Cross-model completo solo despues de estabilizar selector**
   - El smoke test ya muestra que algunos modelos no siguen igual el formato.
   - Ejecutar full 6-model benchmark antes de estabilizar selector puede gastar tiempo sin aislar causa.

## Conclusion Tecnica

`compiled` ya demuestra valor fuerte en el dominio GSP development/planning con Gemma 4: mejor calidad, mejor soporte, menos unsupported y mayor eficiencia por token que RAG. Sin embargo, en corpora naturales externos actuales, `compiled` aun no supera a RAG en calidad global; empata o pierde por poco, aunque conserva mejores perfiles de soporte/eficiencia.

El techo actual no parece ser "GSP es inviable", sino "el selector determinista todavia no convierte toda la evidencia relevante extraida en un plan suficientemente completo". El cuello de botella probable es `extracted_not_selected` / packing por cobertura, agravado por dependencia de dominio y slots codificados manualmente.

La siguiente mejora consciente debe atacar ese punto, no ampliar arquitectura ni reabrir graph-compiled:

```text
mejor extractor diagnostico
  -> selector por cobertura marginal no-gold
  -> decision log completo
  -> finalizer con citation binding estricto
  -> router factual-vs-development
  -> ablation para comprobar contribucion real
```

Si despues de eso los corpora naturales externos siguen sin superar a RAG, el limite sera mas fundamental: `compiled` seria una capa de seguridad/estructura/eficiencia para tareas complejas, no un reemplazo general de RAG.
