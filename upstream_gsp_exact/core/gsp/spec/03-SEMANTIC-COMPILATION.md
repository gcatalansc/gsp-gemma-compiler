---
title: "03 — Capa Semantic Compilation"
scope: post-retrieval, pre-task-projection
date: 2026-04-12
upstream: EvidenceBundle (02-RETRIEVAL-RAG.md)
downstream: CompilationBundle → Task Projection → LLM Final
---

# 03 — Capa Semantic Compilation

## 0. Tesis

En esta arquitectura, **Semantic Compilation** no es "un extractor con prompt".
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

Y la tesis técnica central:

> **La representación intermedia debe ser más rígida que la extracción, y la validación debe ser más rígida que la representación.**

> Para los contratos formales de `SemanticCompilationRequest`, `CandidateBundle` y `CompilationBundle`, ver [`04-CONTRACTS.md`](04-CONTRACTS.md).
> Para métricas y SLOs, ver [`05-EVALUATION.md`](05-EVALUATION.md).
> Para el modelo de amenazas, ver [`06-SECURITY.md`](06-SECURITY.md).

---

## 1. Base empírica resumida

La literatura y los estándares más útiles convergen en varios puntos:

- La extracción más robusta hoy es **schema-driven**: UIE formaliza extracción universal text-to-structure; RexUIE extiende esto con **explicit schema instruction**; GLiNER2 demuestra que un modelo compacto y eficiente puede cubrir NER, clasificación y extracción jerárquica con una interfaz guiada por esquema; RUIE muestra que la **recuperación de demostraciones** mejora la generalización a tareas/esquemas no vistos. [SC1][SC2][SC3][SC4]
- La robustez del extractor no puede medirse solo en test limpio: RUIE-Bench introduce 12,700 muestras con 14 perturbaciones y muestra caídas significativas en modelos UIE; su estrategia de **loss-guided data augmentation** mejora robustez usando una fracción de los ejemplos aumentados. [SC5]
- Para salidas estructuradas, **constrained decoding ayuda, pero no basta**. Los trabajos de structured output muestran que la fidelidad al esquema mejora mucho con entrenamiento/postproceso especializado; además, restricciones rígidas pueden degradar la calidad semántica si se usan como única defensa. [SC6][SC7][SC8][SC9][SC10][SC11]
- La compilación canónica robusta no debe descansar en triples SPO simples como única IR. W3C documenta patrones de **relaciones n-arias** cuando un hecho tiene múltiples participantes o metapropiedades; RDF 1.2 añade **triple terms / quoted triples** y datasets con named graphs, lo que permite metadatos sobre aserciones. [SC12][SC13]
- La trazabilidad debe modelarse como dato de primer nivel. PROV-O ofrece una ontología ligera y ampliamente interoperable para provenance y, salvo pocas axiomas, se alinea con OWL RL. [SC14]
- La validación fuerte no es "otro prompt". SHACL 1.2 Core define restricciones estructurales sobre grafos; SHACL 1.2 Rules añade inferencia declarativa; OWL 2 RL ofrece un perfil razonable para razonamiento escalable basado en reglas. [SC15][SC16][SC17]
- La normalización de entidades es un cuello de botella real: ReFinED muestra que tipos finos + descripciones ayudan al entity linking escalable; trabajos de joint EL+coref y mention-coreference muestran que resolver identidad de menciones de forma global mejora recuperación y consistencia; además, la popularidad induce sesgo en retrievers y linkers si no se restringen candidatos por tipo/contexto. [SC18][SC19][SC20][SC21]
- Para construcción de grafos robustos, los mejores resultados recientes son **ontology-/taxonomy-first**: taxonomías expertas, restricciones de tipo y normalización de entidades reducen duplicación y mejoran consistencia; Wikontic explicita esto con tripletas con qualifiers, restricciones Wikidata y entity normalization. [SC22][SC23]
- En relaciones y validación, lo robusto es híbrido: modelos ligeros especializados para RE/DocRE/ERE, complementados por reglas, shapes, razonamiento explícito sobre subgrafos y detectores de contradicción/corpus inconsistency. Trabajos recientes van en esa dirección con GLiREL, GLiDRE, CaDRL, PGR, GraphJudge, CLAIRE y verificadores en cascada. [SC24][SC25][SC26][SC27][SC28][SC29][SC30][SC31]
- En documentos complejos, **coreference resolution**, **sentence decomposition** y candidate pruning importan mucho; CoDe-KG y trabajos recientes de ERE/temporal extraction refuerzan que no conviene lanzar clasificación relacional exhaustiva sobre texto crudo. [SC25][SC32][SC33][SC34]

