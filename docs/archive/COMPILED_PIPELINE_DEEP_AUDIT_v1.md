> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# Compiled Pipeline Deep Audit v1

Fecha: 2026-06-17.

Objetivo: auditar el corazon de `compiled`/GSP con evidencia concreta, no con
suposiciones. Esta auditoria usa los reportes v13 externos, el failure audit
existente y lectura directa del codigo.

## Dictamen Ejecutivo

El resultado externo v13 es positivo, pero la lectura correcta no es
"cross-model". Lo demostrado hoy es:

> `compiled` supera a RAG en corpus externos Technical, Policy y Noisy con
> Gemma 4 E2B, bajo comparacion pairwise `rag` vs `compiled`.

Lo que no esta demostrado aun:

- superioridad universal sobre RAG;
- superioridad en factual QA breve;
- portabilidad cross-model amplia;
- superioridad de `graph-compiled`;
- validez externa fuerte con preguntas organicas no templated.

El hallazgo tecnico mas importante es que el cuello de botella sistematico es
`extracted_not_selected`:

| Corpus | not_retrieved | retrieved_not_extracted | extracted_not_selected | selected_not_answered | unsupported_answered |
| --- | ---: | ---: | ---: | ---: | ---: |
| Technical v13 | 0 | 0 | 37 | 0 | 5 |
| Policy v13 | 0 | 0 | 64 | 0 | 1 |
| Noisy v13 | 0 | 15 | 77 | 0 | 2 |

Interpretacion:

- retrieval funciona: `not_retrieved = 0`;
- el modelo sigue el plan cuando recibe claims: `selected_not_answered = 0`;
- el problema esta en selector/packer: evidencia extraida queda fuera del plan;
- Noisy tiene una excepcion menor: `retrieved_not_extracted = 15`, concentrado
  en ruido/obsolescencia y una fila fuerte (`noisy-q03`).

Esto sugiere que muchas perdidas actuales son recuperables por calibracion del
selector/packer, no por redisenar la arquitectura.

## Resultados Externos v13

| Corpus | RAG quality | compiled quality | Delta | compiled support | compiled unsupported | compiled wins | RAG wins |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Technical | 0.730020 | 0.887744 | +0.157724 | 0.954798 | 0.045202 | 17 | 3 |
| Policy | 0.693839 | 0.812107 | +0.118268 | 0.994444 | 0.005556 | 16 | 4 |
| Noisy | 0.578333 | 0.789867 | +0.211534 | 0.980000 | 0.020000 | 17 | 3 |

El corpus Noisy es el caso de portfolio mas fuerte:

- es el corpus con distractores, documentos obsoletos y contradicciones;
- RAG cae a 0.578333;
- `compiled` se mantiene en 0.789867;
- `unsupported` queda en 0.020000;
- delta `+0.211534`.

Lectura: aqui se ve la tesis GSP con mas claridad. RAG absorbe ruido en el
contexto; `compiled` filtra, normaliza y proyecta menos ruido al modelo.

## Validez Externa De Las Queries

Los tres datasets externos tienen una plantilla fija:

`... in the [corpus] robustness corpus while preserving citations, limits, and reportability.`

Conteo:

| Dataset | Preguntas | Sufijo templated | Mencion robustness corpus |
| --- | ---: | ---: | ---: |
| `qa_robust_technical.json` | 20 | 20 | 20 |
| `qa_robust_policy.json` | 20 | 20 | 20 |
| `qa_robust_noisy.json` | 20 | 20 | 20 |

Implicacion:

- afirmacion defendible: `compiled` supera a RAG en preguntas development/planning
  templated sobre tres corpus externos;
- afirmacion pendiente: `compiled` supera a RAG en preguntas naturales/organicas
  de development/planning sobre dominios externos.

Accion necesaria: crear una suite `qa_robust_external_natural.json` con preguntas
escritas manualmente, sin sufijo comun, y balanceada por tipo.

## Anatomia Del Pipeline

Flujo real:

1. retrieval:
   - `retrieve_evidence_sqlite`;
   - SQLite FTS5;
   - `top_k`;
   - query expansion determinista.
