---
title: "07 — Anti-patrones consolidados"
scope: pipeline completo
date: 2026-04-12
---

# 07 — Anti-patrones consolidados

Este documento unifica los anti-patrones de ambos módulos, añade diagnóstico y remediación para cada uno.

---

## Retrieval / RAG

### AP-R1: "Vector DB = RAG"

**Error:** Creer que recuperar embeddings top-k de una base vectorial constituye una arquitectura RAG robusta.

**Diagnóstico:** Sistema que no tiene fusión, reranking, curation ni corrective loops. Recall alto pero precisión baja; evidencia redundante y sin curación.

**Remediación:** Implementar el pipeline completo: candidate generation → fusion → reranking → curation → confidence gating.

---

### AP-R2: Fixed-size chunks como única estrategia

**Error:** Dividir documentos en chunks de N tokens con sliding window como única política de chunking.

**Diagnóstico:** Chunks que cortan tablas, captions, secciones; pérdida de jerarquía documental. Retrieval pobre en documentos estructurados [R6][R8].

**Remediación:** Structure-aware chunking como política principal. Late chunking y multimodal chunking como escalado.

---

### AP-R3: Dense-only por defecto

**Error:** Usar solo retrieval denso sin canal sparse.

**Diagnóstico:** Baja precisión en queries con IDs, números, artículos legales, tablas. Dense-only no domina universalmente en estos regímenes [R14][R16].

**Remediación:** Retrieval híbrido (sparse + dense) como default. BM25/SPLADE con peso alto en dominios exact-match.

---

### AP-R4: RRF siempre

**Error:** Usar RRF como fusión fija sin considerar alternativas calibradas.

**Diagnóstico:** Sub-óptimo cuando se dispone de datos de calibración. Learned convex fusion puede ser mejor [R26].

**Remediación:** Si hay dev set, evaluar learned convex fusion. RRF como fallback robusto.

---

### AP-R5: HyDE en todas las queries

**Error:** Activar HyDE por defecto para todas las consultas.

**Diagnóstico:** Puede empeorar precisión en queries numéricas, exactas o dominios de tablas [R15][R16].

**Remediación:** HyDE solo bajo gating, cuando hay semantic gap fuerte. Desactivar en queries exact-match/numéricas.

---

### AP-R6: LLM reranker everywhere

**Error:** Usar LLM-based reranking como default universal.

**Diagnóstico:** Costoso, generalización variable en queries novedosas, overhead alto [R28][R29].

**Remediación:** Cross-encoder como default. LLM reranker solo como escalado bajo gating.

---

### AP-R7: Top-k concat sin curación

**Error:** Concatenar los top-k resultados sin deduplicación, cobertura ni diversidad.

**Diagnóstico:** Ruido, redundancia, longitud excesiva. Más contexto puede empeorar rendimiento del LLM [R17].

**Remediación:** Evidence curation con función objetivo multi-criterio (relevancia + cobertura + diversidad + suficiencia).

---

### AP-R8: No registrar provenance

**Error:** No preservar metadatos de origen por cada chunk recuperado.

**Diagnóstico:** Imposibilidad de auditar resultados; debugging ciego.

**Remediación:** Provenance obligatorio: doc_id, chunk_id, source_uri, section_path, page, span, version, canal de recuperación.

---

### AP-R9: No separar retrieval confidence de answer confidence

**Error:** Tratar la confianza de retrieval y la confianza de respuesta como la misma señal.

**Diagnóstico:** No se puede diagnosticar si un fallo fue de retrieval o de generation.

**Remediación:** `retrieval_confidence` como señal separada en el `EvidenceBundle`.

---

### AP-R10: Evaluar solo answer accuracy

**Error:** Medir solo si la respuesta final es correcta, sin descomponer por componente.

**Diagnóstico:** Oculta si el fallo fue de retrieval, reranking, packing o generation [R22][R23][R24].

**Remediación:** Evaluación desacoplada por componente (ver [`05-EVALUATION.md`](05-EVALUATION.md)).

---

## Semantic Compilation

### AP-SC1: "Semantic Compilation = prompt con JSON"

**Error:** Creer que un prompt con instrucciones de formato JSON constituye compilación semántica.

**Diagnóstico:** Produce forma, no garantía semántica. Sin validación ontológica, sin provenance, sin control de merge.

