> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# Robustness Pending Audit

Fecha: 2026-06-17.

## Actualización Vigente 2026-06-18: Dictamen Sonnet + Stage 12

Esta sección reemplaza la prioridad operativa anterior. Las secciones históricas
de este documento se conservan como trazabilidad, pero el orden de trabajo
vigente es el siguiente.

### Dictamen Honesto

La retroalimentación de Sonnet es técnicamente correcta en lo esencial:

- `compiled` no debe evaluarse solo con una métrica donde `claim_support`
  (soporte de afirmaciones) y `unsupported` (afirmaciones sin respaldo) pesan
  mucho, porque esas variables favorecen a `compiled` por construcción.
- En corpora externos, el problema dominante sigue siendo cobertura informativa:
  muchos candidatos extraídos no llegan al paquete final.
- `answer_blueprint` (esqueleto/frases guía de respuesta) puede estar inflando
  métricas de soporte si el modelo copia citas preinsertadas.
- Antes de una matriz completa de modelos, hay que probar métricas de contenido,
  ablación de blueprint y packing budget externo.
- `graph-compiled` sigue pausado correctamente.

La tesis pública debe quedar acotada:

```text
GSP no reemplaza RAG universalmente.
GSP ruteado decide cuándo usar RAG y cuándo compilar.
compiled es fuerte en dominios conocidos, tareas multiunidad, ruido,
restricciones, evidencia controlada y trazabilidad.
```

### Pendientes Reales Actualizados

| Prioridad | Pendiente | Motivo | Estado |
| --- | --- | --- | --- |
| P0 | Calcular `quality_content` | La métrica actual puede favorecer estructura/citación de `compiled`; falta una métrica de contenido sin `claim_support` ni `unsupported` | Hecho |
| P0 | Ablación `compiled_no_blueprint` con Gemma 4 E2B | Sin esto no sabemos si el blueprint ayuda a razonar o solo alinea el evaluador | Hecho en Technical/Policy/Noisy |
| P0 | Probar packing budget externo 8-10 cards | El selector usa pocos candidatos en externos; es la prueba barata antes de rediseñar selector | Hecho |
| P1 | Recalcular reportes externos con `quality_content` | Necesario para saber si Noisy/Technical siguen siendo fuertes por contenido, no solo por soporte/citas | Hecho |
| P1 | Auditar selector/packer con budget ampliado | Si expected_support sube, el cuello era budget/cobertura; si no, el problema está en slots/inferencia | Hecho: budget ayuda Noisy, no Technical/Policy |
| P1 | Probar variante de retrieval con `length_bonus` | La crítica es plausible, pero no está demostrada porque auditorías previas tenían `not_retrieved=0`; debe tratarse como diagnóstico, no como certeza | Hecho |
| P1 | Detección determinística de `version_conflict` por entidad/version markers | Policy/version_contradiction sigue siendo débil; la contradicción actual es superficial | Pendiente |
| P2 | Prompt fallback simplificado para modelos no Gemma | Qwen falló por formato; antes de cross-model completo hay que probar fallback de citas inline | Pendiente |
| P2 | Slot schemas YAML por dominio | Reduce dependencia de reglas Python hardcodeadas; no debe hacerse antes de probar budget/ablación | Pendiente medio plazo |
| P2 | Evaluación humana ciega | Necesaria para distinguir calidad real vs alineación con métrica | Pendiente externo |
| P2 | Segunda revisión de `expected_claims` | Necesaria para controlar granularidad excesiva y sesgo de gold post-hoc | Pendiente externo |
| Diferido | Full 5/6-model benchmark | No conviene antes de blueprint ablation, quality_content y prompt fallback | Diferido |
| Diferido | Reabrir graph-compiled | No ataca el cuello actual selector/packer | Diferido |

### Resultados P0/P1 Ejecutados

Reportes:

- `reports-stage12-content-budget-e2b-v1/REPORT_QUALITY_CONTENT_BLUEPRINT_BUDGET.md`;
- `reports-stage12-content-budget-e2b-v1/REPORT_RETRIEVAL_LENGTH_BONUS_DIAGNOSTIC.md`.