2. extraction:
   - `extract_claims`;
   - patrones requirement/declarative/document-pattern;
   - genera `CandidateBundle`.
3. canonical compilation:
   - `build_compilation_bundle`;
   - frames con provenance/support;
   - contradiction scan.
4. projection/packing:
   - `build_task_projection`;
   - `select_pairs_for_answer_plan`;
   - `select_claim_cards_by_coverage`;
   - genera claim cards, answer units, skeleton y mandatory citations.
5. prompt:
   - `compiled_prompt_context`;
   - slots, units, blueprint, claim cards y citation bindings.
6. generation:
   - Ollama provider.
7. finalizer/verifier:
   - `finalize_compiled_answer`;
   - `verify_answer_units`;
   - repair diagnostico no comparable si se activa.

## Cuello De Botella Medido

Resumen de candidatos vs seleccionados:

| Corpus | compiled rows | avg candidate frames | avg selected units | avg available_not_selected | avg missing slots |
| --- | ---: | ---: | ---: | ---: | ---: |
| Technical v13 | 20 | 22.0 | 10.0 | 12.0 | 0.3 |
| Policy v13 | 20 | 22.0 | 6.1 | 15.9 | 0.4 |
| Noisy v13 | 20 | 15.0 | 5.5 | 8.5 | 0.7 |

Las perdidas principales muestran el mismo patron:

| Row | Tipo | Delta | candidates | selected | available_not_selected | missing slots | unsupported |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| technical-q09 | multi_stage_plan | -0.103810 | 22 | 10 | 12 | 0 | 0.0 |
| technical-q19 | multi_stage_plan | -0.079762 | 22 | 10 | 12 | 0 | 0.0 |
| policy-q08 | version_contradiction | -0.237142 | 22 | 5 | 17 | 0 | 0.0 |
| policy-q02 | e2e_audit | -0.201428 | 22 | 5 | 17 | 0 | 0.0 |
| noisy-q03 | failure_diagnosis | -0.160000 | 15 | 5 | 9 | 1 | 0.2 |

Interpretacion:

- el packer suele tener material suficiente;
- el limite fijo de unidades y el scoring de cobertura deciden demasiado pronto;
- el modelo no es el fallo primario en estas filas;
- el extractor solo aparece como problema claro en Noisy.

## Auditoria Por Componente

### Retrieval

Estado: saludable en externos v13.

Evidencia:

- `not_retrieved = 0` en Technical, Policy y Noisy.

Riesgo restante:

- top_k alto puede introducir ruido; top_k bajo puede perder recall;
- el benchmark externo v13 usa top_k 8, no prueba sensibilidad completa por modelo.

Mejora recomendada:

- mantener retrieval estable;
- no optimizar retrieval hasta que el selector use mejor lo ya recuperado.

### Extraction

Estado: suficiente en Technical/Policy, parcial en Noisy.

Evidencia:

- `retrieved_not_extracted = 0` en Technical/Policy;
- `retrieved_not_extracted = 15` en Noisy.

Codigo relevante:

- `src/gspgemma/compiler/pipeline.py`
- `extract_claims`;
- `REQUIREMENT_PATTERNS`;
- `DECLARATIVE_PATTERNS`;
- `DOCUMENT_PATTERN_CLAIMS`.

Riesgos:

- patrones declarativos amplios ya fueron probados y degradaron resultados;
- agregar verbos sin control aumenta ruido;
- Noisy necesita patrones especificos de `obsolete/current/conflict` y no una
  extraccion general mas amplia.

Mejoras candidatas:

1. patrones especificos para `Obsolete note`, `Current rule`, `Deprecated`,
   `Superseded by`, `Conflicts with`;
2. claim type `current_vs_obsolete`;
3. tests unitarios con ejemplos noisy;
4. aceptar solo si mejora Noisy sin degradar Technical/Policy.

### Selector/Packer

Estado: cuello de botella principal.

Codigo relevante:

- `src/gspgemma/projection/pipeline.py`;
- `select_pairs_for_answer_plan`;
- `select_claim_cards_by_coverage`;
- `select_external_source_coverage_pairs`;
- `slot_card_score`;
- `card_covers_slot`;
- `build_task_projection`.

