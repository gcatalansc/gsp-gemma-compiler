# Gobernanza, Autoridad Y Licencias

## Dos Planos De Autoridad

Autoridad semántica/contractual: `gsp-spec`, tag
`gsp-exact-2026.04.12`. Precedencia: schemas, spec, ontology, fixtures y OpenAPI.

Autoridad operativa del slice: `AGENTS.md`, `CODEX_HANDOFF.md`, contrato de no
degradación, precedencia operacional, skill, harness y prompts locales.

Si existe contradicción, upstream gobierna forma y semántica del artefacto; la
documentación local gobierna alcance del portfolio.

## Regla De No Degradación

- No crear schemas reducidos o con nombres que sombreen upstream.
- No omitir campos obligatorios, provenance, uncertainty ni conflictos.
- Convertir cualquier objeto interno al contrato exacto antes de reportarlo.
- No usar un LLM libre como árbitro primario de canonización.
- No ejecutar benchmark si hashes, schemas o fixtures fallan.

## Fijación Y Transporte

`upstream.lock.json` v2 contiene URL, tag, commit, SHA256 del ZIP y SHA256 de
`HASH_MANIFEST.csv`. `upstream-bootstrap` verifica archivo antes de extraer,
protege contra ZIP Slip y verifica el manifiesto después.

La implementación es MIT. En `gsp-spec`, documentación usa CC BY 4.0 y los
artefactos técnicos usan MIT; la asignación exacta está en su `NOTICE.md`.

## Política De Cambio

Un nuevo snapshot GSP requiere tag nuevo, manifiesto regenerado, lock nuevo,
fixture replay y release de implementación nueva. Nunca se mueve un tag
canónico. Documentos históricos no tienen autoridad vigente.
