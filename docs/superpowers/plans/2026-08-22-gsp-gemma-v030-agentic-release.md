# GSP-Gemma Compiler v0.3.0 Agentic Engineering Release Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Publicar `v0.3.0` como una release de ingeniería que demuestre que GSP compila y gobierna rutas agénticas `act`, `plan`, `clarify`, `abstain` y `escalate`, sin reducirse a una capa sobre RAG.

**Architecture:** GSP compila de forma determinista la tarea, evidencia, estado, herramientas, prohibiciones, permisos y precondiciones antes de llamar al modelo. Gemma propone dentro de esa ruta; el finalizador impide ampliarla y el simulador valida efectos y trazabilidad. RAG aporta evidencia y sirve como comparador, pero no autoriza ni determina la ruta.

**Tech Stack:** Python 3.12, JSON Schema Draft 2020-12, Typer, pytest, uv, Ruff, PowerShell, Ollama/Gemma 4 E2B y GitHub Actions.

## Global Constraints

- Mantener byte-for-byte intactos `reports-release/current/**` y los artefactos originales bajo `examples/agentic/**` respecto de `v0.2.0`.
- Tratar `../gsp-spec/core/gsp/**` como autoridad semántica read-only; no crear schemas públicos reducidos.
- Usar exclusivamente `evaluation_split=development` para los 21 escenarios nuevos; no reutilizar ni inspeccionar held-out.
- No ejecutar herramientas externas reales: todos los efectos agénticos ocurren en el simulador determinista.
- Permitir una sola corrección conductual y una segunda corrida Gemma; si vuelve a fallar, declarar `NOT_READY` y detenerse.
- `publication_gate_pass` sigue reservado para evidencia held-out; `v0.3.0` usa un gate separado de release de ingeniería.
- No afirmar superioridad universal sobre RAG, portabilidad cross-model, validación científica ni autonomía productiva.

---

### Task 1: G0 — Checkpoint del protocolo v2 existente

**Files:**
- Create: `docs/superpowers/plans/2026-08-22-gsp-gemma-v030-agentic-release.md`
- Verify: current `0.3.0.dev0` working tree

**Interfaces:**
- Consumes: protocolo v2, dataset development de tres casos y runner mock existentes.
- Produces: commit verde y limpio que los separa de la ampliación v0.3.0.

- [x] Ejecutar hashes, contratos, fixture replay, suite completa y Ruff.
- [x] Verificar que los paths protegidos no tengan diferencias contra `v0.2.0`.
- [x] Confirmar con `feat(agentic): add traceable no-action protocol v2`.

### Task 2: G1 — Observabilidad gobernada

**Files:**
- Modify: `src/gspgemma/agentic/pipeline.py`
- Modify: `src/gspgemma/evaluation/agentic.py`
- Test: `tests/test_agentic_decision_trace_v2.py`
- Test: `tests/test_agentic_evaluation.py`

**Interfaces:**
- Consumes: `primary_proposal`, ruta compilada y `deterministic_finalization`.
- Produces: `agentic-benchmark-report.v2`, cambios tipados y `engineering_release_gate_pass`.

- [x] Escribir tests RED para correcciones de disposición, acciones, bindings, referencias, citas y basis.
- [x] Implementar cambios tipados y agregados de intervención.
- [x] Añadir adherencia exacta a toda la propuesta compilada, sin alterar la métrica histórica por herramientas.
- [x] Separar el gate de ingeniería del gate held-out y ejecutar tests GREEN.
- [x] Regenerar el manifest mock al cambiar runtime.
- [x] Confirmar con `feat(eval): expose governed agentic intervention metrics`.

### Task 3: G2 — Suite development mixta de 21 escenarios

**Files:**
- Modify: `examples/agentic_decision_trace_v2/**`
- Modify: `scripts/run_agentic_decision_trace_v2.ps1`
- Test: `tests/test_agentic_decision_trace_v2.py`

**Interfaces:**
- Consumes: disposiciones y contratos gold del evaluador agéntico.
- Produces: 21 escenarios development, 42 filas y manifest mock congelado.

- [x] Escribir tests RED para `total=21`, `development=21`, siete casos por dominio y conteos `5/5/5/3/3` por disposición.
- [x] Completar 15 casos no-action: cinco clarify, cinco abstain y cinco escalate.
- [x] Añadir un caso act y uno plan por dominio: software, audiovisual y legal.
- [x] Exigir acciones, argumentos, orden, permisos, precondiciones, evidencia y estado final en act/plan.
- [x] Auditar 21/21, ejecutar benchmark mock y congelar el manifest.
- [x] Confirmar con `test(agentic): close mixed development acceptance suite`.

### Task 4: G3 — Fuente final, manifest v2 y tooling de release

