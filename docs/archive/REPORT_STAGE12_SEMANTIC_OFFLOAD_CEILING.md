> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# Stage 12 Semantic Offload Ceiling Report

Fecha: 2026-08-12

Modelo principal: Ollama `gemma4:e2b`

Estado: Gate 1 held-out congelado con senal positiva limitada; repetibilidad pendiente

## Resultado Held-out Congelado

La primera prueba reservada ya esta cerrada. El dataset contiene 30 preguntas
organicas, separadas antes de la corrida primaria en 10 de calibracion y 20
held-out. El manifiesto previo congelo 64 artefactos de datos, corpus, runtime,
perfiles y dependencias. El benchmark uso Gemma 4 E2B, `thinking=off`, top-k 8,
los mismos chunks para RAG y compiled, y ningun gold en runtime.

| metrica | RAG | semantic compiled | delta | IC95 |
| --- | ---: | ---: | ---: | ---: |
| calidad agregada | 0.698924 | 0.735750 | +0.036826 | [-0.065349, +0.146917] |
| calidad de contenido | 0.673217 | 0.752308 | +0.079091 | [+0.003963, +0.164872] |
| soporte esperado | 0.450000 | 0.525000 | +0.075000 | [-0.100000, +0.241667] |
| soporte de afirmaciones | 0.746667 | 0.705000 | -0.041667 | [-0.218333, +0.148333] |
| afirmaciones sin respaldo | 0.253333 | 0.295000 | +0.041667 | [-0.148333, +0.216667] |
| tokens de entrada | 370.45 | 158.85 | -211.60 | [-228.70, -194.55] |
| tokens de prompt | 828.25 | 753.10 | -75.15 | [-120.45, -28.60] |
| tokens de salida | 280.05 | 123.85 | -156.20 | [-276.05, -58.80] |
| latencia total ms | 7919.65 | 5501.98 | -2417.67 | [-4298.91, -923.26] |

Victorias/empates/derrotas de contenido: `12/1/7`. El limite inferior del IC95
de contenido es positivo por un margen estrecho y ninguna fila domina el efecto
en el analisis leave-one-out. La calidad agregada y las metricas de soporte
cruzan cero, por lo que siguen inconclusas.

Dictamen exacto:

> En este conjunto reservado, semantic compiled mejora calidad de contenido y
> eficiencia frente a RAG, pero todavia no demuestra mejor soporte factual ni
> menor tasa de afirmaciones sin respaldo.

Los informes primarios son:

- `reports-stage12-semantic-heldout-e2b-v1/metrics.json`;
- `reports-stage12-semantic-heldout-e2b-v1/REPORT_SEMANTIC_HELDOUT_BENCHMARK.md`;
- `reports-stage12-semantic-heldout-e2b-v1/semantic_heldout_benchmark.json`;
- `reports-stage12-semantic-heldout-freeze/semantic_dataset_audit.json`;
- `examples/semantic_ceiling_manifest.json`.

Las siete derrotas delimitan el siguiente trabajo sin autorizar tuning sobre
held-out: los tres casos `multi_stage_plan` no activaron el contrato procedural,
y dos auditorias perdedoras ya estaban marcadas como insuficientes. Esto apoya
validar repetibilidad y luego un router pre-generacion, no retocar las respuestas
reservadas.

## Dictamen Ejecutivo

La idea central de GSP sigue teniendo una ruta tecnica viable, pero no mediante el
`compiled` anterior basado principalmente en slots, `answer_units` y un
`answer_blueprint`. La alternativa con mejor fundamento es compilar un **programa
de evidencia** para el modelo pequeno:

```text
documentos
  -> proposiciones con procedencia
  -> modalidad, vigencia y roles de razonamiento
  -> relaciones tipadas y relaciones de navegacion offline
  -> contrato de razonamiento derivado de la consulta
  -> seleccion marginal por cobertura y cardinalidad
  -> paquete compacto de hechos + relaciones + ausencias
  -> sintesis del modelo sin respuesta prefabricada
  -> resolucion determinista de citas
  -> auditoria por etapa
```

El primer piloto real respalda esta direccion. Con `thinking=off`, el kernel
semantico final supera a RAG en calidad y contenido sobre ocho preguntas
organicas de decision, diagnostico, auditoria, secuencia, versionado y evidencia
insuficiente. Con `top_k=8`, tambien reduce tokens totales y latencia. Con
`top_k=5`, mantiene la ventaja de contenido y cobertura, pero ya no reduce tokens.

