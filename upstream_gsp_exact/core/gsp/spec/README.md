---
title: "Grounded Semantic Pipeline — Especificación técnica unificada"
date: 2026-04-12
codename: GSP
---

# Grounded Semantic Pipeline (GSP)

## Propósito de este documento

Este repositorio contiene la **especificación técnica unificada** de un pipeline de procesamiento de información diseñado para transformar consultas arbitrarias en conocimiento estructurado, auditable y razonablemente correcto.

El pipeline cubre desde la recuperación de evidencia cruda hasta la compilación semántica validada, lista para consumo por un LLM final o por cualquier sistema downstream que necesite una base de hechos fiable.

## Tesis central

> **La calidad de un sistema basado en LLM no se mide por la potencia del modelo final, sino por la calidad de la base operativa de razonamiento que recibe.**

Este pipeline existe para construir esa base. No para "responder preguntas", sino para **encontrar, curar, estructurar, validar y entregar evidencia compilada** de forma que el razonamiento posterior sea auditable, reproducible y robusto.

## Arquitectura de alto nivel

```text
Query / User Input
  ↓
┌─────────────────────────────────────────────┐
│  CAPA 1 — RETRIEVAL / RAG                   │
│  → EvidenceBundle                           │
└──────────────────┬──────────────────────────┘
                   ↓
┌─────────────────────────────────────────────┐
│  CAPA 2 — SEMANTIC COMPILATION              │
│  → CompilationBundle                        │
└──────────────────┬──────────────────────────┘
                   ↓
┌─────────────────────────────────────────────┐
│  CAPA 3 — MEMORY / CONTEXT RUNTIME          │
│                                             │
│  Memory Layer (stores + write path)         │
│  Context Compiler (budget + assembly)       │
│  Task Projector (profiles + abstention)     │
│  → TaskProjectionBundle                     │
└──────────────────┬──────────────────────────┘
                   ↓
┌─────────────────────────────────────────────┐
│  CAPA 4 — LLM / TOOL EXECUTION             │
│                                             │
│  Agent Runtime (sessions + checkpoints)     │
│  → Response                                 │
└─────────────────────────────────────────────┘
```

## Estructura del repositorio

| Fichero | Contenido |
|---|---|
| [`README.md`](README.md) | Este documento: visión general, tesis, arquitectura |
| [`01-ARCHITECTURE.md`](01-ARCHITECTURE.md) | Arquitectura unificada: principios, límites, flujo de datos, contratos inter-módulo |
| [`02-RETRIEVAL-RAG.md`](02-RETRIEVAL-RAG.md) | Especificación completa del módulo Retrieval / RAG |
| [`03-SEMANTIC-COMPILATION.md`](03-SEMANTIC-COMPILATION.md) | Especificación completa de la capa Semantic Compilation |
| [`04-CONTRACTS.md`](04-CONTRACTS.md) | Contratos de datos: schemas YAML de interfaces Retrieval + Compilation |
| [`05-EVALUATION.md`](05-EVALUATION.md) | Framework de evaluación: métricas retrieval/compilation, SLOs, benchmarks |
| [`06-SECURITY.md`](06-SECURITY.md) | Modelo de amenazas y controles de seguridad/robustez end-to-end |
| [`07-ANTI-PATTERNS.md`](07-ANTI-PATTERNS.md) | Anti-patrones consolidados con diagnóstico y remediación |
| [`08-REFERENCES.md`](08-REFERENCES.md) | Base bibliográfica unificada con anotaciones |
| [`09-IMPLEMENTATION-GUIDE.md`](09-IMPLEMENTATION-GUIDE.md) | Dependencias técnicas entre capas: contratos, operadores, validadores y superficies |
| [`10-MEMORY-ARCHITECTURE.md`](10-MEMORY-ARCHITECTURE.md) | Arquitectura de memoria: stores, write path, lifecycle, scopes |
| [`11-CONTEXT-ENGINEERING.md`](11-CONTEXT-ENGINEERING.md) | Context engineering: budgeting, trimming, compression, injection |
| [`12-TASK-PROJECTION.md`](12-TASK-PROJECTION.md) | Task projection: perfiles por tarea, abstención, citación, output contract |
| [`13-MEMORY-CONTRACTS.md`](13-MEMORY-CONTRACTS.md) | Contratos de datos: schemas YAML de memoria, contexto, task projection |
| [`14-MEMORY-EVALUATION.md`](14-MEMORY-EVALUATION.md) | Evaluación de memoria multi-turn: métricas, benchmarks, SLOs |
| [`15-AGENT-RUNTIME.md`](15-AGENT-RUNTIME.md) | Agent runtime: sessions, checkpoints, tool state, resume, recovery |
| [`16-EXECUTABLE-CONTRACTS.md`](16-EXECUTABLE-CONTRACTS.md) | Contratos ejecutables: JSON Schema, OpenAPI, compatibilidad y codegen |
| [`17-DETERMINISTIC-OPERATORS.md`](17-DETERMINISTIC-OPERATORS.md) | Operadores deterministas: scoring, packing, supersession, abstention, context assembly |
| [`18-TRANSACTION-AND-CONCURRENCY.md`](18-TRANSACTION-AND-CONCURRENCY.md) | Semántica transaccional: idempotencia, ordering, consistency, rollback, outbox |
| [`19-CONFORMANCE-SUITE.md`](19-CONFORMANCE-SUITE.md) | Conformance de frontera: goldens, metamorphic tests, chaos, criterios críticos de conformance |
| [`20-GOVERNANCE-AND-OPERATIONS.md`](20-GOVERNANCE-AND-OPERATIONS.md) | Gobernanza y operación: retention, redaction, incidents, backfills, observabilidad |
| [`21-CODEX-EXECUTION-PROFILE.md`](21-CODEX-EXECUTION-PROFILE.md) | Perfil estructural de consumo: superficies primarias, partición del árbol, mutabilidad coordinada |
| [`22-MCP-AND-TOOLING.md`](22-MCP-AND-TOOLING.md) | MCP y superficie de herramientas: resources, prompts, tools, approvals |
| [`23-REFERENCE-REPOSITORY.md`](23-REFERENCE-REPOSITORY.md) | Topología estructural de referencia del árbol |
| [`GLOSSARY.md`](GLOSSARY.md) | Glosario canónico de términos técnicos |
| `../schemas/` | Contratos ejecutables en JSON Schema Draft 2020-12 |
| `../ontology/` | Snapshots ontológicos, shapes SHACL, reglas y perfil RDF persistente |
| `../openapi/` | Superficie control-plane OpenAPI 3.1 |
| `../fixtures/` | Fixtures de contratos y goldens E2E |
| `../AGENTS.md` | Invariantes estructurales del núcleo GSP |

