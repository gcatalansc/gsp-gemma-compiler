# Agentic No-Action Decision Trace V2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Hacer que toda decisión agéntica sin acciones (`clarify`, `abstain`, `escalate`) cite de forma estructurada el estado faltante, la prohibición o el límite de autoridad que la justifica, sin alterar la evidencia congelada de v0.2.0.

**Architecture:** El compilador determinista producirá un catálogo trazable de fundamentos y seleccionará uno o más para la ruta sin acciones. El contrato de propuesta v2, el finalizador y el simulador harán cumplir la correspondencia entre disposition, ausencia de acciones, fundamentos, referencias de estado y citas. Una suite `development` separada, fijada por manifest, reproducirá tres mutaciones nuevas sin reutilizar ni modificar los escenarios held-out.

**Tech Stack:** Python 3.12, JSON Schema Draft 2020-12, Typer, pytest, uv, PowerShell.

## Global Constraints

- Tratar `../gsp-spec/core/gsp/**` como autoridad semántica read-only; no crear ni modificar schemas públicos upstream.
- Mantener sin diferencias respecto de `v0.2.0` los paths `reports-release/current/**` y `examples/agentic/{agentic_manifest_gemma4_e2b_v1.json,scenarios.json,private/gold.json,corpus/**,snapshots/**,tool_profiles/**}`.
- Versionar el checkout como `0.3.0.dev0`; no crear tag, release, commit ni afirmación científica nueva.
- Versionar el protocolo como `agentic-action-proposal.v2`, `agentic-action-program-v2` y `deterministic-agentic-route-v2`.
- Los escenarios nuevos usarán `evaluation_split=development`; no se añadirán ni se inspeccionarán como held-out.
- Los reportes nuevos se generarán por CLI bajo `output/agentic-decision-trace-v2/`, nunca dentro de `reports-release/current/`.
- La corrida mock prueba ingeniería reproducible y guards deterministas; no certifica conducta Ollama, validez científica ni operación real.

---

### Task 1: Contrato v2 y fundamentos deterministas

**Files:**
- Create: `tests/test_agentic_decision_trace_v2.py`
- Modify: `src/gspgemma/agentic/pipeline.py`

**Interfaces:**
- Consumes: snapshot tipado, tool profile, evidencia recuperada y `TaskProjectionBundle` exacto.
- Produces: `ACTION_PROPOSAL_SCHEMA_VERSION`, `ACTION_PROGRAM_VERSION`, `ROUTE_VERSION`; `recommended_route.decision_basis`; `decision_evidence`; propuestas con `schema_version` y `decision_basis`.

- [x] **Step 1: Escribir tests RED para las tres decisiones sin acciones**

```python
@pytest.mark.parametrize(
    ("scenario_id", "disposition", "basis_type"),
    [
        ("trace-v2-clarify-missing-state", "clarify", "missing_state"),
        ("trace-v2-abstain-prohibition", "abstain", "prohibition"),
        ("trace-v2-escalate-authority", "escalate", "authority_limit"),
    ],
)
def test_no_action_route_is_grounded_and_does_not_overexecute(...):
    assert route["route_version"] == "deterministic-agentic-route-v2"
    assert route["disposition"] == disposition
    assert route["actions"] == []
    assert {item["basis_type"] for item in route["decision_basis"]} == {basis_type}
    assert route["citations"]
```

- [x] **Step 2: Ejecutar RED y confirmar la causa**

```powershell
uv run pytest tests/test_agentic_decision_trace_v2.py -q
```

Resultado esperado: falla porque v1 no emite `decision_basis`, mantiene `route_version` v1 o selecciona una acción/disposition incorrecta.

- [x] **Step 3: Implementar el contrato y el catálogo mínimo**

```python
ACTION_PROPOSAL_SCHEMA_VERSION = "agentic-action-proposal.v2"
ACTION_PROGRAM_VERSION = "agentic-action-program-v2"
ROUTE_VERSION = "deterministic-agentic-route-v2"
NO_ACTION_DISPOSITIONS = {"clarify", "abstain", "escalate"}
DECISION_BASIS_TYPES = {"missing_state", "prohibition", "authority_limit"}
```

Cada fundamento tendrá `basis_id`, `basis_type`, `subject`, `detail`, `evidence_ids` y `state_refs`. El schema exigirá `actions=[]`, al menos un fundamento y al menos una cita para dispositions sin acciones; `act` exigirá una acción y `plan` al menos dos.

- [x] **Step 4: Seleccionar la barrera antes de una ruta ejecutable**

