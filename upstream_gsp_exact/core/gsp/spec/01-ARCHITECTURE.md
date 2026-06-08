---
title: "01 — Arquitectura unificada del Grounded Semantic Pipeline"
scope: pipeline completo
date: 2026-04-12
---

# 01 — Arquitectura unificada

## 0. Tesis arquitectónica

Este pipeline no es "RAG + un extractor". Es un **sistema completo de grounding, compilación semántica, memoria y context engineering** cuyo objetivo es transformar consultas en una base operativa de razonamiento que sea:

- **mínima y suficiente** — no maximiza volumen, sino utilidad;
- **auditable de extremo a extremo** — cada hecho compilado enlaza a su evidencia original;
- **ontológicamente consistente** — los hechos se validan contra esquemas y restricciones formales;
- **robusta ante adversarios y ruido** — no colapsa ante perturbaciones, poisoning o ACL leakage;
- **modular** — cada módulo tiene contratos de entrada/salida estrictos y responsabilidades delimitadas;
- **con memoria persistente** — no solo compila evidencia para un request, sino que recuerda, actualiza, supersede y olvida selectivamente;
- **con context engineering explícito** — el contexto que recibe el LLM final se ensambla bajo presupuesto, precedencia y trazabilidad.

La arquitectura se divide en cuatro capas con fronteras contractuales bien definidas:

```text
Retrieval → Semantic Compilation → Memory / Context Runtime → LLM / Tool Execution
```

---

## 1. Principios transversales

Estos principios aplican a **todo el pipeline**, no a un módulo individual.

### 1.1 Principios no negociables

1. **Provenance end-to-end**: cada aserción del `CompilationBundle` final **MUST** ser trazable hasta su chunk de origen, su documento, su versión y su canal de recuperación.

2. **Separación de confianzas**: la confianza de retrieval, la confianza de extracción, la confianza de compilación y la confianza de validación **MUST** mantenerse como señales separadas. Colapsarlas en un solo score destruye capacidad diagnóstica.

3. **Minimal sufficient context**: en cada etapa, el sistema **MUST** optimizar la cantidad mínima de información necesaria, no el máximo posible. Más contexto puede degradar rendimiento del LLM incluso con retrieval perfecto [R17].

4. **Conflicto como objeto de primer nivel**: contradicciones, ambigüedades y conflictos epistemológicos **MUST NOT** resolverse por overwrite silencioso. Son datos explícitos del `CompilationBundle`.

5. **Seguridad pre-rank**: los controles de acceso, permisos y quarantine **MUST** aplicarse antes del ranking final en retrieval, no después.

6. **Determinismo del núcleo**: el compilador canónico **MUST** tener un núcleo determinista. Un LLM libre **MUST NOT** ser el árbitro primario de canonización ni de validación.

7. **Append-only audit**: las correcciones se aplican vía patch auditable, no borrando historia. Aplica tanto a compilation como a memoria.

8. **Robustez explícita**: todos los módulos **MUST** evaluarse con perturbaciones (typos, paraphrases, adversarial inputs, poisoning, schema noise, long-context degradation).

9. **Compilar no es recordar**: el `CompilationBundle` es un artefacto semántico por request. La persistencia en memoria requiere un write path separado con validación, conflict resolution y commit explícito.

10. **Precedencia explícita**: el sistema **MUST** operar con una jerarquía de precedencia formal para resolver conflictos entre fuentes de contexto: policies > ACL > authoritative state > durable memory > fresh evidence > conversation > tool results.

11. **Memoria con lifecycle**: la memoria **MUST** soportar supersession, retraction, expiry y decay. Acumular sin gestionar no es memoria.

12. **Context assembly trazable**: toda inyección al contexto del LLM final **MUST** ser trazable: qué se inyectó, por qué, qué se omitió, cuántos tokens consume.

### 1.2 Principio epistemológico compartido

El pipeline **SHOULD** operar con un esquema de mundo **híbrido**:

- **open-world** por defecto para ausencia de evidencia;
- **closed-world pockets** solo para propiedades o dominios explícitamente cerrados por ontología o por política de fuente.

Esto evita falsas contradicciones por simple falta de contexto y permite que el pipeline escale a dominios heterogéneos.

---

## 2. Flujo de datos completo