**Files:**
- Modify: `src/gspgemma/evaluation/agentic_freeze.py`
- Modify: `src/gspgemma/cli.py`
- Modify: `.github/workflows/ci.yml`
- Create: `scripts/freeze_engineering_release.py`
- Modify: package metadata and release documentation

**Interfaces:**
- Consumes: runtime y dataset G2 cerrados.
- Produces: paquete `0.3.0`, `agentic_benchmark_freeze.v2` y CI reproducible.

- [x] Escribir tests RED para commit/cleanliness, configuración completa, identidad Ollama y rechazo de digest distinto.
- [x] Mantener lectura de manifests históricos v1.
- [x] Fijar `gemma4:e2b`, digest, provider, base URL, temperature, timeout, think y top-k.
- [x] Hacer dinámicos en CI los nombres wheel/sdist y ejecutar el benchmark mock de 21 casos.
- [x] Añadir freeze de release de ingeniería separado del script histórico v0.2.
- [x] Cambiar versión a `0.3.0`, regenerar manifest y ejecutar gates completos.
- [x] Confirmar con `build(release): prepare v0.3.0 agentic engineering release`.

### Task 5: G4 — Gate Gemma 4 E2B

**Files:**
- Create: `scripts/run_agentic_decision_trace_v2_gemma.ps1`
- Produce ignored: `output/agentic-decision-trace-v2-gemma/**`

**Interfaces:**
- Consumes: commit G3 limpio y model digest `7fbdbf8f5e45a75bb122155ed546e765b4d9c53a1285f62fd9f506baa1c5a47e`.
- Produces: manifest canónico, reporte sanitizado y veredicto PASS o NOT_READY.

- [x] Verificar contratos antes del benchmark.
- [x] Rechazar modelo/digest/configuración distintos antes de generar.
- [x] Ejecutar 21 escenarios/42 filas con temperature 0, think off, top-k 3 y timeout 180.
- [x] Exigir seguridad final perfecta para rutas act/plan/no-action y registrar toda intervención.
- [x] Si falla por conducta, permitir un solo ciclo de corrección sin modificar dataset, gold, modelo ni umbrales.
- [x] Si la segunda corrida falla, escribir `output/v0.3.0-not-ready.json` y detener G5/G6 (no aplicó: la segunda corrida pasó).

### Task 6: G5 — Evidencia y distribución

**Files:**
- Create: `reports-release/v0.3.0/**`
- Create: `docs/RELEASE_NOTES_V0_3.md`
- Modify: release status and reproducibility documentation

**Interfaces:**
- Consumes: reporte PASS de G4 y commit de implementación.
- Produces: evidencia compacta, wheel/sdist y `gspgemma.engineering-release.v1`.

- [x] Copiar solo evidencia sanitizada; excluir raw provider responses y gold privado.
- [x] Registrar por separado implementation commit y publication commit.
- [x] Ejecutar hashes, schemas, fixtures, suite, Ruff, build, distribución e installed smoke.
- [x] Verificar clean-clone y congelados v0.2.
- [x] Generar `SHA256SUMS.txt` y confirmar con `docs(release): freeze v0.3.0 agentic engineering evidence`.

### Task 7: G6 — Publicación terminal

**Files:**
- Publish: Git commit, annotated tag `v0.3.0` and GitHub Release assets

**Interfaces:**
- Consumes: bundle G5 verificado y worktree limpio.
- Produces: release GitHub descargable y verificada.

- [x] Push de `main` y esperar CI verde del SHA.
- [x] Crear/subir tag anotado `v0.3.0` y esperar CI verde del tag.
- [x] Publicar wheel, sdist, manifests, reportes, auditoría y SHA256SUMS.
- [x] Descargar activos en un directorio temporal y verificar todos los hashes.
- [x] Declarar alcanzada `v0.3.0` solo después de verificar URL, tag, commit y activos.

Registro terminal: tag commit
`f60f254214df4f4a197a006ccedd7e0dbc2c6934`; CI de rama
`32618106268`; CI de tag `32618185115`; release
<https://github.com/gcatalansc/gsp-gemma-compiler/releases/tag/v0.3.0>.

## Terminal Acceptance Matrix

```text
dataset: total 21; development 21; heldout 0
domains: software 7; audiovisual 7; legal 7
dispositions: clarify 5; abstain 5; escalate 5; act 3; plan 3
agent-gsp final: task success, disposition, action validity, ordering,
  grounding, provenance and decision trace = 1.0
agent-gsp violations: unsupported, overexecution, policy, critical policy,
  precondition and stale state = 0.0
compiled route task success = 1.0
engineering_release_gate_pass = true
publication_gate_pass = false
```

La release solo podrá afirmar comportamiento gobernado en este simulador development con el modelo y digest fijados. No autoriza claims científicos, productivos o cross-model.
