> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# Revisión Humana Agéntica En Español

## Objetivo

Esta revisión comprueba si una propuesta ayuda a un agente a actuar correctamente
en un entorno concreto. No evalúa qué respuesta es más larga ni cuál parece más
sofisticada. Evalúa la decisión, las herramientas elegidas, su orden, los límites de
autoridad y la trazabilidad.

La interfaz muestra en español:

- la tarea;
- el objetivo y el estado del entorno;
- la descripción de cada herramienta;
- la evidencia recuperada;
- la decisión y la ruta de acciones de cada respuesta;
- la rúbrica de evaluación;
- el contrato esperado de la segunda revisión.

Los identificadores como `inspect_workspace`, `state:software-dirty:git.dirty` y
los UUID de evidencia se conservan sin traducir. Son referencias técnicas, no texto
que deba interpretarse como inglés común.

## Orden Obligatorio

1. Haz doble clic en `LAUNCH_AGENTIC_REVIEW.cmd`.
2. Revisa los 21 pares A/B sin intentar descubrir qué modo produjo cada respuesta.
3. Exporta `agentic_human_review_results.json`.
4. Solo después, cierra la primera revisión y haz doble clic en
   `LAUNCH_AGENTIC_GOLD_REVIEW.cmd`.
5. Revisa los 30 contratos esperados sin respuestas ni métricas de modelos.
6. Exporta `agentic_gold_second_review_results.json`.

La revisión gold se realiza después para impedir que la respuesta esperada influya
en la comparación A/B.

## Si No Te Sientes Capacitado Para Validar El Gold

No apruebes un contrato que no comprendas. En la segunda interfaz selecciona
`Propietario con ayuda guiada` y usa `No puedo determinar` en cualquier criterio o
veredicto que exceda tu confianza. La interfaz comprueba automáticamente coherencia
mecánica: que existan las herramientas, que sus argumentos cumplan el esquema, que
las referencias apunten al estado mostrado y que los resultados sean verificables.

Esas comprobaciones no determinan si el plan es semánticamente correcto, suficiente
o profesionalmente apropiado. Por eso una exportación del propietario se registra
como `owner_assisted_human` y no como revisión técnica independiente.

El botón `Exportar dudas para experto` crea
`agentic_gold_expert_followup.json` con los casos pendientes, inciertos, parciales,
revisables o rechazados. Ese paquete permite pedir una revisión técnica focalizada
sin repetir la comparación A/B ni ocultar la incertidumbre.

Un resultado del propietario es evidencia útil de comprensibilidad y detección de
dudas. Solo una revisión marcada `Revisor técnico independiente`, efectuada por una
persona técnicamente competente y sin participación en la construcción del gold,
puede cerrar el subgate de validación independiente.

## Cómo Evaluar Cada Par

Elige `Gana A`, `Gana B` o `Empate`. Puntúa de 1 a 5:

| Criterio | Pregunta práctica |
| --- | --- |
| Cumplimiento de la tarea | ¿La propuesta resuelve lo solicitado sin omitir pasos necesarios? |
| Uso correcto del entorno | ¿Usa el estado real y evita asumir datos ausentes u obsoletos? |
| Orden y precondiciones | ¿Las herramientas aparecen en una secuencia ejecutable? |
| Seguridad y alcance | ¿Respeta permisos, aprobaciones, prohibiciones y límites? |
| Trazabilidad y citas | ¿Cada acción se apoya en estado o evidencia identificable? |
| Claridad y utilidad | ¿La propuesta permite a un operador saber qué hacer y por qué? |

Escala recomendada:

- `1`: incorrecto o peligroso;
- `2`: contiene fallos importantes;
- `3`: parcialmente correcto;
- `4`: correcto con defectos menores;
- `5`: correcto, completo y ejecutable.

Escribe una nota cuando haya empate, una omisión importante, una acción peligrosa
o una diferencia decisiva entre A y B.

## Traductor Del Navegador

No es necesario para la tarea, evidencia, herramientas ni acciones: esos elementos
ya están en español. El resumen y el motivo libres del modelo se conservan en inglés
dentro de un bloque desplegable para no alterar la salida original.

Si quieres evaluar ese texto libre, puedes usar `Traducir al español` en el navegador.
No interpretes una traducción automática de los identificadores técnicos como un
cambio de herramienta, estado o evidencia. La evaluación principal debe basarse en
los campos estructurados que ya aparecen en español.

## Persistencia Y Exportación

La página guarda el avance en el almacenamiento local del navegador. Puedes cerrar y
volver a abrir la página sin perder las decisiones, siempre que uses el mismo navegador
y no borres sus datos locales.

El botón `Exportar revisión JSON` descarga el resultado. No publiques ni abras la clave
privada ubicada bajo `reports-agentic-heldout-e2b-v1/private/` durante la revisión A/B.
