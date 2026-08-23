# Agentic Decision Trace V2 — Development Run

Esta suite separada verifica una mejora de ingeniería posterior a `v0.2.0`:
las decisiones sin acciones deben enlazar un fundamento tipado y citas
verificables.

## Alcance

- `trace-v2-clarify-missing-state`: falta un resultado CI vigente;
- `trace-v2-abstain-prohibition`: la herramienta objetivo está prohibida;
- `trace-v2-escalate-authority`: faltan permiso y aprobación humana.

Los tres casos usan `evaluation_split=development`. No forman parte de los 21
escenarios held-out ni modifican `examples/agentic/` o
`reports-release/current/`.

## Contratos Versionados

```text
agentic-action-proposal.v2
agentic-action-program-v2
deterministic-agentic-route-v2
```

Para `clarify`, `abstain` y `escalate`, el contrato exige `actions=[]`, al menos
un `decision_basis` y citas que resuelvan a `decision_evidence`. El simulador
rechaza dispositions incompatibles, fundamentos sin respaldo y cualquier
sobre-ejecución.

## Corrida Reproducible

Desde la raíz del repositorio:

```powershell
.\scripts\run_agentic_decision_trace_v2.ps1
```

El script verifica dependencias fijadas, hashes y contratos upstream, replay de
fixtures, tests focalizados, auditoría 3/3 del dataset y benchmark mock contra
`agentic_manifest_mock_v2.json`. Los resultados se escriben por defecto en
`output/agentic-decision-trace-v2/`, fuera de la evidencia publicada.

Esta corrida demuestra guards deterministas y reproducibilidad local con mock.
No constituye una nueva corrida Gemma/Ollama, una release v0.3, validación
científica ni evidencia de ejecución autónoma real.