Conclusiones:

- Noisy es el unico corpus externo donde `compiled` mejora tambien en
  `quality_content` con budget 10: `0.684088` vs RAG `0.662546`.
- Technical queda casi empatado en `quality_score`, pero pierde fuerte en
  `quality_content`: `0.586611` vs RAG `0.669002`.
- Policy tambien pierde en contenido: `0.633933` vs RAG `0.676191`.
- `answer_blueprint` ayuda, pero en Technical su mejora es principalmente
  soporte/citas: quality drop `0.031248`, content drop solo `0.001867`, y
  claim-support drop `0.085814`.
- Budget 8/10 no llena Technical/Policy: avg cards `3.70` y `3.50`;
  por tanto el cuello no es solo limite numerico, sino slots/score/inferencia.
- `length_bonus` no corrige Technical/Policy para compiled; mejora o sostiene
  RAG y confirma que retrieval puro no es el cuello dominante de compiled.

Nuevo dictamen:

```text
compiled es defendible como capa selectiva y fuerte en Noisy.
Technical/Policy requieren router hacia RAG o una futura inferencia de slots por dominio.
La proxima mejora real no es mas benchmark, sino version_conflict deterministico,
prompt fallback no-Gemma y, si se busca generalizacion, YAML slots por dominio.
```

### Orden Profesional Recomendado

1. Implementar `quality_content` como métrica diagnóstica:
   - excluir `claim_support`;
   - excluir `(1 - unsupported)`;
   - normalizar con los componentes restantes;
   - reportar junto a `quality_score`, no reemplazarla todavía.
2. Ejecutar `compiled_no_blueprint` en:
   - `examples/qa_development.json`;
   - `examples/qa_robust_noisy_natural.json`;
   - `examples/qa_robust_technical_natural.json`;
   - `examples/qa_robust_policy_natural.json`.
3. Probar packing budget externo:
   - baseline actual;
   - budget 8;
   - budget 10;
   - comparar `expected_support`, `quality_content`, tokens y unsupported.
4. Solo si budget mejora:
   - formalizar selector marginal real por cobertura;
   - si no mejora, aceptar límite de slots/inferencia determinística.
5. Probar retrieval `length_bonus` como experimento aislado:
   - no mezclarlo con selector;
   - medir cambios en taxonomía de fallos.
6. Añadir version conflict determinístico por entidad y markers:
   - `current`, `legacy`, `deprecated`, `supersedes`, `v1`, `v2`,
     `as of`, `effective`.
7. Implementar fallback prompt para modelos externos:
   - si el primer intento no produce JSON/citas válidas;
   - reintentar con lista numerada de `answer_units` y citas `[evidence_id]`.
8. Recién después correr subset multi-modelo:
   - Gemma 4 E2B/E4B;
   - Qwen o Llama;
   - solo Development + Noisy.

### Criterio De Parada

Si después de `quality_content`, ablación de blueprint y budget 8-10:

- `compiled` no supera o empata a RAG en contenido externo;
- `expected_support` no sube materialmente;
- el aumento de budget sube ruido o unsupported;

entonces el límite debe declararse estructural:

```text
compiled es una capa de estructura, seguridad y eficiencia para tareas complejas
en dominios conocidos; no es un reemplazo universal de RAG en dominios abiertos.
```

## Estado Del Plan

El plan de robustez no esta cerrado, pero el estado cambio materialmente con
la iteracion v13:

- el corpus GSP development/planning sigue fuerte con Gemma 4 E2B/E4B;
- la portabilidad externa con Gemma 4 E2B ahora pasa en 3/3 corpus externos bajo
  comparacion pairwise `rag` vs `compiled`;
- la robustez en espanol ya tiene una corrida real con Gemma 4 E2B, no solo mock;
- faltan revision humana ciega con evaluadores reales, segunda revision de
  `expected_claims`, UI final y validacion opcional E4B en corpus externos.

## Pendientes Reales

