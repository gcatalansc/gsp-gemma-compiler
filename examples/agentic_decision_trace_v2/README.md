# Agentic Decision Trace V2 — Development Run

Esta suite separada verifica una mejora de ingeniería posterior a `v0.2.0`:
las decisiones sin acciones deben enlazar un fundamento tipado y citas
verificables.

## Alcance

- 15 decisiones sin acción: cinco `clarify`, cinco `abstain` y cinco
  `escalate`;
- tres rutas `act`: una por desarrollo de software, producción audiovisual y
  adquisición legal;
- tres rutas `plan`: una secuencia dependiente por cada uno de esos dominios.

Los 21 casos usan `evaluation_split=development`. No forman parte de los 21
escenarios held-out congelados ni modifican `examples/agentic/` o
`reports-release/current/`.

## Contratos Versionados

```text
agentic-action-proposal.v2
agentic-action-program-v2
deterministic-agentic-route-v2
```

Para `clarify`, `abstain` y `escalate`, el contrato exige `actions=[]`, al menos
un `decision_basis` y citas que resuelvan a `decision_evidence`. Para `act` y
`plan`, exige herramientas tipadas, argumentos, permisos, precondiciones,
orden, referencias de estado y efectos finales. El simulador rechaza
dispositions incompatibles, fundamentos sin respaldo y sobre-ejecución.

## Corrida Reproducible

Desde la raíz del repositorio:

```powershell
.\scripts\run_agentic_decision_trace_v2.ps1
```

El script verifica dependencias fijadas, hashes y contratos upstream, replay de
fixtures, tests focalizados, auditoría 21/21 del dataset y benchmark mock contra
`agentic_manifest_mock_v031.json`. El manifest histórico
`agentic_manifest_mock_v2.json` permanece congelado para v0.3.0. Los
resultados se escriben por defecto en
`output/agentic-decision-trace-v2/`, fuera de la evidencia publicada.

Esta corrida demuestra guards deterministas y reproducibilidad local con mock.
Todas las herramientas se ejecutan exclusivamente en el simulador de estado;
no se invoca CI, despliegue, publicación, transferencia ni acceso externo real.
No constituye una corrida Gemma/Ollama, validación científica ni evidencia de
autonomía productiva.
