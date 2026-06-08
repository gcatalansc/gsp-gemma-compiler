# Especificación técnica canónica — capa Semantic Compilation

## 0. Tesis

En esta arquitectura, **Semantic Compilation** no es “un extractor con prompt”.  
Es una **capa híbrida de compilación semántica** que transforma un `EvidenceBundle` post-retrieval en un `CompilationBundle`:

- **auditable**,
- **tipado**,
- **ontológicamente consistente**,
- **con provenance completo**,
- **apto para razonamiento posterior**.

Su trabajo no es responder.  
Su trabajo es **convertir evidencia cruda en una base operativa de razonamiento**.

La especificación fuerte de esta capa es:

```text
EvidenceBundle
  → micro-extractor
  → canonical compiler
  → relation/validation
  → CompilationBundle
```

Y la tesis técnica central es esta:

> **la representación intermedia debe ser más rígida que la extracción, y la validación debe ser más rígida que la representación.**

---

## 1. Base empírica resumida

La literatura y los estándares más útiles convergen en varios puntos:

- La extracción más robusta hoy es **schema-driven**: UIE formaliza extracción universal text-to-structure; RexUIE extiende esto con **explicit schema instruction**; GLiNER2 demuestra que un modelo compacto y eficiente puede cubrir NER, clasificación y extracción jerárquica con una interfaz guiada por esquema; RUIE muestra que la **recuperación de demostraciones** mejora la generalización a tareas/esquemas no vistos. [SC1][SC2][SC3][SC4]
- La robustez del extractor no puede medirse solo en test limpio: RUIE-Bench introduce 12,700 muestras con 14 perturbaciones y muestra caídas significativas en modelos UIE; su estrategia de **loss-guided data augmentation** mejora robustez usando una fracción de los ejemplos aumentados. [SC5]
- Para salidas estructuradas, **constrained decoding ayuda, pero no basta**. Los trabajos de structured output muestran que la fidelidad al esquema mejora mucho con entrenamiento/postproceso especializado; además, restricciones rígidas pueden degradar la calidad semántica si se usan como única defensa. [SC6][SC7][SC8][SC9][SC10][SC11]
- La compilación canónica robusta no debe descansar en triples SPO simples como única IR. W3C documenta patrones de **relaciones n-arias** cuando un hecho tiene múltiples participantes o metapropiedades; RDF 1.2 añade **triple terms / quoted triples** y datasets con named graphs, lo que permite metadatos sobre aserciones. [SC12][SC13]
- La trazabilidad debe modelarse como dato de primer nivel. PROV-O ofrece una ontología ligera y ampliamente interoperable para provenance y, salvo pocas axiomas, se alinea con OWL RL. [SC14]
- La validación fuerte no es “otro prompt”. SHACL 1.2 Core define restricciones estructurales sobre grafos; SHACL 1.2 Rules añade inferencia declarativa; OWL 2 RL ofrece un perfil razonable para razonamiento escalable basado en reglas. [SC15][SC16][SC17]
- La normalización de entidades es un cuello de botella real: ReFinED muestra que tipos finos + descripciones ayudan al entity linking escalable; trabajos de joint EL+coref y mention-coreference muestran que resolver identidad de menciones de forma global mejora recuperación y consistencia; además, la popularidad induce sesgo en retrievers y linkers si no se restringen candidatos por tipo/contexto. [SC18][SC19][SC20][SC21]
- Para construcción de grafos robustos, los mejores resultados recientes son **ontology-/taxonomy-first**: taxonomías expertas, restricciones de tipo y normalización de entidades reducen duplicación y mejoran consistencia; Wikontic explicita esto con tripletas con qualifiers, restricciones Wikidata y entity normalization. [SC22][SC23]
- En relaciones y validación, lo robusto es híbrido: modelos ligeros especializados para RE/DocRE/ERE, complementados por reglas, shapes, razonamiento explícito sobre subgrafos y detectores de contradicción/corpus inconsistency. Trabajos recientes van en esa dirección con GLiREL, GLiDRE, CaDRL, PGR, GraphJudge, CLAIRE y verificadores en cascada. [SC24][SC25][SC26][SC27][SC28][SC29][SC30][SC31]
- En documentos complejos, **coreference resolution**, **sentence decomposition** y candidate pruning importan mucho; CoDe-KG y trabajos recientes de ERE/temporal extraction refuerzan que no conviene lanzar clasificación relacional exhaustiva sobre texto crudo. [SC25][SC32][SC33][SC34]

---

## 2. Principios normativos

Usaré terminología RFC:

- **MUST** = obligatorio.
- **SHOULD** = recomendado fuerte.
- **MAY** = opcional.

### 2.1 Principios no negociables

1. La capa **MUST** operar **post-retrieval** sobre evidencia ya trazable.  
   No reemplaza Retrieval/RAG; lo sucede.

2. El `micro-extractor` **MUST** producir **candidatos**, no verdad canónica.

3. El `canonical compiler` **MUST** ser **determinista o híbrido con núcleo determinista**.  
   Un LLM libre **MUST NOT** ser el árbitro primario de canonización.

4. La representación canónica **MUST NOT** ser solo una lista de triples SPO sin qualifiers.

