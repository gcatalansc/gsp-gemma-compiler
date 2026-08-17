> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# Auditoría E2E Del Proyecto Para Portfolio Recruiter

Fecha: 2026-08-11

Repositorio auditado: `gsp-gemma-compiler`

Rama: `compiled-v3-answer-plan`

Commit del release congelado: `ff491dbad37a916a8b1cb20b49d7be4fe4ec5169`

Commit actual al iniciar la auditoría: `390a86c`

## Dictamen Ejecutivo

El proyecto **sí tiene esperanza real y material de servir para conseguir un
trabajo de ingeniería de IA**. Ya demuestra competencias valiosas:

- contratos JSON Schema exactos y no degradados;
- compilación semántica determinista con procedencia;
- benchmark reproducible con Ollama/Gemma 4;
- métricas, trazas, hashes y artefacto de release;
- proveedor mock para CI;
- UI de inspección y revisión humana;
- criterio para separar RAG, `compiled` y routing.

No obstante, **el release actual no demuestra todavía que GSP mejore la calidad
informativa frente a RAG**. Demuestra una implementación amplia y una señal de
control/citación, pero la evidencia experimental headline tiene problemas que un
revisor técnico detectaría:

1. `compiled` forzado pierde contenido, tokens y latencia frente a RAG;
2. el router fue calibrado con las mismas familias/datos sobre las que se informa;
3. el router del release selecciona post-hoc respuestas ya generadas, no ejecuta
   una ruta `auto` completa;
4. el selector reporta `marginal_packer_v1` aunque usa el selector anterior si no
   se define una variable de entorno;
5. el finalizador cambia la respuesta primaria en 25% de las filas y el gate de
   preservación no lo detecta;
6. el evaluador puede premiar citas/estructura aunque la respuesta no cumpla la
   instrucción;
7. el corpus canónico tiene cinco documentos y cinco chunks, mientras `top_k=8`;
8. la evaluación humana funciona, pero el cegamiento puede inferirse por las citas
   y la UI presenta problemas de codificación, privacidad y móvil.

La mejor narrativa actual no es "GSP supera RAG". Es:

> Se construyó y auditó una capa contract-first posterior a retrieval que convierte
> evidencia en unidades citables y verificables. El prototipo reduce afirmaciones
> sin soporte por construcción, pero su ventaja de contenido en un conjunto held-out
> independiente todavía debe demostrarse.

## Alcance E2E Verificado

Se auditó el flujo completo:

```text
canonical upstream GSP
  -> hash verification
  -> schema registry validation
  -> fixture replay
  -> ingestion / SQLite FTS5
  -> retrieval / EvidenceBundle
  -> deterministic candidate extraction
  -> CompilationBundle + provenance + contradictions
  -> TaskProjectionBundle / answer plan
  -> prompt Gemma 4
  -> primary model answer
  -> deterministic verifier/finalizer
  -> automatic metrics
  -> frozen release
  -> router report
  -> blind-review UI
  -> Git / CI publication path
```

Comprobaciones ejecutadas el 2026-08-11:

| Comprobación | Resultado |
| --- | --- |
| `verify-upstream-hashes` | pass |
| `validate-contracts` | pass |
| `fixture-replay` | pass |
| hashes de 42 inputs del release | 0 fallos |
| hashes de 11 archivos del release | 0 fallos |
| `uv run ruff check .` | pass |
| suite completa | `150 passed in 506.39s` |
| build one-click human review | pass |
| HTTP local `/review-public/human_review.html` | 200 |
| puntuar, persistir, navegar y exportar revisión | pass |
| escritorio y viewport móvil | renderizan, con defectos descritos abajo |

Los reportes contractuales de esta auditoría están en
`reports-audit-2026-08-11/`.

## Resultado Canónico Observado

Fuente: `reports-release/gsp-gemma-v1` y `reports-release-run-v1`.

Configuración:

- modelo: Ollama `gemma4:e2b`;
- thinking: off;
- 20 preguntas, todas dificultad `hard`;
- corpus: cinco Markdown, 1.669 bytes totales;
- retrieval: cinco chunks totales, `top_k=8`;
- modos generados: RAG y `compiled` forzado;
- prompt `compiled`: `legacy`;
- `expected_claims`: siete por pregunta, solo evaluación post-hoc.

| Métrica | RAG | `compiled` forzado | router post-hoc |
| --- | ---: | ---: | ---: |
| quality | 0.729405 | 0.716348 | 0.751565 |
| quality content | 0.677931 | 0.598626 | 0.651447 |
| expected support | 0.314286 | 0.271428 | 0.271428 |
| claim support | 0.825000 | 0.934975 | 0.937500 |
| unsupported | 0.175000 | 0.065025 | 0.062500 |
| direct answer | 0.950000 | 0.550000 | no publicado |
| provider prompt tokens | 541.60 | 1383.30 | 848.40 aprox. |
| provider total tokens | 668.75 | 1573.80 | 982.85 |
| pipeline latency ms | 5696.99 | 6863.33 | 5884.51 reportado |
| quality / 1k total tokens | 1.106964 | 0.566247 | 0.966467 |

### Bootstrap Pareado

Se calculó bootstrap pareado por pregunta, 10.000 iteraciones, semilla
`20260811`, intervalo percentil 95%.

#### `compiled` Forzado Menos RAG

| Métrica | Delta medio | IC 95% | Lectura |
| --- | ---: | ---: | --- |
| quality | -0.013057 | [-0.046156, 0.022809] | sin victoria |
| quality content | -0.079305 | [-0.119877, -0.043329] | pérdida clara |
| expected support | -0.042857 | [-0.142857, 0.057143] | sin victoria |
| claim support | +0.109975 | [-0.010858, 0.250505] | señal, no robusta |
| unsupported | -0.109975 | [-0.250505, 0.010859] | señal, no robusta |
| prompt tokens | +841.70 | [598.30, 1096.60] | coste claro |
| total model tokens | +905.05 | [632.25, 1188.35] | coste claro |
| pipeline ms | +1166.33 | [493.67, 1892.89] | más lento |

Wins/ties/losses de `compiled`:

- quality: `6/1/13`;
- quality content: `3/1/16`;
- expected support: `5/6/9`;
- claim support: `5/13/2`;
- menor unsupported: `5/13/2`.

Conclusión: el release no permite afirmar que `compiled` forzado mejora
respuestas. El soporte mayor es una propiedad prometedora, pero el intervalo
incluye cero y el contenido empeora de forma robusta.

#### Router Post-hoc Menos RAG

| Métrica | Delta medio | IC 95% |
| --- | ---: | ---: |
| quality | +0.022161 | [0.004750, 0.044125] |
| quality content | -0.026484 | [-0.067033, 0.003846] |
| expected support | -0.042857 | [-0.128572, 0.042857] |
| claim support | +0.112500 | [0.025000, 0.237500] |
| unsupported | -0.112500 | [-0.237500, -0.025000] |
| prompt tokens | +306.80 | [102.90, 547.60] |
| total model tokens | +314.10 | [98.60, 564.00] |

La señal del router es interesante, pero no es prueba independiente. El registro
del proyecto llama a esta etapa "router auto calibration from Stage 12 evidence"
(`IMPLEMENTATION_PROGRESS.md:2217`), y las decisiones del router coinciden con el
modo de mayor `quality_score` en 18 de 20 filas, empatan en una y pierden en una.
Debe repetirse con router congelado y un test held-out que no haya intervenido en
reglas, thresholds, corpus ni prompts.

## Hallazgos Priorizados

### P0-1: El Selector Ejecutado Está Etiquetado Incorrectamente

Evidencia:

- `DEFAULT_SELECTOR_STRATEGY = "marginal_packer_v1"` en
  `src/gspgemma/projection/pipeline.py:1831`;
- si no existe `GSPGEMMA_OBLIGATION_PROFILE`,
  `select_pairs_for_answer_plan_marginal` llama a
  `select_pairs_for_answer_plan_old` (`pipeline.py:2445-2452`);