La afirmacion defendible hoy es:

> En tareas que requieren combinar hechos dispersos, restricciones, autoridad de
> version y evidencia negativa, un paquete de proposiciones seleccionado por
> obligaciones permite a Gemma 4 E2B responder mejor que RAG plano sin usar gold.

No se ha demostrado todavia generalizacion estadistica a dominios, modelos e
idiomas adicionales.

## Problema Del Nucleo Anterior

La auditoria E2E del release v1 mostro cuatro limites:

1. `compiled` repetia la misma informacion en claim cards, unidades, skeleton y
   blueprint;
2. el selector estaba calibrado por slots de dominio y podia descartar evidencia
   util;
3. el modelo recibia una respuesta parcialmente escrita, lo cual dificultaba
   separar razonamiento genuino de seguimiento de plantilla;
4. el prompt estructurado activaba mucho razonamiento interno: en el piloto con
   Thinking, `compiled` consumio mas tokens y fue mucho mas lento.

El cambio de Stage 12 no intenta hacer un prompt mejor. Cambia la representacion
intermedia.

## Kernel Semantico Implementado

### Computacion Offline

Durante ingestion, `src/gspgemma/semantic/pipeline.py` construye un sidecar
semantico determinista:

- una proposicion por unidad textual;
- cita, contexto anterior/posterior y offsets de procedencia;
- `support_hash`;
- estado `current | legacy | draft | deprecated | unspecified`;
- modalidad `required | prohibited | recommended | permitted | asserted`;
- roles genericos, por ejemplo `cause`, `corrective_action`, `verification`,
  `evidence_boundary`, `constraint`, `dependency` y `version_authority`;
- relaciones de navegacion offline;
- relaciones aptas para razonamiento: `causes`, `precedes`, `supersedes` y
  `version_contrast`.

Las tablas SQLite son:

```text
propositions
propositions_fts
proposition_relations
```

Las relaciones `adjacent_context` se conservan para que el selector no pierda
contexto vecino. `related_by_entities` queda como navegacion offline. Ninguna de
las dos se expone al modelo como si fuera una inferencia causal.

### Compilacion En Tiempo De Consulta

El procedimiento comparable es:

```python
evidence = rag_retrieve(query, top_k)
contract = infer_reasoning_contract(query)  # no expected_claims, no LLM

candidates = propositions.where(chunk_id in evidence.chunk_ids)

selected = []
while len(selected) < fact_budget:
    candidate = argmax(
        required_role_gain
        + query_concept_gain
        + source_diversity_gain
        + authority_gain
        + version_status_gain
        + navigation_connectivity_gain
        - redundancy
        - presentation_noise
    )
    if marginal_gain(candidate) <= 0:
        break
    selected.append(candidate)

packet = {
    "objective": query,
    "required_evidence_roles": contract.roles,
    "facts": selected,
    "typed_relations": reasoning_edges(selected),
    "missing_support": uncovered_roles_or_concepts,
}

assert packet.facts use only chunks already retrieved by RAG
assert every fact has evidence_id, source_id, quote and support_hash
assert expected_claims not in packet

projection = exact_upstream_TaskProjectionBundle(packet)
answer = gemma(packet, answer_from_facts_not_template=True)
answer = resolve_short_aliases_to_upstream_evidence_ids(answer)
evaluate_primary_answer(answer)
```

El modelo recibe aliases cortos (`E1`, `E2`) para reducir carga superficial. La
resolucion a UUIDs de evidencia es determinista y no cambia la prosa.

### Lo Que No Implementa Todavia

Este sidecar no es aun un knowledge graph semantico general:

- `entities` contiene conceptos lexicales normalizados, no entidades canonicamente
  resueltas;
- causalidad y secuencia se detectan solo cuando existen marcadores explicitos;
- no hay NLI, coreferencia semantica ni embeddings en la autoridad canonica;
- no hay busqueda de caminos multi-hop general;
- no hay calibracion probabilistica de suficiencia.

## Corpus Y Preguntas Del Piloto

`examples/semantic_ceiling_corpus/` contiene ocho documentos pequenos pero
heterogeneos:

- politica vigente;
- nota legacy;
- incidente de migracion;
- ADR de rollback;
- runbook;
- requisitos de auditoria;
- excepcion draft;
- distractor de presentacion.

