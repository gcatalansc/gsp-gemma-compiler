# Estado Público De GSP-Gemma Compiler

Última versión publicada: `0.3.1`.
La release de portfolio permanece verificada y publicada en
[`gcatalansc/gsp-gemma-compiler`](https://github.com/gcatalansc/gsp-gemma-compiler).

| Área | Estado |
| --- | --- |
| API/CLI instalable | implementada |
| contratos upstream | spec integral 0.3.0 fijada como `gsp-exact-2026.08.23` |
| demo mock | implementada |
| integración Ollama/Gemma 4 | implementada |
| benchmark semántico congelado | disponible, 20 filas E2B |
| verificación de release | suite, Ruff, build, auditoría, smoke y clean-clone |
| simulador agéntico | 21 escenarios development; sin herramientas externas reales |
| trazabilidad de decisiones | protocolo v2 para act, plan y 15 decisiones no-action |
| graph-compiled | pausado |
| revisión gold independiente | no realizada |
| portabilidad cross-model | no demostrada |

La afirmación pública y sus límites están en
[`docs/CURRENT_RESULTS.md`](docs/CURRENT_RESULTS.md). La fuente contractual está
en [`gsp-spec`](https://github.com/gcatalansc/gsp-spec).

Tag de implementación: `v0.3.1`. Tag contractual: `gsp-exact-2026.08.23`.
Wheel, sdist y verificación se distribuyen como activos de GitHub Release.

## Alineación 0.3.1

`0.3.0` añadió `agentic-action-proposal.v2`,
`agentic-action-program-v2` y `deterministic-agentic-route-v2`. Las decisiones
`clarify`, `abstain` y `escalate` deben mantener `actions=[]` y citar un
`decision_basis` de tipo `missing_state`, `prohibition` o `authority_limit`.

`0.3.1` consume esos contratos desde el registry canónico bloqueado y falla
cerrado ante cualquier divergencia del upstream. Su corrida real reproduce 21
escenarios y 42 filas `development`, con `heldout=0`, equivalencia conductual
respecto de 0.3.0 y tasas de sobre-ejecución y violación en `0.0`.

La evidencia vive en `reports-release/v0.3.1/`. No modifica los artefactos
congelados de `v0.2.0` ni `v0.3.0`, no amplía los claims científicos y no
autoriza autonomía productiva.