- aun así devuelve `selection_algorithm=marginal_packer_v1`
  (`pipeline.py:2453`).

El release no declara esa variable de entorno. Sus runtime events son
`slot_coverage`, `obligation_coverage`, `external_source_family_rescue` y
`coverage_fallback`, consistentes con la ruta anterior. Por tanto, el reporte no
permite saber honestamente qué selector produjo el resultado.

Impacto: invalida ablations y diagnósticos que comparen "old" vs "marginal".

Corrección:

1. hacer que el selector marginal sea realmente default, o etiquetar la ruta como
   `old_selector_vN`;
2. persistir `requested_selector`, `executed_selector`, perfil y hash del perfil;
3. agregar un test conductual que falle si el label no coincide con la función
   ejecutada.

### P0-2: Slots Específicos Del Benchmark Siguen Dominando El Runtime

`extract_question_slots` contiene ramas por frases concretas y labels GSP
(`pipeline.py:415-540`). El perfil genérico solo se activa por variable de entorno.
En una consulta sobre corpus ruidoso, el release exige slots irrelevantes como:

- `documents and chunks tables`;
- `sqlite fts5 retrieval`;
- `implementation sequence`.

Esto es overfitting de reglas al dominio/demo. También explica que una consulta
externa pueda recibir una estructura aparentemente guiada pero conceptualmente
incorrecta.

Corrección: obligaciones genéricas como default; perfiles YAML versionados y
opcionales; reglas específicas solo como adaptador de dominio declarado.

### P0-3: El Gate De Suficiencia Admite Filas Que Él Mismo Marca Como Fallo

`compiled_sufficiency_gate` exige cobertura 0.75 (`pipeline.py:356-376`), pero el
router permite override si la query parece conflicto/plan, hay tres unidades y
cobertura >=0.5 (`pipeline.py:324-331`). En el release, `q08`, `q09` y `q18`
fueron enrutadas a `compiled` con gate `fail` y cuatro obligaciones faltantes.

Impacto: la afirmación "si compiled no cubre la tarea, enruta a RAG" no coincide
con el comportamiento.

Corrección: eliminar el override en el benchmark primario o renombrarlo como
`low_confidence_compiled_override` y evaluarlo por separado.

### P0-4: `router_auto` No Es Una Ejecución Auto E2E

`scripts/evaluate_release_router.py:38-68` carga las filas RAG/compiled ya
generadas, decide y elige una fila. No mide una solicitud auto real. La latencia
seleccionada de RAG no incluye el trabajo de compilación/proyección usado para
calcular su gate.

Existe `answer --mode auto`, pero consume bundles globales previos
(`cli.py:338-379`) sin comprobar que correspondan al `query` actual. El benchmark
no acepta `auto` como modo comparable.

Corrección:

1. implementar `auto` dentro del benchmark por fila;
2. ejecutar retrieval, precompilación mínima, routing y generación una sola vez;
3. contabilizar todo el coste de decidir;
4. validar linaje query -> EvidenceBundle -> projection antes de responder.

### P0-5: El Benchmark Canónico No Estresa Retrieval Ni Autoridad Real

El corpus tiene cinco archivos de 302-375 bytes y cinco chunks. Con `top_k=8`,
todas las consultas recuperan todo el corpus. No hay selección de base de datos
significativa.

Además, `evidence_item` asigna a toda fuente:

- `language=en`;
- `trust_tier=high`;
- `version=1`;
- `trust=1.0`;
- `low_trust=false`.

Esto incluye `obsolete_notes` y `lexical_distractors`
(`src/gspgemma/retrieval/pipeline.py:215-247`). El sistema reconoce obsolescencia
porque el texto la declara explícitamente, no porque ingestion haya modelado
autoridad, vigencia o procedencia documental.

Corrección: un benchmark independiente con suficientes documentos/chunks para que
`top_k << total_chunks`, metadatos current/legacy/superseded, fuentes con autoridad
distinta y distractores no autoetiquetados.