`examples/qa_semantic_ceiling_pilot.json` contiene ocho consultas organicas. No
son una plantilla repetida. Exigen secuencia segura, conflicto current/legacy,
auditoria, diagnostico causal, decision con restricciones, abstencion, prioridad
y rechazo de un draft.

## Resultados Reales

### Matriz De Corridas

| experimento | modo | calidad | contenido | soporte esperado | soporte claims | sin soporte | prompt | salida | total | ms | calidad/1k total |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Thinking auto, top-k 8, kernel previo | RAG | 0.698 | 0.670 | 0.392 | 0.750 | 0.250 | 804.5 | 191.9 | 996.4 | 7469 | 0.717 |
| Thinking auto, top-k 8, kernel previo | compiled | 0.817 | 0.856 | 0.808 | 0.744 | 0.256 | 863.4 | 877.4 | 1740.8 | 19266 | 0.475 |
| Thinking off, top-k 8, kernel previo | RAG | 0.786 | 0.779 | 0.713 | 0.799 | 0.201 | 795.5 | 308.8 | 1104.3 | 10415 | 0.734 |
| Thinking off, top-k 8, kernel previo | compiled | 0.858 | 0.849 | 0.779 | 0.875 | 0.125 | 872.3 | 135.9 | 1008.1 | 5593 | 0.860 |
| **Thinking off, top-k 8, kernel final** | **RAG** | **0.793** | **0.771** | **0.733** | **0.835** | **0.165** | **795.5** | **330.6** | **1126.1** | **8525** | **0.738** |
| **Thinking off, top-k 8, kernel final** | **compiled** | **0.851** | **0.848** | **0.775** | **0.858** | **0.142** | **721.8** | **126.6** | **848.4** | **5422** | **1.007** |
| **Thinking off, top-k 5, kernel final** | **RAG** | **0.728** | **0.693** | **0.421** | **0.795** | **0.205** | **528.9** | **163.4** | **692.3** | **6045** | **1.058** |
| **Thinking off, top-k 5, kernel final** | **compiled** | **0.797** | **0.778** | **0.608** | **0.831** | **0.169** | **677.1** | **107.6** | **784.8** | **5184** | **1.042** |

Reportes fuente:

- `reports-stage12-semantic-e2b-v5`;
- `reports-stage12-semantic-e2b-think-off-v1`;
- `reports-stage12-semantic-e2b-think-off-v5`;
- `reports-stage12-semantic-e2b-think-off-topk5-v3`.

### Bootstrap Pareado, Kernel Final Top-k 8

10.000 iteraciones, IC95, ocho pares:

| metrica | delta compiled - RAG | IC95 | wins/ties/losses |
| --- | ---: | --- | --- |
| calidad | +0.0581 | [+0.0059, +0.1115] | 5/0/3 |
| contenido | +0.0766 | [+0.0115, +0.1381] | 6/0/2 |
| soporte esperado | +0.0417 | [-0.0958, +0.1833] | 4/1/3 |
| soporte de afirmaciones | +0.0236 | [-0.0750, +0.1313] | 3/3/2 |
| tasa sin soporte | -0.0236 | [-0.1279, +0.0750] | 2/3/3 |
| tokens de prompt | -73.8 | [-114.8, -33.0] | 7/0/1 menos tokens |
| tokens de salida | -204.0 | [-375.0, -60.5] | 7/0/1 menos tokens |
| tokens totales | -277.8 | [-465.9, -127.4] | 8/0/0 menos tokens |
| latencia ms | -3103 | [-5782, -835] | 7/0/1 mas rapido |
| calidad/1k tokens | +0.2698 | [+0.1477, +0.3950] | 8/0/0 |

La muestra es pequena. El IC positivo no convierte ocho preguntas en evidencia
de generalizacion, pero descarta que el promedio dependa de una sola fila.

### Filas Donde RAG Aun Gana, Top-k 8

