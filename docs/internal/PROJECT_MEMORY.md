# Memoria Canónica Del Proyecto

Actualizada: 2026-08-16. Esta memoria describe exclusivamente el estado
vigente. La cronología anterior está en `docs/archive/` y en Git.

## Identidad Y Repositorios

- Implementación: `gsp-gemma-compiler`, versión `0.2.0`.
- Especificación exacta: <https://github.com/gcatalansc/gsp-spec>.
- Tag contractual: `gsp-exact-2026.04.12`.
- Commit contractual: `004b14d7b64837025671970eac2469f092c49475`.
- SHA256 del ZIP: `59395d1ecd0c573451f2fcdaa6cf04ce70fb1f4fe129ba1a3d2ec2b754ab074b`.
- SHA256 de `HASH_MANIFEST.csv`:
  `c6ca0f6df33bda69e7e73eb201058884a3111bce506c9328aca5c421836e2e8c`.

`gsp-spec` gobierna schemas, fixtures, ontología y semántica. Este repositorio
gobierna empaquetamiento, CLI/API, implementación del slice y evidencia.

## Estado Funcional

- Paquete, CLI y API post-RAG implementados.
- Hashes upstream, schema registry y fixture replay fail-closed.
- Ingesta Markdown/TXT, SQLite FTS5 y EvidenceBundle exacto.
- Extracción determinista, canonización, provenance, uncertainty y conflictos.
- Contrato de razonamiento, selector marginal, decision log y gate de suficiencia.
- Router adaptativo RAG/compiled, prompt compacto, mock y Ollama/Gemma 4.
- Reportes por fila, UI de trazas y simulador agéntico experimental.
- `graph-compiled` pausado y fuera de la narrativa 0.2.

La explicación implementable completa está en
`docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

## Evidencia Vigente

Benchmark semántico reservado: 20 preguntas, Gemma 4 E2B, thinking off.

| Métrica | RAG | Compiled | Lectura |
| --- | ---: | ---: | --- |
| calidad de contenido | 0.673217 | 0.752308 | delta +0.079091; IC95 positivo |
| contexto seleccionado | 370.45 | 158.85 | 57% menos |
| salida | 280.05 | 123.85 | 56% menos |
| latencia total ms | 7919.65 | 5501.98 | menor en esta corrida |

La calidad agregada, soporte esperado, claim support y unsupported fueron
inconclusos. La evidencia completa está en `docs/CURRENT_RESULTS.md` y
`G-GSP-Archive/releases/gsp-gemma-compiler/v0.2.0/`.

Simulador agéntico reservado: GSP mejoró task success, acciones válidas y
grounding, pero falló el gate estricto de provenance completo (0.761905 < 1.0).
No es un agente de producción.

## Curación Y Archivo

- Documentación vigente: diez archivos directos bajo `docs/`.
- Historia: `docs/archive/`, marcada explícitamente como no vigente.
- Memoria operativa: este archivo, fuera de la navegación pública principal.
- 256 directorios experimentales, 7.449 archivos y 8.235.785.503 bytes se
  preservaron en
  `G-GSP-Archive/research/_research_archive/gsp-gemma-compiler/2026-08-16/`.
- La verificación posterior del archivo fue `pass`, con 0 hashes divergentes.
- Otros 22.737 archivos auxiliares y 30.141.014.176 bytes se preservaron por
  ruta/tamaño mediante movimiento en el mismo volumen; un nodo con ACL
  restringida se conservó por movimiento atómico del padre.
- La evidencia v0.2.0 permanece en el archivo hermano; wheel/sdist son activos de
  GitHub Release, no archivos versionados.

## Reglas De Cambio

1. No modificar archivos cubiertos por el manifiesto contractual.
2. No crear schemas públicos reducidos ni usar gold en runtime comparable.
3. Toda salida GSP reportada valida contra schemas exactos.
4. Un cambio en retrieval, compilación, proyección, prompt o evaluación obliga
   a regenerar benchmarks; una curación documental no.
5. No afirmar superioridad universal, validez científica, portabilidad
   cross-model ni autonomía agéntica.

## Estado De Publicación

Release `v0.2.0` publicada en
<https://github.com/gcatalansc/gsp-gemma-compiler>. El gate local final registró:

- 9/9 verificaciones;
- 283 hashes, 31 schemas y 140 fixtures con 0 fallos;
- 231/231 tests y Ruff limpio;
- wheel/sdist auditados;
- `init`, `doctor` y `demo` mock desde el wheel instalado.

La release debe considerarse completa solo mientras el CI público del tag se
mantenga verde y los activos coincidan con los SHA256 de GitHub Release.

La revisión humana independiente y una segunda validación del gold siguen
pendientes como validación científica externa; no bloquean la release de
ingeniería/portfolio y no se presentan como completadas.