Problemas observados:

1. Limite fijo:
   - development_plan usa `max_cards = 10`;
   - otros tipos bajan a 6, 5 o 3;
   - Policy pierde con 22 candidatos y solo 5-7 unidades.
2. Slots cubiertos no garantizan suficiencia:
   - una fila puede tener `missing_slots = 0` y aun perder por claims no
     seleccionados.
3. Scoring local:
   - el selector prioriza cobertura inmediata de slot/query;
   - no optimiza cobertura global de subtareas ni diversidad semantica real.
4. No hay segunda pasada de recuperabilidad:
   - si hay muchos `available_not_selected`, no se evalua si esos candidatos
     cubren constraints/limits/reportability faltantes.

Mejoras recomendadas:

1. selector de dos fases:
   - fase A: cubrir slots requeridos;
   - fase B: cubrir obligaciones transversales (`citations`, `limits`,
     `reportability`, `current_vs_legacy`, `negative constraints`);
   - fase C: compactar redundancia.
2. presupuesto adaptativo:
   - si `available_not_selected_count > selected_unit_count`, permitir expansion
     controlada;
   - mantener limite de tokens, no limite rigido de cards.
3. scoring por obligacion:
   - cada claim debe mapear a una o mas obligaciones;
   - seleccionar para maximizar obligaciones cubiertas, no solo terms/slots.
4. auditoria de candidatos descartados:
   - persistir top 5 descartados por row con razon;
   - hacer visible si el descarte fue por limite, redundancia, fuente repetida,
     baja autoridad o baja pertinencia.

### Prompt/Generation

Estado: funcional cuando el plan es bueno.

Evidencia:

- `selected_not_answered = 0` en failure audit externo;
- el modelo responde lo que recibe.

Riesgo:

- algunos modelos no Gemma no obedecen el formato compiled actual;
- Qwen 3 4B fue evaluable pero tuvo muy bajo compiled quality en smoke previo;
- Phi responde prompt minimo, pero habia fallado en prompts reales largos.

Mejora recomendada:

- crear perfiles de prompt por familia:
  - Gemma: blueprint + units;
  - Llama: units compactas;
  - Qwen: instrucciones mas explicitas y menos etiquetas internas;
  - Phi: prompts mucho mas cortos o excluir hasta validacion.

### Verifier/Finalizer

Estado: no es cuello principal externo.

Evidencia:

- `selected_not_answered = 0`;
- bajo unsupported en v13.

Riesgo:

- el verifier detecta cobertura de answer units, pero no detecta si un claim
  importante fue descartado antes del plan;
- por eso la auditoria debe mirar `available_not_selected`.

Mejora recomendada:

- agregar `pre_answer_selection_verifier`:
  - inspecciona candidatos descartados;
  - marca `selection_risk = high` si hay muchos candidatos con obligaciones no
    cubiertas;
  - no usa gold.

## Instrumentacion Implementada

Se agrego `selection_decision_log` dentro de
`TaskProjectionBundle.profile`.

Campos principales:

- `candidate_count`;
- `selected_count`;
- `rejected_count`;
- `limit`;
- `rejection_counts`;
- `decisions[]` con:
  - `frame_id`;
  - `claim_id`;
  - `evidence_id`;
  - `source_id`;
  - `claim_type`;
  - `decision`;
  - `reason`;
  - `selected_slot_id`;
  - `slot_matches`;
  - `query_overlap_terms`;
  - `quote_token_count`;
  - `claim_token_count`.

Esto permite verificar fila por fila si `extracted_not_selected` se debe a:

- limite de unidades (`answer_unit_budget_limit`);
- falta de match de slot (`no_slot_match`);
- candidato disponible pero no elegido (`available_not_selected`);
- seleccion normal (`selected_for_answer_plan`).

Conclusion actualizada: el failure audit indica fuertemente selector/packer como
cuello de botella, y el nuevo log permite confirmarlo o refutarlo por fila en
las siguientes corridas. No se debe presentar como certeza absoluta sin mirar el
log regenerado sobre los benchmarks.

## Plan De Mejora No Especulativo