| Pendiente | Estado | Evidencia | Prioridad |
| --- | --- | --- | --- |
| Human blind evaluation | Pendiente externo | Existen paquetes A/B, faltan revisores humanos | Alta |
| Cross-model generalization | Parcial | Llama 3.2 completo positivo; Qwen lento y malo; Phi no fiable | Media |
| External corpus robustness | Pasa para Gemma 4 E2B | v13 pasa Technical, Policy y Noisy bajo criterios del plan | Cerrado para E2B; opcional E4B |
| Spanish robustness | Pasa como primera corrida real E2B | `reports-robustness-es-e2b-v13`, 20 preguntas, `rag` vs `compiled` | Media: ampliar a 60/66 y/o E4B |
| Graph-compiled | Pausado | Fuera de narrativa principal por decision tecnica | Baja por ahora |
| Expected-claim second review | Pendiente externo | Faltan 10-15 filas revisadas por segunda persona | Media |
| UI robustness panel final | Parcial | Hay reportes; falta curar narrativa visual final con limites actuales | Media |

## Estado Vigente v13

### Corpus Externos Gemma 4 E2B

| Corpus | RAG quality | compiled quality | Delta | claim support | unsupported | compiled wins | RAG wins | Criterio |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Technical | 0.730020 | 0.887744 | 0.157724 | 0.954798 | 0.045202 | 17 | 3 | pass |
| Policy | 0.693839 | 0.812107 | 0.118268 | 0.994444 | 0.005556 | 16 | 4 | pass |
| Noisy | 0.578333 | 0.789867 | 0.211534 | 0.980000 | 0.020000 | 17 | 3 | pass |

Interpretacion:

- v13 revierte el diagnostico anterior de "no portabilidad externa" para
  Gemma 4 E2B en tareas development/planning.
- La afirmacion publica sigue acotada: no aplica a factual QA breve, no aplica
  a `graph-compiled`, y no prueba aun todos los modelos locales.
- La mejora aceptada es de selector/packer y no de grafo.

### Espanol Gemma 4 E2B

Reporte: `reports-robustness-es-e2b-v13`.

| Modo | quality | expected support | claim support | unsupported | q/1k |
| --- | ---: | ---: | ---: | ---: | ---: |
| RAG | 0.564223 | 0.082381 | 0.617892 | 0.382108 | 4.802813 |
| compiled | 0.732738 | 0.102619 | 0.975000 | 0.025000 | 34.789347 |

Resultado par-a-par: `compiled` gana 15/20, RAG gana 3/20 y hay 2 empates.

Interpretacion:

- La ruta espanola ya no es solo mock: hay una corrida real con Gemma 4 E2B.
- El soporte esperado sigue bajo en ambos modos; para publicacion debe
  presentarse como metrica post-hoc estricta, no como unica medida de calidad.
- Las filas donde gana RAG son `dev-es-q01`, `dev-es-q11` y `dev-es-q14`; deben
  auditarse si se quiere cerrar espanol al mismo nivel que ingles.

## Historial De Auditoria Externa v5-v12

La auditoria de fallos externos v5 mostro:

| Corpus | not_retrieved | retrieved_not_extracted | extracted_not_selected | unsupported_answered |
| --- | ---: | ---: | ---: | ---: |
| technical | 0 | 85 | 44 | 7 |
| policy | 0 | 17 | 75 | 5 |
| noisy | 0 | 15 | 92 | 7 |

Interpretacion:

- No domina retrieval: `not_retrieved = 0`.
- Technical pierde sobre todo por `retrieved_not_extracted`.
- Policy/noisy pierden sobre todo por `extracted_not_selected`.
- Por lo tanto, el mejor siguiente trabajo no es mas modelos ni mas top-k.
- El mejor siguiente trabajo es precision de compiler/projection:
  - slots externos correctos;
  - evitar que el prompt confunda `slot-*` con citas;
  - seleccion slot-aware sin meter ruido;
  - mejorar extraccion precisa, no extraccion amplia.

## Cambios Probados

### Aceptado: v7

