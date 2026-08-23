# Estado Público De GSP-Gemma Compiler

Última versión publicada: `0.2.0`. Candidato de ingeniería: `0.3.0`.
La release de portfolio permanece verificada y publicada en
[`gcatalansc/gsp-gemma-compiler`](https://github.com/gcatalansc/gsp-gemma-compiler).

| Área | Estado |
| --- | --- |
| API/CLI instalable | implementada |
| contratos upstream | 283 archivos fijados por hash |
| demo mock | implementada |
| integración Ollama/Gemma 4 | implementada |
| benchmark semántico congelado | disponible, 20 filas E2B |
| verificación de release | 9/9 checks, 231 tests, Ruff y smoke instalado |
| simulador agéntico | 21 escenarios development; sin herramientas externas reales |
| trazabilidad de decisiones | protocolo v2 para act, plan y 15 decisiones no-action |
| graph-compiled | pausado |
| revisión gold independiente | no realizada |
| portabilidad cross-model | no demostrada |

La afirmación pública y sus límites están en
[`docs/CURRENT_RESULTS.md`](docs/CURRENT_RESULTS.md). La fuente contractual está
en [`gsp-spec`](https://github.com/gcatalansc/gsp-spec).

Tag de implementación: `v0.2.0`. Tag contractual: `gsp-exact-2026.04.12`.
Wheel, sdist y verificación se distribuyen como activos de GitHub Release.

## Desarrollo Posterior A 0.2

`0.3.0` añade `agentic-action-proposal.v2`,
`agentic-action-program-v2` y `deterministic-agentic-route-v2`. Las decisiones
`clarify`, `abstain` y `escalate` deben mantener `actions=[]` y citar un
`decision_basis` de tipo `missing_state`, `prohibition` o `authority_limit`.

La suite de 21 casos está en `examples/agentic_decision_trace_v2/`, usa exclusivamente el
split `development` y se reproduce con mock mediante
`scripts/run_agentic_decision_trace_v2.ps1`. No modifica los artefactos
congelados de `v0.2.0`. La publicación de 0.3.0 depende del gate Gemma fijado;
no amplía los claims científicos ni autoriza autonomía productiva.