### P0-6: El Evaluador No Mide Bien Cumplimiento De La Tarea

La métrica automática puede puntuar alto respuestas que repiten evidencia pero no
hacen lo solicitado.

Auditoría visual:

| Fila | Solicitud | Resultado `compiled` | quality |
| --- | --- | --- | ---: |
| q04 | priorizar fixes | enumera hechos; no prioriza | 0.864286 |
| q08 | presentar ambos lados | expone current y dice "cite ambos"; omite el draft | 0.727143 |
| q09 | ruta multi-stage | entrega tres afirmaciones; no hay etapas | 0.857143 |
| q18 | resolver y citar ambos lados | omite el lado draft y agrega inspección genérica | 0.752381 |
| q20 | historia de portfolio | agrega claims genéricas irrelevantes | 0.680357 |

La fórmula `quality_score` pondera soporte, expected support, ID de cita,
estructura, respuesta directa, unsupported y extra claims
(`benchmark.py:1398-1417`). El parámetro llamado `valid_json` recibe
`structured_output_validity` (`benchmark.py:2476-2490`), mientras el policy report
lo publica como `valid_json` (`benchmark.py:5173-5180`).

`quality_content` tampoco es contenido puro: incluye validez de IDs, estructura y
extra claims (`benchmark.py:1420-1435`).

Corrección:

- métrica independiente de `task_fulfillment` por tipo de tarea;
- exactitud current/legacy y cumplimiento de MUST/MUST_NOT;
- completitud de ambos lados de una contradicción;
- abstención correcta;
- evaluación humana ciega como primaria;
- métricas automáticas como diagnósticas, no verdad final.

### P0-7: El Finalizador Contamina La Respuesta Primaria Comparable

`finalize_compiled_answer` puede anexar unidades y citas, marca
`applied_to_primary=True` y cambia `parse_status`/estructura
(`benchmark.py:649-709`).

En el release:

- aplicado en 5/20 filas (25%);
- agregó 21 unidades;
- primary quality: 0.691902;
- final quality: 0.716348;
- primary claim support: 0.865833;
- final claim support: 0.934975;
- primary unsupported: 0.134167;
- final unsupported: 0.065025;
- primary direct answer: 0.600000;
- final direct answer: 0.550000.

El cambio mejora principalmente garantías estructurales por construcción; casi no
mueve content quality (0.598247 -> 0.598626).

El gate RI-04 no lo detecta porque `verify_answer_units` siempre devuelve
`primary_answer_preserved=True` (`benchmark.py:514-527`) y preflight solo lee ese
booleano (`benchmark.py:5117-5128`).

Corrección: publicar dos tracks separados:

1. `model_primary`: lo que Gemma respondió;
2. `system_final`: respuesta después de verificación/finalización.

RI-04 debe comparar hashes/texto antes/después y fallar si se afirma preservación
cuando el finalizador modificó la salida.

### P0-8: La Eficiencia Headline Usa El Denominador Favorable

El reporte muestra compresión e `input_token_count` de contexto, pero el prompt
compiled repite las mismas afirmaciones en:

- `REQUIRED_UNITS`;
- `ANSWER_BLUEPRINT`;
- `CLAIM_CARDS`;
- además de slots, bindings y forbidden outputs.

Un prompt real inspeccionado mide 4.510 caracteres y ordena al modelo copiar o
adaptar mínimamente frases preformadas. En agregado:

- RAG prompt tokens: 541.6;
- compiled prompt tokens: 1383.3;
- RAG total model tokens: 668.75;
- compiled total model tokens: 1573.80;
- quality/1k total: RAG 1.106964, compiled 0.566247.

Conclusión: el release no demuestra ahorro real de tokens. `compact-v2` es una
ablación prometedora, pero tres preguntas no bastan para promoverlo.

### P1-1: El Release Congelado Es Reproducible Pero Incompleto

Positivo:

- 42 inputs y 11 outputs con SHA256;
- commit, comando, modelo, dataset y corpus registrados;
- todos los hashes verificados en esta auditoría.

