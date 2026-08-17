> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# Kernel10 To GSP Transfer Notes

Fecha: 2026-06-18

## Dictamen

Kernel10 aporta patrones utiles para GSP, pero no debe convertirse todavia en implementacion nueva dentro de `gsp-gemma-compiler`. Su valor inmediato es funcionar como dominio externo de arquitectura analitica: evidencia obligatoria, consulta deterministica, arbitraje y benchmark por capa.

## Lo Que Ya Se Extrajo

Ya existe una primera transferencia en el proyecto:

- `compiled_query_envelope`;
- provider planning con estados `ready | partial | not_supported`;
- `compiled_result_rows`;
- `compiled_answer_plan`;
- missing slots;
- candidates available-but-not-selected;
- prompt lineage y reportabilidad.

Esto captura parte del Query Engine de Kernel10, pero todavia falta formalizarlo como patron reusable y medirlo por capa.

## Lo Que Ya Se Implemento En Stage 12

Kernel10 ya no queda solo como lectura. En Stage 12 se transfirio un patron
concreto de evidencia/arbitraje al carril `compiled`:

- `arbitration_status`: `accepted`, `tentative`, `rejected`;
- `evidence_strength`: `strong`, `supported`, `weak`, `not_supported`;
- `arbitration_reason`: razon deterministica por la cual una claim se expone,
  queda tentativa o se rechaza.

Estos campos quedan persistidos en:

- claim cards;
- `answer_units`;
- `selection_decision_log`.

La transferencia es deliberadamente acotada: mejora auditabilidad y control de
evidencia sin introducir el motor narrativo completo de Kernel10.

## Patrones Utiles Para GSP

### Query Engine Deterministico

Patron transferible:

```text
consulta normalizada
  -> plan de providers
  -> readiness/capability
  -> resultado estructurado
  -> evidencia obligatoria
  -> partial/not_supported si falta provider
```

Uso en GSP:

- `router_auto`;
- boundary guard;
- compiled answer plan;
- decision logs;
- no inventar cuando falta evidencia.

### Evidence And Arbitration

Patron transferible:

- evidencia antes que score;
- fuente y autoridad explicitas;
- manual sobre automatico;
- decision explicable;
- estados `accepted | tentative | rejected | superseded`;
- `partial` o `not_supported` antes que respuesta fabricada.

Uso en GSP:

- mejorar `unsupported_claims`;
- distinguir respuesta soportada, debil o no soportada;
- reforzar abstencion cuando el corpus no valida una afirmacion;
- explicar por que una claim fue seleccionada o rechazada.

### Benchmark Por Capa

Kernel10 exige metricas por capa. En GSP debe traducirse a:

- retrieval;
- extraction;
- selection;
- projection;
- finalization;
- evaluation.

Cada etapa debe poder explicar regresiones y no depender solo de `quality_score`.

### Familias Narrativas Futuras

No se implementan ahora, pero son buenos dominios futuros para probar portabilidad:

- continuidad;
- contradiccion temporal;
- promesa narrativa;
- payoff pendiente;
- desviacion de voz;
- estado de personaje;
- conflicto de autoridad.

## Lo Que No Debe Transferirse Ahora

- narrative graph completo;
- temporal engine;
- authorial style engine;
- detector SDK;
- DDL/API completa de Kernel10;
- runtime local-first;
- editor;
- publicacion literaria.

## Decision

La transferencia correcta es:

```text
Kernel10 como fuente de patrones de consulta/evidencia/arbitraje/benchmark.
No Kernel10 como nuevo producto dentro de GSP.
```

Etapa 12 debe cerrar primero el techo selector/packer de GSP. Solo despues conviene crear un slice futuro:

```text
manuscript
  -> evidence atoms
  -> findings
  -> arbitration
  -> report
```

## Siguiente Transferencia Recomendada

Los proximos patrones de Kernel10 que si conviene portar son:

1. readiness/capability por capa: `ready`, `partial`, `not_supported`;
2. respuesta parcial explicita cuando falta evidencia o proveedor;
3. metricas por capa: retrieval, extraction, arbitration, selection, projection,
   finalization, evaluation;
4. router que use readiness real y no solo heuristica de query;
5. politica `manual_over_auto` para futuros datasets revisados por humano.

No conviene portar aun narrative graph, temporal engine ni style engine.

## Transferencia Materializada En El Kernel Semantico

La transferencia dejo de ser solo una lectura de referencia. La Etapa 12 ya
incorpora estos patrones de Kernel10 en el carril `compiled`:

- estados documentales `current`, `legacy`, `draft` y `deprecated`, heredados
  por las proposiciones cuando el encabezado del documento fija su vigencia;
- roles genericos `evidence`, `evidence_inventory`, `evidence_boundary`,
  `cause`, `failure`, `corrective_action`, `verification`, `dependency` y
  `decision_criterion`;
- relaciones tipadas `causes`, `precedes`, `requires`, `supersedes`,
  `contradicts` y `version_contrast` con procedencia textual;
- separacion entre relaciones de navegacion offline y relaciones de razonamiento
  expuestas al modelo;
- contrato de suficiencia con soporte faltante explicito, en lugar de completar
  una respuesta con inferencias no demostradas;
- auditoria determinista por afirmacion y metricas separadas por retrieval,
  extraccion, seleccion, proyeccion, generacion y evaluacion.

No se transfirieron el grafo narrativo, el motor temporal completo ni el motor de
estilo. La decision se basa en el resultado del piloto: una representacion
proposicional acotada ya produjo una señal positiva; ampliar el dominio antes de
validarla en held-out agregaria complejidad sin aislar causalidad.