5. Todo objeto compilado **MUST** conservar:
   - `source_id`
   - `evidence_id`
   - `span / locator`
   - `schema_version`
   - `ontology_version`
   - `extractor_version`
   - `timestamp`
   - `confidence`
   - `epistemic_status`

6. La capa **MUST** distinguir explícitamente:
   - **observed**
   - **inferred**
   - **reported**
   - **user_stated**
   - **hypothesis**
   - **negated**
   - **conflicted**
   - **retracted**

7. La capa **MUST** preservar:
   - negación,
   - modalidad,
   - atribución,
   - cuantificación,
   - tiempo,
   - unidad / escala cuando aplique.

8. La capa **MUST NOT** forzar entity linking cuando el match no supera el umbral.  
   “No link” o `local_entity_id` es mejor que un enlace popular pero falso.

9. La validación **MUST** tratar conflicto y contradicción como objetos explícitos, no como overwrite silencioso.

10. La capa **MUST** ser **append-only a nivel de audit log**.  
    Las correcciones se aplican vía patch / historial, no borrando historia.

### 2.2 Principio epistemológico

La capa **SHOULD** trabajar con un esquema de mundo **híbrido**:

- **open-world** por defecto para ausencia de evidencia;
- **closed-world pockets** solo para propiedades o dominios explícitamente cerrados por ontología o por política de fuente.

Esto evita falsas contradicciones por simple falta de contexto.

---

## 3. Límite exacto de la capa

## 3.1 Entradas

La capa recibe como mínimo:

```yaml
SemanticCompilationRequest:
  request_id: string
  evidence_bundle_ref: string
  schema_registry:
    schema_version: string
    entity_types: list[string]
    frame_types: list[string]
    predicates: list[string]
    roles: list[string]
    cardinalities: map
    closed_world_properties: optional[list[string]]
  ontology_snapshot:
    ontology_version: string
    snapshot_manifest_ref: string
    type_hierarchy_ref: string
    predicate_registry_ref: string
    relation_constraints_ref: string
    alias_maps_ref: string
    kb_snapshot_ref: string
    shacl_shapes_ref: string
    shacl_rules_ref: string
    rdf_projection_ref: string
    provenance_profile_ref: string
  policies:
    allow_llm_fallback: bool
    allow_external_kb_linking: bool
    max_relation_candidates_per_doc: int
    validation_strictness: enum[relaxed, standard, strict]
    merge_policy: enum[conservative, balanced, aggressive]
  budgets:
    latency_ms: int
    token_budget: optional[int]
    max_patch_rounds: int
```

### 3.2 Salida final

La capa devuelve un `CompilationBundle`.

```yaml
CompilationBundle:
  request_id: string
  extractor_version: string
  schema_version: string
  ontology_version: string
  timestamp: datetime
  compilation_version: string
  assumptions:
    world_assumption: enum[open, hybrid]
    closed_world_properties: list[string]
  mentions:
    - mention_id: string
      evidence_id: string
      text: string
      span:
        start: int
        end: int
      type_candidates:
        - type_id: string
          score: float
      cluster_id: optional[string]
      extractor_score: float
  canonical_entities:
    - entity_id: string
      canonical_name: string
      type_id: string
      kb_id: optional[string]
      aliases: list[string]
      mention_ids: list[string]
      resolution_status: enum[linked, local_only, ambiguous]
      timestamp: datetime
      epistemic_status: enum[observed, inferred, reported, user_stated, hypothesis, negated, conflicted, retracted]
      confidence:
        linker: float
        aggregate: float
      provenance:
        support:
          - evidence_id: string
            source_id: string
            span:
              start: int
              end: int
            mention_id: optional[string]
            rule_ref: optional[string]
            timestamp: optional[datetime]
  frames:
    - frame_id: string
      frame_type: enum[event, state, claim, measurement, requirement, decision, relation]
      predicate_id: string
      arguments: map[string, string]   # role -> entity_id | frame_id
      qualifiers: map[string, any]
      polarity: enum[positive, negative]
      modality: enum[asserted, reported, desired, possible, conditional]
      temporal:
        event_time: optional[string]
        valid_from: optional[string]
        valid_to: optional[string]
        asserted_at: optional[string]
      epistemic:
        status: enum[observed, inferred, hypothesis, negated, conflicted, retracted]
        confidence:
          extractor: optional[float]
          compiler: optional[float]
          validator: optional[float]
          final: float
      provenance:
        support:
          - evidence_id: string
            source_id: string
            span:
              start: int
              end: int
  relations:
    - relation_id: string
      relation_type: enum[supports, contradicts, depends_on, blocks, causes, precedes, corefers_with, same_as]
      source_node: string
      target_node: string
      confidence: float
      provenance:
        support:
          - evidence_id: string
            source_id: string
            span:
              start: int
              end: int
            mention_id: optional[string]
            rule_ref: optional[string]
            timestamp: optional[datetime]
  validation:
    status: enum[pass, partial, fail]
    shape_violations: list[object]
    ontology_violations: list[object]
    contradiction_clusters: list[object]
    inferred_facts: list[string]
    unresolved_items: list[string]
  uncertainty_map:
    request_id: string
    compilation_bundle_ref: string
    generated_at: datetime
    items:
      - target_node: string
        target_kind: enum[mention, entity, frame, relation, bundle]
        uncertainty_type: enum[identity_ambiguity, evidence_gap, weak_support, ontology_misalignment, conflict, temporal_unknown, validation_partial]
        severity: enum[low, medium, high]
        confidence: float
        evidence_ids: list[string]
        related_relations: optional[list[string]]
        notes: list[string]
    summary:
      high_severity_count: optional[int]
      partial_validation: optional[bool]
  patch_log:
    - patch_id: string
      format: enum[json_patch, internal_op]
      author: string
      reason: string
```