Cambios:

- Las preguntas de corpus externos usan slots genericos externos antes de reglas GSP internas.
- El prompt compiled deja de exponer `slot-001` / `unit-001`.
- El prompt compiled declara que solo `evidence_id` de `CITATION_BINDINGS` puede ir entre corchetes.

Resultado v7:

| Corpus | RAG quality | compiled quality | Delta | unsupported | claim support | compiled wins | RAG wins |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| technical | 0.788052 | 0.676179 | -0.111873 | 0.040000 | 0.960000 | 2 | 16 |
| policy | 0.711827 | 0.707710 | -0.004117 | 0.025000 | 0.975000 | 7 | 13 |
| noisy | 0.613214 | 0.675071 | 0.061857 | 0.091667 | 0.908333 | 11 | 9 |

Conclusion: v7 es una mejora real. No pasa todavia el criterio externo completo,
pero reduce mucho unsupported y acerca policy/noisy a una tesis portable.

### Rechazado: extractor amplio v6

Cambio:

- Se agregaron verbos declarativos amplios como `added`, `allowed`, `runs`,
  `mentions`, `conflicts`, etc.

Resultado:

- Degrado los tres corpus.
- Aumento ruido.
- Fue revertido.

Conclusion: extraer mas no es mejor. La extraccion debe ser precisa y consciente
del slot.

### Rechazado: fallback minimo diverso v8

Cambio:

- Forzar mas unidades distintas por slots externos.

Resultado:

| Corpus | Cambio calidad compiled vs v7 | Cambio unsupported vs v7 |
| --- | ---: | ---: |
| technical | -0.102459 | +0.116667 |
| policy | -0.010588 | -0.015000 |
| noisy | -0.052586 | +0.086591 |

Conclusion: mas unidades no mejora. El LLM pequeno pierde precision si el paquete
incluye claims adicionales de baja pertinencia. Fue revertido.

### Aceptado Con Cautela: extraccion documental precisa v9

Cambios:

- Se agregaron patrones documentales especificos, no verbos amplios:
  - `Version X added ...`;
  - `The CI route runs ...`;
  - `Missing external models may be skipped ...`.
- Se agregaron tests unitarios para esos patrones.

Resultado v9:

| Corpus | RAG quality | compiled quality | Delta | unsupported | claim support | compiled wins | RAG wins |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| technical | 0.799867 | 0.671202 | -0.128665 | 0.045000 | 0.955000 | 3 | 16 |
| policy | 0.722193 | 0.736173 | 0.013980 | 0.000000 | 1.000000 | 8 | 12 |
| noisy | 0.613214 | 0.675071 | 0.061857 | 0.091667 | 0.908333 | 11 | 9 |

Conclusion:

- Policy mejora y pasa a delta positivo, pero no alcanza el umbral `>= 0.05`.
- Noisy mantiene delta positivo, pero queda apenas sobre el limite de unsupported
  (`0.091667` vs `0.08`).
- Technical mantiene buen soporte, pero sigue perdiendo en calidad.
- v9 no valida portabilidad externa todavia, pero es una mejora mas rigurosa que
  v6 porque aumenta cobertura sin abrir verbos amplios.

## Siguiente Trabajo Recomendado

1. Ejecutar o coordinar la evaluacion humana ciega:
   - usar `reports-human-eval-e2b-v4` y/o `reports-human-eval-e4b-v4`;
   - pedir dos revisores tecnicos;
   - registrar preferencias y desacuerdos, no solo porcentaje.
2. Hacer segunda revision de `expected_claims`:
   - 10-15 filas;
   - documentar si hay granularidad excesiva, sinonimia o claims faltantes;
   - mantener `expected_claims` fuera del runtime comparable.
3. Cerrar UI/narrativa final:
   - mostrar v13 externo y espanol E2B;
   - separar claramente factual QA, development/planning y anexos;
   - marcar `graph-compiled` como pausado.
4. Decidir si conviene E4B externo:
   - no es obligatorio para la tesis E2B;
   - si se ejecuta, debe usar los mismos tres corpus externos y el mismo criterio.
