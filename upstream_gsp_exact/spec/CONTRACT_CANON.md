
# CONTRACT_CANON

## Regla dura

- `spec/CONTRACT_CANON.md` es la única fuente de verdad del canon raíz de `Plataforma/`.
- `schemas/schema-registry.json` publica mecánicamente este mismo canon y, en `http_auxiliary`, los contratos HTTP auxiliares que cierran superficies ya publicadas.
- `README.md` y `MASTER_CANONICO.md` solo publican este mismo canon; no pueden ampliarlo, reducirlo ni renombrarlo.
- `core/gsp/openapi/gsp-control-plane.openapi.yaml` y `openapi/plataforma-control-plane.openapi.yaml` **MUST** publicar el mismo set de **core canonical contracts** y el mismo set de **core HTTP auxiliary contracts** en `components.schemas`.

## Core canónico

| Contrato | Path |
|---|---|
| `RetrievalRequest` | `core/gsp/schemas/retrieval.request.schema.json` |
| `EvidenceBundle` | `core/gsp/schemas/evidence.bundle.schema.json` |
| `SemanticCompilationRequest` | `core/gsp/schemas/semantic-compilation.request.schema.json` |
| `OntologySnapshot` | `core/gsp/schemas/ontology.snapshot.schema.json` |
| `CandidateBundle` | `core/gsp/schemas/candidate.bundle.schema.json` |
| `CompilationBundle` | `core/gsp/schemas/compilation.bundle.schema.json` |
| `ValidationReport` | `core/gsp/schemas/validation.report.schema.json` |
| `UncertaintyMap` | `core/gsp/schemas/uncertainty.map.schema.json` |
| `CompilationFeedback` | `core/gsp/schemas/compilation.feedback.schema.json` |
| `MemoryWriteProposal` | `core/gsp/schemas/memory.write.proposal.schema.json` |
| `MemoryCommit` | `core/gsp/schemas/memory.commit.schema.json` |
| `ContextPlanRequest` | `core/gsp/schemas/context.plan.request.schema.json` |
| `ContextPlan` | `core/gsp/schemas/context.plan.schema.json` |
| `TaskProjectionRequest` | `core/gsp/schemas/task.projection.request.schema.json` |
| `TaskProjectionBundle` | `core/gsp/schemas/task.projection.bundle.schema.json` |
| `SessionState` | `core/gsp/schemas/session.state.schema.json` |
| `Checkpoint` | `core/gsp/schemas/checkpoint.schema.json` |
| `RestoreRequest` | `core/gsp/schemas/restore.request.schema.json` |

## Core HTTP auxiliary contracts

| Contrato | Path |
|---|---|
| `CheckpointCreateRequest` | `core/gsp/schemas/checkpoint.create.request.schema.json` |
| `ErrorEnvelope` | `core/gsp/schemas/common.schema.json#/$defs/errorEnvelope` |

## Vertical agente

| Contrato | Path |
|---|---|
| `AgentPipelineInputEnvelope` | `verticals/agent/shared/schemas/AgentPipelineInputEnvelope.json` |
| `PolicyContext` | `verticals/agent/shared/schemas/PolicyContext.json` |
| `PolicyRegistry` | `verticals/agent/shared/schemas/PolicyRegistry.json` |
| `WorkspaceReference` | `verticals/agent/shared/schemas/WorkspaceReference.json` |
| `FileReference` | `verticals/agent/shared/schemas/FileReference.json` |
| `FolderReference` | `verticals/agent/shared/schemas/FolderReference.json` |
| `ConnectorReference` | `verticals/agent/shared/schemas/ConnectorReference.json` |
| `TaskPacket` | `verticals/agent/shared/schemas/TaskPacket.json` |
| `FinalAnswerEnvelope` | `verticals/agent/shared/schemas/FinalAnswerEnvelope.json` |
| `VerifierReport` | `verticals/agent/shared/schemas/VerifierReport.json` |
| `PipelineAgentOutputEnvelope` | `verticals/agent/shared/schemas/PipelineAgentOutputEnvelope.json` |
| `ActionSuggestion` | `verticals/agent/shared/schemas/ActionSuggestion.json` |

## Vertical agente — HTTP auxiliary product surface contracts

| Contrato | Path |
|---|---|
| `WorkspacePatchRequest` | `verticals/agent/shared/schemas/WorkspacePatchRequest.json` |
| `GmailDraftCreateRequest` | `verticals/agent/shared/schemas/GmailDraftCreateRequest.json` |

## Vertical trading MT5

| Contrato | Path |
|---|---|
| `MT5TerminalState` | `verticals/trading_mt5/schemas/MT5TerminalState.json` |
| `MarketSnapshot` | `verticals/trading_mt5/schemas/MarketSnapshot.json` |
| `AccountState` | `verticals/trading_mt5/schemas/AccountState.json` |
| `PositionState` | `verticals/trading_mt5/schemas/PositionState.json` |
| `ExecutionIntent` | `verticals/trading_mt5/schemas/ExecutionIntent.json` |
| `RiskDecision` | `verticals/trading_mt5/schemas/RiskDecision.json` |
| `OrderCheckReport` | `verticals/trading_mt5/schemas/OrderCheckReport.json` |
| `ExecutionReport` | `verticals/trading_mt5/schemas/ExecutionReport.json` |
| `TradingErrorEnvelope` | `verticals/trading_mt5/schemas/TradingErrorEnvelope.json` |

## Proyecciones derivadas

| Contrato | Path |
|---|---|
| `EvidenceBatch` | `verticals/agent/shared/schemas/EvidenceBatch.json` |
| `AtomizedEvidence` | `verticals/agent/shared/schemas/AtomizedEvidence.json` |
| `PredicateGraph` | `verticals/agent/shared/schemas/PredicateGraph.json` |

## Adapter boundaries

- `EvidenceBundle -> EvidenceBatch`
- `CompilationBundle -> PredicateGraph`
- `TaskProjectionBundle -> TaskPacket`
- `ActionSuggestion -> trading_mt5` es la **única frontera upstream directa** hacia MT5 cuando la acción implique inspección del terminal, chequeo o envío de órdenes.
- `TaskPacket` permanece como proyección vertical del agente y **no** cruza directamente a `trading_mt5`.
