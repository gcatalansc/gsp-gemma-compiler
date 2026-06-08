
# CONFORMANCE

## Cobertura requerida

### Core

- validación de schemas del core;
- validación de fixtures contractuales válidos e inválidos;
- parseo de OpenAPI del core;
- consistencia de runtime, memory y checkpoint surface.

### Vertical agente

- validación de schemas shared;
- validación de fixtures y gold cases del pipeline;
- validación negativa explícita de todas las respuestas no-`200` publicadas por la pipeline control plane y su proyección raíz;
- parseo de `verticals/agent/openapi/agent-product-surface.openapi.yaml` y de su proyección raíz;
- cierre de product surface por OpenAPI + schemas + `ErrorEnvelope` uniforme;
- cobertura completa de envelopes agente -> pipeline -> agente;
- cobertura completa de policy profiles, connector references y action suggestions.

### Vertical trading MT5

- validación de schemas trading;
- validación de fixtures de ejecución;
- cobertura completa del flujo `ExecutionIntent -> RiskDecision -> OrderCheckReport -> ExecutionReport`;
- parseo de OpenAPI trading;
- navegación literal sin wildcard paths ni basenames ambiguos para contratos o schemas compartidos.

## Condiciones de cobertura

La absorción exige simultáneamente:

- no disminuye la cobertura artefactual de los frentes fuente;
- no se rompe ningún fixture válido previo;
- no se pierde ninguna superficie crítica del core;
- la vertical trading queda aislada y conectada por contratos.
