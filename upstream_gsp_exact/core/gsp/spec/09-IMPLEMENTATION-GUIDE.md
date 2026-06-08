---
title: "09 — Dependencias técnicas entre capas"
scope: dependencias entre contratos, operadores, validadores y superficies
---

# 09 — Dependencias técnicas entre capas

## 0. Tesis

Este documento fija el cierre técnico mínimo entre contratos, operadores, persistencia y superficies publicadas del núcleo GSP.

## 1. Núcleo mínimo común

Todo cierre de frontera depende simultáneamente de:

- contratos narrativos en `04-CONTRACTS.md` y `13-MEMORY-CONTRACTS.md`;
- schemas ejecutables en `core/gsp/schemas/`;
- superficie pública en `core/gsp/openapi/gsp-control-plane.openapi.yaml` cuando la frontera es HTTP/JSON;
- fixtures en `core/gsp/fixtures/`;
- operadores deterministas en `17-DETERMINISTIC-OPERATORS.md`;
- semántica transaccional en `18-TRANSACTION-AND-CONCURRENCY.md`.

## 2. Cadena Retrieval / RAG

```text
parser estructural
 -> chunking con jerarquía
 -> índices sparse / dense / metadata
 -> routing y candidate generation
 -> fusión y reranking
 -> evidence curation / packing
 -> EvidenceBundle
```

Invariantes:

- cada item de evidencia conserva provenance;
- ACL y filtros de fuente se aplican antes del ranking final;
- el empaquetado minimiza longitud sin perder cobertura crítica.

## 3. Cadena Semantic Compilation

```text
evidence normalization
 -> mention spotting
 -> typing / trigger detection
 -> role assembly
 -> structured-output repair
 -> CandidateBundle
 -> lexical normalization
 -> clustering / coreference
 -> entity linking
 -> predicate mapping
 -> frame compilation
 -> conservative merge
 -> CompilationBundle
```

Invariantes:

- `CandidateBundle` conserva spans y tipado candidatos;
- `CompilationBundle` conserva provenance, qualifiers y estado epistemológico;
- ninguna fusión elimina conflicto, temporalidad o modalidad.

## 4. Cadena Memory / Context / Runtime

```text
MemoryWriteProposal
 -> conflict resolution
 -> MemoryCommit
 -> durable stores + indexes
 -> ContextPlan
 -> TaskProjectionBundle
 -> SessionState / Checkpoint / Restore
```

Invariantes:

- el write path es append-only a nivel de historial;
- la compacción de contexto no borra trazabilidad;
- runtime, checkpoint y restore respetan ordering e idempotencia.

## 5. Superficies de evaluación y seguridad

Las verificaciones técnicas se apoyan en:

- `05-EVALUATION.md`;
- `06-SECURITY.md`;
- `14-MEMORY-EVALUATION.md`;
- `19-CONFORMANCE-SUITE.md`;
- `20-GOVERNANCE-AND-OPERATIONS.md`;
- `22-MCP-AND-TOOLING.md`.

## 6. Invariantes transversales

- schema-first para toda interfaz estructurada;
- fixtures válidos e inválidos alineados con cada contrato;
- OpenAPI literal cuando la frontera sea pública;
- provenance obligatoria de extremo a extremo;
- `patch_log` y eventos de memoria sin borrado histórico;
- ausencia de deriva entre prosa, schema y superficie publicada.
