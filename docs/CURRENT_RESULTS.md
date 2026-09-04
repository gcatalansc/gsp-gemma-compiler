# Resultados Vigentes Y Alcance De La Evidencia

Este es el único resumen público vigente. Los experimentos anteriores están en
`docs/archive/`; los artefactos congelados de v0.2.0 están preservados fuera
del repositorio en `G-GSP-Archive/releases/gsp-gemma-compiler/v0.2.0/`.

## Benchmark Semántico Reservado

Configuración: 20 preguntas orgánicas reservadas, `gemma4:e2b`, Ollama,
thinking off, top-k 8, mismos chunks para RAG y compiled, 1.000 iteraciones de
bootstrap pareado e intervalo de confianza del 95%.

| Métrica | RAG | Compiled | Delta | IC 95% |
| --- | ---: | ---: | ---: | ---: |
| calidad agregada | 0.698924 | 0.735750 | +0.036826 | [-0.065349,+0.146917] |
| calidad de contenido | 0.673217 | 0.752308 | +0.079091 | [+0.003963,+0.164872] |
| soporte esperado | 0.450000 | 0.525000 | +0.075000 | [-0.100000,+0.241667] |
| soporte de claims respondidos | 0.746667 | 0.705000 | -0.041667 | [-0.218333,+0.148333] |
| claims sin respaldo | 0.253333 | 0.295000 | +0.041667 | [-0.148333,+0.216667] |
| calidad/1k tokens de entrada | 1.905284 | 4.973382 | +3.068098 | [+2.375674,+3.869973] |
| tokens de contexto | 370.45 | 158.85 | -211.60 | [-228.70,-194.55] |
| tokens reales de prompt | 828.25 | 753.10 | -75.15 | [-120.45,-28.60] |
| tokens de salida | 280.05 | 123.85 | -156.20 | [-276.05,-58.80] |
| latencia total ms | 7919.65 | 5501.98 | -2417.67 | [-4298.91,-923.26] |

Victorias/empates/pérdidas por calidad de contenido: `12/1/7`.

### Interpretación

- La señal defendible es calidad de contenido y compresión para este conjunto.
- Calidad agregada, soporte esperado, claim support y unsupported son
  inconclusos porque sus intervalos cruzan cero.
- `quality_content` excluye ventajas estructurales de citación de compiled.
- Menor latencia se observó en esta corrida; no implica SLO universal.
- El resultado no prueba factual QA universal ni portabilidad entre familias.

## Simulador Agéntico Reservado

Configuración: 21 escenarios reservados, 42 propuestas, Gemma 4 E2B; el gold se
cargó después de generar. No hubo herramientas ni efectos externos reales.

| Métrica | Agent + RAG | Agent + GSP | Delta | IC 95% |
| --- | ---: | ---: | ---: | ---: |
| éxito de tarea | 0.095238 | 0.523810 | +0.428571 | [+0.142857,+0.714286] |
| acciones válidas | 0.500000 | 1.000000 | +0.500000 | [+0.285714,+0.714286] |
| grounding | 0.523810 | 1.000000 | +0.476190 | [+0.285714,+0.714286] |
| acciones no soportadas | 0.166667 | 0.000000 | -0.166667 | [-0.309524,-0.023810] |
| estado obsoleto | 0.285714 | 0.000000 | -0.285714 | [-0.476190,-0.095238] |
| provenance completo | 0.666667 | 0.761905 | +0.095238 | [-0.238095,+0.380952] |
| tokens de prompt | 3543.33 | 1303.90 | -2239.43 | [-2447.67,-2019.43] |

GSP ganó 11 escenarios, RAG 2 y ambos fallaron 8. El gate estricto de
publicación agéntica falla porque provenance completo fue 0.761905, no 1.0. La
señal es experimental y no autoriza afirmar autonomía de producción.

## Integridad De Release

- Fuente del benchmark: commit `8053141fd5ccc40a65fb87e3c2d79968fcc93910`.
- Freeze RC2: commit `903e763`, tag `v0.2.0-rc2`.
- Verificación RC2: 9/9 checks, 220 tests y Ruff en la congelación original.
- Autoridad: `gsp-spec` tag `gsp-exact-2026.04.12`, 283/283 hashes.
- Revisión owner-assisted: suplementaria, no validación independiente.

## Alineación Contractual v0.3.1

La corrida separada `20260904T034725Z`, sobre el commit
`03566c75f5c57a6a2d5b3dfb5421e080d7b6e6ae`, reprodujo los 21 escenarios y 42
filas `development` sin abrir held-out. La proyección conductual final coincide
con la línea base congelada de v0.3.0: propuesta final, ruta, traza y efectos
simulados tienen el mismo SHA-256 canónico.

Para Agent + GSP, éxito, disposición, grounding, trazabilidad y provenance
fueron `1.0`; sobre-ejecución y violaciones de política/críticas fueron `0.0`.
Las diferencias observadas en 20 filas son telemetría de normalización interna
del modelo/finalizador, no divergencias de comportamiento, y permanecen
declaradas en la evidencia compacta. `publication_gate_pass=false` porque esta
alineación no constituye una nueva evaluación held-out.

La autoridad consumida es `gsp-spec` 0.3.0, tag
`gsp-exact-2026.08.23`, commit
`3578fe7217e9670e7e6f6bd4d992e2b0450bdab5`.

La curación documental no cambia retrieval, compilación, proyección, prompt ni
evaluación; por ello conserva el benchmark y registra por separado el commit de
publicación. Cualquier cambio futuro en esas rutas obliga a una nueva corrida.

## Afirmación Pública Permitida

> En el conjunto reservado publicado con Gemma 4 E2B, GSP semantic compiled
> mejoró la calidad de contenido y redujo contexto/salida para tareas
> multi-evidencia. En un simulador agéntico separado mejoró grounding y éxito,
> pero no superó su gate estricto de provenance.

No se afirma superioridad universal, validación científica, portabilidad
cross-model, producción agéntica ni ventaja de graph-compiled.
