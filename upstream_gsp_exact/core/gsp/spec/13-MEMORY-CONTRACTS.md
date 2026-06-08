---
title: "13 — Contratos de memoria y contexto"
scope: memory layer, context engineering, task projection
date: 2026-04-12
---

# 13 — Contratos de memoria y contexto

Este documento define los schemas formales de la capa de memoria, el context compiler y el task projector. Complementa [`04-CONTRACTS.md`](04-CONTRACTS.md) que cubre retrieval y compilation.

---

## 1. MemoryNote

Unidad atómica de memoria persistida.

```yaml
MemoryNote:
  memory_id: string
  memory_kind: enum[fact, preference, constraint, goal,
                     plan, decision, note, profile, entity_state]
  scope: enum[session, user, project, task, org, workspace]
  visibility: enum[public, private, confidential]
  content:
    text: string
    structured: optional[object]     # datos tipados si aplica
    frame_ref: optional[string]      # referencia al frame de CompilationBundle
    entity_refs: optional[list[string]]
  source: enum[user, tool, compiler, llm, operator]
  provenance:
    origin_request_id: optional[string]
    evidence_ids: optional[list[string]]
    compilation_version: optional[string]
  confidence: float
  epistemic_status: enum[observed, inferred, reported, user_stated, hypothesis, negated, conflicted, retracted]
  temporal:
    created_at: datetime
    valid_from: optional[datetime]
    valid_to: optional[datetime]
    expires_at: optional[datetime]
  lifecycle:
    status: enum[active, superseded, retracted, expired, pending_review]
    superseded_by: optional[string]
    retracted_by: optional[string]
    retraction_reason: optional[string]
  tags: optional[list[string]]
```

### Invariantes

1. `memory_id` es globalmente único.
2. Si `status = superseded`, `superseded_by` **MUST** ser no nulo.
3. Si `status = retracted`, `retraction_reason` **MUST** ser no nulo.
4. Solo notas con `status = active` se inyectan en contexto.
5. `confidence` refleja confianza en la nota, no en la evidencia original.

---

## 2. MemoryWriteProposal

Propuesta de escritura en memoria. Debe pasar por el write path antes de convertirse en `MemoryNote`.

```yaml
MemoryWriteProposal:
  proposal_id: string
  source: enum[user, tool, compiler, llm, operator]
  scope: enum[session, user, project, task, org, workspace]
  memory_kind: enum[fact, preference, constraint, goal,
                     plan, decision, note, profile, entity_state]
  payload:
    text: string
    structured: optional[object]
    frame_ref: optional[string]
  provenance:
    origin_request_id: string
    evidence_ids: optional[list[string]]
    actor_id: string
  confidence: float
  supersedes: optional[list[string]]     # memory_ids a superseder
  expires_at: optional[datetime]
  requires_human_review: bool
  justification: string
```

---

## 3. MemoryCommit

Resultado del write path. Puede representar aceptación, rechazo o revisión pendiente sin perder trazabilidad.

```yaml
MemoryCommit:
  commit_id: string
  proposal_id: string
  memory_id: string                       # id de la MemoryNote creada
  status: enum[accepted, rejected, pending_review]
  rejection_reason: optional[string]
  superseded_ids: optional[list[string]]  # notas marcadas como supersedidas
  committed_at: datetime
  committed_by: string
```

---

## 4. SupersessionRule

Regla de reemplazo de memoria.

```yaml
SupersessionRule:
  rule_id: string
  new_memory_id: string
  supersedes: list[string]
  reason: string
  source_authority: string
  resolution_method: enum[source_authority, freshness, human_override, policy]
  effective_from: datetime
```

---

## 5. ForgettingPolicy

Política de exclusión de memorias del contexto.

```yaml
ForgettingPolicy:
  policy_id: string
  scope: enum[session, user, project, task, org, workspace]
  rules:
    - condition: string              # e.g., "age > 90d AND access_count = 0"
      action: enum[exclude_from_injection, mark_expired, flag_for_review]
      priority: int
  decay_function:
    enabled: bool
    half_life_days: optional[int]
    factors: list[enum[age, access_frequency, scope_distance, confidence]]
  exceptions:
    - memory_kind: string            # e.g., "decision" nunca se olvida
      min_retention_days: int
```

---

## 6. AuthoritativeState

Verdad estructurada vigente para un sujeto y un scope.

```yaml
AuthoritativeState:
  state_id: string
  scope: enum[session, user, project, task, org, workspace]
  subject_ref: string
  state_kind: enum[entity_state, decision_state, policy_state, session_state, preference_state, access_state]
  content: object
  source_authority: string
  confidence: optional[float]
  provenance:
    source_request_id: optional[string]
    memory_ids: optional[list[string]]
    evidence_ids: optional[list[string]]
  effective_at: datetime
  expires_at: optional[datetime]
  lifecycle:
    status: enum[active, superseded, retracted, expired, pending_review]
    superseded_by: optional[string]
    retracted_by: optional[string]
    retraction_reason: optional[string]
```

---

## 7. SessionState

Estado de una sesión de agente.

```yaml
SessionState:
  session_id: string
  user_id: string
  scope: string                          # project_id, task_id, etc.
  task_id: optional[string]
  active_goal: optional[string]
  pending_goals: list[string]
  open_questions: list[string]
  working_memory_ref: string
  authoritative_state_ref: optional[string]
  tool_state: map[string, any]
  checkpoints:
    - checkpoint_id: string
      created_at: datetime
      state_snapshot_ref: string
      reason: string
  last_compaction_at: optional[datetime]
  last_memory_injection_at: optional[datetime]
  turn_count: int
  total_tokens_used: int
```