```text
                    ┌────────────────┐
                    │  User Input    │
                    └───────┬────────┘
                            ↓
              ┌─────────────────────────┐
              │  Agent Runtime          │
              │  (SessionState +        │
              │   rehydration)          │
              └───────────┬─────────────┘
                          ↓
    ╔═══════════════════════════════════════════════╗
    ║  CAPA 1 — RETRIEVAL / RAG                     ║
    ║                                               ║
    ║  Corpus Modeling + Indexación                  ║
    ║    → Query Understanding + Routing             ║
    ║    → Parallel Candidate Generation             ║
    ║    → Hybrid Fusion                             ║
    ║    → Cross-Encoder Reranking                   ║
    ║    → Evidence Curation + Packing               ║
    ║    → Confidence-Gated Corrective Retrieval     ║
    ╚══════════════════┬════════════════════════════╝
                       ↓
              ┌────────────────┐
              │ EvidenceBundle │
              └───────┬────────┘
                      ↓
    ╔═══════════════════════════════════════════════╗
    ║  CAPA 2 — SEMANTIC COMPILATION                ║
    ║                                               ║
    ║  Evidence Normalization                        ║
    ║    → Micro-Extractor (schema-driven)           ║
    ║    → Canonical Compiler (ontology-first)       ║
    ║    → Relation / Validation                     ║
    ╚══════════════════┬════════════════════════════╝
                       ↓
             ┌──────────────────┐
             │CompilationBundle │
             └────────┬─────────┘
                      ↓
    ╔═══════════════════════════════════════════════╗
    ║  CAPA 3 — MEMORY / CONTEXT RUNTIME            ║
    ║                                               ║
    ║  Memory Layer                                  ║
    ║    ├─ AuthoritativeStateStore                   ║
    ║    ├─ SemanticMemoryIndex                      ║
    ║    ├─ EpisodicEventLog                         ║
    ║    ├─ WorkingMemory                            ║
    ║    └─ Write Path (proposal → validate → commit)║
    ║                                               ║
    ║  Context Compiler                              ║
    ║    → Token budgeting                           ║
    ║    → Precedence-based assembly                 ║
    ║    → Deduplication + compression               ║
    ║    → Injection tracing                         ║
    ║    → ContextPlan                               ║
    ║                                               ║
    ║  Task Projector                                ║
    ║    → Task-type profiling                       ║
    ║    → Abstention policy                         ║
    ║    → Citation requirements                     ║
    ║    → TaskProjectionBundle                      ║
    ╚══════════════════┬════════════════════════════╝
                       ↓
    ╔═══════════════════════════════════════════════╗
    ║  CAPA 4 — LLM / TOOL EXECUTION               ║
    ║                                               ║
    ║  LLM Final (grounded response)                 ║
    ║  Tool Execution (si aplica)                    ║
    ║  ActionTrace logging                           ║
    ║  Working Memory update                         ║
    ║  Checkpoint (si criteria met)                  ║
    ╚══════════════════┬════════════════════════════╝
                       ↓
              ┌────────────────┐
              │  User Response │
              └────────────────┘
```

---

## 3. Fronteras contractuales

El pipeline tiene tres fronteras contractuales principales:

### 3.1 `EvidenceBundle` — Retrieval ↔ Compilation

Garantías: provenance completo, scores por canal, confianza de retrieval separada, suficiencia clasificada, conflictos marcados, injection flags, contexto jerárquico.

No garantiza: identidad de entidades, predicados canónicos, fusión epistemológica, causalidad.

### 3.2 `CompilationBundle` — Compilation ↔ Memory/Context

Garantiza: entidades canónicas, frames tipados con qualifiers, relaciones validadas, provenance consolidado, estado epistemológico, validación ontológica.

No garantiza: persistencia en memoria (requiere write path), relevancia para el request futuro, prioridad de inyección.

### 3.3 `TaskProjectionBundle` — Context ↔ LLM/Tool

Garantiza: contexto ensamblado bajo budget, precedencia aplicada, citaciones requeridas, política de abstención, uncertainty surfaceada, output contract.

No garantiza: calidad de la respuesta del LLM (depende del modelo), side effects de tool calls.

---

## 4. Capa 3 — Memory / Context Runtime (resumen)

Esta es la capa que convierte un buen pipeline documental en un sistema de memoria de verdad.

### 4.1 Memory Layer

Cuatro almacenes con funciones diferenciadas:

- **AuthoritativeStateStore**: fuente de verdad estructurada y vigente.
- **SemanticMemoryIndex**: memoria recuperable de hechos, notas, grafos.
- **EpisodicEventLog**: log append-only de eventos y cambios.
- **WorkingMemory**: estado efímero de la ejecución actual.

Con un **write path seguro**: `MemoryWriteProposal → validator → conflict resolver → policy checker → MemoryCommit`.

Y **lifecycle completo**: supersession, retraction, expiry, decay, selective forgetting.