### 3.3 No-responsabilidades

La capa **no** debe:

- responder al usuario;
- hacer retrieval adicional salvo fallback explícito y acotado;
- ocultar evidencia original detrás de una “copia limpia” no trazable;
- presentar inferencias como hechos observados;
- colapsar conflicto a una sola verdad sin reportarlo.

---

## 4. Representación canónica obligatoria

## 4.1 Dos representaciones, no una

La implementación robusta **SHOULD** usar dos representaciones simultáneas:

### A. Runtime IR en JSON
Para:
- extracción,
- compilación,
- patches,
- validación programática rápida,
- debugging.

Esta IR **MUST** validarse con **JSON Schema 2020-12**. [SC10][SC11]

### B. Proyección persistente en RDF dataset
Para:
- interoperabilidad,
- grafos persistentes,
- reasoning declarativo,
- provenance,
- shapes,
- consultas.

La proyección persistente **SHOULD** usar:

- **RDF 1.2 datasets / named graphs**, [SC13]
- **triple terms / quoted triples** cuando se necesiten metadatos sobre aserciones, [SC13]
- **PROV-O** para provenance, [SC14]
- **SHACL** para validación, [SC15][SC16]
- **OWL 2 RL** para inferencia escalable. [SC17]

## 4.2 Unidad semántica principal: frame tipado

La unidad canónica **MUST** ser un **frame tipado**, no solo un triple.

Ejemplo mínimo:

```yaml
frame_id: fr_00172
frame_type: requirement
predicate_id: requires
arguments:
  subject: ent_release
  object: ent_oauth_gmail
qualifiers:
  environment: desktop_local_agent
  priority: high
  status: open
polarity: positive
modality: asserted
temporal:
  asserted_at: 2026-04-12
epistemic:
  status: observed
  confidence:
    final: 0.93
provenance:
  support:
    - evidence_id: ev_44
      source_id: SPEC_ROOT
      span:
        start: 1024
        end: 1098
```

## 4.3 Reglas de modelado

1. Hechos con más de dos participantes **MUST** modelarse como frame / n-ary relation, no como expansión SPO plana. [SC12]

2. Las metapropiedades de una aserción:
   - confianza,
   - fuente,
   - tiempo,
   - estado epistemológico,
   - autoría,
   - validación

   **MUST** vivir sobre el frame/aserción, no embebidas como texto.

3. Las relaciones entre frames (`supports`, `contradicts`, `depends_on`, `blocks`, `precedes`, `causes`) **SHOULD** modelarse explícitamente.

4. La capa **MUST** mantener separadas:
   - **mención textual**
   - **entidad canónica**
   - **aserción / frame**
   - **relación entre aserciones**

---

## 5. Submódulo A — `micro-extractor`

## 5.1 Responsabilidad exacta

El `micro-extractor` convierte evidencia recuperada en **candidatos estructurados**:

- menciones,
- spans,
- tipos,
- triggers de evento,
- argumentos,
- claims,
- restricciones,
- relaciones candidatas,
- cues de negación/modality/temporality.

No canoniza.  
No hace merge final.  
No decide identidad global.

## 5.2 Arquitectura recomendada

La implementación más robusta hoy no es monolítica.  
Es un extractor en **múltiples pases**:

```text
A1. Evidence normalization
A2. Mention spotting
A3. Typing / trigger detection
A4. Argument / role assembly
A5. Structured-output repair
A6. Confidence calibration + hard-case routing
```

### A1. Evidence normalization

El extractor **MUST** trabajar sobre evidencia ya delimitada y enriquecida con:

- oraciones,
- spans originales,
- secciones,
- tablas linealizadas con coordenadas,
- metadatos de documento,
- contexto local suficiente.

En documentos complejos, el sistema **SHOULD** incluir:
- **coreference resolution** previa o auxiliar,
- **sentence decomposition** cuando la prosa sea sintácticamente densa. [SC32]

### A2. Mention spotting

La primera pasada **MUST** ser de spotting/localización, no de JSON global.

Patrones robustos:
- UIE-style spotting/association, [SC1]
- explicit schema instruction, [SC2]
- compact encoder schema-driven tipo GLiNER2 para despliegue eficiente. [SC3]

### A3. Typing / trigger detection

La segunda pasada **MUST** asignar:
- tipo de entidad,
- trigger/event type,
- claim type,
- measurement type,
- restriction/goal type.

La entrada de esta pasada **SHOULD** incluir:
- schema explícito,
- descripciones de labels,
- ejemplos positivos/negativos,
- guidelines de anotación cuando existan. [SC2][SC4]

### A4. Argument / role assembly

La tercera pasada construye registros candidatos:

- evento + argumentos,
- claim + sujeto/objeto,
- requirement + target/condition,
- measurement + variable/value/unit.

Este ensamblado **SHOULD** ser independiente del spotting para evitar que un fallo estructural destruya los spans buenos.

### A5. Structured-output repair

