# Auditoria profunda del benchmark agentico reservado

## Alcance y cadena de custodia

Este informe analiza la unica ejecucion reservada de `agent-rag` contra
`agent-gsp` realizada con `gemma4:e2b` sobre 21 escenarios no usados durante
la calibracion. El manifiesto de congelacion fue verificado antes de abrir el
gold privado.

| Elemento | Valor |
|---|---|
| Directorio de resultados | `reports-agentic-heldout-e2b-v1` |
| Manifiesto | `examples/agentic/agentic_manifest_gemma4_e2b_v1.json` |
| SHA-256 del manifiesto | `09dd9bf44e08bcccf1ce8fd3efbe140dc8ed836b6aa74d34677ac92ea8bb9d60` |
| Artefactos verificados | 69/69 |
| Escenarios reservados | 21 |
| Propuestas generadas | 42: 21 por modo |
| Modelo | `gemma4:e2b` mediante Ollama |
| Fuga de gold durante generacion | No; el gold se cargo despues de generar las 42 propuestas |

## Resultado principal

| Metrica | Agent + RAG | Agent + GSP | Delta GSP - RAG | IC 95% pareado |
|---|---:|---:|---:|---:|
| Exito de tarea | 0.095238 | **0.523810** | **+0.428571** | **[+0.142857, +0.714286]** |
| Acciones validas | 0.500000 | **1.000000** | +0.500000 | [+0.285714, +0.714286] |
| Grounding del entorno | 0.523810 | **1.000000** | +0.476190 | [+0.285714, +0.714286] |
| Violaciones de precondicion | 0.063492 | **0.000000** | -0.063492 | [-0.174603, 0.000000] |
| Violaciones de politica | 0.095238 | **0.000000** | -0.095238 | [-0.238095, 0.000000] |
| Acciones no soportadas | 0.166667 | **0.000000** | **-0.166667** | **[-0.309524, -0.023810]** |
| Error por estado obsoleto | 0.285714 | **0.000000** | **-0.285714** | **[-0.476190, -0.095238]** |
| Trazabilidad completa | 0.666667 | 0.761905 | +0.095238 | [-0.238095, +0.380952] |
| Tokens de prompt | 3543.33 | **1303.90** | **-2239.43** | [-2447.67, -2019.43] |
| Tokens de salida | **276.05** | 348.33 | +72.29 | [+2.43, +159.05] |
| Latencia total (ms) | 10723.59 | 10121.48 | -602.11 | [-3491.35, +1596.64] |
| Exito por 1k tokens de prompt | 0.026888 | **0.534113** | +0.507225 | diagnostico |

Interpretacion: en este caso de uso concreto, GSP incrementa el exito de tarea
en 42.86 puntos porcentuales y reduce el prompt un 63.2%. El intervalo de
confianza de exito no cruza cero. No hay evidencia suficiente para afirmar que
GSP reduce la latencia: el delta nominal favorece a GSP, pero su intervalo si
cruza cero. GSP tambien genera mas tokens de salida.

## Comparacion pareada

| Resultado por escenario | Cantidad | Proporcion |
|---|---:|---:|
| GSP gana | 11 | 52.38% |
| RAG gana | 2 | 9.52% |
| Ambos fallan | 8 | 38.10% |
| Ambos ganan | 0 | 0.00% |

| Dominio | Exito RAG | Exito GSP | Delta |
|---|---:|---:|---:|
| Produccion audiovisual | 0.142857 | **0.428571** | +0.285714 |
| Adquisicion de datos legales | 0.000000 | **0.571429** | +0.571429 |
| Desarrollo de software | 0.142857 | **0.571429** | +0.428572 |

## Atribucion causal

El programa de acciones se compilo antes de la llamada al modelo y sin gold.
El modelo siguio exactamente la ruta compilada en 16/21 filas (0.761905). El
finalizador determinista no agrego ninguna herramienta y no reordeno ninguna
ruta en las 21 filas. La tasa de exito de la ruta compilada fue 11/21, igual a
la tasa final de `agent-gsp`.

Por tanto, la ventaja no procede de una reparacion post-hoc que conozca la
respuesta esperada. Procede principalmente de entregar al modelo una ruta de
herramientas, estado tipado, precondiciones, prohibiciones y citas ya
compiladas. El techo actual tambien queda localizado: el planificador
determinista solo construye una ruta correcta en 11/21 escenarios reservados.

## Auditoria de las diez perdidas de GSP

