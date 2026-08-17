> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# Stage 12 Selector/Packer Ceiling And Kernel10 Transfer Plan

Fecha: 2026-06-18

## Dictamen

Etapa 12 es necesaria, pero debe ser una prueba de techo tecnico, no una expansion abierta. El objetivo no es seguir iterando indefinidamente: es decidir si `compiled` pierde en corpora naturales externos por un selector/packer corregible o por un limite estructural del enfoque determinista.

La recomendacion de ChatGPT es correcta en el punto principal: el router es producto, pero el cuello tecnico esta antes, en seleccion y empaquetado. Si el packer descarta una unidad relevante, el modelo nunca la ve.

## Estado Actual

`compiled` ya supera a RAG en development/planning GSP-native con Gemma 4, pero no supera robustamente a RAG en corpora naturales externos:

- Technical Natural: practicamente empate negativo.
- Policy Natural: RAG gana.
- Noisy Natural: practicamente empate, con mejor soporte/eficiencia para `compiled`.

La auditoria actual apunta a selector/packer:

- muchos candidatos disponibles no seleccionados;
- `slot_sufficiency_rate` incompleto;
- alto `claim_support` pero `expected_support` limitado;
- el modelo responde bien cuando recibe unidades correctas.

## Objetivo De Etapa 12

Determinar si `compiled` puede mejorar en corpora naturales externos sin sacrificar:

- soporte de claims alto;
- unsupported bajo;
- calidad por 1k tokens alta;
- trazabilidad completa;
- no uso de gold en runtime.

## Implementacion Decidida

1. Selector/packer marginal sin LLM y sin gold:
   - optimiza slots nuevos, obligaciones nuevas, entidades nuevas, diversidad de fuente, restricciones, modalidad normativa, version/current/legacy, quote quality y boundary compatibility;
   - penaliza redundancia, ruido y distractores no autoritativos.

2. Decision log por candidato:
   - `score_total`;
   - `slot_matches`;
   - `obligation_matches`;
   - `new_entity_gain`;
   - `source_diversity_gain`;
   - `redundancy_penalty`;
   - `noise_penalty`;
   - `rejection_reason`;
   - `would_cover_missing_slot`.

3. Router publico `auto`:
   - factual simple -> RAG;
   - lookup exacto -> RAG;
   - enumeracion con citas estrictas -> compiled;
   - planning/audit/constraints/insufficient evidence/versioning -> compiled.

4. Ablation minima:
   - `rag`;
   - `compiled_full`;
   - `compiled_marginal_packer`;
   - `compiled_old_selector`;
   - `compiled_no_blueprint`;
   - `compiled_no_answer_units`;
   - `compiled_no_citation_bindings`;
   - `compiled_no_finalizer`;
   - `router_auto`.

## Gates De Exito

Technical Natural:

- `compiled quality >= RAG - 0.01`;
- `expected_support >= 0.35`;
- `unsupported <= RAG`;
- `q/1k >= 2x RAG`;
- candidatos utiles no seleccionados bajan o quedan explicados.

Policy Natural:

- `compiled quality >= RAG - 0.01`;
- `claim_support >= RAG`;
- `unsupported <= RAG`;
- `q/1k >= 2x RAG`.

Noisy Natural:

- `compiled quality > RAG`;
- `expected_support > RAG`;
- `unsupported < RAG`;
- `q/1k >= 2x RAG`.

Development GSP:

- no degradar mas de `0.01` quality frente a `reports-development-e2b-v7`.

## Criterios De Parada

Continuar con `compiled` portable si:

- Noisy gana claramente;
- Technical queda empatado o casi empatado;
- Policy no pierde mas de `0.01`;
- `slot_sufficiency_rate` sube;
- decision log muestra menos candidatos utiles descartados.

Cerrar como capa selectiva si:

- Policy sigue perdiendo mas de `0.02`;
- Technical expected support sigue bajo;
- `available_not_selected` sigue alto;
- `slot_sufficiency_rate` no mejora.

Si falla, no es fracaso del proyecto: la narrativa queda como arquitectura hibrida madura:

```text
RAG para lectura factual.
Compiled para planificacion, auditoria, restricciones y evidencia controlada.
Router para decidir.
```

## Kernel10

Kernel10 no debe implementarse como motor dentro de este repo. Debe usarse como fuente de patrones:

- query engine deterministico;
- providers con capability y estados `ready | partial | not_supported`;
- evidencia obligatoria;
- autoridad manual sobre automatica;
- evidencia/arbitraje con estados `accepted | tentative | rejected | superseded`;
- benchmark por capa;
- tipos narrativos futuros para probar generalizacion.

Fuera de alcance ahora:

- narrative graph completo;
- temporal engine completo;
- style engine;
- detector SDK;
- API local-first;
- editor;
- runtime literario completo.

## Salidas Esperadas

- `REPORT_STAGE12_CEILING_TEST.md`;
- `REPORT_SELECTOR_DECISION_LOG_AUDIT.md`;
- `REPORT_ROUTER_AUTO_EVALUATION.md`;
- `REPORT_COMPILED_ABLATION.md`;
- `docs/KERNEL10_GSP_TRANSFER_NOTES.md`.
