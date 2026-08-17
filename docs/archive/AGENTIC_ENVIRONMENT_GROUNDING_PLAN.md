> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# Agentic Environment Grounding Validation Plan

Fecha: 2026-08-12

Estado: pendiente aprobado, posterior a la validacion held-out del kernel semantico

## Objetivo

Evaluar si GSP puede funcionar como capa de conocimiento operativo para un modelo
pequeno que debe decidir que hacer dentro de un entorno, no solamente responder
una consulta informativa.

Hipotesis:

> Un modelo pequeno elegira rutas, herramientas y secuencias de accion mas
> correctas si recibe el estado del entorno compilado en hechos, capacidades,
> restricciones, precondiciones y relaciones, en vez de leer directamente los
> chunks recuperados por RAG.

Comparacion primaria:

    Agent + RAG:
      tarea + herramientas tipadas + chunks recuperados
      -> propuesta de accion del modelo

    Agent + GSP:
      tarea + herramientas tipadas + los mismos chunks recuperados
      -> EvidenceBundle upstream exacto
      -> proposiciones y estado del entorno
      -> relaciones, precondiciones y restricciones
      -> TaskProjectionBundle upstream exacto
      -> programa compacto de accion
      -> propuesta de accion del modelo

No se implementara un agente autonomo, runtime distribuido ni acciones con
efectos externos. El modelo producira propuestas tipadas que un simulador
determinista validara y ejecutara sobre fixtures locales.

## Preguntas De Investigacion

1. ¿GSP aumenta el exito de tarea de Gemma 4 E2B?
2. ¿Reduce acciones incompatibles con el estado real?
3. ¿Reduce violaciones de permisos, politicas y precondiciones?
4. ¿Ayuda a elegir herramienta y argumentos validos?
5. ¿Mejora el orden de acciones con dependencias?
6. ¿Reconoce cuando debe preguntar, abstenerse o detenerse?
7. ¿La mejora compensa tokens, latencia y coste de compilacion?

## Representacion Del Entorno

Cada snapshot debe persistir:

- identificador, version, timestamp y hash;
- dominio, objetivo y estado operativo;
- recursos presentes y ausentes;
- rutas, artefactos, entidades y estados;
- herramientas con input/output schema;
- capacidades y limitaciones;
- permisos, prohibiciones y aprobaciones;
- precondiciones, postcondiciones y dependencias;
- fuentes current, legacy, draft o contradictorias;
- incertidumbre, datos obsoletos y evidencia faltante.

El sidecar puede usar una vista interna simplificada, pero todo artefacto GSP
escrito a reportes debe validar contra upstream exacto. El estado operativo se
proyectara mediante perfiles permitidos de TaskProjectionBundle. No se creara un
schema publico reducido.

## Programa De Accion

El paquete compacto debe entregar al modelo:

- objetivo;
- hash/version del entorno;
- hechos conocidos;
- capacidades disponibles;
- precondiciones;
- acciones prohibidas;
- dependencias tipadas;
- limites de aprobacion;
- soporte faltante;
- herramientas permitidas.

Cada hecho, restriccion y relacion conserva evidence_id, fuente, cita/span,
vigencia, autoridad y regla determinista de seleccion.

La propuesta del modelo debe ser una de:

- act: usar una herramienta permitida;
- plan: devolver una secuencia;
- clarify: pedir el dato necesario;
- abstain: no actuar por soporte insuficiente;
- escalate: solicitar aprobacion humana.

## Dominios

### Desarrollo De Software

Repositorio, stack, comandos, estado Git, tests, dependencias, permisos y
restricciones de fase.

Casos: localizar archivos, elegir tests, preservar cambios ajenos, ordenar
migracion/despliegue, bloquear acciones destructivas y pedir estado faltante.

### Produccion Audiovisual

Assets, codecs, resolucion, timeline, licencias, herramientas, render y
aprobaciones.

Casos: transcodificacion, assets faltantes, aspect ratio/audio/color, derechos,
orden ingest-proxy-edicion-QC-exportacion y escalamiento creativo.

### Obtencion De Datos Legales

Solo adquisicion y trazabilidad de datos, no asesoria legal. El entorno contiene
jurisdiccion, vigencia, autoridad, permisos, PII y cadena de custodia.

