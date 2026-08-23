# Evidencia De Ingeniería v0.3.0

Este directorio conserva evidencia compacta y sanitizada de la corrida
`development` que gobierna la release de ingeniería v0.3.0. La implementación
evaluada es el commit `71c431044023d8caf5b70137ffb4b624579ec360`.

- `agentic_manifest_gemma4_e2b_v2.json`: hashes, protocolos y configuración
  fijada del benchmark real.
- `agentic_metrics_compact.json`: métricas agregadas, sin filas ni respuestas
  del proveedor.
- `REPORT_AGENTIC_GROUNDING_BENCHMARK.md`: interpretación y límites del gate.
- `distribution_audit.json`: higiene de wheel y sdist.
- `release_verification.json`: contratos, suite, Ruff e installed smoke.
- `clean_clone_verification.json`: reproducción independiente desde checkout
  limpio y hashes byte-idénticos de ambos binarios.
- `release_manifest.json`: linaje y activos del bundle de ingeniería.

No se versionan respuestas crudas, filas por escenario, SQLite, gold privado ni
los binarios. El wheel y sdist se publican como activos de GitHub Release. Esta
evidencia solo cubre el simulador determinista, el dataset `development` y el
modelo/digest fijados; no acredita autonomía productiva, validez científica,
portabilidad cross-model ni superioridad universal de GSP sobre RAG.
