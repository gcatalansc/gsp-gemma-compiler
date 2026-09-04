# Notas De Release v0.3.1

## Objetivo

`v0.3.1` alinea el compilador con la especificación integral GSP `0.3.0`,
publicada como `gsp-exact-2026.08.23`. Es un parche de alineación contractual:
no amplía la semántica agéntica publicada en `v0.3.0`.

## Cambios Versionados

- los contratos públicos `agentic-action-program-v2`,
  `deterministic-agentic-route-v2` y `agentic-action-proposal.v2` se cargan
  desde el registry canónico bloqueado;
- el runtime falla cerrado si no existe un upstream externo cuyo ZIP,
  manifiesto, tag y commit coincidan con `upstream.lock.json`;
- desaparece del código activo el fallback al portfolio legado;
- `clarify`, `abstain` y `escalate` mantienen `actions=[]` y fundamentos
  tipados que citan evidencia y estado aplicable;
- la comparación con `v0.3.0` separa comportamiento final de la telemetría no
  normativa de normalización del modelo.

## Evidencia De Alineación

La corrida aislada `20260904T034725Z` corresponde al commit de implementación
`03566c75f5c57a6a2d5b3dfb5421e080d7b6e6ae`:

- 21 escenarios `development` y 42 filas; `heldout=0`;
- equivalencia conductual con la línea base congelada de `v0.3.0`;
- éxito, disposición, grounding y trazabilidad GSP finales en `1.0`;
- sobre-ejecución, violaciones de política y violaciones críticas en `0.0`;
- ninguna herramienta externa real ejecutada;
- `publication_gate_pass=false`, porque la corrida no es held-out.

Veinte filas presentan diferencias diagnósticas en normalizaciones internas
del finalizador. No cambian la propuesta final, la ruta compilada, la traza de
decisión ni los efectos simulados; se conservan explícitamente en
`spec_alignment_compact.json`.

## Límites

La release acredita alineación de ingeniería para un modelo, digest, dataset
development y simulador fijados. No acredita autonomía productiva, validez
científica, superioridad universal sobre RAG ni portabilidad entre modelos.
Los tags y artefactos publicados de `v0.2.0` y `v0.3.0` permanecen intactos.
