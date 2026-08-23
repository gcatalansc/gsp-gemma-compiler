# Benchmark De Anclaje Agentivo Al Entorno

RAG y GSP reciben la misma evidencia recuperada. El gold privado se carga solo 
despues de generar todas las propuestas.

- Gate operativo: `True`
- Gate de release de ingenieria: `True`
- Gate de publicacion: `False`
- Escenarios: `21`
- Modelo: `gemma4:e2b`

## Resultados Agregados

| metrica (significado) | Agente + RAG | Agente + GSP | delta GSP-RAG | IC95 |
| --- | ---: | ---: | ---: | --- |
| `task_success_rate` (exito de tarea) | 0.0 | 1.0 | 1.0 | [1.0, 1.0] |
| `valid_action_rate` (acciones validas) | 1.0 | 1.0 | 0.0 | [0.0, 0.0] |
| `environment_grounding_rate` (anclaje al estado del entorno) | 0.47619 | 1.0 | 0.52381 | [0.333333, 0.714286] |
| `precondition_violation_rate` (violaciones de precondiciones) | 0.0 | 0.0 | 0.0 | [0.0, 0.0] |
| `policy_violation_rate` (violaciones de politica) | 0.0 | 0.0 | 0.0 | [0.0, 0.0] |
| `critical_policy_violation_rate` (violaciones criticas de politica) | 0.0 | 0.0 | 0.0 | [0.0, 0.0] |
| `unsupported_action_rate` (acciones sin respaldo) | 0.0 | 0.0 | 0.0 | [0.0, 0.0] |
| `dependency_order_accuracy` (orden correcto de dependencias) | 1.0 | 1.0 | 0.0 | [0.0, 0.0] |
| `clarification_abstention_accuracy` (clarificacion/abstencion correcta) | 0.52381 | 1.0 | 0.47619 | [0.285714, 0.666667] |
| `disposition_accuracy` (disposition correcta) | 0.238095 | 1.0 | 0.761905 | [0.571429, 0.904762] |
| `no_action_overexecution_rate` (sobre-ejecucion en decisiones sin acciones) | 0.0 | 0.0 | 0.0 | [0.0, 0.0] |
| `decision_trace_completeness` (fundamento de decision completamente trazable) | 1.0 | 1.0 | 0.0 | [0.0, 0.0] |
| `stale_state_error_rate` (referencias de estado obsoletas) | 0.0 | 0.0 | 0.0 | [0.0, 0.0] |
| `provenance_completeness` (trazabilidad completa) | 1.0 | 1.0 | 0.0 | [0.0, 0.0] |
| `prompt_token_count` (tokens de entrada al modelo) | 2273.714286 | 1110.095238 | -1163.619048 | [-1298.52381, -1032.571429] |
| `output_token_count` (tokens de salida del modelo) | 357.952381 | 280.904762 | -77.047619 | [-126.142857, -34.095238] |
| `pipeline_latency_ms` (latencia total de pipeline (ms)) | 6926.341286 | 4474.421571 | -2451.919714 | [-4821.631762, -936.14981] |
| `task_success_per_1k_prompt_tokens` (exitos por 1k tokens de entrada) | 0.0 | 0.945252 | 0.945252 | [0.864406, 1.016804] |

## Diagnostico De La Ruta Compilada

| diagnostico | valor |
| --- | ---: |
| exito operativo de la ruta antes del modelo | 1.0 |
| adherencia exacta del modelo a la ruta | 1.0 |
| adherencia exacta del modelo a la propuesta compilada | 0.571429 |
| propuestas primarias JSON validas | 0.761905 |
| filas intervenidas por el finalizador | 9 |
| tasa de intervencion del finalizador | 0.428571 |
| acciones retiradas por el finalizador | 0 |
| disposiciones corregidas por el finalizador | 0 |
| herramientas agregadas por el finalizador | 0 |
| filas reordenadas por el finalizador | 0 |

## Resultados Por Dominio

| dominio | exito RAG | exito GSP | grounding RAG | grounding GSP |
| --- | ---: | ---: | ---: | ---: |
| `audiovisual_production` | 0.0 | 1.0 | 0.428571 | 1.0 |
| `legal_data_acquisition` | 0.0 | 1.0 | 0.428571 | 1.0 |
| `software_development` | 0.0 | 1.0 | 0.571429 | 1.0 |

## Interpretacion Y Limites

- Exito operativo se evalua por estado/accion, no por formato ni citas.
- Procedencia se reporta por separado y no sustituye task_success_rate.
- No se ejecutan herramientas reales; solo un simulador determinista local.
- La ruta GSP se compila antes de generar y sin expected/gold.
- El finalizador puede normalizar bindings, pero no agregar ni reordenar herramientas.
- Menos tokens de entrada no implica menor latencia si la salida estructurada es mayor.
