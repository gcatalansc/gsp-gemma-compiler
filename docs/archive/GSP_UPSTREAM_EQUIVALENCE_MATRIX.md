> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# Equivalence Matrix — GSP canonical upstream GSP vs GSP-Gemma current package

## Dictamen

`gsp_gemma_portfolio_slice` conserva el GSP de `canonical upstream platform package` sin degradación normativa mediante copia exacta bajo `upstream_gsp_exact/`.

La modularización afecta solo el **orden y alcance de implementación**, no la semántica del módulo GSP.

## Matriz

| Área GSP | Fuente canonical upstream GSP exacta en este paquete | Estado current package | Regla |
|---|---|---|---|
| Arquitectura GSP | `upstream_gsp_exact/core/gsp/spec/01-ARCHITECTURE.md` | preservado | read-only upstream |
| Retrieval/RAG | `upstream_gsp_exact/core/gsp/spec/02-RETRIEVAL-RAG.md` + `evidence.bundle.schema.json` | preservado | local profile no sustituye canon |
| Semantic Compilation | `upstream_gsp_exact/core/gsp/spec/03-SEMANTIC-COMPILATION.md` + schemas relacionados | preservado | no reducción de IR ni estados |
| Contratos | `upstream_gsp_exact/core/gsp/schemas/*.schema.json` | preservado | validación obligatoria |
| Ontología | `upstream_gsp_exact/core/gsp/ontology/**` | preservado | referencias completas obligatorias |
| Fixtures | `upstream_gsp_exact/core/gsp/fixtures/**` | preservado | fixture replay obligatorio |
| OpenAPI | `upstream_gsp_exact/core/gsp/openapi/**` | preservado | no mutar superficie |
| Conformance | `upstream_gsp_exact/core/gsp/spec/19-CONFORMANCE-SUITE.md` | preservado | harness local debe alinearse |
| MCP/tooling | `upstream_gsp_exact/core/gsp/spec/22-MCP-AND-TOOLING.md` | preservado | MCP local es borrador tipado |
| Codex profile | `upstream_gsp_exact/core/gsp/AGENTS.md`, `core/gsp/codex/**`, root `AGENTS.md`/`CODEX_HANDOFF.md` | preservado | prompts locales no contradicen |

## Diferencias permitidas

| Diferencia | Tipo | Degradación |
|---|---|---:|
| CLI portfolio `gspgemma` | implementación derivada | No |
| Markdown/TXT primero | secuencia de implementación | No |
| mock Gemma para CI | testabilidad | No |
| RDF/SHACL/OWL engines diferidos | materialización, no contrato | No si se mantienen referencias/campos |
| no implementar agente/MT5/conectores | alcance externo al módulo GSP slice | No |

## Diferencias prohibidas

| Diferencia | Estado |
|---|---|
| schema local reducido | prohibido |
| `CompilationBundle` sin `uncertainty_map` | prohibido |
| `ontology_snapshot` parcial | prohibido |
| `relations.provenance` como strings | prohibido |
| predicados/relaciones retirados | prohibido |
| LLM libre como compiler primario | prohibido |
| benchmark sin fixture replay | prohibido |
