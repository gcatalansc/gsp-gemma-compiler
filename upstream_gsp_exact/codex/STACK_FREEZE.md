# STACK_FREEZE

## Regla rectora

La materialización usa una sola baseline inicial por módulo. Las variantes declaradas no son defaults, no compiten con la baseline inicial y solo pueden activarse mediante configuración explícita, reporte trazado y aprobación humana cuando generen efectos externos.

La baseline preserva las capacidades publicadas por `spec/RETRIEVAL_RAG.md` y `spec/SEMANTIC_COMPILATION.md`. Está prohibido reducir Retrieval/RAG a `top-k` plano, vector DB simple o BM25 aislado. Está prohibido reducir Semantic Compilation a JSON sin RDF, SHACL, reglas, provenance y validación semántica.

## Baseline técnica común

| Componente | Baseline default | Variantes no-default | Motivo | Pass/fail materializativo |
|---|---|---|---|---|
| lenguaje_runtime | Python `>=3.12,<3.13` | otros runtimes | unificar CLI, codegen, validación y workers locales | falla si el repo implementado usa otro runtime como default |
| framework_http | FastAPI sobre ASGI | Flask, Django, otros frameworks HTTP | OpenAPI-first con handlers handwritten y tipados | falla si una surface pública se expone fuera de FastAPI/ASGI como default |
| persistencia_transaccional | SQLite WAL local | PostgreSQL | baseline de un solo host con outbox local reproducible | falla si el arranque local requiere PostgreSQL |
| cola_outbox | outbox transaccional SQLite + worker local | broker externo | preservar atomicidad local sin infraestructura extra | falla si un comando inicial exige Redis, RabbitMQ, Kafka o broker externo |
| validación_contractual | JSON Schema Draft 2020-12 + OpenAPI 3.1 + YAML parse | validadores ad hoc | contratos ejecutables y auditables | falla si un schema/OpenAPI no se valida antes del cierre del slice |
| codegen | `datamodel-code-generator` + `openapi-python-client` invocados solo por `codegen` | generadores alternativos | separar generación mutante de validación read-only | falla si `validate` genera artefactos |
| bridge_mt5 | `python_terminal_bridge` con paquete oficial MetaTrader5 | MQL5 bridge, WebRequest, sockets | materialización local controlada y reversible | falla si `simulation` inicial depende de bridge no default |
| secret_storage | OS keyring en `local`, `file_stub` en `ci` | variables de entorno | separar secretos reales de stubs de CI | falla si `local` usa secreto plano o `ci` usa secreto real requerido |
| despliegue_inicial | un host local con control plane, worker, storage local y terminal MT5 opcional | distribuido/multi-host | minimizar inferencia inicial de infraestructura | falla si el primer slice requiere despliegue distribuido |

## Baseline Retrieval/RAG

| Submódulo | Baseline default | Variantes no-default | Motivo | Pass/fail materializativo |
|---|---|---|---|---|
| `gsp_retrieval.lexical_index` | SQLite FTS5/BM25 con campos `doc_id`, `chunk_id`, `section_path`, `source_uri`, `acl_scope`, `trust_tier`, `updated_at` | SPLADE o learned sparse | BM25 preserva exact-match; SPLADE queda como escalado | falla si no existe índice lexical o si no conserva metadata mínima |
| `gsp_retrieval.dense_embedding` | BGE-M3-compatible local embedding provider con normalización de vectores y cache por hash de chunk | E5 multilingual, proveedor remoto | baseline multilingüe y robusta sin servicio externo obligatorio | falla si dense retrieval queda deshabilitado en el core |
| `gsp_retrieval.vector_index` | Qdrant local single-node o índice FAISS persistente con metadata filters equivalentes | servicio vectorial remoto | soportar búsqueda semántica con filtros ACL/freshness | falla si el índice vectorial no filtra por ACL antes del packing |
| `gsp_retrieval.multivector_index` | no-default: ColBERT-style late interaction documentado y aislado bajo feature flag | otros late-interaction | conservar ruta de máxima calidad sin obligarla en el arranque | falla si se presenta como default rival o si reemplaza al híbrido base |
| `gsp_retrieval.reranker` | cross-encoder reranker local sobre `top_30..100` | listwise reranker, LLM reranker gateado | reranking neural requerido en corpora no triviales | falla si el packer consume solo top-k sin rerank |
| `gsp_retrieval.metadata_acl_index` | índice relacional SQLite para ACL, freshness, trust, tenant y versión | motor externo de metadata | ACL-before-rank y provenance verificable | falla si ACL se aplica después del ranking final |
| `gsp_retrieval.fusion_policy` | RRF cuando no existe devset; learned convex fusion solo con calibración trazada | dense-only, sparse-only | preservar retrieval híbrido | falla si una query general usa un solo canal por default |
| `gsp_retrieval.evidence_packer` | packer coverage/diversity/sufficiency-aware con provenance por evidence item | concatenación top-k | contexto mínimo suficiente, no top-k plano | falla si no emite `EvidenceBundle` con sufficiency/conflict flags |