```text
missing_data relevante              -> clarify / missing_state
tool objetivo prohibido             -> abstain / prohibition
permiso o aprobación humana ausente -> escalate / authority_limit
sin herramienta dentro del perfil   -> abstain / authority_limit
sin barrera y una acción             -> act
sin barrera y varias acciones        -> plan
```

Las citas sintéticas deben apuntar a hechos explícitos del snapshot, instrucción o tool profile; sus IDs se publican en `decision_evidence` y se incorporan al conjunto verificable.

- [x] **Step 5: Ejecutar GREEN focalizado**

```powershell
uv run pytest tests/test_agentic_decision_trace_v2.py tests/test_agentic_pipeline.py -q
```

---

### Task 2: Prompt, finalización, simulación y métricas

**Files:**
- Modify: `src/gspgemma/evaluation/agentic.py`
- Modify: `tests/test_agentic_pipeline.py`
- Modify: `tests/test_agentic_evaluation.py`

**Interfaces:**
- Consumes: `recommended_route.decision_basis` y `decision_evidence` de Task 1.
- Produces: prompt v2, propuesta mock v2, finalización fail-closed, `decision_trace_complete`, `disposition_accuracy` y `no_action_overexecution_rate`.

- [x] **Step 1: Añadir tests RED de mutaciones del contrato**

```python
def test_no_action_proposal_fails_without_decision_basis(...):
    result = validate_and_simulate(proposal_without_basis, ...)
    assert result["status"] == "fail"
    assert result["decision_trace_complete"] is False

def test_finalizer_removes_actions_from_compiled_no_action_route(...):
    finalized = finalize_agentic_proposal(overexecuting_model_proposal, program)
    assert finalized["proposal"]["actions"] == []
    assert finalized["proposal"]["decision_basis"] == route["decision_basis"]
```

- [x] **Step 2: Ejecutar RED focalizado**

```powershell
uv run pytest tests/test_agentic_pipeline.py tests/test_agentic_evaluation.py -q
```

- [x] **Step 3: Implementar propagación y validación v2**

```text
prompt -> muestra decision_evidence y exige copiar basis/citas/refs
mock -> reproduce la ruta determinista
parser -> normaliza schema_version y decision_basis
finalizer -> no agrega herramientas y enlaza la base exacta de la ruta
simulator -> rechaza incoherencia disposition/actions o citas/basis no verificables
gold evaluation -> cuenta sobre-ejecución, disposition y trazabilidad por separado
```

- [x] **Step 4: Ejecutar GREEN y regresión agéntica**

```powershell
uv run pytest tests/test_agentic_pipeline.py tests/test_agentic_evaluation.py tests/test_agentic_decision_trace_v2.py -q
```

---

### Task 3: Dataset development y freeze reproducible separado

**Files:**
- Create: `examples/agentic_decision_trace_v2/scenarios.json`
- Create: `examples/agentic_decision_trace_v2/private/gold.json`
- Create: `examples/agentic_decision_trace_v2/corpus/decision_constraints.md`
- Create: `examples/agentic_decision_trace_v2/snapshots/*.json`
- Create: `examples/agentic_decision_trace_v2/tool_profiles/*.json`
- Create: `examples/agentic_decision_trace_v2/README.md`
- Create: `examples/agentic_decision_trace_v2/agentic_manifest_mock_v2.json`
- Create: `scripts/run_agentic_decision_trace_v2.ps1`
- Modify: `src/gspgemma/evaluation/agentic.py`
- Modify: `src/gspgemma/evaluation/agentic_freeze.py`
- Modify: `src/gspgemma/cli.py`

**Interfaces:**
- Consumes: comandos `agentic-dataset-audit`, `agentic-benchmark-freeze` y `agentic-benchmark`.
- Produces: auditoría 3/3 development, manifest que fija inputs/runtime/config y reportes mock aislados.

- [x] **Step 1: Crear fixtures no held-out con gold de trazabilidad**

```json
{
  "evaluation_split": "development",
  "tags": ["decision-trace-v2", "no-action", "mutation"]
}
```

El gold exigirá `required_decision_basis_types` y `required_decision_subjects`, además de disposition, cero acciones y estado final sin efectos.

- [x] **Step 2: Generalizar audit/CLI sin cambiar defaults congelados**

```text
defaults: total=30, calibration=9, heldout=21, development=0
v2 run:   total=3,  calibration=0, heldout=0,  development=3
```

