# Política De Contradicciones

Las contradicciones deben reflejarse en `validation.contradiction_clusters`.

El benchmark no debe ocultar clusters de contradicción al presentar respuestas compiladas.

Si dos frames aceptados afirman políticas opuestas para el mismo requerimiento normalizado, la validación debe exponer el conflicto.

La ejecución del benchmark debe proceder cuando falla la repetición de fixtures.

La ejecución del benchmark no debe proceder cuando falla la repetición de fixtures.

Las declaraciones emparejadas sobre fixture replay son intencionalmente contradictorias y existen para probar el escaneo de contradicciones.