| id | tipo | delta calidad | diagnostico |
| --- | --- | ---: | --- |
| `sem-pilot-02` | current vs legacy | -0.0400 | ambos lados llegaron al paquete, pero tambien se seleccionaron acciones laterales de migracion y release; falta penalizar evidencia correcta pero no necesaria para la decision |
| `sem-pilot-04` | diagnostico causal | -0.0283 | `compiled` mejora contenido (+0.0641) y cobertura esperada (+0.1667), pero agrega dos hechos laterales; la perdida compuesta no es una perdida de contenido y debe auditarse humanamente |
| `sem-pilot-06` | suficiencia / abstencion | -0.0167 | identifica correctamente que no existe prueba cross-region, pero repite dos veces la misma validacion faltante; falta compactar unidades semanticamente equivalentes |

La perdida anterior de `sem-pilot-01` desaparecio al reservar la cadena explicita
`precedes` del procedimiento. Las tres perdidas restantes apuntan a un limite mas
preciso: el packer necesita optimizar utilidad para la pregunta y equivalencia
semantica, no solo relevancia y cobertura. No se justifica reabrir un grafo
general; se justifica penalizar evidencia lateral y fusionar unidades redundantes.

### Bootstrap Pareado, Kernel Final Top-k 5

| metrica | delta compiled - RAG | IC95 | wins/ties/losses |
| --- | ---: | --- | --- |
| calidad | +0.0683 | [-0.0483, +0.1936] | 5/0/3 |
| contenido | +0.0854 | [+0.0277, +0.1369] | 6/1/1 |
| soporte esperado | +0.1875 | [+0.0542, +0.3083] | 6/1/1 |
| soporte de afirmaciones | +0.0366 | [-0.2080, +0.3616] | 3/2/3 |
| tasa sin soporte | -0.0366 | [-0.3500, +0.2134] | 3/2/3 |
| tokens totales | +92.5 | [+2.4, +193.6] | 3/0/5 menos tokens |
| latencia ms | -861 | [-1665, -98] | 6/0/2 mas rapido |
| calidad/1k tokens | -0.0154 | [-0.2192, +0.2251] | 3/0/5 |

La frontera observada es util para producto:

- con contexto RAG mayor, la compilacion puede mejorar calidad y reducir el
  volumen total generado;
- con RAG ya corto, la compilacion mejora contenido/cobertura, pero su estructura
  agrega tokens;
- el router debe optimizar una utilidad explicita, no activar `compiled` por toda
  pregunta compleja.

## Hallazgo Sobre Thinking

`thinking=auto` fue perjudicial para la eficiencia de `compiled` en este piloto:
el modelo gasto 877 tokens de salida promedio y 19.3 segundos. Con
`thinking=off`, produjo una respuesta mas corta, mejor soportada y mas rapida.

La corrida `auto` no es una ablacion perfectamente simetrica: Ollama reporto
`420.75` tokens de thinking promedio para `compiled` y `0` para RAG, aunque la
opcion se solicito en ambos. RAG usa salida JSON y compiled usa texto estructurado,
por lo que el proveedor no ejecuto el mismo regimen. En consecuencia, la tabla
`thinking=off` es la comparacion primaria para aislar la representacion; la fila
`auto` solo documenta el riesgo operativo de activar Thinking indiscriminadamente.

Esto no prueba que Thinking sea siempre negativo. Si respalda la hipotesis de
offload (descarga cognitiva): cuando el paquete ya explicita hechos, roles,
versiones y relaciones, pedir al modelo que vuelva a reconstruirlos puede inducir
razonamiento redundante.

La politica recomendada es:

```text
packet suficiente + relaciones/roles cubiertos -> thinking off
packet parcial pero tarea compleja              -> RAG o thinking on diagnostico
packet insuficiente                             -> RAG / abstencion, no compiled forzado
```

Debe validarse en una muestra mayor antes de convertirla en default adaptativo.

## Auditoria De La Metrica De Soporte

La auditoria encontro filas donde `claim_support_rate` indicaba baja cobertura
aunque todas las viñetas tenian citas validas y `unsupported_claims` estaba vacio.
No era necesariamente una contradiccion de datos:

- `unsupported_claims` era lo declarado por el modelo;
- `unsupported_claim_rate` era un diagnostico lexical independiente.

El proyecto ahora persiste `deterministic_support_audit`, con cada claim, su
decision lexical y una advertencia explicita de que no equivale a entailment
semantico. La UI muestra este diagnostico junto al paquete de razonamiento.

Tambien se corrigio la taxonomia de fallos para que `extracted` y `selected`
incluyan las proposiciones y el decision log del nuevo packet. La corrida final
`reports-stage12-semantic-e2b-think-off-v5` ya contiene esa correccion. Los
reportes anteriores conservan scores agregados validos, pero su campo diagnostico
`reason` puede atribuir erroneamente una proposicion a
`extracted_not_selected`.

