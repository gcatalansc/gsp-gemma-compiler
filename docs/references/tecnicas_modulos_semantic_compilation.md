# Técnicas robustas para `micro-extractor`, `canonical compiler` y `relation/validation`

## TL;DR

Si tu objetivo es **potencia + robustez**, hoy la combinación más seria no es “prompt bonito + LLM grande”. Es esta:

- **micro-extractor**: extracción **schema-driven**, con **spans**, **salida estructurada**, **entrenamiento especializado**, **ejemplos/esquemas recuperados** y **robustez ante perturbaciones**. [R1][R2][R3][R4][R5][R6][R7][R8][R9]
- **canonical compiler**: compilador **determinista/híbrido**, guiado por **ontología/taxonomía**, que compile a **predicados tipados o frames n-arios con qualifiers**, haga **entity linking/normalization**, preserve **provenance** y evite la deduplicación destructiva. [R10][R11][R12][R13][R14][R15][R22]
- **relation/validation**: capa híbrida con **extracción relacional razonada**, **constraints y reglas declarativas**, **verificador de triples/grafo**, y **búsqueda explícita de contradicciones** a nivel de corpus. [R15][R16][R17][R18][R19][R20][R21]

La regla general es simple:

> **la representación intermedia debe ser más rígida que el extractor, y la validación debe ser más rígida que la representación.**

---

## Criterio usado aquí

Cuando digo **“más potente y robusto”**, estoy priorizando:

1. **precisión semántica**;
2. **cumplimiento de schema / contrato de salida**;
3. **robustez OOD** y ante perturbaciones;
4. **trazabilidad a evidencia**;
5. **mantenibilidad / control**;
6. **latencia razonable** para producción.

---

# 1) `micro-extractor`

## Qué debe hacer

Convertir texto recuperado en **candidatos**: entidades, eventos, claims, restricciones, objetivos, fechas, roles y relaciones preliminares, **sin fijar todavía la verdad canónica**.

Su trabajo no es “entender todo el dominio”. Su trabajo es:

- **detectar**;
- **tipar**;
- **localizar spans**;
- **proponer estructuras candidatas**.

---

## Técnicas más potentes y robustas

### Tier 1 — las que sí pondría

#### 1. Extracción **schema-driven**
La técnica más sólida hoy es que el extractor opere contra un **schema explícito** y no contra prompts libres. UIE formalizó un marco unificado text-to-structure con *schema instructor*; GLiNER2 lleva esta idea a una interfaz eficiente y compacta para extracción multi-tarea y datos jerárquicos. [R1][R2]

**Qué ganas:**

- control sobre qué extraer;
- menos ambigüedad;
- mejor adaptación a nuevos tipos;
- menos dependencia de prompts ad hoc.

**Mi lectura práctica:** el extractor debe recibir siempre algo como:

- tipos válidos;
- roles válidos;
- cardinalidades esperadas;
- formato de salida;
- ejemplos positivos/negativos.

---

#### 2. Salida estructurada **con constraints**, pero **no** confiar solo en constrained decoding
Constrained decoding ayuda a asegurar validez estructural, y JSONSchemaBench lo trata como capacidad crítica con trade-offs de **eficiencia, cobertura de constraints y calidad**. Pero la evidencia de 2025 es clara: **constrained decoding por sí solo no basta**, e incluso puede degradar modelos instruction-tuned si no se adapta el prompting o el entrenamiento. [R6][R8]

Los trabajos más útiles aquí son:

- **SLOT**: un modelo ligero post-procesador mejora drásticamente schema accuracy y fidelidad semántica; pequeñas SFT + post-processing superan prompting puro por mucho. [R7]
- **BoostCD / BoostIE**: combina generación constrained y unconstrained porque sus errores son complementarios; mejora fuerte in-distribution y OOD. [R9]
- **Schema Reinforcement Learning / Thoughts of Structure**: entrena explícitamente para seguir esquemas complejos y mejora generación JSON compleja. [R6][R23]

**Conclusión práctica:**

No uses esta receta:

> `LLM + constrained decoding = extractor robusto`

Usa esta:

> `schema-driven extractor + structured output + SFT/post-process + validación`

---

#### 3. Extracción en **múltiples pases**, no en un solo JSON gigante
Para documentos reales, el patrón robusto es separar:

1. **mention spotting / span detection**;
2. **typing / role assignment**;
3. **record assembly**.

UIE ya decomponía el problema en *spotting* y *associating*; la literatura posterior refuerza esa idea. [R1][R5]

**Por qué importa:** si haces “extrae todo en una pasada”:

- empeora el recall;
- suben inconsistencias internas;
- se pierden spans exactos;
- cuesta auditar errores.

---

#### 4. `schema retrieval` + ejemplos + guidelines
En dominios variables, la mejor extracción no sale solo de un schema estático. **ASEE** muestra valor en **schema paraphrasing + schema retrieval** para extracción más robusta y versátil. Además, el trabajo sobre **annotation guidelines** muestra que las guías —incluidas las generadas automáticamente— mejoran extracción y generalización cross-schema. [R4][R5]

**Recomendación concreta:**

Antes de extraer, recupera:

- el schema más cercano;
- ejemplos positivos;
- ejemplos negativos;
- guidelines del tipo/rol.

Eso hace al extractor más estable que un prompt genérico.

---

#### 5. Robustez adversarial / perturbacional
La mayoría de extractores parecen buenos hasta que cambia un nombre, una fecha, una palabra de contexto o una superficie textual. **RUIE-Bench** documenta justamente eso: 12,700 muestras, 14 tipos de perturbación y caídas significativas en modelos UIE. También propone **Loss-guided Data Augmentation (LDA)** para mejorar robustez con menos datos. [R3]

**Esto vuelve casi obligatorio** tener:

- test suite de perturbaciones;
- entrenamiento o selección guiada por hard cases;
- medición de caída por perturbación, no solo F1 limpia.

---

### Tier 2 — muy recomendables si tu input es largo o técnico

#### 6. Preprocesamiento documental: **coreference resolution + sentence decomposition**
En documentos largos o técnicos, el extractor se degrada si recibe prosa compleja sin desambiguación previa. **CoDe-KG** muestra que quitar coreference resolution o sentence decomposition daña el rendimiento de forma fuerte; reportan que el recall cae por debajo de la mitad sin esos pasos. [R21]

**Lo usaría cuando haya:**

- correos largos;
- actas;
- documentación técnica;
- papers;
- informes médicos/jurídicos;
- narrativas con muchas menciones elípticas.

---

#### 7. Modelos gráficos/documentales para dependencias largas
La revisión de document-level IE muestra que la **resolución de coreferencia**, el **razonamiento** y las **dependencias largas** siguen siendo cuellos de botella. Los modelos basados en grafos ayudan a capturar dependencias de documento completo, aunque no resuelven todo por sí solos. [R24]

---

## Qué stack recomiendo para este módulo

### Opción robusta V1
- extractor **schema-driven**;
- salida con **spans + tipo + rol + confidence**;
- JSON/estructura validable;
- **guidelines** y ejemplos recuperados;
- set de perturbaciones para robustez.

### Opción robusta V2
- **paso 1**: spotting / spans;
- **paso 2**: typing / roles;
- **paso 3**: assembler o formatter ligero tipo SLOT;
- **paso 4**: fallback al texto fuente para spans dudosos.

---

## Qué descartaría en `micro-extractor`

- prompting puro zero/few-shot como mecanismo principal;
- extracción one-shot de documentos largos a JSON grande;
- outputs sin spans;
- extractor que devuelve solo triples simples;
- extractor sin ejemplos negativos;
- extractor evaluado solo en test limpio.

---

# 2) `canonical compiler`

## Qué debe hacer

Tomar los candidatos del extractor y producir una **representación canónica, estable, auditable y reutilizable**.

Aquí no quieres “otra opinión del modelo”. Quieres:

- normalización;
- canonización;
- entity resolution;
- qualifiers;
- deduplicación controlada;
- provenance;
- versionado;
- contratos semánticos claros.

## Mi posición fuerte

El `canonical compiler` debe ser **principalmente determinista/híbrido**, no un LLM libre.