Faltan en el artefacto público congelado:

- reportes de hashes/contracts/fixtures;
- `model_runs.jsonl`;
- bundles completos por fila;
- `win_pairing_report.json`;
- UI congelada;
- campos como `direct_answer_rate`, `valid_json_rate`,
  `structured_output_validity`, `extra_claim_rate`, primary answer y finalizer.

La lista reducida de campos está en
`scripts/freeze_benchmark_release.py:85-113`.

### P1-2: Revisión Humana Funcional Pero No Ciega En Sentido Fuerte

La app pasa E2E:

- 20 casos;
- A/B sin answer key pública;
- scoring, notas, `localStorage`, navegación y export JSON funcionan.

Defectos:

1. RAG suele aparecer sin IDs inline y `compiled` con UUIDs en cada frase; un
   revisor puede inferir el modo;
2. el HTML generado con Windows PowerShell 5 muestra mojibake (`Revisión`,
   `Rúbrica`, `Por qué` corruptos);
3. expone rutas `C:/Users/Alfredo/...` en fuentes y en la key de localStorage;
4. en móvil lista los 20 casos completos antes de la primera comparación;
5. el pack no pide al revisor adivinar el modo, por lo que no mide si el
   cegamiento fue efectivo.

Corrección: normalizar visualmente citations en ambos modos sin alterar contenido,
usar IDs de fuente cortos, rutas relativas, UTF-8 robusto en PowerShell 5 y un
selector de caso colapsable en móvil. Registrar `guessed_mode`.

### P1-3: GitHub/CI Todavía No Existen Como Evidencia Pública

- working tree limpio al iniciar;
- rama actual `compiled-v3-answer-plan`;
- `master` queda en `9ce868f`, antes del release;
- no hay remote;
- no hay tag;
- CI requiere el secreto `GSPGEMMA_UPSTREAM_ARCHIVE_URL`
  (`.github/workflows/ci.yml:13,31-32`).

La CI local está bien diseñada, pero un recruiter no puede verificar una ejecución
pública todavía.

### P1-4: Español No Está Listo Para Claim Público

`examples/qa_development_es.json` contiene caracteres reemplazados, por ejemplo
`publicaci?n`, `revisi?n`, `implementaci?n`. El release canónico es solo inglés.
No debe afirmarse robustez bilingüe hasta reparar datos, patrones y rerun.

### P2: Mantenibilidad

Los módulos principales son demasiado grandes:

- `evaluation/benchmark.py`: 5.649 líneas;
- `projection/pipeline.py`: 3.387;
- `evaluation/robustness.py`: 3.103;
- `ui.py`: 1.344;
- `graph/pipeline.py`: 1.179;
- `cli.py`: 1.012.

Esto no invalida la demo, pero dificulta que un recruiter revise ownership,
contratos de capa y tests. Conviene separar evaluadores, report writers, prompt
builders, routing y finalization después de cerrar la validez experimental.

## Lo Que Sí Es Fuerte Hoy

1. **No degradación contractual real.** Hashes, registry y fixtures upstream pasan.
2. **Trazabilidad estructural.** Claim -> quote -> evidence ID -> source está
   materializado.
3. **Guardas deterministas.** Provenance y contradicciones básicas tienen tests.
4. **Observabilidad amplia.** Prompts, respuestas, bundles, selector, tokens y
   latencias existen en el source report.
5. **Disciplina de benchmark.** Hay mock CI, Ollama real, artefactos congelados y
   separación de gold post-hoc.
6. **Capacidad de autocrítica.** El propio release reconoce que forced compiled no
   gana calidad ni tokens.
7. **Producto inspeccionable.** La UI permite ver consulta, evidencia, prompt,
   bundles y respuesta; la revisión A/B ya funciona técnicamente.

Estas competencias son valiosas para un puesto de AI engineer incluso si la
hipótesis experimental final requiere otra iteración.

## Caso De Uso Con Mayor Probabilidad De Victoria

La ventaja plausible y diferenciable no es QA general. Es:

> Responder sobre evidencia versionada y contradictoria, con jerarquía de
> autoridad, restricciones MUST/MUST_NOT, citas obligatorias y abstención cuando
> falta evidencia suficiente.

Métricas primarias apropiadas:

- selección correcta de current frente a legacy/superseded;
- contradicciones importantes surfaced;
- cumplimiento de restricciones;
- citations que realmente soportan cada afirmación;
- abstención correcta;
- task fulfillment humano;
- coste total de tokens y latencia E2E.

En este caso, RAG puede conservar recall y riqueza textual; GSP debe demostrar que
reduce errores de autoridad/versión y aumenta control sin degradar materialmente la
utilidad.

## Plan Finito Para Convertirlo En Evidencia Recruiter-Grade

No se recomienda otra expansión abierta. Son seis gates cerrados.

### Gate 1: Veracidad Interna

- corregir selector ejecutado vs selector reportado;
- hacer genéricas las obligaciones default;
- eliminar/aislar sufficiency override;
- separar primary vs final;
- corregir RI-04;
- tests conductuales de estos contratos.

### Gate 2: Benchmark Independiente Congelado

- crear corpus realista versionado, no autoetiquetado;
- `top_k` claramente menor que total de chunks;
- separar calibración y held-out por documento y pregunta;
- congelar router/prompts antes de mirar held-out;
- preguntas orgánicas, no templates repetidos;
- autoridad/versión como metadata ingerida.

### Gate 3: Auto E2E Real

- benchmark `auto` por fila;
- una sola respuesta generada por consulta;
- todo el coste de routing incluido;
- linaje de query/bundles validado;
- fallback a RAG cuando suficiencia no pasa.

### Gate 4: Evaluación Honesta

- score separado para modelo primario y sistema final;
- `task_fulfillment` y correctness de current/legacy;
- bootstrap pareado predefinido;
- quality automática tratada como diagnóstico;
- completar segunda revisión de expected claims.

### Gate 5: Revisión Humana Real

- corregir UI/UTF-8/rutas/móvil;
- normalizar pistas de modo;
- 2 revisores sobre held-out;
- aleatorización estratificada;
- publicar desacuerdos, preferencias y ejemplos;
- medir si el revisor adivinó el modo.

### Gate 6: Publicación

- release completo con contratos, runs, primary/final y UI;
- merge a rama principal limpia;
- tag de release;
- remote GitHub;
- CI pública verde con upstream inmutable;
- README con claim limitado, resultado held-out y limitaciones.

## Criterio De Éxito Y Parada

La tesis queda defendible si, en held-out:

1. GSP/auto mejora de forma pareada el cumplimiento de restricciones,
   resolución current/legacy o preferencia humana;
2. citas correctas y unsupported mejoran sin depender solo del finalizador;
3. content/task fulfillment no se degrada materialmente;
4. el resultado sobrevive al bootstrap y a la revisión humana;
5. todos los tokens y latencia de routing se reportan;
6. ninguna regla de selector/router contiene frases de las preguntas held-out.

Si esto no ocurre, el resultado igualmente es publicable como un estudio negativo
honesto: la compilación determinista mejora control y trazabilidad, pero el coste de
packing y la pérdida de contexto limitan su ventaja sobre RAG.

## Veredicto Para Contratación

**Sí, el proyecto puede ayudar a ser contratado.** Incluso hoy muestra más criterio
de ingeniería que una demo RAG convencional. Lo que no debe hacerse es presentarlo
como prueba cerrada de superioridad de GSP.

La forma profesional de venderlo ahora es:

- "construí una capa de compilación semántica contract-first";
- "la hice trazable, validable y reproducible";
- "detecté que mi primer benchmark sobreestimaba ciertas ventajas";
- "separé model output de system finalization";
- "diseñé un held-out para probar el caso donde la arquitectura debería ganar".

Cerrar los seis gates anteriores convertiría el proyecto de un prototipo amplio
con evidencia discutible en una demostración especialmente fuerte de AI evaluation,
RAG systems, data contracts, observability y criterio científico.