---

## 8. ContextPlan

Salida del context compiler. Define qué se inyecta al LLM final.

```yaml
ContextPlan:
  request_id: string
  session_id: string
  task_objective: string
  precedence_order:
    - policies
    - permissions
    - authoritative_state
    - durable_memory_notes
    - compilation_bundle
    - recent_turns
    - tool_results
    - working_memory
    - episodes
  token_budget:
    total: int
    reserved: int
    available: int
    per_block: map[string, int]
    actual_used: int
  blocks:
    - block_id: string
      source: enum[policy, acl, auth_state, memory, compilation,
                    conversation, tool_result, working_memory, episode]
      content_ref: string
      content_summary: optional[string]
      tokens: int
      priority: int
      was_compressed: bool
      compression_ratio: optional[float]
      injection_reason: string
  exclusions:
    - source_ref: string
      reason: string
      original_tokens: int
  compressions:
    - source_ref: string
      original_tokens: int
      compressed_tokens: int
      method: enum[summary, truncation, clearing, merge]
  unresolved_conflicts:
    - conflict_id: string
      source_a: string
      source_b: string
      nature: string
      resolution: enum[precedence, deferred, surfaced_to_llm]
  injection_trace: list[InjectionTrace]
```

---

## 9. InjectionTrace

Registro de una inyección individual al contexto.

```yaml
InjectionTrace:
  trace_id: string
  block_id: string
  source_type: string
  source_id: string
  memory_id: optional[string]
  evidence_id: optional[string]
  tokens: int
  reason: string
  priority: int
  was_compressed: bool
  timestamp: datetime
```

---

## 10. TaskProjectionRequest

Solicitud de proyección de tarea.

```yaml
TaskProjectionRequest:
  request_id: string
  task_type: enum[qa, planning, audit, compare, summarize, extract, verify]
  objective: string
  context_plan_ref: string
  compilation_bundle_ref: string
  user_query: string
  constraints: optional[list[string]]
  output_preferences: optional[object]
```

---

## 11. TaskProjectionBundle

Salida del task projector. Input directo del LLM final.

```yaml
TaskProjectionBundle:
  request_id: string
  task_type: enum[qa, planning, audit, compare, summarize, extract, verify]
  objective: string
  context_plan_ref: string
  profile: object
  injected_blocks:
    - block_id: string
      role: enum[instruction, evidence, memory, constraint, example]
      tokens: int
      source_ref: string
  mandatory_citations: list[string]
  abstention_policy:
    threshold: float
    current_confidence: float
    should_abstain: bool
    abstention_scope: optional[enum[total, partial]]
  uncertainty_notes:
    - frame_id: string
      issue: enum[conflicted, flagged, low_confidence, insufficient]
      description: string
  output_contract:
    format: enum[prose, structured, json, verdict_with_evidence]
    max_tokens: int
    required_fields: optional[list[string]]
    citation_format: optional[string]
```

---

## 12. EpisodicEvent

Entrada individual en el EpisodicEventLog.

```yaml
EpisodicEvent:
  event_id: string
  timestamp: datetime
  event_type: enum[preference_change, decision_approved, plan_modified,
                    conflict_resolved, tool_executed, evidence_invalidated,
                    memory_superseded, error_corrected, goal_completed,
                    session_started, session_ended, compaction_performed]
  actor: enum[user, system, tool, operator]
  scope: string
  payload: object
  provenance:
    request_id: optional[string]
    memory_ids: optional[list[string]]
    evidence_ids: optional[list[string]]
  related_events: optional[list[string]]
```

---

## 12. Diagrama de flujo completo de contratos

```text
RetrievalRequest
      ↓
  [Retrieval/RAG]
      ↓
EvidenceBundle ──────────────────────────────────────────────────┐
      ↓                                                          │
SemanticCompilationRequest                                       │
      ↓                                                          │
  [micro-extractor] → CandidateBundle                            │
      ↓                                                          │
  [canonical compiler]                                           │
      ↓                                                          │
  [relation/validation]                                          │
      ↓                                                          │
CompilationBundle ──────────────────┐                            │
      │                             │                            │
      ├─→ MemoryWriteProposal       │                            │
      │     ↓                       │                            │
      │   MemoryCommit              │                            │
      │     ↓                       │                            │
      │   MemoryNote ──→ Stores     │                            │
      │                             ↓                            │
      │            ┌────────────────────────────┐                │
      │            │  Context Compiler          │                │
      │            │                            │                │
      │            │  ← AuthoritativeState      │                │
      │            │  ← MemoryNotes (relevant)  │                │
      │            │  ← CompilationBundle       │←───────────────┘
      │            │  ← Conversation            │
      │            │  ← Tool results            │
      │            │  ← WorkingMemory           │
      │            │  ← EpisodicEvents          │
      │            │                            │
      │            │  → ContextPlan             │
      │            └────────────┬───────────────┘
      │                         ↓
      │            TaskProjectionRequest
      │                         ↓
      │            [Task Projector]
      │                         ↓
      │            TaskProjectionBundle
      │                         ↓
      │                   LLM Final
      │                         │
      └─── CompilationFeedback ←┘
              (optional loop)
```
