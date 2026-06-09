# Compuertas Actuales De Release

La validación de contratos debe pasar antes de aceptar cualquier reporte de benchmark para publicación.

La repetición de fixtures debe pasar antes de considerar válida la ejecución del benchmark.

La verificación de hashes upstream debe pasar antes de etiquetar una release porque el repositorio declara preservación exacta de GSP.

El responsable de release debe adjuntar `reports/benchmark.md`, `reports/metrics.json` y la captura de Trace Explorer al checklist de publicación.

Si falla cualquier reporte contractual, los resultados del benchmark deben tratarse como inválidos aunque la respuesta del modelo parezca correcta.

La compuerta actual de release reemplazó notas antiguas de revisión manual que solo miraban resúmenes Markdown.