**Remediación:** Schema-driven extraction + ontology-first compilation + validation pipeline formal.

---

### AP-SC2: Triples SPO como única IR

**Error:** Representar hechos solo como triples sujeto-predicado-objeto sin qualifiers.

**Diagnóstico:** Insuficiente para temporalidad, confidence, provenance, modalidad, hechos n-arios [SC12].

**Remediación:** Frames tipados con qualifiers, temporal, epistemic y provenance.

---

### AP-SC3: Forzar entity linking siempre

**Error:** Forzar un enlace a KB externa para toda mención, incluso con baja confianza.

**Diagnóstico:** Errores silenciosos y sesgo de popularidad [SC21]. Entidades mal resueltas propagan errores downstream.

**Remediación:** `ambiguous` y `local_only` como salidas válidas. Linking restringido por tipo/contexto.

---

### AP-SC4: Canonización sin ontología o taxonomía

**Error:** Producir labels canónicos sin una ontología o taxonomía curada como referencia.

**Diagnóstico:** Labels inestables entre ejecuciones, baja interoperabilidad, duplicación [SC22][SC23].

**Remediación:** Ontology-first compilation. Taxonomía curada como base de canonización.

---

### AP-SC5: Constrained decoding como único validador

**Error:** Confiar solo en constrained decoding para garantizar fidelidad estructural.

**Diagnóstico:** Mejora sintaxis pero puede empeorar semántica [SC7][SC8]. No detecta inconsistencias ontológicas.

**Remediación:** Constrained decoding como ayuda, no como única defensa. Validación con JSON Schema + SHACL + fact verification.

---

### AP-SC6: Merge destructivo

**Error:** Mergear entidades o frames borrando qualifiers, tiempo, modalidad o negación.

**Diagnóstico:** Pérdida de información epistemológica irreversible. Imposibilidad de distinguir versiones o contextos.

**Remediación:** Conservative merge que preserva todos los qualifiers. No mergear si hay conflicto temporal o epistemológico.

---

### AP-SC7: No distinguir observado de inferido

**Error:** No marcar si un hecho fue observado en evidencia o inferido por reglas.

**Diagnóstico:** Destruye trazabilidad epistemológica. Hechos inferidos se tratan como verdad directa.

**Remediación:** `epistemic_status` obligatorio: `observed`, `inferred`, `reported`, `user_stated`, `hypothesis`, `negated`, `conflicted`, `retracted`.

---

### AP-SC8: LLM único como "graph judge" universal

**Error:** Usar un solo LLM como verificador universal de todo el grafo compilado.

**Diagnóstico:** Los validadores aprendidos ayudan, pero deben vivir dentro de una pila con reglas y evidencia explícita [SC28][SC29].

**Remediación:** Cascada de verificación: determinista → razonamiento explícito → LLM solo para residuos.

---

### AP-SC9: Clasificación relacional exhaustiva O(n²)

**Error:** Clasificar todas las parejas posibles de entidades/frames en documentos largos.

**Diagnóstico:** Ineficiente, poco robusta. Explosión cuadrática de candidatos [SC25][SC33].

**Remediación:** Candidate pruning por tipo, proximidad, coreference chains. Retriever + classifier para event pairs.

---

### AP-SC10: Esperar que el LLM final arregle esta capa

**Error:** Asumir que un LLM potente downstream compensará errores de compilación semántica.

**Diagnóstico:** Si la compilación está mal, el LLM final razona sobre una realidad mal compilada. Garbage in, garbage out.

**Remediación:** Invertir en calidad de compilación. La calidad del pipeline se mide por la calidad de la base que recibe el LLM final.

---

### AP-SC11: `ontology_snapshot` como string opaco sin resolución canónica

**Error:** Publicar `ontology_snapshot` como un conjunto de strings sin familia resoluble de assets, shapes, rules y perfil RDF.

**Diagnóstico:** La compilación parece ontology-first en la prosa, pero runtime y validación quedan parcialmente narrativos. Se rompe la reproducibilidad del snapshot y se debilita la validación declarativa.

**Remediación:** Resolver `ontology_snapshot` mediante `core/gsp/ontology/registry.json` y materializar el mismo snapshot en `snapshots/`, `shapes/`, `rules/`, `rdf/` y `provenance/`.
