---
title: "12 — Task Projection"
scope: pre-LLM, response grounding
date: 2026-04-12
upstream: ContextPlan (11-CONTEXT-ENGINEERING.md), CompilationBundle (03-SEMANTIC-COMPILATION.md)
downstream: LLM Final / Tool Execution
---

# 12 — Task Projection

## 0. Tesis

No basta con producir un `CompilationBundle` y un `ContextPlan`. Falta especificar **cómo una tarea concreta los consume** para producir una respuesta grounded, citable y con abstención calibrada.

Task Projection es la capa que transforma un `ContextPlan` ensamblado en un **`TaskProjectionBundle`** optimizado para el tipo de tarea, con reglas de citación, abstención, uncertainty surfacing y output contract.

---

## 1. Principios normativos

1. El task projector **MUST** adaptar el prompt final al tipo de tarea. Un `qa` no necesita el mismo formato que un `audit` o un `compare`.

2. Toda respuesta del LLM final **SHOULD** ser trazable hasta bloques del `ContextPlan`. El task projector define qué citaciones son obligatorias.

3. El task projector **MUST** definir una **política de abstención**: bajo qué condiciones el LLM debe declarar "no sé" o "insuficiente evidencia" en lugar de generar una respuesta.

4. El task projector **MUST** surfacear uncertainty explícitamente. Si el `CompilationBundle` tiene frames `conflicted` o `flagged`, eso debe reflejarse en las instrucciones al LLM.

5. El task projector **MUST NOT** inyectar frames con `final_status = rejected` como contexto para responder.

6. El task projector **SHOULD** incluir un `output_contract` que define estructura, formato y restricciones de la respuesta esperada.

---

## 2. Perfiles por tipo de tarea

### 2.1 QA (Question Answering)

```yaml
profile: qa
objective: Responder una pregunta específica con evidencia.
evidence_mode: focused         # solo frames relevantes
citation_policy: mandatory     # cada claim cita su fuente
abstention_threshold: 0.6      # si retrieval_confidence < 0.6, abstener
conflict_policy: surface       # si hay conflicto, mencionarlo
output_format: prose           # respuesta en texto
max_output_tokens: 500
```

### 2.2 Audit

```yaml
profile: audit
objective: Verificar conformidad contra criterios.
evidence_mode: exhaustive      # incluir toda evidencia relevante
citation_policy: mandatory_per_criterion
abstention_threshold: 0.8      # exigente
conflict_policy: flag_all      # todo conflicto es relevante
output_format: structured      # matriz o tabla
max_output_tokens: 2000
```

### 2.3 Compare

```yaml
profile: compare
objective: Comparar dos o más entidades/opciones.
evidence_mode: balanced        # evidencia para cada entidad
citation_policy: per_entity
abstention_threshold: 0.5
conflict_policy: surface_if_material
output_format: structured      # tabla comparativa
max_output_tokens: 1500
```

### 2.4 Planning

```yaml
profile: planning
objective: Producir un plan de acción.
evidence_mode: constraint_focused  # restricciones, dependencias
citation_policy: on_constraints
abstention_threshold: 0.4
conflict_policy: conservative  # no planificar sobre conflictos no resueltos
output_format: structured      # lista de pasos / timeline
max_output_tokens: 2000
```

### 2.5 Summarize

```yaml
profile: summarize
objective: Resumir información.
evidence_mode: comprehensive
citation_policy: optional
abstention_threshold: 0.3
conflict_policy: mention
output_format: prose
max_output_tokens: 1000
```

### 2.6 Extract

```yaml
profile: extract
objective: Extraer datos estructurados.
evidence_mode: targeted
citation_policy: per_field
abstention_threshold: 0.7
conflict_policy: flag_per_field
output_format: json
max_output_tokens: 1000
```

### 2.7 Verify

```yaml
profile: verify
objective: Verificar veracidad de un claim.
evidence_mode: adversarial     # buscar evidencia a favor y en contra
citation_policy: mandatory
abstention_threshold: 0.8      # exigente
conflict_policy: surface_all
output_format: verdict_with_evidence
max_output_tokens: 800
```

---

## 3. Política de abstención

### 3.1 Cuándo abstener

El LLM **SHOULD** abstenerse de responder (total o parcialmente) cuando:

- `evidence_sufficiency = insufficient` en el `EvidenceBundle`.
- `retrieval_confidence` < `abstention_threshold` del perfil.
- Todos los frames relevantes tienen `final_status = flagged` o `rejected`.
- El `CompilationBundle` tiene `validation.status = fail`.
- No hay frames que cubran la pregunta central.

### 3.2 Formas de abstención

- **Total**: "No tengo evidencia suficiente para responder."
- **Parcial**: "Puedo responder X pero no tengo evidencia para Y."
- **Condicional**: "Según la fuente A, X. Sin embargo, la fuente B contradice esto."
- **Con sugerencia**: "No puedo verificar esto. Sugiero consultar [fuente específica]."

### 3.3 Anti-patrón

El LLM **MUST NOT** generar respuestas que parezcan confiables cuando la evidencia es insuficiente o conflictiva. La abstención calibrada es preferible a la hallucination confiada.

---

## 4. Política de citación

### 4.1 Reglas generales

- Las citaciones referencian `evidence_id` del `EvidenceBundle` y/o `frame_id` del `CompilationBundle`.
- El task projector define en el perfil si las citaciones son mandatory, per-entity, per-field u optional.
- El LLM **SHOULD** citar la fuente más autoritativa cuando hay múltiples fuentes para un mismo hecho.

### 4.2 Citación de conflictos

Cuando hay frames `conflicted`, el LLM **SHOULD**:

1. Citar ambas fuentes.
2. Indicar la naturaleza del conflicto.
3. Indicar cuál tiene mayor confianza o autoridad si aplica.
4. No presentar una como verdad sin mencionar la otra.

---

## 5. Contrato: TaskProjectionBundle

```yaml
TaskProjectionBundle:
  request_id: string
  task_type: enum[qa, planning, audit, compare, summarize, extract, verify]
  objective: string
  context_plan_ref: string
  profile: object              # perfil completo del tipo de tarea
  injected_blocks:
    - block_id: string
      role: enum[instruction, evidence, memory, constraint, example]
      tokens: int
      source_ref: string
  mandatory_citations: list[string]    # evidence_ids / frame_ids que deben citarse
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

### 5.1 Invariantes

1. Si `should_abstain = true`, el LLM recibe instrucción explícita de abstenerse.
2. `mandatory_citations` solo contiene ids de bloques efectivamente inyectados.
3. `uncertainty_notes` cubre todos los frames con issues detectados.
4. `output_contract` define el formato esperado que el LLM debe respetar.