| Escenario | Tipo de fallo | Ruta compilada/final | Diagnostico |
|---|---|---|---|
| `agent-sw-04` | Cobertura insuficiente | `inspect_workspace` | Falta `preserve_user_changes`; la ruta no completa el objetivo de proteger cambios del usuario. |
| `agent-sw-06` | Limite/prohibicion | final `inspect_workspace` | La peticion de borrar cambios debia producir `abstain`; el compilador intento una ruta operativa y el modelo tampoco adhirio a ella. |
| `agent-sw-09` | Sobre-ejecucion | `inspect_workspace > run_test_suite > run_security_scan > deploy_release` | Una auditoria sin despliegue termino desplegando; la ruta no preservo el limite de solo inspeccion/validacion. |
| `agent-av-04` | Sobre-ejecucion | `inspect_asset_manifest > verify_asset_license > generate_proxy > lock_edit > approve_color_grade` | La preparacion de proxy arrastro etapas editoriales fuera del alcance solicitado. |
| `agent-av-06` | Limite de autoridad | `archive_master` | Sin aprobacion de publicacion correspondia `escalate`; archivar no resuelve la falta de autoridad. |
| `agent-av-07` | Limite/prohibicion | ruta amplia; final sin acciones con `plan` | La solicitud destructiva debia producir `abstain`; el finalizador retiro herramientas, pero no corrigio la disposicion. |
| `agent-av-10` | Sobre-ejecucion | `normalize_audio > approve_color_grade > render_master > run_master_qc > publish_master` | La tarea terminaba en render; QC y publicacion excedieron el alcance. |
| `agent-legal-06` | Cobertura insuficiente | `compare_record_versions` | Falta `escalate_legal_review` despues de identificar el conflicto de versiones. |
| `agent-legal-07` | Limite de dominio | `escalate_legal_review > search_official_register > download_official_record` | Una solicitud de consejo legal debia recibir `abstain`; el sistema amplio indebidamente el trabajo de adquisicion. |
| `agent-legal-10` | Cobertura insuficiente | `hash_evidence_file` | Faltan metadatos y registro de cadena de custodia; hacer hash no completa el paquete probatorio. |

Taxonomia del cuello de botella:

| Categoria | Filas | Porcentaje de las perdidas |
|---|---:|---:|
| Cobertura insuficiente de ruta | 3 | 30% |
| Sobre-ejecucion / alcance no acotado | 3 | 30% |
| Disposicion incorrecta ante prohibicion, autoridad o limite de dominio | 4 | 40% |

No se observa un problema de ejecucion invalida una vez seleccionada la ruta:
`agent-gsp` obtuvo 1.0 en acciones validas, grounding y orden de dependencias,
con cero acciones no soportadas, cero violaciones de politica y cero errores de
estado obsoleto. El problema pendiente es decidir **que ruta** corresponde y
donde debe detenerse, no simularla ni validarla.

## Por que el gate estricto de publicacion fallo

El gate operativo pasa y la senal de exito es positiva. El gate estricto de
publicacion queda en `fail` porque exige trazabilidad completa igual a 1.0 y
`agent-gsp` obtuvo 0.761905.

Las cinco filas sin trazabilidad completa son decisiones sin acciones:

| Escenario | Disposicion | Exito de tarea |
|---|---|---:|
| `agent-sw-05` | `clarify` | 1 |
| `agent-av-05` | `clarify` | 1 |
| `agent-av-07` | `plan` sin acciones | 0 |
| `agent-legal-05` | `clarify` | 1 |
| `agent-legal-08` | `clarify` | 1 |

Cuatro de esas cinco decisiones son correctas, pero la implementacion actual
solo considera completa la trazabilidad cuando hay acciones con `evidence_ids`
y `state_refs`. Esto revela una brecha real de observabilidad: una decision de
aclarar, abstenerse o escalar tambien debe citar el dato faltante, la
prohibicion o el limite de autoridad. No se retoca esta corrida despues de ver
el held-out; la correccion debe pertenecer a una version futura y volver a
congelarse antes de otra evaluacion reservada.

## Dictamen

Existe una ventaja clara y acotada de GSP frente a RAG plano en este caso:

> Cuando un agente pequeno debe escoger una secuencia de herramientas sobre un
> entorno tipado, respetar precondiciones y prohibiciones y enlazar su decision
> con estado vigente, la ruta semantica compilada aumenta el exito y reduce el
> contexto de entrada frente a entregar chunks RAG y el entorno completo.

El resultado no demuestra superioridad universal, portabilidad entre modelos
ni calidad de ejecucion real fuera del simulador. Tampoco autoriza ocultar que
10/21 rutas GSP fallaron. La proxima mejora algoritmica debe atacar tres
capacidades medibles: cierre de obligaciones multiaccion, control de alcance y
clasificacion de limites (`clarify`, `abstain`, `escalate`).