La salida del extractor **MUST** pasar por una fase de reparación/normalización estructural:

- validación contra JSON Schema, [SC10][SC11]
- reparación por patch o formatter ligero,
- normalización de tipos nulos / opcionales,
- chequeo de cardinalidad local,
- rechazo de campos fuera de contrato.

Para este paso, la evidencia reciente favorece:
- **modelos pequeños afinados/postprocesadores** tipo SLOT, [SC6]
- reflexión/guardrails de schema tipo PARSE, [SC9]
- JSON Patch para modificaciones parciales auditables. [SC11]

### A6. Confidence calibration + hard-case routing

El extractor **MUST** emitir confianza por:
- span,
- tipo,
- rol,
- registro.

Los casos con baja confianza **SHOULD** entrar a una ruta secundaria:

- recuperación de ejemplos/demostraciones (RUIE-style), [SC4]
- extractor generativo auxiliar,
- o fallback controlado a LLM.

## 5.3 Política de modelos recomendada

### Default robusto

- **Extractor primario**: encoder compacto, schema-driven, afinado para IE general.  
  Familias relevantes: UIE/UniEX/GLiNER2-style. [SC1][SC3]

- **Ayuda contextual**: retrieval de ejemplos y esquemas para tareas no vistas. [SC4]

- **Postprocesador**: formatter/repair model pequeño o guardrails + patching. [SC6][SC9][SC11]

### Qué no usar como default

- LLM general + prompt libre + constrained decoding como único extractor.  
  Eso mejora la forma, pero no garantiza fidelidad semántica; además, puede degradar calidad si se impone estructura rígida sin adaptación. [SC7][SC8]

## 5.4 Robustez obligatoria

El `micro-extractor` **MUST** evaluarse con perturbaciones:

- entity replacement,
- context change,
- negation,
- paraphrase,
- sentence extension,
- typo / surface noise,
- schema paraphrasing,
- long-context degradation.

RUIE-Bench hace esto especialmente visible y muestra que incluso extractores modernos se degradan sin hardening explícito. [SC5]

## 5.5 Contrato de salida del submódulo

```yaml
CandidateBundle:
  mentions:
    - mention_id: string
      evidence_id: string
      text: string
      span: {start: int, end: int}
      type_candidates:
        - type_id: string
          score: float
  candidate_frames:
    - candidate_frame_id: string
      frame_type: string
      predicate_candidate: string
      arguments:
        role_name: mention_id
      qualifiers: map[string, any]
      polarity: optional[string]
      modality: optional[string]
      temporal: map[string, any]
      support:
        - evidence_id: string
          span: {start: int, end: int}
      scores:
        extraction: float
  candidate_relations:
    - relation_candidate_id: string
      relation_type_candidate: string
      source_candidate: string
      target_candidate: string
      score: float
```

---

## 6. Submódulo B — `canonical compiler`

## 6.1 Responsabilidad exacta

El `canonical compiler` toma `CandidateBundle` y produce:

- entidades canónicas,
- frames tipados,
- ids estables,
- qualifiers normalizados,
- provenance consolidado,
- versiones y patches,
- semántica controlada por ontología.

Es el **núcleo** de la capa.

## 6.2 Principio de diseño

El compilador **MUST** ser:

- **ontology-first**,
- **conservative by default**,
- **loss-aware**,
- **versioned**,
- **deterministic where possible**.

La evidencia reciente favorece precisamente eso: taxonomías/ontologías curadas, type constraints, entity normalization y qualifiers mejoran consistencia y reducen duplicación/hallucination. [SC22][SC23]

## 6.3 Etapas obligatorias

```text
B1. Lexical normalization
B2. Mention clustering / local coreference
B3. Entity linking / identity resolution
B4. Predicate mapping
B5. Frame compilation
B6. Qualifier normalization
B7. Conservative merge / dedup
B8. Provenance + versioning + patch log
B9. JSON + RDF projection
```

### B1. Lexical normalization

El compilador **MUST** normalizar de forma determinista, al menos:

- Unicode / whitespace,
- casefolding controlado,
- fechas,
- cantidades,
- unidades,
- monedas,
- booleanos,
- enumeraciones conocidas,
- ids y referencias documentales.

### B2. Mention clustering / local coreference

Antes de linkar a una KB externa, el sistema **SHOULD** resolver clusters de menciones internas por documento/lote.

La evidencia en EL/coref muestra que resolver menciones de forma aislada perjudica la consistencia global. [SC19][SC20]

### B3. Entity linking / identity resolution

La estrategia robusta es:

1. **candidate generation restringida** por tipo y dominio;
2. scoring con:
   - contexto local,
   - descripción,
   - tipo fino,
   - alias,
   - coreference cluster;
3. reranking;
4. decisión:
   - `linked`,
   - `ambiguous`,
   - `local_only`.

ReFinED muestra valor claro de tipos finos + descripciones, y la literatura sobre disambiguación recuerda que la popularidad produce sesgo si se recuperan candidatos “libres”. [SC18][SC21]

**Regla fuerte:**  
El linker **MUST NOT** forzar match solo porque existe un candidato popular.  
`ambiguous` y `local_only` son salidas válidas.

### B4. Predicate mapping

Los predicados candidatos **MUST** mapearse a un vocabulario controlado resuelto por `ontology_snapshot.predicate_registry_ref`:

- `requires`
- `blocks`
- `depends_on`
- `causes`
- `supports`
- `contradicts`
- `precedes`
- etc.

Si no existe mapping confiable:

- se emite `predicate_status = provisional`,
- se conserva el label textual original,
- no se lo promociona a predicado canónico estable sin revisión.

### B5. Frame compilation

Los hechos canónicos **MUST** compilarse como frames tipados.

Ejemplos de `frame_type` mínimos recomendados:

- `event`
- `state`
- `claim`
- `measurement`
- `requirement`
- `decision`
- `relation`

### B6. Qualifier normalization

Los qualifiers **MUST** normalizarse y no deben perderse durante merge:

- prioridad,
- estado,
- entorno,
- unidad,
- valor,
- tiempo,
- autoría,
- evidencia,
- confianza,
- condición,
- negación,
- modalidad.

### B7. Conservative merge / dedup

La política de merge **MUST** ser conservadora.

**Un merge se permite solo si coinciden, o son compatibles, al menos:**

- predicado,
- tipos de argumentos,
- identidad de argumentos,
- qualifiers críticos,
- ventana temporal,
- polaridad,
- modalidad,
- source scope.

**No se debe mergear** si hay conflicto temporal o epistemológico.

### B8. Provenance + versioning + patch log

Todo frame y entidad **MUST** enlazar a provenance.

Para interoperabilidad, la proyección persistente **SHOULD** usar PROV-O. [SC14]

Las correcciones **MUST** registrarse como:
- JSON Patch, [SC11]
- o `internal_op` serializable equivalente.

### B9. JSON + RDF projection

La salida canónica **SHOULD** mantenerse:

- en JSON para runtime,
- en RDF dataset para graph storage y rules.

## 6.4 Política de canonización recomendada

### Lo que sí recomiendo

- taxonomía / ontología curada; [SC22][SC23]
- types and relation constraints; [SC23]
- qualifiers de primer nivel; [SC12]
- provenance explícito; [SC14]
- named graphs / quoted assertions para statement-level metadata; [SC13]
- linker con restricciones fuertes por tipo/contexto; [SC18][SC19][SC21]

### Lo que descarto

- canonización “solo con el LLM”;
- relación textual abierta como IR final;
- merge por string equality;
- deduplicación que borre tiempo o modalidad;
- triple SPO como representación única.

---

## 7. Submódulo C — `relation/validation`

## 7.1 Responsabilidad exacta

Este submódulo:

1. extrae y/o refina relaciones entre entidades y frames;
2. valida estructura y ontología;
3. detecta contradicciones;
4. infiere relaciones seguras;
5. produce un `ValidationReport` y un `UncertaintyMap`, ambos publicables como contratos auxiliares; `ValidationReport` se embebe dentro de `CompilationBundle.validation`, `UncertaintyMap` se embebe dentro de `CompilationBundle.uncertainty_map` y `frames[].validation_state` conserva el estado por frame.

No es un “post-check estético”.  
Es una **capa formal de garantía semántica**.

## 7.2 Diseño por capas

La implementación robusta **MUST** ser multicapa:

```text
C1. Relation candidate generation
C2. Relation classification / refinement
C3. Schema validation
C4. Ontology validation
C5. Rule-based inference
C6. Fact / contradiction verification
C7. Temporal / causal consistency
C8. Corpus-level inconsistency surfacing
```

## 7.3 C1 — Relation candidate generation

El sistema **MUST NOT** clasificar todas las parejas posibles si el documento es largo.

Para evitar explosión cuadrática, **SHOULD** usar:

- filtros por tipo válido,
- proximidad textual/documental,
- shared evidence windows,
- coreference chains,
- candidate retrieval para event pairs.

La literatura reciente de ERE refuerza justamente un esquema retriever + classifier para pares de eventos. [SC25][SC33]

## 7.4 C2 — Relation classification / refinement

### Política recomendada

- Para RE general y zero-shot relation labels:
  - modelos especializados tipo **GLiREL**. [SC24]

- Para DocRE / relaciones largas:
  - modelos document-level tipo **GLiDRE**. [SC25]

- Para reforzar consistencia lógica:
  - aprendizaje de reglas doc-specific tipo **CaDRL** como complemento, no como núcleo único. [SC26]

- Para casos muy difíciles:
  - refiner LLM sobre candidatos reducidos, no sobre texto crudo exhaustivo. [SC27]

## 7.5 C3 — Schema validation

La representación JSON **MUST** validar contra JSON Schema. [SC10][SC11]

Chequeos mínimos:
- tipos,
- campos requeridos,
- cardinalidad local,
- enums,
- nullability,
- formatos,
- patch validity.

## 7.6 C4 — Ontology validation

La proyección en grafo **MUST** validar con shapes y constraints resueltos por `snapshot_manifest_ref`. El snapshot estándar publica `type_hierarchy.ttl`, `predicate_registry.json`, `relation_constraints.ttl`, `core-validation.shacl.ttl`, `core-inference.rules.ttl`, `projection-profile.ttl` y `prov-profile.ttl`.

### Stack recomendado

- **SHACL 1.2 Core** para structure validation, [SC15]
- **SHACL 1.2 Rules** para inferencia declarativa controlada, [SC16]
- **OWL 2 RL** para inferencia escalable basada en reglas. [SC17]