---

## 2. Principios normativos

### 2.1 Principios no negociables

1. La capa **MUST** operar **post-retrieval** sobre evidencia ya trazable. No reemplaza Retrieval/RAG; lo sucede.

2. El `micro-extractor` **MUST** producir **candidatos**, no verdad canónica.

3. El `canonical compiler` **MUST** ser **determinista o híbrido con núcleo determinista**. Un LLM libre **MUST NOT** ser el árbitro primario de canonización.

4. La representación canónica **MUST NOT** ser solo una lista de triples SPO sin qualifiers.

5. Todo objeto compilado **MUST** conservar: `source_id`, `evidence_id`, `span / locator`, `schema_version`, `ontology_version`, `extractor_version`, `timestamp`, `confidence`, `epistemic_status`.

6. La capa **MUST** distinguir explícitamente: **observed**, **inferred**, **reported**, **user_stated**, **hypothesis**, **negated**, **conflicted**, **retracted**.

7. La capa **MUST** preservar: negación, modalidad, atribución, cuantificación, tiempo, unidad/escala cuando aplique.

8. La capa **MUST NOT** forzar entity linking cuando el match no supera el umbral. "No link" o `local_entity_id` es mejor que un enlace popular pero falso.

9. La validación **MUST** tratar conflicto y contradicción como objetos explícitos, no como overwrite silencioso.

10. La capa **MUST** ser **append-only a nivel de audit log**. Las correcciones se aplican vía patch / historial, no borrando historia.

### 2.2 Principio epistemológico

La capa **SHOULD** trabajar con un esquema de mundo **híbrido**:

- **open-world** por defecto para ausencia de evidencia;
- **closed-world pockets** solo para propiedades o dominios explícitamente cerrados por ontología o por política de fuente.

Esto evita falsas contradicciones por simple falta de contexto.

### 2.3 No-responsabilidades

La capa **no** debe:

- responder al usuario;
- hacer retrieval adicional salvo fallback explícito y acotado;
- ocultar evidencia original detrás de una "copia limpia" no trazable;
- presentar inferencias como hechos observados;
- colapsar conflicto a una sola verdad sin reportarlo.

---

## 3. Representación canónica obligatoria

### 3.1 Dos representaciones, no una

La implementación robusta **SHOULD** usar dos representaciones simultáneas:

**A. Runtime IR en JSON** — para extracción, compilación, patches, validación programática rápida, debugging. Esta IR **MUST** validarse con **JSON Schema 2020-12** [SC10][SC11].

**B. Proyección persistente en RDF dataset** — para interoperabilidad, grafos persistentes, reasoning declarativo, provenance, shapes, consultas. La proyección persistente **SHOULD** usar:

- **RDF 1.2 datasets / named graphs** [SC13],
- **triple terms / quoted triples** cuando se necesiten metadatos sobre aserciones [SC13],
- **PROV-O** para provenance [SC14],
- **SHACL** para validación [SC15][SC16],
- **OWL 2 RL** para inferencia escalable [SC17].

### 3.2 Unidad semántica principal: frame tipado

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

### 3.3 Reglas de modelado

1. Hechos con más de dos participantes **MUST** modelarse como frame / n-ary relation, no como expansión SPO plana [SC12].

2. Las metapropiedades de una aserción (confianza, fuente, tiempo, estado epistemológico, autoría, validación) **MUST** vivir sobre el frame/aserción, no embebidas como texto.

3. Las relaciones entre frames (`supports`, `contradicts`, `depends_on`, `blocks`, `precedes`, `causes`) **SHOULD** modelarse explícitamente.

4. La capa **MUST** mantener separadas: **mención textual**, **entidad canónica**, **aserción / frame**, **relación entre aserciones**.

---

## 4. Submódulo A — `micro-extractor`

### 4.1 Responsabilidad exacta

El `micro-extractor` convierte evidencia recuperada en **candidatos estructurados**: menciones, spans, tipos, triggers de evento, argumentos, claims, restricciones, relaciones candidatas, cues de negación/modality/temporality.

No canoniza. No hace merge final. No decide identidad global.

### 4.2 Arquitectura recomendada

La implementación más robusta hoy no es monolítica. Es un extractor en **múltiples pases**:

