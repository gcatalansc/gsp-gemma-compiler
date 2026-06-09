# Reporte De Incidente Mayo

El 18 de mayo, un benchmark mock fue presentado accidentalmente como benchmark Ollama en una nota borrador.

La corrección requirió regenerar reportes con proveedor `ollama` y verificar que `rows=24` apareciera en Trace Explorer.

El incidente mostró que los tests pueden mutar el directorio de reportes por defecto si `GSPGEMMA_REPORTS_DIR` no está aislado.

Después de la corrección, los tests deberían usar un directorio temporal de reportes cuando sea posible.

El log del proyecto debe actualizarse cuando cambien materialmente la semántica de reportes o los datos del benchmark.

El checklist de release ahora requiere revisar proveedor, modelo, cantidad de filas y ruta de dataset antes de publicar.