Chequeos mínimos:
- domain/range,
- cardinalidad,
- disjointness operativa,
- tipos incompatibles,
- relaciones prohibidas,
- constraints cross-node.

## 7.7 C5 — Rule-based inference

La inferencia **SHOULD** ser limitada, auditable y reversible.

Solo se deben inferir relaciones si:
- la regla es declarativa,
- su fuente es conocida,
- el resultado queda marcado como `epistemic_status = inferred`,
- y el soporte queda explícito.

Ejemplos materializados en el snapshot estándar:
- `same_as` transitivo seguro bajo reglas de identidad controladas;
- `precedes` por cierre temporal;
- `depends_on` por cierre de dependencia.

## 7.8 C6 — Fact / contradiction verification

Aquí conviene una **cascada de verificación**, no un único juez.

### Cascada recomendada

1. **Verificador barato**
   - chequeos deterministas,
   - coincidencia exacta,
   - constraints,
   - NLI ligero o classifier barato para casos simples.

2. **Verificador de razonamiento explícito**
   - programa de razonamiento sobre subgrafo, al estilo PGR,
   - funciones explícitas `MATCH / SEARCH / VERIFY`. [SC29]

3. **Verificador LLM / expert fallback**
   - solo para los residuos,
   - con evidencia mínima y conflicto explícito.

La evidencia reciente es clara en dos sentidos:

- El razonamiento explícito sobre KGs mejora verificabilidad y transparencia frente a métodos implícitos tipo NLI-only. [SC29][SC28]
- Una cascada multietapa con filtros baratos + filtro semántico más potente + fail-safe final puede mejorar alineación con juicio humano y eficiencia. [SC31]

## 7.9 C7 — Temporal / causal consistency

Las relaciones temporales y causales **MUST** validarse globalmente, no solo localmente.

Política recomendada:

- normalización temporal primero;
- luego relaciones explícitas (`before`, `overlaps`, `during`, `causes`);
- luego chequeos de consistencia;
- luego cierre/inferencia limitada.

Los trabajos recientes en temporal extraction muestran que:
- LLMs no son especialmente fiables zero-shot,
- y la consistencia global necesita estructura y reflexión explícita. [SC33][SC34]

## 7.10 C8 — Corpus-level inconsistency surfacing

La validación robusta **SHOULD** incluir búsqueda de inconsistencias a nivel de corpus, no solo a nivel de documento.

CLAIRE es especialmente relevante aquí: contradicciones corpus-level no son excepciones marginales y deben surfacerse explícitamente. [SC30]

## 7.11 Estado final por frame

Cada frame **MUST** salir con un estado de validación explícito:

```yaml
validation_state:
  structural_valid: bool
  ontology_valid: bool
  support_status: enum[supported, weakly_supported, unsupported]
  contradiction_status: enum[none, local_conflict, corpus_conflict]
  temporal_consistency: enum[consistent, unknown, inconsistent]
  final_status: enum[accepted, flagged, rejected]
```

---

## 8. Política de implementación recomendada

## 8.1 Stack cerrado recomendado

### `micro-extractor`
- extractor primario schema-driven compacto;
- salida por spans + tipos + roles;
- retrieval de ejemplos/esquemas para schemas nuevos;
- postprocess / repair especializado;
- hardening con perturbaciones. [SC1][SC3][SC4][SC5][SC6]

### `canonical compiler`
- compilador ontology-first;
- linker restringido por tipo/contexto;
- frames n-arios con qualifiers;
- PROV-O + versioning + patch log;
- JSON runtime + RDF persistencia. [SC12][SC13][SC14][SC18][SC22][SC23]

### `relation/validation`
- candidate pruning tipado;
- RE/DocRE/ERE especializado;
- SHACL + SHACL Rules + OWL RL;
- verifier cascade;
- contradiction + temporal consistency + corpus inconsistency surfacing. [SC15][SC16][SC17][SC24][SC25][SC26][SC29][SC30][SC31][SC33][SC34]

## 8.2 Qué considero “máxima robustez” hoy

No una técnica aislada, sino esta combinación:

```text
schema-driven candidate extraction
+ ontology-first canonical compilation
+ n-ary typed frames with qualifiers
+ explicit provenance
+ conservative linking and merge
+ declarative graph validation
+ explicit graph reasoning verification
+ contradiction / temporal / corpus consistency passes
+ append-only patchable audit trail
```

---

## 9. Métricas mínimas por módulo

## 9.1 `micro-extractor`

- mention span F1
- type F1
- argument / role F1
- schema validity rate
- perturbation robustness drop
- confidence calibration error
- long-context degradation

## 9.2 `canonical compiler`

- entity linking accuracy
- false-link rate
- false-merge rate
- ambiguous-but-forced-link rate
- alias normalization precision
- qualifier preservation rate
- provenance completeness
- patch reproducibility
- canonical stability across reruns

## 9.3 `relation/validation`

- relation F1
- contradiction precision / recall
- unsupported-fact surfacing rate
- temporal consistency score
- rule-inference precision
- ontology-violation recall
- corpus inconsistency detection precision
- accepted-frame precision after validation

## 9.4 Pipeline end-to-end

- downstream task gain over raw RAG chunks
- token reduction toward final LLM
- audit completeness
- rollback success rate
- unresolved ambiguity rate

---