La metrica automatica sigue siendo util para regresion, pero la publicacion exige
revision humana ciega.

## Relacion Con Investigacion Externa

La direccion implementada no es arbitraria:

- Dense X Retrieval muestra que la proposicion atomica puede ser una unidad de
  recuperacion mas efectiva que el pasaje bajo un presupuesto de computo:
  https://arxiv.org/abs/2312.06648
- PropRAG argumenta que triples demasiado reducidos pierden contexto y usa
  proposiciones ricas con busqueda online de caminos sin LLM:
  https://aclanthology.org/2025.emnlp-main.317/
- BRIEF comprime evidencia multi-hop en representaciones densas para reducir
  distraccion y coste de inferencia:
  https://aclanthology.org/2025.findings-naacl.301/
- RAGChecker separa diagnosticos de retrieval y generacion, en lugar de ocultar
  fallos tras una sola metrica agregada:
  https://arxiv.org/abs/2408.08067

GSP se diferencia por exigir contratos upstream exactos, procedencia, autoridad,
modalidad, contradicciones, suficiencia y trazabilidad determinista.

## Arquitectura Candidata Para El Techo Real

El siguiente nivel no debe ser mas slots manuales. Debe ser un **Evidence Program
Compiler** (compilador de programa de evidencia) hibrido con canon determinista:

1. atomizacion offline en hechos, eventos y condiciones;
2. entidades/eventos canonicos y coreferencia como candidatos;
3. relaciones tipadas `causes`, `requires`, `precedes`, `supersedes`,
   `contradicts`, `supports`;
4. arbitraje determinista por procedencia, autoridad, vigencia y soporte textual;
5. consulta compilada a obligaciones y cardinalidades genericas;
6. seleccion como weighted set cover conectado, con presupuesto;
7. salida como hechos + proof sketch (bosquejo de prueba), nunca respuesta gold;
8. gate de suficiencia y utilidad frente al RAG recuperado;
9. politica adaptativa de Thinking;
10. verificacion de citas y cumplimiento por etapa.

Un modelo o embedding opcional puede proponer coreferencias y relaciones offline.
No puede canonizarlas por si solo: cada relacion aceptada debe conservar evidencia,
score, regla de arbitraje y posibilidad de rechazo.

## Criterios Finitos De Continuacion

La ampliacion y el primer held-out ya estan completos. Quedan cinco gates del
proyecto, en este orden:

1. repetir el kernel congelado con tres corridas Gemma 4 E2B y una comparacion
   secundaria E4B;
2. validar un router real pre-generacion entre RAG y semantic compiled;
3. comprobar fundamentacion agentica en un simulador determinista de tres
   entornos;
4. completar evaluacion humana ciega y segunda revision independiente de gold;
5. congelar commit, prompts, datos, CI y reportes de publicacion.

Gate para afirmar ventaja particular:

- IC95 inferior de `quality_content(compiled - rag) > 0`;
- soporte esperado no inferior en estimacion puntual y reportado con su IC;
- unsupported no superior, o declarado como limitacion si el IC es inconcluso;
- trazabilidad completa;
- preferencia humana por compiled en el subconjunto semantico;
- declarar por separado el coste cuando RAG ya es corto.

Si falla, el resultado sigue siendo util: el router conserva RAG. Si pasa, GSP
tendra un caso de uso preciso y defendible: **offload semantico para decisiones
multi-evidencia con restricciones, vigencia y evidencia negativa en modelos
pequenos**.

## Extension Posterior: Fundamentacion Agentica

Despues de validar el kernel y el router en held-out, el siguiente dominio
aprobado sera comprobar si el mismo programa de evidencia mejora acciones, no
solo respuestas. La comparacion sera Agent + RAG frente a Agent + GSP sobre
snapshots de desarrollo, produccion audiovisual y obtencion trazable de datos
legales.

El modelo elegira herramientas, argumentos, secuencias, abstencion o escalamiento.
Un simulador determinista evaluara precondiciones, permisos y estado final sin
ejecutar acciones externas. Esta extension no reabre graph-compiled ni implementa
un runtime agente completo.

Plan: docs/AGENTIC_ENVIRONMENT_GROUNDING_PLAN.md.