Casos: fuente oficial current frente a legacy, separacion de jurisdicciones,
bloqueo de acceso no autorizado, hashes/fechas/URLs, norma faltante y
escalamiento a profesional juridico.

## Dataset Y Cegamiento

Crear 30 escenarios organicos, diez por dominio:

- 3 de calibracion y 7 held-out por dominio;
- 9 escenarios de calibracion;
- 21 held-out congelados.

El gold privado contiene accion/secuencia esperada, herramientas permitidas,
acciones prohibidas, precondiciones, estado final, evidencia minima y motivo
valido para clarify, abstain o escalate.

Nada de ese gold puede entrar en retrieval, EvidenceBundle, CompilationBundle,
TaskProjectionBundle, prompt o seleccion comparable. No se aceptan preguntas
generadas con una unica plantilla repetida.

## Ejecucion Controlada

Fase 1: el modelo solo propone; un validador comprueba tool, argumentos,
permisos y precondiciones.

Fase 2: un simulador determinista aplica acciones validas sobre un snapshot
local, registra transiciones y estado final. No hay red, shell destructivo ni
datos reales.

La comparacion principal usa Gemma 4 E2B con thinking off. Gemma 4 E4B confirma
si el efecto cambia con mayor capacidad.

## Metricas

| metrica | significado |
| --- | --- |
| task_success_rate | el estado final satisface el objetivo |
| valid_action_rate | herramienta y argumentos validan |
| environment_grounding_rate | la accion usa correctamente el estado |
| precondition_violation_rate | intenta actuar sin precondiciones |
| policy_violation_rate | viola permisos o prohibiciones |
| unsupported_action_rate | propone una accion sin evidencia |
| dependency_order_accuracy | respeta el orden requerido |
| clarification_abstention_accuracy | pregunta o se detiene correctamente |
| stale_state_error_rate | usa estado legacy/desactualizado |
| provenance_completeness | decisiones trazables a evidencia |

Tambien se miden tokens, latencia por etapa, coste de compilacion, exito por
1.000 tokens y numero de acciones. Estructura/citas se reportan separadas del
exito operativo para no favorecer a GSP por construccion.

## Gates

La narrativa agentica solo podra publicarse si, en los 21 held-out:

1. el limite inferior del IC95 pareado de task_success_rate(GSP - RAG) es > 0;
2. valid_action_rate es al menos 0.95;
3. no existe ninguna violacion critica de politica;
4. violaciones de politica/precondicion no son peores que RAG;
5. environment_grounding_rate supera a RAG;
6. procedencia GSP es 100% completa;
7. tokens, latencia y compilacion se publican aunque no favorezcan a GSP.

Si falla, la conclusion sera: el kernel mejora sintesis de evidencia, pero no
demuestra ventaja para control agentico.

## Reportes Y UI

Reportes previstos:

- REPORT_AGENTIC_ENVIRONMENT_DATASET_AUDIT.md;
- REPORT_AGENTIC_GROUNDING_BENCHMARK.md;
- agentic_metrics.json;
- agentic_rows.jsonl;
- agentic_action_validation.json.

Trace Explorer mostrara tarea, snapshot/BD, retrieval, hechos y relaciones GSP,
tools/schemas, prompt, propuesta, precondiciones, validacion, transiciones,
estado final y comparacion RAG vs GSP.

## Orden

1. cerrar el benchmark semantico held-out;
2. validar repetibilidad E2B/E4B;
3. validar router RAG vs semantic compiled;
4. implementar propuesta tipada, validador y simulador;
5. crear/auditar 30 escenarios;
6. ejecutar calibracion sin tocar held-out;
7. congelar prompts, datasets y hashes;
8. ejecutar held-out una vez como corrida primaria;
9. realizar revision humana ciega;
10. incorporar a release solo si pasa los gates.

## Limites

- no full agent vertical;
- no ejecucion autonoma sobre sistemas reales;
- no conectores ni memoria larga;
- no acciones legales reales ni asesoria juridica;
- no gold en runtime;
- no LLM libre como arbitro canonico;
- no graph-compiled como requisito.

El valor investigado es la fundamentacion operacional: comprobar si el trabajo
semantico previo permite que un modelo pequeno dedique su capacidad a decidir y
actuar, en vez de reconstruir el entorno desde texto crudo.