## 10. Anti-patrones

1. **“Semantic Compilation = prompt con JSON”**  
   Falso. Eso produce forma, no garantía semántica.

2. **Triples SPO como única IR**  
   Insuficiente para qualifiers, temporalidad, confidence y provenance. [SC12]

3. **Forzar entity linking siempre**  
   Introduce errores silenciosos y sesgo de popularidad. [SC21]

4. **Canonización sin ontología o taxonomía**  
   Produce labels inestables y baja interoperabilidad. [SC22][SC23]

5. **Constrained decoding como único validador**  
   Puede mejorar sintaxis y empeorar semántica. [SC7][SC8]

6. **Merge destructivo**  
   Borra tiempo, modalidad, negación y conflicto.

7. **No distinguir observado de inferido**  
   Destruye trazabilidad epistemológica.

8. **LLM único como “graph judge” universal**  
   Los validadores aprendidos ayudan, pero deben vivir dentro de una pila con reglas y evidencia explícita. [SC28][SC29]

9. **Clasificación relacional exhaustiva O(n²) sobre texto largo**  
   Ineficiente y poco robusta; usa candidate pruning. [SC25][SC33]

10. **Esperar que el LLM final arregle esta capa**  
    Si la compilación semántica está mal, el LLM final solo razona sobre una realidad mal compilada.

---

## 11. Arquitectura recomendada final

```text
EvidenceBundle
  ↓
Evidence normalization
  ↓
Micro-extractor
  ├─ mention spotting
  ├─ typing / trigger detection
  ├─ role assembly
  ├─ structured-output repair
  └─ hard-case routing
  ↓
Canonical compiler
  ├─ lexical normalization
  ├─ mention clustering / coreference
  ├─ entity linking
  ├─ predicate mapping
  ├─ frame compilation
  ├─ qualifier normalization
  ├─ conservative merge
  ├─ provenance + versioning
  └─ JSON + RDF projection
  ↓
Relation / validation
  ├─ relation candidate generation
  ├─ RE / DocRE / ERE classification
  ├─ JSON Schema validation
  ├─ SHACL validation
  ├─ OWL RL / SHACL Rules inference
  ├─ fact verification cascade
  ├─ contradiction detection
  ├─ temporal / causal consistency
  └─ corpus inconsistency surfacing
  ↓
CompilationBundle
```

## 11.1 Recomendación operativa inicial

La implementación inicial recomendada es esta:

```text
Retrieval
  → schema-driven micro-extractor (compacto)
  → deterministic ontology-first compiler
  → SHACL/OWL validation + contradiction pass
  → task projection
  → final LLM
```

### Lo que no metería en la etapa inicial
- inferencia causal automática demasiado agresiva;
- LLM judge como árbitro central;
- linking abierto sin restricciones;
- ontología inducida online en runtime.

---

## 12. Referencias base

- [SC1] Lu et al. (2022), **UIE — Unified Structure Generation for Universal Information Extraction**. ACL 2022.  
  <https://aclanthology.org/2022.acl-long.395/>

- [SC2] Liu et al. (2023), **RexUIE — A Recursive Method with Explicit Schema Instructor for Universal Information Extraction**. Findings of EMNLP 2023.  
  <https://aclanthology.org/2023.findings-emnlp.1024.pdf>

- [SC3] Zaratiana et al. (2025), **GLiNER2: An Efficient Multi-Task Information Extraction System with Schema-Driven Interface**. arXiv 2025.  
  <https://arxiv.org/abs/2507.18546>

- [SC4] Liao et al. (2025), **RUIE: Retrieval-based Unified Information Extraction using Large Language Model**. COLING 2025.  
  <https://aclanthology.org/2025.coling-main.645.pdf>

- [SC5] Zhu et al. (2025), **Towards Robust Universal Information Extraction: Dataset, Evaluation, and Solution**. ACL 2025.  
  <https://aclanthology.org/2025.acl-long.1360.pdf>

- [SC6] Shen et al. (2025), **SLOT — Structuring the Output of Large Language Models**. EMNLP Industry 2025.  
  <https://aclanthology.org/2025.emnlp-industry.32.pdf>

- [SC7] Schall et al. (2025), **The Hidden Cost of Structure: How Constrained Decoding Affects Language Model Performance**. RANLP 2025.  
  <https://aclanthology.org/2025.ranlp-1.124.pdf>

- [SC8] Raspanti et al. (2025), **Grammar-Constrained Decoding Makes Large Language Models Better Problem Generators**. ACL Industry 2025.  
  <https://aclanthology.org/2025.acl-industry.34.pdf>

- [SC9] Shrimal et al. (2025), **PARSE: LLM Driven Schema Optimization for Reliable Structured Extraction**. EMNLP Industry 2025.  
  <https://aclanthology.org/2025.emnlp-industry.184.pdf>

- [SC10] JSON Schema Draft 2020-12 — **JSON Schema Core**.  
  <https://json-schema.org/draft/2020-12/json-schema-core>

- [SC11] Bryan & Nottingham (2013), **RFC 6902 — JSON Patch**; JSON Schema Validation 2020-12.  
  <https://datatracker.ietf.org/doc/html/rfc6902>  
  <https://json-schema.org/draft/2020-12/json-schema-validation>