Ver [`10-MEMORY-ARCHITECTURE.md`](10-MEMORY-ARCHITECTURE.md) para la especificación completa.

### 4.2 Context Compiler

Ensambla las múltiples fuentes de información en un `ContextPlan` bajo presupuesto de tokens y reglas de precedencia. Operaciones: token budgeting, trimming, compression, tool result clearing, deduplication, conflict surfacing, injection tracing.

Ver [`11-CONTEXT-ENGINEERING.md`](11-CONTEXT-ENGINEERING.md) para la especificación completa.

### 4.3 Task Projector

Adapta el `ContextPlan` al tipo de tarea para producir un `TaskProjectionBundle` con perfiles por tarea, política de abstención, citaciones obligatorias y output contract.

Ver [`12-TASK-PROJECTION.md`](12-TASK-PROJECTION.md) para la especificación completa.

---

## 5. Perfiles de operación del pipeline

El pipeline completo soporta tres perfiles de operación que ajustan el trade-off calidad/latencia/costo en todas las capas simultáneamente.

### 5.1 Perfil "robusto canónico" (recomendado)

```yaml
Retrieval:
  chunking: structure-aware + late_chunking + contextual + multimodal
  sparse: BM25 or SPLADE
  dense: BGE-M3 or E5
  multivector: ColBERTv2 (if budget allows)
  fusion: learned_convex_if_devset_else_rrf
  reranking: cross_encoder (default) + listwise (escalation)
  corrective: query_rewrite + decomposition + crag_like_loop
  packing: minimal_sufficient_evidence

Compilation:
  extractor: schema-driven compacto + retrieval de ejemplos
  compiler: ontology-first determinista
  linker: restringido por tipo/contexto
  ontology_assets: registry resoluble + SHACL + RDF projection profile
  validation: SHACL + OWL RL + verifier cascade
  representation: JSON runtime + RDF persistencia

Memory:
  stores: authoritative_state + semantic_memory + episodic_log + working
  write_path: full validation + conflict resolution
  lifecycle: supersession + retraction + expiry
  scopes: user + project + task + session

Context:
  budget: dynamic per request
  compression: summary + tool_clearing
  precedence: full hierarchy
  tracing: complete injection_trace

Task Projection:
  profiles: per task_type
  abstention: calibrated
  citations: mandatory where applicable
```

### 5.2 Perfil "low latency"

```yaml
Retrieval:
  chunking: structure-aware only
  sparse: BM25
  dense: E5/BGE-M3
  multivector: disabled
  fusion: RRF
  reranking: cross_encoder_top_30
  corrective: decomposition only if multi-hop
  packing: max_evidence_items low

Compilation:
  extractor: schema-driven compacto
  compiler: ontology-first (reduced taxonomy)
  linker: local-only or high-confidence-only
  validation: JSON Schema + lightweight SHACL
  representation: JSON only

Memory:
  stores: authoritative_state + working (semantic_memory optional)
  write_path: lightweight validation
  lifecycle: supersession only
  scopes: session + user

Context:
  budget: fixed per request
  compression: aggressive trimming
  precedence: simplified
  tracing: minimal

Task Projection:
  profiles: per task_type (simplified)
  abstention: threshold-based
  citations: optional
```

### 5.3 Perfil "máxima calidad"

```yaml
Retrieval:
  chunking: structure-aware + late_chunking + contextual + multimodal
  sparse: SPLADE
  dense: BGE-M3
  multivector: ColBERTv2
  hierarchy_or_graph_route: enabled
  fusion: learned_convex
  reranking: cross_encoder + listwise_top_30 + llm_rerank_on_low_margin
  corrective: decomposition + crag_like_loop + hierarchical_completion

Compilation:
  extractor: schema-driven + LLM fallback para hard cases
  compiler: ontology-first con taxonomía completa
  linker: full pipeline con ReFinED-style
  ontology_assets: snapshot registry + SHACL shapes + SHACL rules + PROV-O profile
  validation: SHACL + SHACL Rules + OWL RL + full verifier cascade
  representation: JSON runtime + RDF dataset + named graphs

Memory:
  stores: all four + scratchpad
  write_path: full validation + human review for high-scope writes
  lifecycle: supersession + retraction + expiry + decay
  scopes: full hierarchy with inheritance

Context:
  budget: dynamic with generous allocation
  compression: semantic summary + selective clearing
  precedence: full hierarchy with conflict surfacing
  tracing: complete with observability dashboard

Task Projection:
  profiles: full per task_type with custom overrides
  abstention: calibrated with partial abstention
  citations: mandatory with conflict citation
```

---

## 6. Decisiones de diseño transversales

### 6.1 ¿Por qué cuatro capas y no menos?