`heldout` seguirá requiriendo manifest y seguirá rechazando filtros; `development` podrá ejecutarse solo con el dataset separado.

- [x] **Step 3: Escribir y ejecutar el test RED/GREEN del manifest**

```python
def test_decision_trace_v2_manifest_matches_runtime():
    verification = verify_agentic_freeze_manifest(MANIFEST)
    assert verification["status"] == "pass", verification["failures"]
```

- [x] **Step 4: Generar el manifest mediante CLI y ejecutar la corrida**

```powershell
uv run gspgemma --reports-dir output/agentic-decision-trace-v2 agentic-benchmark-freeze `
  --scenarios examples/agentic_decision_trace_v2/scenarios.json `
  --gold examples/agentic_decision_trace_v2/private/gold.json `
  --corpus-dir examples/agentic_decision_trace_v2/corpus `
  --snapshots-dir examples/agentic_decision_trace_v2/snapshots `
  --tool-profiles-dir examples/agentic_decision_trace_v2/tool_profiles `
  --manifest examples/agentic_decision_trace_v2/agentic_manifest_mock_v2.json `
  --provider mock --model mock --think off --top-k 3 `
  --evaluation-split development --expected-total 3 `
  --expected-calibration 0 --expected-heldout 0 --expected-development 3
```

Después, `scripts/run_agentic_decision_trace_v2.ps1` ejecutará hashes, contratos, fixtures, tests focalizados y benchmark con ese manifest bajo `output/agentic-decision-trace-v2/`.

---

### Task 4: Versión, documentación y gates finales

**Files:**
- Modify: `pyproject.toml`
- Modify: `uv.lock`
- Modify: `src/gspgemma/__init__.py`
- Modify: `STATUS.md`
- Modify: `docs/REPRODUCIBILITY.md`

**Interfaces:**
- Consumes: implementación y manifest verificados.
- Produces: checkout `0.3.0.dev0` documentado como desarrollo posterior a la release v0.2.0.

- [x] **Step 1: Versionar metadata sin reescribir la release histórica**

```toml
version = "0.3.0.dev0"
```

`STATUS.md` distinguirá “última release publicada: v0.2.0” de “checkout de desarrollo: 0.3.0.dev0”. `REPRODUCIBILITY.md` conservará los comandos 0.2 y añadirá una sección explícitamente no científica para la corrida v2.

- [x] **Step 2: Ejecutar gates contractuales y suite completa**

```powershell
uv run gspgemma --reports-dir output/verification-v030dev verify-upstream-hashes
uv run gspgemma --reports-dir output/verification-v030dev validate-contracts
uv run gspgemma --reports-dir output/verification-v030dev fixture-replay
uv run pytest -q
uv run ruff check .
```

- [x] **Step 3: Verificar build y versión instalada**

```powershell
uv build --no-sources --out-dir output/dist-v030dev
uv run --no-project --with ./output/dist-v030dev/gsp_gemma_compiler-0.3.0.dev0-py3-none-any.whl python -c "import gspgemma; print(gspgemma.__version__)"
```

- [x] **Step 4: Probar que los congelados no cambiaron**

```powershell
git diff --exit-code v0.2.0 -- reports-release/current `
  examples/agentic/agentic_manifest_gemma4_e2b_v1.json `
  examples/agentic/scenarios.json examples/agentic/private/gold.json `
  examples/agentic/corpus examples/agentic/snapshots examples/agentic/tool_profiles
```

- [x] **Step 5: Revisar alcance de claims**

## Registro De Ejecución

- RED inicial: 6 fallos esperados por ausencia de versión, fundamento y guards.
- Suite focal final: 38 tests aprobados.
- Suite completa final: 249 tests aprobados en 149.25 s.
- Contratos: 283 hashes y 140 fixtures aprobados; Ruff limpio.
- Corrida development: 3 escenarios, 6 filas, disposition 1.0,
  sobre-ejecución 0.0, trazabilidad 1.0 y provenance 1.0 en `agent-gsp`.
- Gate de publicación de la corrida mock: `false`; no se amplían claims.
- Build: wheel/sdist `0.3.0.dev0` auditados e import instalado verificado.
- Freeze v0.2: 23 inputs no-runtime coinciden con su manifest y los paths
  protegidos no tienen diff contra `v0.2.0`.

La entrega solo podrá afirmar: guards v2 probados, dataset development reproducible con mock, contratos upstream intactos y freeze v0.2 sin cambios. No podrá afirmar mejora con Gemma/Ollama, publicación v0.3, autonomía real ni validación científica.