- [SC12] W3C, **Defining N-ary Relations on the Semantic Web**.  
  <https://www.w3.org/TR/swbp-n-aryRelations/>

- [SC13] W3C, **RDF 1.2 Concepts and Abstract Data Model**.  
  <https://www.w3.org/TR/rdf12-concepts/>

- [SC14] W3C, **PROV-O: The PROV Ontology**.  
  <https://www.w3.org/TR/prov-o/>

- [SC15] W3C, **SHACL 1.2 Core**.  
  <https://www.w3.org/TR/shacl12-core/>

- [SC16] W3C, **SHACL 1.2 Rules**.  
  <https://www.w3.org/TR/shacl12-rules/>

- [SC17] W3C, **OWL 2 Web Ontology Language Profiles (Second Edition)**.  
  <https://www.w3.org/TR/owl2-profiles/>

- [SC18] Ayoola et al. (2022), **ReFinED: An Efficient Zero-shot-capable Approach to End-to-End Entity Linking**. NAACL Industry 2022.  
  <https://aclanthology.org/2022.naacl-industry.24.pdf>

- [SC19] Agarwal et al. (2022), **Entity Linking via Explicit Mention-Mention Coreference Modeling**. NAACL 2022.  
  <https://aclanthology.org/2022.naacl-main.343.pdf>

- [SC20] Zaporojets et al. (2022), **Joint Models for Entity Linking and Coreference Resolution**. ACL 2022.  
  <https://aclanthology.org/2022.acl-short.88.pdf>

- [SC21] Chen et al. (2021), **Evaluating Entity Disambiguation and the Role of Popularity in Retrieval-Based NLP**. ACL 2021.  
  <https://aclanthology.org/2021.acl-long.345.pdf>

- [SC22] Pan et al. (2025), **Taxonomy-Driven Knowledge Graph Construction for Domain-Specific Scientific Applications**. Findings of ACL 2025.  
  <https://aclanthology.org/2025.findings-acl.223.pdf>

- [SC23] Chepurova et al. (2026), **Wikontic: Constructing Wikidata-Aligned, Ontology-Aware Knowledge Graphs with Large Language Models**. EACL 2026.  
  <https://aclanthology.org/2026.eacl-long.388.pdf>

- [SC24] Boylan et al. (2025), **GLiREL — Generalist Model for Zero-Shot Relation Extraction**. NAACL 2025.  
  <https://aclanthology.org/2025.naacl-long.418.pdf>

- [SC25] Armingaud & Besançon (2025), **GLiDRE: Generalist Lightweight Model for Document-level Relation Extraction**. arXiv 2025.  
  <https://arxiv.org/abs/2508.00757>

- [SC26] Zhang et al. (2025), **CaDRL: Document-level Relation Extraction via Context-aware Differentiable Rule Learning**. COLING 2025.  
  <https://aclanthology.org/2025.coling-main.551.pdf>

- [SC27] Zhang et al. (2025), **Rethinking the Role of LLMs for Document-level Relation Extraction: a Refiner with Task Distribution and Probability Fusion**. NAACL 2025.  
  <https://aclanthology.org/2025.naacl-long.319.pdf>

- [SC28] Huang et al. (2025), **GraphJudge: Can LLMs be Good Graph Judge for Knowledge Graph Construction?**. EMNLP 2025.  
  <https://aclanthology.org/2025.emnlp-main.554.pdf>

- [SC29] Hao & Wu (2025), **Fact Verification on Knowledge Graph via Programmatic Graph Reasoning**. Findings of EMNLP 2025.  
  <https://aclanthology.org/2025.findings-emnlp.293.pdf>

- [SC30] Semnani et al. (2025), **Detecting Corpus-Level Knowledge Inconsistencies in Wikipedia with Large Language Models**. EMNLP 2025.  
  <https://aclanthology.org/2025.emnlp-main.1765.pdf>

- [SC31] Yuan & Vlachos (2024), **Zero-Shot Fact-Checking with Semantic Triples and Knowledge Graphs**. KaLLM 2024.  
  <https://aclanthology.org/2024.kallm-1.11.pdf>

- [SC32] Anuyah et al. (2025), **Automated Knowledge Graph Construction using Large Language Models and Sentence Complexity Modelling / CoDe-KG**. EMNLP 2025.  
  <https://aclanthology.org/2025.emnlp-main.783.pdf>

- [SC33] Li et al. (2025), **Efficient Document-level Event Relation Extraction**. RepL4NLP 2025.  
  <https://aclanthology.org/2025.repl4nlp-1.7.pdf>

- [SC34] Fan & Strube (2025), **Consistent Discourse-level Temporal Relation Extraction Using Large Language Models**. Findings of EMNLP 2025.  
  <https://aclanthology.org/2025.findings-emnlp.1010.pdf>

- [SC35] Robertson et al. (2026), **KGHaluBench: A Knowledge Graph-Based Hallucination Benchmark**. Findings of EACL 2026.  
  <https://aclanthology.org/2026.findings-eacl.206.pdf>

## 13. Nota de uso

Donde cito trabajos 2026, los uso como evidencia direccional reciente, no como consenso histórico cerrado.

La parte verdaderamente estable de esta spec no depende de una moda puntual, sino de una convergencia bastante clara:

**schema-driven extraction + ontology-first compilation + qualifiers + provenance + declarative validation + explicit graph verification + conflict surfacing**.