## Baseline Semantic Compilation

| Submódulo | Baseline default | Variantes no-default | Motivo | Pass/fail materializativo |
|---|---|---|---|---|
| `gsp_compilation.json_ir` | IR JSON validada con JSON Schema 2020-12 y patch log JSON Patch | IR libre no tipada | runtime auditable y validable | falla si los frames no validan contra schema |
| `gsp_compilation.rdf_projection` | RDF dataset con named graphs mediante RDFLib | graph DB externo | statement-level metadata y proyección interoperable | falla si no existe proyección RDF para frames aceptados |
| `gsp_compilation.shacl_engine` | pySHACL para shapes y constraints | engine SHACL externo | validación estructural de grafo | falla si SHACL queda omitido o reemplazado por checks superficiales |
| `gsp_compilation.owl_rules_engine` | `owlrl` + reglas declarativas equivalentes a OWL RL/SHACL Rules | reasoner externo | inferencia limitada, auditable y reversible | falla si inferencias se mezclan con hechos observados |
| `gsp_compilation.provenance_store` | PROV-O proyectado en RDF + tabla append-only SQLite de eventos de compilación | store externo | trazabilidad de evidencia, fuente, span y versión | falla si un frame aceptado no conserva provenance |
| `gsp_compilation.graph_validation_runtime` | cascada JSON Schema -> SHACL -> reglas -> verifier semántico gateado | LLM judge único | validación más rígida que representación | falla si la aceptación depende de un único prompt |
| `gsp_compilation.contradiction_scan` | búsqueda local/corpus-level de contradicciones con clusters trazados | sin contradiction scan | conflicto explícito, no overwrite silencioso | falla si conflictos no generan estado `conflicted` o reporte |

## Dependencias mínimas del scaffold

La política de dependencias se fija en `codex/BOOTSTRAP_REPO.md`. Los rangos allí publicados son la base reproducible del primer repo. Cualquier dependencia adicional debe aparecer en el reporte del slice que la introduce y no puede reemplazar un default congelado sin declararse variante no-default.

## Reglas duras

- No abrir una segunda baseline rival.
- No mezclar SQLite y PostgreSQL como defaults simultáneos.
- No cambiar el bridge MT5 por defecto dentro del slice `04_trading_mt5`.
- No generar server stubs como fuente de verdad; los handlers siguen siendo handwritten.
- `generated/` se regenera solo mediante `codegen --slice <slice>`.
- `apps/`, `libs/`, `tests/` y `tools/` son handwritten.
- `reports/`, `scorecards/` y `runtime/state/` son outputs de ejecución o estado runtime.

## Perfil operativo inicial

- `apps/control_plane` concentra las superficies HTTP publicadas.
- Un worker local procesa outbox, replay y reports.
- `runtime/config/runtime-config.local.json` es el único archivo local requerido al arranque.
- El modo MT5 por defecto es `simulation`.
- `paper` y `live` son variantes no-default con aprobación humana y configuración explícita.