```text
A1. Evidence normalization
A2. Mention spotting
A3. Typing / trigger detection
A4. Argument / role assembly
A5. Structured-output repair
A6. Confidence calibration + hard-case routing
```

**A1. Evidence normalization** — El extractor **MUST** trabajar sobre evidencia ya delimitada y enriquecida con: oraciones, spans originales, secciones, tablas linealizadas con coordenadas, metadatos de documento, contexto local suficiente. En documentos complejos, el sistema **SHOULD** incluir **coreference resolution** previa o auxiliar y **sentence decomposition** cuando la prosa sea sintácticamente densa [SC32].

**A2. Mention spotting** — La primera pasada **MUST** ser de spotting/localización, no de JSON global. Patrones robustos: UIE-style spotting/association [SC1], explicit schema instruction [SC2], compact encoder schema-driven tipo GLiNER2 para despliegue eficiente [SC3].

**A3. Typing / trigger detection** — La segunda pasada **MUST** asignar tipo de entidad, trigger/event type, claim type, measurement type, restriction/goal type. La entrada **SHOULD** incluir schema explícito, descripciones de labels, ejemplos positivos/negativos, guidelines de anotación cuando existan [SC2][SC4].

**A4. Argument / role assembly** — La tercera pasada construye registros candidatos: evento + argumentos, claim + sujeto/objeto, requirement + target/condition, measurement + variable/value/unit. Este ensamblado **SHOULD** ser independiente del spotting para evitar que un fallo estructural destruya los spans buenos.

**A5. Structured-output repair** — La salida **MUST** pasar por reparación/normalización estructural: validación contra JSON Schema [SC10][SC11], reparación por patch o formatter ligero, normalización de tipos nulos/opcionales, chequeo de cardinalidad local, rechazo de campos fuera de contrato. Para este paso, la evidencia reciente favorece: modelos pequeños afinados/postprocesadores tipo SLOT [SC6], reflexión/guardrails de schema tipo PARSE [SC9], JSON Patch para modificaciones parciales auditables [SC11].

**A6. Confidence calibration + hard-case routing** — El extractor **MUST** emitir confianza por span, tipo, rol y registro. Los casos con baja confianza **SHOULD** entrar a ruta secundaria: recuperación de ejemplos/demostraciones (RUIE-style) [SC4], extractor generativo auxiliar, o fallback controlado a LLM.

### 4.3 Política de modelos recomendada

**Default robusto:**
- **Extractor primario**: encoder compacto, schema-driven, afinado para IE general. Familias relevantes: UIE/UniEX/GLiNER2-style [SC1][SC3].
- **Ayuda contextual**: retrieval de ejemplos y esquemas para tareas no vistas [SC4].
- **Postprocesador**: formatter/repair model pequeño o guardrails + patching [SC6][SC9][SC11].

**Qué no usar como default:**
- LLM general + prompt libre + constrained decoding como único extractor. Eso mejora la forma, pero no garantiza fidelidad semántica; además, puede degradar calidad si se impone estructura rígida sin adaptación [SC7][SC8].

### 4.4 Robustez obligatoria

El `micro-extractor` **MUST** evaluarse con perturbaciones: entity replacement, context change, negation, paraphrase, sentence extension, typo / surface noise, schema paraphrasing, long-context degradation.

RUIE-Bench hace esto especialmente visible y muestra que incluso extractores modernos se degradan sin hardening explícito [SC5].

### 4.5 Contrato de salida

El `micro-extractor` produce un `CandidateBundle`. Ver [`04-CONTRACTS.md`](04-CONTRACTS.md) para el schema completo.

---

## 5. Submódulo B — `canonical compiler`

### 5.1 Responsabilidad exacta

El `canonical compiler` toma `CandidateBundle` y produce: entidades canónicas, frames tipados, ids estables, qualifiers normalizados, provenance consolidado, versiones y patches, semántica controlada por ontología. El `ontology_snapshot` que gobierna esta etapa **MUST** resolverse contra una familia materializada de assets, shapes, reglas y perfil RDF.

Es el **núcleo** de la capa.

### 5.2 Principio de diseño

El compilador **MUST** ser: **ontology-first**, **conservative by default**, **loss-aware**, **versioned**, **deterministic where possible**.

La evidencia reciente favorece precisamente eso: taxonomías/ontologías curadas, type constraints, entity normalization y qualifiers mejoran consistencia y reducen duplicación/hallucination [SC22][SC23].

