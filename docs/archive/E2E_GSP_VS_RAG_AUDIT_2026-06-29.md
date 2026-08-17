> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# E2E Audit: GSP Compiled Vs RAG

Fecha: 2026-06-29

## Pregunta De Auditoria

Objetivo: responder si existe una ventaja clara de usar GSP sobre usar RAG
solamente. No se exige que GSP supere a RAG en todo; se exige encontrar un caso
particular defendible, con limites claros.

Dictamen corto:

> Si. La ventaja clara actual de GSP esta en corpus ruidosos, obsoletos o con
> distractores, cuando la respuesta debe mantener citas, reducir afirmaciones
> sin soporte y cubrir unidades de respuesta. No esta demostrada como ventaja
> universal sobre RAG.

## Estado E2E Del Pipeline

Pipeline actual auditada:

```text
raw documents
  -> ingestion / SQLite FTS
  -> retrieval
  -> EvidenceBundle
  -> deterministic extraction
  -> CandidateBundle
  -> canonical CompilationBundle
  -> validation + contradiction scan
  -> TaskProjectionBundle
  -> prompt compiled / RAG / raw
  -> Gemma 4 E2B/E4B or mock
  -> verifier / metrics / UI / reports
```

La implementacion ya no es un esqueleto: hay ingestion, retrieval, bundles,
selector/packer, projection, prompt, modelo, evaluacion, UI y reportes. La
pregunta critica ahora no es existencia del pipeline, sino si el paquete
compilado conserva suficiente contenido para superar a RAG en casos reales.

## Evidencia Cuantitativa Principal

Fuente principal:

- `reports-stage12-content-budget-e2b-v1/REPORT_QUALITY_CONTENT_BLUEPRINT_BUDGET.md`
- `reports-stage12-content-budget-e2b-v1/REPORT_RETRIEVAL_LENGTH_BONUS_DIAGNOSTIC.md`
- `reports-stage12-external-summary-e2b-v1/REPORT_STAGE12_EXTERNAL_CEILING_SUMMARY.md`
- `docs/RAG_TO_COMPILED_PIPELINE_ALGORITHM_AND_METRICS.md`
- `docs/ROBUSTNESS_PENDING_AUDIT.md`

### Caso Donde GSP Tiene Ventaja Clara: Noisy Natural

Budget 10, Gemma 4 E2B:

| metrica | RAG | compiled | lectura |
| --- | ---: | ---: | --- |
| quality_score | 0.739821 | 0.776254 | compiled gana |
| quality_content | 0.662546 | 0.684088 | compiled gana tambien en contenido |
| expected_support | 0.264286 | 0.485714 | compiled cubre mas claims esperados |
| claim_support | 0.883333 | 0.947421 | compiled cita/soporta mejor |
| unsupported | 0.116667 | 0.052579 | compiled reduce afirmaciones sin soporte |
| avg selected cards | N/A | 6.05 | el selector aprovecha mas cards utiles |

Conclusion: este es el caso defendible. En corpus con ruido, documentos
obsoletos, contradicciones o distractores, GSP filtra y empaqueta mejor que RAG
plano. La ventaja no depende solo de `claim_support`; tambien aparece en
`quality_content`, que excluye parte del sesgo estructural de soporte/citas.

### Casos Donde GSP No Gana En Contenido

Budget 10, Gemma 4 E2B:

| corpus | RAG quality_content | compiled quality_content | dictamen |
| --- | ---: | ---: | --- |
| Technical | 0.669002 | 0.586611 | RAG gana contenido |
| Policy | 0.676191 | 0.633933 | RAG gana contenido |
| Noisy | 0.662546 | 0.684088 | compiled gana contenido |

Conclusion: Technical y Policy no justifican declarar superioridad de compiled.
El sistema debe rutear esos casos a RAG cuando el contexto es claro y poco
ruidoso.

## Auditoria Por Capa

### 1. Retrieval

Estado: suficiente para el caso GSP/Noisy, no parece ser el cuello principal en
Technical/Policy.