## Convenciones

### Terminología RFC

En todos los documentos se usa terminología RFC 2119:

- **MUST** / **MUST NOT** — obligatorio / prohibido.
- **SHOULD** / **SHOULD NOT** — recomendado fuerte / desaconsejado fuerte.
- **MAY** — opcional.

### Identificadores de referencia

- `[R##]` — referencias del módulo Retrieval / RAG.
- `[SC##]` — referencias de la capa Semantic Compilation.
- `[GSP##]` — referencias transversales al pipeline unificado.

### Principio de estabilidad

Las decisiones arquitectónicas de esta especificación no dependen de una técnica o modelo puntual. Se apoyan en convergencias empíricas maduras:

- **Retrieval**: chunking con estructura + retrieval híbrido + reranking + curation + corrective loops + seguridad + observabilidad.
- **Compilation**: schema-driven extraction + ontology-first compilation + qualifiers + provenance + declarative validation + conflict surfacing.

Donde se citan preprints 2026, se usan como evidencia direccional, no como consenso histórico cerrado.

## Cómo leer esta especificación

1. Comenzar por [`01-ARCHITECTURE.md`](01-ARCHITECTURE.md) para entender el flujo completo y los principios compartidos.
2. Leer [`02-RETRIEVAL-RAG.md`](02-RETRIEVAL-RAG.md) y [`03-SEMANTIC-COMPILATION.md`](03-SEMANTIC-COMPILATION.md) como las capas 1 y 2.
3. Leer [`10-MEMORY-ARCHITECTURE.md`](10-MEMORY-ARCHITECTURE.md), [`11-CONTEXT-ENGINEERING.md`](11-CONTEXT-ENGINEERING.md), [`12-TASK-PROJECTION.md`](12-TASK-PROJECTION.md) y [`15-AGENT-RUNTIME.md`](15-AGENT-RUNTIME.md) como la capa 3.
4. Consultar [`04-CONTRACTS.md`](04-CONTRACTS.md) y [`13-MEMORY-CONTRACTS.md`](13-MEMORY-CONTRACTS.md) como referencia de las interfaces narrativas.
5. Usar [`16-EXECUTABLE-CONTRACTS.md`](16-EXECUTABLE-CONTRACTS.md), `../schemas/` y `../openapi/` como forma ejecutable de esos contratos.
6. Leer [`17-DETERMINISTIC-OPERATORS.md`](17-DETERMINISTIC-OPERATORS.md) y [`18-TRANSACTION-AND-CONCURRENCY.md`](18-TRANSACTION-AND-CONCURRENCY.md) para las reglas exactas de decisión y consistencia.
7. Usar [`05-EVALUATION.md`](05-EVALUATION.md), [`14-MEMORY-EVALUATION.md`](14-MEMORY-EVALUATION.md) y [`19-CONFORMANCE-SUITE.md`](19-CONFORMANCE-SUITE.md) para métricas, suites y criterios críticos de conformance.
8. [`06-SECURITY.md`](06-SECURITY.md), [`07-ANTI-PATTERNS.md`](07-ANTI-PATTERNS.md) y [`20-GOVERNANCE-AND-OPERATIONS.md`](20-GOVERNANCE-AND-OPERATIONS.md) cubren la operación segura.
9. [`09-IMPLEMENTATION-GUIDE.md`](09-IMPLEMENTATION-GUIDE.md), [`21-CODEX-EXECUTION-PROFILE.md`](21-CODEX-EXECUTION-PROFILE.md), [`22-MCP-AND-TOOLING.md`](22-MCP-AND-TOOLING.md), [`23-REFERENCE-REPOSITORY.md`](23-REFERENCE-REPOSITORY.md) y `../AGENTS.md` cubren dependencias, particiones y superficies auxiliares del árbol.
10. [`GLOSSARY.md`](GLOSSARY.md) resuelve ambigüedades terminológicas.

## Licencia y uso

Especificación técnica de uso interno. Diseñada para consumo y evolución controlada del árbol documental.