Un LLM puede asistir en casos grises, pero el núcleo del compilador debe vivir en:

- schema;
- ontología;
- reglas;
- normalizadores;
- validadores;
- resolutores de identidad.

---

## Técnicas más potentes y robustas

### Tier 1 — las que sí pondría

#### 1. `Ontology-/taxonomy-first compilation`
La técnica más robusta es compilar **contra una ontología o taxonomía curada**, no contra labels emergentes del extractor. El trabajo taxonomy-driven para KG construction muestra que anclar la extracción a taxonomías expertas y validar con RAG reduce hallucinations y mejora F1. [R10]

**Qué significa operacionalmente:**

- tipos de entidad predefinidos;
- relaciones permitidas;
- domain/range;
- jerarquías;
- alias;
- restricciones de cardinalidad;
- mapping a conceptos canónicos.

**Resultado:** el compiler no “nombra cosas”; las **mapea** a un espacio semántico cerrado o semicurado.

---

#### 2. Representación canónica en **predicados tipados / frames n-arios con qualifiers**
No usaría SPO simple como representación única. La literatura sobre n-ary KGs y la nota de W3C sobre relaciones n-arias dejan claro el problema: muchos hechos reales involucran más de dos participantes o propiedades de la relación; descomponerlos agresivamente en triples hace perder estructura y complica la inferencia. [R12][R15]

**Recomendación concreta:**

Usa dos formatos canónicos:

### A. Formato por defecto: **hyper-relational**
Un triple principal con qualifiers.

```yaml
fact_id: F_1027
anchor:
  subject: release_v1
  relation: requires
  object: oauth_gmail
qualifiers:
  environment: desktop_local_agent
  priority: high
  status: open
  due_date: 2026-05-15
provenance:
  source_id: SPEC_V4
  span: [1024, 1098]
epistemic:
  status: observed
  confidence: 0.93
```

### B. Fallback para hechos sin sujeto/objeto claro: **role-value frame**
```yaml
frame_id: EV_442
type: deployment_event
roles:
  system: auth_service
  environment: staging
  actor: ci_pipeline
  timestamp: 2026-04-12T18:32:10Z
  outcome: failed
provenance:
  source_id: build_log_77
  span: [204, 288]
epistemic:
  status: observed
  confidence: 0.98
```

**Regla:** no fuerces todo a `(s, p, o)` si el hecho real es multi-participante.

---

#### 3. `Entity linking` + normalización con conjunto de candidatos restringido
La parte más crítica del compiler es que las entidades no queden en superficie textual. El patrón más robusto es:

- recuperar candidatos;
- restringir el espacio de salida;
- contrastar conocimiento del modelo con conocimiento externo;
- normalizar aliases.

El paper de **LLM4BioEL** es valioso aquí: usa **restrictive decoding** para garantizar salidas válidas dentro de un conjunto de entidades candidatas y **contrastive decoding** para mezclar probabilidad del LLM con señales del retriever. [R11]

**Traducción a tu arquitectura:**

El compiler debe tener un **entity linker** serio, con:

- alias index;
- candidate generation;
- reranking / contrastive scoring;
- canonical ID;
- surface forms preservadas;
- contexto local para desambiguar.

---

#### 4. **No deduplicar agresivamente** al inicio
Uno de los errores más costosos es colapsar todas las menciones de una entidad demasiado pronto. **E2RAG** lo muestra muy bien: la deduplicación agresiva borra facetas temporales y contextuales de una misma entidad. [R13]

**Regla práctica:**

- primero preserva **mentions**;
- luego crea una capa de **entity identity**;
- solo después decide fusiones;
- nunca pierdas el vínculo mention → canonical entity.

Yo modelaría:

- `Mention`
- `CanonicalEntity`
- `Fact`
- `Event`
- `Evidence`

y no saltaría directo a “entidad única”.

---

#### 5. `Provenance` obligatoria
Si el compilador no preserva procedencia, se vuelve inoperable. **PROV-O** da una base seria para representar procedencia interoperable. [R14]

Cada hecho canónico debería guardar al menos:

```yaml
provenance:
  source_id: ...
  document_version: ...
  span: ...
  extracted_by: ...
  compiled_at: ...
  upstream_evidence_hash: ...
```

Y además:

```yaml
epistemic:
  status: observed | inferred | hypothesis | conflict
  confidence: 0.0-1.0
```

Esto último es síntesis mía, pero lo considero obligatorio si quieres auditabilidad real.

---

### Tier 2 — muy recomendables

#### 6. Refinamiento iterativo guiado por ontología y por el KG actual
**Wikontic** propone una idea muy útil: extracción de tripletas candidatas, refinamiento con ontología (tipos + domain/range), y luego normalización alias-aware + deduplicación. [R22]

Eso sugiere un patrón de compiler muy sólido:

1. candidatos crudos;
2. tipado ontológico;
3. corrección o descarte por incompatibilidad;
4. normalización;
5. merge controlado;
6. inserción incremental en el grafo actual.

---

#### 7. `Current-KG-aware compilation`
El compilador no debería trabajar “a ciegas”. Debe mirar el estado actual del grafo para:

- detectar duplicados;
- reusar IDs canónicos;
- comparar qualifiers;
- decidir merge vs nueva instancia;
- detectar conflictos de valor.

---

## Qué stack recomiendo para este módulo

### Núcleo recomendado
- ontología / taxonomía;
- linker de entidades;
- compiler a predicados tipados / frames;
- provenance completa;
- deduplicación por capas:
  - mention-level
  - entity-level
  - fact-level

### Política de fusión
- **merge fuerte** solo cuando hay alta confianza;
- si no, mantener:
  - dos hechos;
  - relación `possible_same_as`;
  - estado epistemic `conflict` o `underspecified`.

---

## Qué descartaría en `canonical compiler`

- usar solo SPO plano;
- fusionar todas las menciones temprano;
- normalizar sin candidate set;
- compilar sin ontología;
- compilar sin provenance;
- mezclar hecho observado e inferencia en el mismo estado semántico;
- deduplicar borrando qualifiers temporales/contextuales.

---

# 3) `relation/validation`

## Qué debe hacer

Esta capa debe:

- enriquecer relaciones (causal, temporal, dependencia, contradicción, soporte, coreferencia, precedencia);
- validar consistencia estructural y semántica;
- detectar contradicciones locales y globales;
- asignar estado final a cada hecho.

Mi propuesta aquí es **híbrida**:

> extractor relacional + reglas/constraints + verificador + inconsistency mining

No pondría toda la carga en un solo LLM.

---

## Técnicas más potentes y robustas

### Tier 1 — las que sí pondría

#### 1. Extracción relacional con **rationales** y andamiaje lógico
Para relaciones temporales/causales/subevento/coreferencia, los mejores resultados recientes no salen de “clasifica la relación” a secas, sino de dar al modelo una estructura explicativa. **LLMERE** usa rationales basados en **event coreference** y **transitive chains** y reporta mejoras claras. [R20]

**Aplicación práctica:**
no guardes solo:

```yaml
causes(A, B)
```

guarda también:

```yaml
support:
  rationale_type: transitive_chain
  path: [A -> precedes C, C -> causes B]
```

o:

```yaml
support:
  rationale_type: event_coreference
  evidence: [e17 == e52]
```

Eso hace la capa de validación mucho más auditable.

---

#### 2. Modelos/gráficos para relaciones de largo alcance
En relaciones temporales y documentales, los modelos con estructura de grafo siguen siendo muy útiles. **GRAPHTREX** mejora extracción temporal clínica de largo alcance con enfoque span-based + graph transformer; la revisión de document-level IE refuerza que reasoning, transitivity y coreference son errores recurrentes. [R21][R24]

**Conclusión práctica:**
si tus documentos son largos o multi-evento, usa una representación gráfica intermedia para relación/validación.

---

#### 3. Validación estructural y semántica con **SHACL**
Si tu representación vive en RDF/grafo, **SHACL Core** es de lo mejor para declarar constraints formales sobre nodos y aristas. [R15]

Úsalo para validar:

- tipos requeridos;
- cardinalidad;
- datatypes;
- domain/range;
- closed shapes;
- presencia de qualifiers obligatorios;
- formatos de campos.

**Ejemplos de checks:**

- un `requirement` debe tener `subject`, `relation`, `object`;
- un hecho con `status: observed` debe tener `source_id` y `span`;
- un `temporal_relation` debe referenciar dos eventos válidos;
- si `relation = requires`, `priority` debe existir para ciertos dominios.

---

#### 4. Inferencia declarativa con **SHACL Rules** (o motor equivalente)
**SHACL Rules** añade una capa útil para generar hechos derivados o checks semánticos reproducibles. [R16]

Lo usaría para reglas como:

- si `A precedes B` y `B precedes C`, inferir `A precedes C` con marca `inferred`;
- si `A contradicts B`, propagar conflicto a claims dependientes;
- si un requisito depende de otro que está `blocked`, marcar `blocked`;
- si un evento participa en una cadena causal incompatible con tiempos observados, marcar inconsistencia.

---

#### 5. Verificador de triples/grafo tipo **GraphJudge**
La validación no puede quedarse solo en constraints simbólicas. **GraphJudge** añade justo lo que falta: un modelo entrenado para juzgar si los triples generados están soportados o son erróneos/hallucinados, con más de 90% de accuracy en graph judgement y fuerte generalización. [R17]

**Mi lectura práctica:**
después de pasar SHACL y reglas, aún necesitas un `graph judge` para casos donde:

- la estructura es válida pero el hecho está mal;
- el texto es ruidoso;
- hay ambigüedad semántica;
- el extractor produjo una relación plausible pero incorrecta.

---

#### 6. Verificación explícita por programas de razonamiento
**PGR** me parece especialmente útil para tu idea porque evita verificación implícita tipo NLI y en su lugar representa el razonamiento como un programa con funciones definidas (`MATCH`, `SEARCH`, `VERIFY`). Reporta 86.82% en FactKG y hace el proceso más transparente. [R18]

Esto es muy valioso para tu módulo porque puedes validar facts complejos como:

- dependencia;
- negación;
- multi-hop;
- compuestos condicionales.

---

#### 7. Detección de inconsistencias a nivel de corpus
La validación seria no termina en “este hecho parece soportado”. También debes preguntar:

> **¿qué lo contradice dentro del corpus?**

**CLAIRE** formaliza bien esta diferencia respecto de fact verification clásica y usa un score de inconsistencia. [R19]

Esto importa muchísimo porque un sistema puede tener:

- hechos localmente soportados,
- pero globalmente contradictorios.

**Por tanto, tu validación necesita dos modos:**

- **support check**
- **conflict search**

---

### Tier 2 — altamente útiles en dominios temporales y narrativos

#### 8. Temporal reasoning con andamiaje lógico y reflexión de consistencia
El trabajo sobre **Consistent Discourse-level Temporal Relation Extraction** propone una combinación muy útil: selección de contexto, prompts inspirados en **Allen’s interval algebra** y **reflection-based consistency learning**. [R20]

Eso se traduce muy bien a tu capa de validación:

- no validar tiempos solo por pares;
- validar la **coherencia del conjunto** de relaciones temporales.

---

#### 9. Coreference como prerequisito de relaciones buenas
La revisión de doc-level IE y CoDe-KG coinciden en esto: si coreference falla, la relación downstream se degrada. [R21][R24]

Por tanto, `relation/validation` no debería asumir que coref ya quedó “resuelto perfecto”. Debe poder:

- revisar links de coref;
- invalidar relaciones si la identidad subyacente es dudosa;
- bajar confidence si depende de coref inestable.

---

## Cascada de validación que recomiendo

Yo haría esta secuencia exacta:

### Paso 1 — `schema validation`
¿La estructura cumple el contrato?

### Paso 2 — `ontology validation`
¿Los tipos, domain/range y cardinalidades son válidos?

### Paso 3 — `local evidence support`
¿Hay evidencia textual suficiente y trazable?

### Paso 4 — `relation logic checks`
¿Respeta reglas temporales, de dependencia, causalidad o contradicción?

