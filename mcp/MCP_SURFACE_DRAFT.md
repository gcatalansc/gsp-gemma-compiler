# MCP Surface Draft — Deferred Phase

## Status

Deferred. The MVP must expose CLI first. MCP is added only after artifacts and harnesses are stable.

## Tool candidates

| Tool | Input | Output |
|---|---|---|
| `gsp.retrieve` | `RetrievalRequest` | `EvidenceBundle` |
| `gsp.compile` | `SemanticCompilationRequest` | `CompilationBundle` |
| `gsp.validate` | `CompilationBundle` | `ValidationReport` |
| `gsp.project` | `TaskProjectionRequest` | `TaskProjectionBundle` |
| `gsp.benchmark` | `BenchmarkRequest` | `BenchmarkReport` |

## Rule

No MCP tool may expose canonical GSP output as opaque free text. Every canonical artifact must have typed JSON output and schema validation.


## current package typed upstream contract rule

All MCP tools are drafts only until they can expose exact upstream schemas as input/output contracts. A tool such as `gsp.compile` must not return free-form markdown or a local reduced JSON object. It must return an object compatible with `upstream_gsp_exact/core/gsp/schemas/compilation.bundle.schema.json` and companion `ValidationReport`/`UncertaintyMap` references.