### Etapa A - Instrumentacion Del Selector

Objetivo: saber exactamente por que cada claim extraido no entra al plan.

Estado: implementado en codigo; falta regenerar benchmarks principales para
poblar reportes historicos con el nuevo campo.

Implementado:

- `selection_decision_log` por row;
- para cada candidato:
  - candidate id;
  - evidence id;
  - source;
  - slot matches;
  - obligation matches;
  - score;
  - decision: selected/rejected;
  - rejection reason.

Gate siguiente:

- cada row compiled debe poder responder: "que claims quedaron fuera y por que".

### Etapa B - Obligations-Aware Packer

Objetivo: reemplazar scoring local por cobertura de obligaciones.

Obligaciones iniciales:

- `primary_task`;
- `citations`;
- `limits_scope`;
- `reportability`;
- `negative_constraints`;
- `current_vs_obsolete`;
- `version_conflict`;
- `implementation_steps`;
- `evaluation_gates`;
- `failure_modes`.

Gate:

- reducir `extracted_not_selected` al menos 30% sin subir `unsupported` sobre
  0.08 en ninguno de los tres corpus externos.

### Etapa C - Natural External Questions

Objetivo: corregir la validez externa limitada por queries templated.

Crear:

- `examples/qa_robust_external_natural.json`;
- 30 preguntas manuales;
- 10 por corpus;
- sin sufijo comun;
- con 5+ expected claims post-hoc.

Gate:

- comparar templated vs natural;
- si compiled solo gana en templated, la narrativa publica debe decirlo.

### Etapa D - Cross-Model Matrix Real

Objetivo: pasar de cross-corpus Gemma a cross-model real.

Minimo de modelos:

| Tier | Modelo | Parametros | Uso |
| --- | --- | ---: | --- |
| grande local | gemma4:e4b | 8.0B | headline grande local |
| medio Gemma | gemma4:e2b | 5.1B | headline actual |
| medio externo | qwen3:4b | 4.0B | prueba de familia distinta |
| pequeno externo | llama3.2:3b | 3.2B | prueba portable ya positiva parcial |
| pequeno externo | llama3.2:3b | 3.2B | prueba portable parcial |
| muy pequeno externo | llama3.2:1b | 1.2B | limite inferior local |
| opcional | phi4-mini:latest | 3.8B | solo si prompt real es estable |

Gate:

- al menos 5 modelos con smoke operacional;
- al menos 3 modelos con benchmark pairwise completo o subset estratificado;
- usar solo Gemma 4 para cualquier resultado de familia Gemma;
- declarar por separado:
  - `cross-corpus Gemma`;
  - `cross-family partial`;
  - `not reliable locally`.

Estado ejecutado:

- `reports-cross-model-smoke6-v1` corrio 6 modelos instalados sobre 3 preguntas:
  - `gemma4:e4b`;
  - `qwen3:8b`;
  - `gemma4:e2b`;
  - `qwen3:4b`;
  - `llama3.2:3b`;
  - `llama3.2:1b`.
- Resultado: senal positiva en Gemma 4 E4B, Llama 3B y Llama 1B; senal mixta
  en Qwen3 8B y Gemma 4 E2B; fallo real en Qwen3 4B.
- Interpretacion: disponibilidad multi-tier comprobada; robustez cross-model
  completa todavia no demostrada hasta correr el dataset completo.

### Etapa E - Human Blind Eval

Objetivo: validar que el selector/packer no solo optimiza metricas automaticas.

Gate:

- 2 revisores tecnicos;
- 30 pares A/B;
- muestreo estratificado;
- reportar desacuerdos.

## Riesgos De Narrativa

Evitar:

- "cross-model" si solo hay Gemma 4 E2B en tabla;
- "preguntas naturales" si el dataset externo es templated;
- "GSP supera RAG" sin categoria;
- "graph-compiled validado" mientras esta pausado.

Usar:

- "compiled supera a RAG en development/planning en corpus GSP y tres corpus
  externos templated con Gemma 4 E2B";
- "Noisy es el caso mas fuerte porque muestra filtrado de ruido";
- "las perdidas restantes son mayormente recuperables via selector/packer".