### 5.3 Etapas obligatorias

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

**B1. Lexical normalization** — El compilador **MUST** normalizar de forma determinista, al menos: Unicode/whitespace, casefolding controlado, fechas, cantidades, unidades, monedas, booleanos, enumeraciones conocidas, ids y referencias documentales.

**B2. Mention clustering / local coreference** — Antes de linkar a una KB externa, el sistema **SHOULD** resolver clusters de menciones internas por documento/lote. La evidencia en EL/coref muestra que resolver menciones de forma aislada perjudica la consistencia global [SC19][SC20].

**B3. Entity linking / identity resolution** — La estrategia robusta es: (1) candidate generation restringida por tipo y dominio; (2) scoring con contexto local, descripción, tipo fino, alias, coreference cluster; (3) reranking; (4) decisión: `linked`, `ambiguous`, `local_only`. ReFinED muestra valor claro de tipos finos + descripciones, y la literatura sobre disambiguación recuerda que la popularidad produce sesgo si se recuperan candidatos "libres" [SC18][SC21]. **Regla fuerte:** el linker **MUST NOT** forzar match solo porque existe un candidato popular. `ambiguous` y `local_only` son salidas válidas.

**B4. Predicate mapping** — Los predicados candidatos **MUST** mapearse a un vocabulario controlado resuelto por `ontology_snapshot.predicate_registry_ref` (`requires`, `blocks`, `depends_on`, `causes`, `supports`, `contradicts`, `precedes`, etc.). Si no existe mapping confiable: se emite `predicate_status = provisional`, se conserva el label textual original, no se lo promociona a predicado canónico estable sin revisión.

**B5. Frame compilation** — Los hechos canónicos **MUST** compilarse como frames tipados. Tipos mínimos recomendados: `event`, `state`, `claim`, `measurement`, `requirement`, `decision`, `relation`.

**B6. Qualifier normalization** — Los qualifiers **MUST** normalizarse y no deben perderse durante merge: prioridad, estado, entorno, unidad, valor, tiempo, autoría, evidencia, confianza, condición, negación, modalidad.

**B7. Conservative merge / dedup** — La política de merge **MUST** ser conservadora. Un merge se permite solo si coinciden, o son compatibles, al menos: predicado, tipos de argumentos, identidad de argumentos, qualifiers críticos, ventana temporal, polaridad, modalidad, source scope. **No se debe mergear** si hay conflicto temporal o epistemológico.

**B8. Provenance + versioning + patch log** — Todo frame y entidad **MUST** enlazar a provenance. Para interoperabilidad, la proyección persistente **SHOULD** usar PROV-O [SC14]. Las correcciones **MUST** registrarse como JSON Patch [SC11] o `internal_op` serializable equivalente.

**B9. JSON + RDF projection** — La salida canónica **SHOULD** mantenerse en JSON para runtime y en RDF dataset para graph storage y rules.

### 5.4 Política de canonización recomendada

**Lo que sí se recomienda:**
- taxonomía / ontología curada [SC22][SC23];
- types and relation constraints [SC23];
- qualifiers de primer nivel [SC12];
- provenance explícito [SC14];
- named graphs / quoted assertions para statement-level metadata [SC13];
- linker con restricciones fuertes por tipo/contexto [SC18][SC19][SC21].

**Lo que se descarta:**
- canonización "solo con el LLM";
- relación textual abierta como IR final;
- merge por string equality;
- deduplicación que borre tiempo o modalidad;
- triple SPO como representación única.

---

## 6. Submódulo C — `relation/validation`

### 6.1 Responsabilidad exacta

Este submódulo: (1) extrae y/o refina relaciones entre entidades y frames; (2) valida estructura y ontología; (3) detecta contradicciones; (4) infiere relaciones seguras; (5) produce un `ValidationReport` y un `UncertaintyMap`, ambos publicables como contratos auxiliares; `ValidationReport` se embebe en `CompilationBundle.validation`, `UncertaintyMap` se embebe en `CompilationBundle.uncertainty_map` y `frames[].validation_state` conserva el veredicto por frame.

No es un "post-check estético". Es una **capa formal de garantía semántica**.

### 6.2 Diseño por capas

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

**C1. Relation candidate generation** — El sistema **MUST NOT** clasificar todas las parejas posibles si el documento es largo. Para evitar explosión cuadrática, **SHOULD** usar: filtros por tipo válido, proximidad textual/documental, shared evidence windows, coreference chains, candidate retrieval para event pairs [SC25][SC33].