- **Retrieval** optimiza recall bajo presupuesto.
- **Compilation** optimiza precisión semántica y consistencia ontológica.
- **Memory/Context** optimiza persistencia, lifecycle y assembly del contexto final.
- **Execution** ejecuta la tarea y produce la respuesta.

Mezclar responsabilidades impide diagnosticar dónde falló el resultado final. Separar retrieval de compilation, y compilación de memoria, permite evaluar y mejorar cada capa independientemente.

### 6.2 ¿Por qué el compilador no es un LLM libre?

Un LLM libre puede generar JSON, pero no puede garantizar estabilidad ontológica, consistencia de entity linking, preservación de qualifiers, ni cumplimiento de restricciones formales. El LLM es útil como componente auxiliar, pero el núcleo **MUST** ser determinista.

### 6.3 ¿Por qué frames y no triples?

Los hechos reales raramente son binarios. Los frames tipados con qualifiers representan naturalmente hechos n-arios, preservan metadatos sobre aserciones y mantienen compatibilidad con RDF 1.2 [SC12][SC13].

### 6.4 ¿Por qué retrieval híbrido como default?

Ningún canal domina universalmente. BM25/sparse domina en exact-match [R14][R16]; dense domina en semantic gap [R5]; multi-vector añade interacción fina [R4]. El híbrido es la receta más robusta [R14][R15].

### 6.5 ¿Por qué memoria separada de compilación?

El `CompilationBundle` es un artefacto por request. No todo lo compilado debe persistir, y no todo lo persistido viene de compilación (preferencias del usuario, decisiones del operador, estados de herramientas). La capa de memoria gestiona qué recordar, con qué lifecycle y bajo qué scopes. Sin esta separación, el sistema acumula pero no gestiona.

### 6.6 ¿Por qué context engineering explícito?

El LLM final es sensible al contenido, orden, longitud y calidad de su contexto. Más contexto puede degradar rendimiento [R17]. El context compiler asegura que el contexto se ensambla bajo presupuesto, con precedencia explícita, deduplicación, compresión y trazabilidad.

### 6.7 ¿Por qué materializar los assets ontológicos?

`ontology_snapshot` no puede quedar como un set opaco de strings. La implementación robusta **MUST** resolverlo contra `core/gsp/ontology/registry.json` y consumir el mismo snapshot para tipología, constraints, alias maps, shapes SHACL, reglas y perfil RDF. Sin esa familia materializada, la capa pierde reproducibilidad y la validación grafo-céntrica queda subcerrada.

---

## 7. Implementación inicial recomendada

```text
Retrieval:
  → structure-aware chunking
  → BM25 + BGE-M3/E5 (hybrid)
  → RRF fusion
  → cross-encoder reranking
  → coverage-aware packing
  → confidence gating

Compilation:
  → schema-driven micro-extractor (compacto)
  → deterministic ontology-first compiler
  → SHACL/OWL validation + contradiction pass

Memory (etapa inicial):
  → AuthoritativeStateStore básico
  → SemanticMemoryIndex con write path simple
  → EpisodicEventLog append-only
  → WorkingMemory efímera

Context (etapa inicial):
  → Token budgeting estático
  → Precedence-based assembly
  → Basic trimming + tool clearing
  → Injection trace completo

Task Projection (etapa inicial):
  → Perfiles por task_type
  → Abstención threshold-based
  → Citaciones obligatorias para QA/audit/verify
```

### Lo que NO incluiría en la etapa inicial

- ColBERTv2 / multi-vector;
- LLM reranker como default;
- Graph RAG full;
- Inferencia causal automática agresiva;
- Decay automático y forgetting policies avanzadas;
- Checkpoint/rollback completo;
- RDF projection;
- Ontología inducida online.

---

## 7. Mapa de dependencias entre documentos

```text
README.md
  └─ 01-ARCHITECTURE.md (este documento)
       ├─ 02-RETRIEVAL-RAG.md      → detalla Módulo 1
       ├─ 03-SEMANTIC-COMPILATION.md → detalla Módulo 2
       ├─ 04-CONTRACTS.md          → schemas formales de todas las interfaces
       ├─ 05-EVALUATION.md         → métricas y SLOs para ambos módulos
       ├─ 06-SECURITY.md           → modelo de amenazas end-to-end
       ├─ 07-ANTI-PATTERNS.md      → errores comunes consolidados
       ├─ 08-REFERENCES.md         → bibliografía unificada
       ├─ 09-IMPLEMENTATION-GUIDE.md → dependencias técnicas entre capas
       └─ GLOSSARY.md              → definiciones canónicas
```
