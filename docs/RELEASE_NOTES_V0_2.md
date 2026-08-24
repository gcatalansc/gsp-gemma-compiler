# GSP-Gemma Compiler 0.2

## Cambios

- API `GSPCompiler` para `EvidenceBundle` post-RAG.
- comandos `doctor`, `init`, `demo` y `upstream-bootstrap`.
- perfiles y demo incluidos en wheel.
- sdist con allowlist y auditoria anti-private-artifacts.
- MIT para la implementacion y aviso separado para upstream externo.
- guia española y especificacion tecnica completa, enlazada a codigo y tests.
- autoridad contractual separada en `gsp-spec`, fijada por tag y dos SHA256.
- documentacion vigente limitada a diez entradas y archivo historico explicito.
- reportes experimentales retirados de la raiz y preservados fuera del checkout.

## Posicionamiento

Es una release de portfolio de ingenieria, no certificacion cientifica. Demuestra
contratos, trazabilidad, packaging, testing y una hipotesis acotada: predigestion
semantica para tareas multi-evidencia con restricciones, vigencia y evidencia
negativa. RAG sigue siendo correcto para consultas simples o paquetes
insuficientes.

La revision asistida por el propietario es suplementaria. Checks estructurales
no son validacion semantica, y no se completo la segunda revision tecnica
independiente del gold.

No se incluye `graph-compiled` como headline, matriz universal de modelos, pesos,
upstream canonico, agente autonomo, auth, conectores, memoria larga ni runtime
distribuido.

## RC2 - Correccion Del Demo Instalable

RC1 demostro instalacion y contratos, pero su consulta factual permitia una
respuesta correcta seguida de hechos laterales. RC2 sustituye solo ese recurso por
una decision multi-evidencia coherente con el uso selectivo de GSP. Una regresion
exige que aprobacion, rollback y supersesion lleguen al prompt del modelo. El smoke
aislado con `gemma4:e2b` debe conservar las cuatro unidades y sus citas; esto es una
prueba de integracion del producto, no una nueva afirmacion cientifica.

El workspace instalado usa `examples/demo/` como recurso propio. No copia
`examples/corpus/sample.md`, porque esa fixture contiene una contradiccion
intencional para probar validacion y no debe contaminar el recorrido de producto.

## Release Final - Curacion Sin Cambio Algoritmico

La release finaliza navegacion, autoridad, lock v2, distribucion y
reproducibilidad sobre RC2. No cambia retrieval, extraccion, selector,
proyeccion, prompt, modelo ni evaluador; por ello conserva los benchmarks
congelados y no los presenta como una corrida nueva. Los artefactos binarios se
publican en GitHub Release, mientras
`G-GSP-Archive/releases/gsp-gemma-compiler/v0.2.0/` preserva la evidencia
compacta de la corrida congelada fuera del repositorio activo.