**C2. Relation classification / refinement** — Para RE general y zero-shot: modelos especializados tipo **GLiREL** [SC24]. Para DocRE / relaciones largas: modelos document-level tipo **GLiDRE** [SC25]. Para consistencia lógica: aprendizaje de reglas doc-specific tipo **CaDRL** como complemento [SC26]. Para casos muy difíciles: refiner LLM sobre candidatos reducidos, no sobre texto crudo exhaustivo [SC27].

**C3. Schema validation** — La representación JSON **MUST** validar contra JSON Schema [SC10][SC11]. Chequeos mínimos: tipos, campos requeridos, cardinalidad local, enums, nullability, formatos, patch validity.

**C4. Ontology validation** — La proyección en grafo **MUST** validar con shapes y constraints resueltos por `snapshot_manifest_ref`. El snapshot estándar publica `type_hierarchy.ttl`, `predicate_registry.json`, `relation_constraints.ttl`, `core-validation.shacl.ttl`, `core-inference.rules.ttl`, `projection-profile.ttl` y `prov-profile.ttl`. Stack recomendado: **SHACL 1.2 Core** para structure validation [SC15], **SHACL 1.2 Rules** para inferencia declarativa controlada [SC16], **OWL 2 RL** para inferencia escalable basada en reglas [SC17]. Chequeos mínimos materializados: domain/range, cardinalidad, disjointness operativa, tipos incompatibles, relaciones prohibidas y constraints cross-node.

**C5. Rule-based inference** — La inferencia **SHOULD** ser limitada, auditable y reversible. Solo se deben inferir relaciones si la regla es declarativa, su fuente es conocida, el resultado queda marcado como `epistemic_status = inferred`, y el soporte queda explícito. El snapshot estándar materializa `same_as` transitivo seguro, `precedes` por cierre temporal y `depends_on` por cierre de dependencia.

**C6. Fact / contradiction verification** — Aquí conviene una **cascada de verificación**, no un único juez:

1. **Verificador barato** — chequeos deterministas, coincidencia exacta, constraints, NLI ligero.
2. **Verificador de razonamiento explícito** — programa de razonamiento sobre subgrafo, al estilo PGR, funciones explícitas `MATCH / SEARCH / VERIFY` [SC29].
3. **Verificador LLM / expert fallback** — solo para los residuos, con evidencia mínima y conflicto explícito.

El razonamiento explícito sobre KGs mejora verificabilidad y transparencia [SC29][SC28]. Una cascada multietapa mejora alineación con juicio humano y eficiencia [SC31].

**C7. Temporal / causal consistency** — Las relaciones temporales y causales **MUST** validarse globalmente, no solo localmente. Política: normalización temporal primero → relaciones explícitas (`before`, `overlaps`, `during`, `causes`) → chequeos de consistencia → cierre/inferencia limitada. LLMs no son especialmente fiables zero-shot en temporal extraction y la consistencia global necesita estructura y reflexión explícita [SC33][SC34].

**C8. Corpus-level inconsistency surfacing** — La validación robusta **SHOULD** incluir búsqueda de inconsistencias a nivel de corpus. CLAIRE es especialmente relevante aquí: contradicciones corpus-level no son excepciones marginales y deben surfacerse explícitamente [SC30].

### 6.3 Estado final por frame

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

## 7. Interacción con el módulo Retrieval

### 7.1 Dependencia del `EvidenceBundle`

Esta capa asume que el `EvidenceBundle` cumple las garantías definidas en [`01-ARCHITECTURE.md`](01-ARCHITECTURE.md) §3.1. En particular:

- Provenance completo por evidence item.
- Contexto local y jerárquico disponible.
- Flags de confianza, conflicto e injection ya calculados.
- Tablas linealizadas con coordenadas.

### 7.2 Feedback al Retrieval

Cuando la compilación detecta lagunas, la capa **MAY** emitir señales al módulo de Retrieval:

- `evidence_gap` — subqueries o entidades sin cobertura;
- `low_extraction_confidence` — evidencia ambigua;
- `conflict_escalation` — conflictos que requieren fuentes adicionales.

Estas señales se integran en el corrective retrieval del módulo upstream (ver [`02-RETRIEVAL-RAG.md`](02-RETRIEVAL-RAG.md) §3.7).

> Para el detalle completo de las referencias bibliográficas, ver [`08-REFERENCES.md`](08-REFERENCES.md).