5. Ampliar espanol si se quiere una tesis bilingue fuerte:
   - pasar de 20 preguntas a 60/66;
   - auditar `dev-es-q01`, `dev-es-q11` y `dev-es-q14`;
   - opcionalmente repetir con Gemma 4 E4B.

## Technical Follow-up v10-v12

### Aceptado: v10 ADR + seleccion unica

Cambios:

- Extraccion determinista de `ADR-### keeps/treats/requires ...`.
- El planner deja de contar un mismo frame como cobertura de multiples slots si
  no produce unidades de respuesta distintas.

Resultado Technical v10:

| Corpus | RAG quality | compiled quality | Delta | unsupported | claim support | expected support | compiled wins | RAG wins |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| technical | 0.788052 | 0.672622 | -0.115429 | 0.042500 | 0.957500 | 0.278571 | 4 | 16 |

Conclusion:

- Mejora `expected_support` frente a v9 (`0.278571` vs `0.107143`).
- Mantiene buen soporte y unsupported bajo.
- No resuelve Technical: `compiled` sigue perdiendo en calidad.
- La auditoria pasa a mostrar `extracted_not_selected` como causa dominante,
  por lo que el siguiente trabajo real es selector/packer.

### Rechazado: v11/v12 scoring tecnico

Cambios probados:

- Bonos de scoring para `implementation sequence`, `required gates`,
  `reports reportability`, `mode comparison`, `metrics`, `current policy` y
  `legacy or contradiction`.
- Variante v11 con bonos aplicados sobre `claim_text` y cobertura estricta de
  citas.
- Variante v12 con scoring tecnico aislado.

Resultados:

| Variante | compiled quality | Delta | unsupported | expected support | compiled wins | RAG wins |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| v10 | 0.672622 | -0.115429 | 0.042500 | 0.278571 | 4 | 16 |
| v11 | 0.662116 | -0.137751 | 0.000000 | 0.200000 | 3 | 17 |
| v12 | 0.669161 | -0.130706 | 0.032500 | 0.257143 | 3 | 17 |

Conclusion:

- v11/v12 fueron revertidos.
- No conviene seguir agregando heuristicas de scoring puntuales.
- El pendiente real es un selector/packer que optimice cobertura de slots,
  diversidad de fuentes y suficiencia sin aumentar ruido.

## Cierre Vigente Stage 13 - 2026-06-30

Esta seccion reemplaza el estado anterior de pendientes P1/P2.

Reportes vigentes:

- `reports-stage13-native-version-conflict-e2b-v3`;
- `reports-stage13-qwen3-fallback-smoke-v4`.

Estado actualizado:

- `version_conflict` deterministico por entidad y markers current/legacy ya
  esta implementado y verificado. En el subset nativo de versionado,
  `compiled` supera a RAG en `quality` (`0.755555` vs `0.601190`),
  `quality_content` (`0.623932` vs `0.565935`), expected support
  (`0.166667` vs `0.071429`) y unsupported (`0.0` vs `0.333333`).
- El fallback no-Gemma fue redisenado y probado con `qwen3:4b`. Mejora una
  fila, pero el agregado sigue perdiendo contra RAG: `compiled` `0.391407`
  vs RAG `0.478571`, con unsupported `0.625`.
- Por tanto, `qwen3:4b` no debe usarse como evidencia de portabilidad y no se
  debe ejecutar matriz completa no-Gemma hasta que un smoke estratificado logre
  al menos empate o margen positivo.
- La tesis fuerte vigente es selectiva: `compiled` aporta valor claro en
  evidencia versionada/ruidosa con conflictos current/legacy y necesidad de
  citas, no como reemplazo universal de RAG.
- `graph-compiled` sigue pausado correctamente.

Pendientes reales restantes para cierre portfolio:

1. Evaluacion humana ciega externa.
2. Segunda revision externa de `expected_claims`.
3. UI opcional para destacar `version_conflict_cluster_count` si la pestana
   actual de version no basta para la demo.
