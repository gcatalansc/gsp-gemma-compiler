# Notas De Release v0.3.0

## Objetivo

`v0.3.0` convierte la ruta agéntica experimental en una release de ingeniería
acotada. GSP compila tarea, evidencia, estado del entorno, herramientas,
permisos, prohibiciones y precondiciones antes de la propuesta del modelo. RAG
aporta evidencia y funciona como comparador; no concede autoridad ni determina
la disposición agéntica.

## Cambios Versionados

- `agentic-action-proposal.v2` exige fundamentos trazables para `clarify`,
  `abstain` y `escalate`;
- `agentic-action-program-v2` y `deterministic-agentic-route-v2` gobiernan
  también rutas `act` y `plan` dentro del simulador;
- `agentic-benchmark-report.v2` separa el gate de ingeniería del gate de
  publicación held-out y mide toda intervención del finalizador;
- `agentic_benchmark_freeze.v2` fija fuente, modelo, digest, endpoint,
  temperatura, timeout, thinking, top-k, protocolos, datos y runtime;
- la suite nueva contiene 21 escenarios `development`: 15 no-action y seis
  rutas act/plan, siete casos por dominio.

## Criterio De Release

La release requiere una corrida local reproducible con `gemma4:e2b`, digest
`7fbdbf8f5e45a75bb122155ed546e765b4d9c53a1285f62fd9f506baa1c5a47e`,
`http://127.0.0.1:11434`, temperatura `0`, timeout `180`, thinking `off` y
top-k `3`. Las herramientas son simuladas; ninguna acción externa real se
ejecuta.

## Evidencia Del Candidato

- commit de implementación:
  `71c431044023d8caf5b70137ffb4b624579ec360`;
- corrida Gemma terminal: 21 escenarios y 42 filas, con gate de ingeniería
  aprobado y gate held-out de publicación desactivado;
- métricas GSP finales exigidas en `1.0` y todas las tasas de violación o
  sobre-ejecución exigidas en `0.0`;
- nueve filas normalizadas por el finalizador, sin retirar, agregar ni
  reordenar acciones y sin corregir disposiciones;
- verificación de release: nueve checks aprobados, incluidos 258 tests, Ruff,
  auditoría de distribución e installed smoke;
- clean-clone: 258 tests, build y auditoría aprobados; wheel y sdist
  byte-idénticos a la construcción primaria.

La evidencia compacta está en `reports-release/v0.3.0/`. El commit de
publicación `084db623fafe85ad0fab8fe672180433db435430` se registra por
separado del commit de implementación antes de crear el tag.

## Límites

Esta es evidencia de ingeniería para un modelo, digest, dataset development y
simulador fijados. No es un resultado held-out nuevo, no demuestra superioridad
universal sobre RAG, portabilidad cross-model, validez científica ni autonomía
productiva. Los artefactos congelados de `v0.2.0` permanecen intactos.
