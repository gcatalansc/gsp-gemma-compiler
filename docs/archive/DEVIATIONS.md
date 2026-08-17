> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# DEVIATIONS — current package

## Dictamen

No se permiten desviaciones semánticas de GSP respecto a `canonical upstream platform package`.

Este paquete solo admite **diferencias de materialización implementativa** por razones de portfolio/tiempo. Esas diferencias no pueden alterar contratos, schemas, fixtures, ontología, provenance, validación, estados epistemológicos ni pipeline canónico.

## Desviaciones permitidas

| Área | Estado | Condición |
|---|---|---|
| Formatos de ingesta | Markdown/TXT primero | PDF/DOCX/HTML diferidos sin cambiar `EvidenceBundle` |
| Infraestructura | local-first | no cambia contratos ni reports |
| Gemma backend | mock permitido en CI | no sustituye benchmark real |
| RDF/SHACL/OWL engines | diferibles como ejecución | referencias y campos contractuales permanecen |
| GraphJudge/PGR/CLAIRE-class checks | diferibles como ejecución | superficies de validación permanecen explícitas |
| UI | fuera de MVP | no afecta GSP |

## Desviaciones prohibidas

- reducir schemas;
- emitir bundles locales incompatibles;
- eliminar `uncertainty_map`;
- eliminar provenance estructurado;
- simplificar `ontology_snapshot`;
- degradar Semantic Compilation a prompt;
- quitar fixtures upstream;
- reportar benchmark sin validación contractual previa.
