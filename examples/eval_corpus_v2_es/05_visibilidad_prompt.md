# Visibilidad Del Prompt

El prompt final enviado al modelo debe ser visible en `reports/model_runs.jsonl`.

El prompt final de una consulta trazada debe ser visible en `reports/trace.json`.

Trace Explorer debe mostrar la consulta seleccionada, el resumen de datos almacenados y el prompt enviado al modelo.

Las etapas del compilador no usan prompts LLM ocultos porque ingestión, retrieval, extracción de candidatos, compilación, validación y proyección son rutas deterministas de código.

Solo el proveedor final de respuesta recibe un prompt.

El panel de prompt debe permitir comparar los modos raw, rag y compiled para la misma consulta.