### Paso 5 — `graph judgement`
¿El hecho completo parece correcto según un verificador entrenado?

### Paso 6 — `global inconsistency scan`
¿Existe algún otro hecho en el corpus que lo contradiga?

### Paso 7 — `status assignment`
Asignar uno de estos estados:

- `valid`
- `unsupported`
- `contradicted`
- `ontology_misaligned`
- `underspecified`
- `inferred`
- `hypothesis`

---

## Qué descartaría en `relation/validation`

- validar solo JSON o schema;
- asumir que un hecho soportado localmente ya es correcto globalmente;
- no diferenciar `observed` de `inferred`;
- no modelar contradicción explícita;
- no hacer verificación temporal/transitiva;
- usar solo un LLM judge sin constraints declarativas;
- usar solo rules sin un verificador semántico.

---

# Recomendación cerrada por módulo

## `micro-extractor`
**Mi recomendación exacta:**

- extractor **schema-driven**;
- extracción en **múltiples pases**;
- salida con **spans**;
- **structured output** con validación;
- **guidelines/esquemas recuperados**;
- **robustness set** con perturbaciones;
- opcionalmente, formatter ligero tipo SLOT.

## `canonical compiler`
**Mi recomendación exacta:**

- núcleo **determinista/híbrido**;
- **ontología/taxonomía** como scaffold;
- compilación a **predicados tipados / frames n-arios**;
- **entity linking + alias normalization**;
- **provenance + epistemic status** obligatorios;
- **mention-preserving merge policy**;
- refinamiento contra el **KG actual**.

## `relation/validation`
**Mi recomendación exacta:**

- extracción relacional con **rationales**;
- checks de **temporalidad / dependencia / contradicción**;
- **SHACL Core** para constraints;
- **SHACL Rules** (o equivalente) para inferencia declarativa;
- **GraphJudge-class verifier** para filtrar hechos erróneos;
- **PGR-class explicit reasoning** para verificación compleja;
- **CLAIRE-class inconsistency search** para contradicciones globales.

---

# Qué implementaría yo en una V1 seria

```text
micro-extractor
  = schema-driven IE model
  + spans
  + schema/example retrieval
  + structured output validator
  + perturbation tests

canonical compiler
  = ontology-first deterministic compiler
  + entity linker
  + n-ary / hyper-relational representation
  + provenance
  + mention-preserving dedup

relation/validation
  = relation extractor
  + SHACL Core
  + SHACL Rules
  + graph judge
  + contradiction scan
```

---

# Métricas mínimas por módulo

## `micro-extractor`
- span-F1
- type/role F1
- schema compliance
- content fidelity
- robustness drop por perturbación
- recall en documentos largos

## `canonical compiler`
- entity linking accuracy
- alias normalization precision
- dedup precision / false merge rate
- qualifier preservation rate
- provenance completeness
- conflict surfacing rate

## `relation/validation`
- constraint violation rate
- triple acceptance precision
- contradiction precision/recall
- temporal consistency score
- inferred-fact precision
- global graph consistency score

---

# Mi conclusión

Si tuviera que resumir todo en una línea:

> **El mejor `micro-extractor` actual es schema-driven y multi-paso; el mejor `canonical compiler` es ontology-first y n-ary/hyper-relational con provenance; la mejor `relation/validation` es híbrida: constraints + rules + verifier + inconsistency mining.**

Ese stack es el que más se alinea con tu idea original de **semantic compilation engine**, y es mucho más robusto que “RAG + prompt + LLM final”.

---

# Referencias

- **[R1]** UIE — *Unified Structure Generation for Universal Information Extraction*. ACL 2022.  
  https://aclanthology.org/2022.acl-long.395/

- **[R2]** GLiNER2 — *An Efficient Multi-Task Information Extraction System with Schema-Driven Interface*. arXiv 2025.  
  https://arxiv.org/abs/2507.18546

- **[R3]** *Towards Robust Universal Information Extraction: Dataset, Evaluation, and Solution*. ACL 2025.  
  https://aclanthology.org/2025.acl-long.1360/