Evidencia:

- `length_bonus` no corrige Technical/Policy para compiled.
- En Technical, RAG mejora o conserva expected support, pero compiled queda en
  expected support 0.192857.
- En Policy, RAG conserva mejor contenido aunque compiled tenga buen soporte.

Lectura: hay evidencia recuperada, pero compiled no siempre la convierte en
paquete de contenido. El problema principal no es "la BD no encuentra nada";
es selection/projection.

### 2. Extraction

Estado: suficiente en Technical/Policy para muchos casos, parcial en Noisy.

Noisy tiene fallos de `retrieved_not_extracted` en auditorias anteriores, pero
el resultado global sigue favoreciendo a compiled. Esto indica que hay margen de
mejora, no ruptura del enfoque.

### 3. Compilation / Contradiction Scan

Estado: valido para contradicciones directas, debil para versionado.

El codigo actual detecta contradiccion cuando dos claims tienen la misma clave
normalizada y polaridad opuesta:

- `src/gspgemma/compiler/pipeline.py:382`

Esto detecta negaciones directas, pero no cubre bien:

- current vs legacy;
- supersedes/deprecated;
- version 1 exige X vs version 2 retira X;
- conflicto temporal con misma entidad pero distinta superficie textual.

Por eso `version_conflict` deterministico es un siguiente paso tecnico correcto.
Ataca directamente el carril donde GSP debe aportar mas que RAG: no solo traer
texto, sino separar lo vigente, obsoleto y conflictivo.

### 4. Projection / Selector-Packer

Estado: cuello principal para generalizacion externa.

El budget ampliado ayuda en Noisy, pero no llena Technical/Policy:

| corpus | avg selected cards |
| --- | ---: |
| Noisy | 6.05 |
| Technical | 3.70 |
| Policy | 3.50 |

Lectura: no basta con aumentar limite. En Technical/Policy el selector no
encuentra suficiente ganancia por slots/obligaciones. Esto apunta a dependencia
de dominio y a slots hardcodeados, no solo a falta de tokens.

### 5. Prompt Compiled

Estado: funciona bien con Gemma 4; portabilidad no-Gemma no esta probada.

El prompt compiled incluye:

- `ANSWER_PLAN`
- `QUESTION_SLOTS`
- `REQUIRED_UNITS`
- `ANSWER_BLUEPRINT`
- `CLAIM_CARDS`
- `CITATION_BINDINGS`

Referencias:

- `src/gspgemma/evaluation/benchmark.py:964`
- `src/gspgemma/evaluation/benchmark.py:1354`

La ablation sin blueprint muestra que el blueprint ayuda, pero parte de la
ganancia es soporte/citation binding:

| corpus | quality drop sin blueprint | content drop sin blueprint | claim-support drop |
| --- | ---: | ---: | ---: |
| Noisy | 0.039259 | 0.030914 | 0.054760 |
| Technical | 0.031248 | 0.001867 | 0.085814 |
| Policy | 0.066363 | 0.041520 | 0.112500 |

Lectura: en Noisy el blueprint ayuda tambien al contenido. En Technical ayuda
mucho mas a citar que a mejorar contenido. Por eso la narrativa publica debe
mostrar `quality_content`, no solo `quality_score`.

### 6. Router

Estado: necesario y correcto.

El producto no debe forzar compiled siempre. Los resultados respaldan un router:

- Policy router v3 rutea 20/20 a RAG y evita una perdida de producto.
- Technical router v2 mejora frente a RAG baseline en quality_score y baja
  unsupported.
- Noisy debe preferir compiled cuando hay ruido/obsolescencia/distractores.

Conclusion: el producto defendible no es "compiled reemplaza RAG"; es "GSP
decide cuando compilar evidencia y cuando dejar RAG".

## Respuesta A La Recomendacion: Version Conflict O Prompt Fallback

### Opcion A: `version_conflict` Deterministico

Prioridad recomendada: P1, primero.

Motivo:

- fortalece el caso donde GSP ya muestra ventaja: Noisy/conflict/obsolete;
- ataca un limite real del compilador, no solo del prompt;
- mejora trazabilidad y validacion, que son la tesis central de GSP;
- puede implementarse sin LLM y sin gold leakage.

Implementacion esperada:

```text
for each pair of frames:
  if same canonical entity or overlapping entity alias:
    if one frame has legacy/deprecated/superseded markers
       and another has current/active/as-of-now markers:
         create contradiction_cluster:
           reason = version_marker_conflict_same_entity
           conflict_type = version_conflict
           evidence_ids = [left.evidence_id, right.evidence_id]
```

Metricas a mirar despues:

- contradiction_cluster_count en preguntas version_conflict;
- contradiction_surface_rate;
- expected_support en Noisy/version_conflict;
- quality_content;
- unsupported;
- filas donde RAG incluye material obsoleto y compiled lo separa.

### Opcion B: Prompt Fallback No-Gemma

Prioridad recomendada: P2, despues de version_conflict.

Motivo:

- resuelve portabilidad de prompt, no el valor central de GSP vs RAG;
- Qwen3 4B fallo por formato/citas, pero eso no invalida el caso Gemma 4;
- antes de una matriz cross-model amplia, si conviene tener fallback simple.

Fallback propuesto:

```text
if provider/model response has invalid format
   or missing inline citations
   or unsupported is very high:
     retry once with compact prompt:
       - numbered answer_units
       - selected claim cards
       - inline citation requirement [evidence_id]
       - no ANSWER_BLUEPRINT block
       - no JSON requirement
```

Metricas a mirar:

- parse_status;
- claim_support;
- unsupported;
- quality_content;
- latency/costo del retry;
- si fallback mejora Qwen/Phi/Llama sin degradar Gemma.

## Decision Profesional

Para demostrar ventaja clara de GSP sobre RAG, el siguiente paso correcto es:

1. Implementar `version_conflict` deterministico.
2. Re-ejecutar Noisy Natural y subset version_conflict con Gemma 4 E2B.
3. Mostrar en UI/reportes un caso donde RAG arrastra evidencia obsoleta o
   distractora y compiled separa current/legacy con citas.
4. Solo despues implementar prompt fallback no-Gemma y correr cross-model smoke.

Razon: el usuario no necesita probar que GSP gana en todo. Necesita un caso
particular fuerte. Ese caso hoy es Noisy/versioned/conflict evidence.

## Claim Publico Defendible

No decir:

> GSP supera a RAG.

Decir:

> En preguntas de desarrollo o decision con evidencia ruidosa, obsoleta o
> contradictoria, GSP compiled convierte chunks recuperados en unidades citadas
> y verificables. En el corpus Noisy Natural con Gemma 4 E2B, compiled supera a
> RAG en `quality_content`, soporte esperado y reduccion de unsupported. En
> contextos Technical/Policy claros, el router conserva RAG.

## Pendientes Reales Despues De Esta Auditoria

1. Implementar deteccion deterministica `version_conflict` por entidad y markers
   current/legacy/deprecated/superseded.
2. Re-ejecutar Noisy Natural y preguntas `version_conflict`.
3. Crear panel/report section que muestre current vs legacy evidence.
4. Implementar prompt fallback no-Gemma antes de full cross-model.
5. Mantener Technical/Policy bajo router a RAG salvo mejoras futuras de slots
   por dominio.
6. Mantener evaluacion humana ciega como validacion externa, no como bloqueo
   para implementar el siguiente fix.

## Conclusion Final

Existe ventaja clara de GSP sobre RAG, pero es selectiva:

- GSP gana cuando hay ruido, obsolescencia, distractores, necesidad de citas y
  control de unsupported.
- RAG sigue siendo mejor o suficiente cuando la pregunta es clara, factual,
  tecnica o policy-like con buena evidencia directa.
- Por eso el producto correcto es `router_auto`: RAG para lectura directa,
  compiled para evidencia complicada que necesita estructura y verificacion.