- **[R4]** *Adaptive Schema-aware Event Extraction with Large Language Models*. Findings of EMNLP 2025.  
  https://aclanthology.org/2025.findings-emnlp.419/

- **[R5]** *Instruction-Tuning LLMs for Event Extraction with Annotation Guidelines*. Findings of ACL 2025.  
  https://aclanthology.org/2025.findings-acl.677/

- **[R6]** JSONSchemaBench — *A Rigorous Benchmark of Structured Outputs for Language Models*. arXiv 2025.  
  https://arxiv.org/abs/2501.10868

- **[R7]** SLOT — *Structuring the Output of Large Language Models*. EMNLP Industry 2025.  
  https://aclanthology.org/2025.emnlp-industry.32/

- **[R8]** *The Hidden Cost of Structure: How Constrained Decoding Affects Language Model Performance*. RANLP 2025.  
  https://aclanthology.org/2025.ranlp-1.124/

- **[R9]** *Boosted Constrained Decoding for Structured NLP Tasks* / BoostIE. EMNLP 2025.  
  https://aclanthology.org/2025.emnlp-main.926/

- **[R10]** *Taxonomy-Driven Knowledge Graph Construction for Domain-Specific Scientific Applications*. Findings of ACL 2025.  
  https://aclanthology.org/2025.findings-acl.223/

- **[R11]** *Guiding Large Language Models for Biomedical Entity Linking via Restrictive and Contrastive Decoding*. Findings of EMNLP 2025.  
  https://aclanthology.org/2025.findings-emnlp.1292/

- **[R12]** *A Survey of Link Prediction in N-ary Knowledge Graphs*. EMNLP 2025.  
  https://aclanthology.org/2025.emnlp-main.1451/

- **[R13]** *Respecting Temporal-Causal Consistency: Entity-Event Knowledge Graph for Retrieval-Augmented Generation*. EACL 2026.  
  https://aclanthology.org/2026.eacl-long.90/

- **[R14]** PROV-O — *The PROV Ontology*. W3C.  
  https://www.w3.org/TR/prov-o/

- **[R15]** *Defining N-ary Relations on the Semantic Web*. W3C Working Group Note.  
  https://www.w3.org/TR/swbp-n-aryRelations/

- **[R16]** SHACL 1.2 Core. W3C.  
  https://www.w3.org/TR/shacl12-core/

- **[R17]** SHACL 1.2 Rules. W3C.  
  https://www.w3.org/TR/shacl12-rules/

- **[R18]** GraphJudge — *Can LLMs be Good Graph Judge for Knowledge Graph Construction?* EMNLP 2025.  
  https://aclanthology.org/2025.emnlp-main.554/

- **[R19]** PGR — *Fact Verification on Knowledge Graph via Programmatic Graph Reasoning*. Findings of EMNLP 2025.  
  https://aclanthology.org/2025.findings-emnlp.293/

- **[R20]** CLAIRE — *Detecting Corpus-Level Knowledge Inconsistencies in Wikipedia with Large Language Models*. EMNLP 2025.  
  https://aclanthology.org/2025.emnlp-main.1765/

- **[R21]** *Consistent Discourse-level Temporal Relation Extraction Using Large Language Models*. Findings of EMNLP 2025.  
  https://aclanthology.org/2025.findings-emnlp.1010/

- **[R22]** CoDe-KG — *an open-source, end-to-end pipeline for extracting sentence-level knowledge graphs by combining robust coreference resolution with syntactic sentence decomposition*. EMNLP 2025.  
  https://aclanthology.org/2025.emnlp-main.783/

- **[R23]** Wikontic — ontology-guided KG construction pipeline with ontology-aware refinement and alias-aware normalization. EACL 2026.  
  https://aclanthology.org/2026.eacl-long.388/

- **[R24]** *From Sentence to Document: A Comprehensive Survey on Document-Level Information Extraction*. FUTURED 2024.  
  https://aclanthology.org/2024.futured-1.6/

- **[R25]** *Learning to Generate Structured Output with Schema Reinforcement Learning*. ACL 2025.  
  https://aclanthology.org/2025.acl-long.243/
