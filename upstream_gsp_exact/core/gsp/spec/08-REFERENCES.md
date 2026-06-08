---
title: "08 — Base bibliográfica unificada"
scope: pipeline completo
date: 2026-04-12
---

# 08 — Referencias base

## Nota de uso

Donde se citan preprints 2026, se usan como **evidencia direccional**, no como consenso cerrado. La parte estable de esta especificación no depende de una moda puntual, sino de convergencias empíricas maduras.

---

## Retrieval / RAG [R##]

- **[R1]** Lewis et al. (2020), *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*.
  <https://arxiv.org/abs/2005.11401>
  — Paper fundacional de RAG. Establece el acoplamiento entre memoria paramétrica y no paramétrica.

- **[R2]** Formal et al. (2021), *SPLADE v2: Sparse Lexical and Expansion Model for Information Retrieval*.
  <https://arxiv.org/abs/2109.10086>
  — Learned sparse retrieval. Superior a BM25 en muchos benchmarks, preservando interpretabilidad.

- **[R3]** Gao et al. (2023), *Precise Zero-Shot Dense Retrieval without Relevance Labels (HyDE)*.
  <https://aclanthology.org/2023.acl-long.99/>
  — Hypothetical Document Embeddings. Útil en semantic gap, pero no universalmente beneficioso.

- **[R4]** Santhanam et al. (2022), *ColBERTv2: Effective and Efficient Retrieval via Lightweight Late Interaction*.
  <https://aclanthology.org/2022.naacl-main.272/>
  — Multi-vector / late interaction. Interacción token-token fina con eficiencia razonable.

- **[R5]** Chen et al. (2024), *M3-Embedding / BGE-M3*.
  <https://aclanthology.org/2024.findings-acl.137/>
  — Modelo unificado dense+sparse+multivector, multilingüe. Candidato fuerte para stack simplificado.

- **[R6]** Günther et al. (2024), *Late Chunking: Contextual Chunk Embeddings Using Long-Context Embedding Models*.
  <https://arxiv.org/abs/2409.04701>
  — Chunking contextualizado post-embedding. Mejora sobre fixed-size en docs largos.

- **[R7]** Merola & Singh (2025), *Reconstructing Context: Evaluating Advanced Chunking Strategies for RAG*.
  <https://arxiv.org/abs/2504.19754>
  — Evaluación de estrategias de chunking avanzado. Contextualización mejora retrieval ambiguo.

- **[R8]** Shin et al. (2025), *MultiDocFusion: Hierarchical and Multimodal Chunking Pipeline for Enhanced RAG on Long Industrial Documents*.
  <https://aclanthology.org/2025.emnlp-main.1062/>
  — Pipeline jerárquico y multimodal para documentos industriales largos.

- **[R9]** Ammann et al. (2025), *Question Decomposition for Retrieval-Augmented Generation*.
  <https://arxiv.org/abs/2507.00355>
  — Decomposition mejora cobertura en multi-hop; reranking contra query original es clave.

- **[R10]** Choe et al. (2025), *Hierarchical Retrieval with Evidence Curation for Open-Domain Financial Question Answering on Standardized Documents*.
  <https://aclanthology.org/2025.findings-acl.855/>
  — HiREC. Retrieval jerárquico + curation para QA financiero.

- **[R11]** Tao et al. (2025), *TreeRAG: Unleashing the Power of Hierarchical Storage for Retrieval-Augmented Generation*.
  <https://aclanthology.org/2025.findings-acl.20/>
  — Almacenamiento jerárquico para RAG. Mejora en queries de síntesis global.

- **[R12]** Liu et al. (2025), *HopRAG: Multi-Hop Reasoning for Logic-Aware Retrieval-Augmented Generation*.
  <https://aclanthology.org/2025.findings-acl.97/>
  — Razonamiento multi-hop logic-aware en RAG.

- **[R13]** Edge et al. (2024), *From Local to Global: A Graph RAG Approach to Query-Focused Summarization*.
  <https://arxiv.org/abs/2404.16130>
  — GraphRAG. Enfoque de grafo para summarización query-focused.

- **[R14]** Akarsu et al. (2026), *From BM25 to Corrective RAG: Benchmarking Retrieval Strategies for Text-and-Table Documents*.
  <https://arxiv.org/abs/2604.01733>
  — Benchmark extenso. BM25 sigue fuerte en tablas; hybrid + reranking es la receta más consistente.

- **[R15]** Medrano et al. (2026), *Scaling Retrieval Augmented Generation with RAG Fusion: Lessons from an Industry Deployment*.
  <https://arxiv.org/abs/2603.02153>
  — Lecciones de deployment industrial. Multi-query fusion no siempre ayuda post-reranking.

- **[R16]** Juclà et al. (2026), *Retrieval Enhancements for RAG: Insights from a Deployed Search Feature*.
  <https://aclanthology.org/2026.eacl-industry.13/>
  — Insights de producción. HyDE no universalmente beneficioso; hybrid es robusto.

- **[R17]** Du et al. (2025), *Context Length Alone Hurts LLM Performance Despite Perfect Retrieval*.
  <https://arxiv.org/abs/2510.05381>
  — Más contexto puede degradar LLM incluso con retrieval perfecto. Justifica minimal sufficient context.

- **[R18]** Hu et al. (2024), *Prompt Perturbation in Retrieval-Augmented Generation based Large Language Models*.
  <https://arxiv.org/abs/2402.07179>
  — Prefijos adversarios afectan RAG factual. Base para query robustness testing.

- **[R19]** Chang et al. (2025), *One Shot Dominance: Knowledge Poisoning Attack on Retrieval-Augmented Generation Systems*.
  <https://aclanthology.org/2025.findings-emnlp.1023/>
  — Un solo documento envenenado puede dominar rankings. Base para poisoning guardrails.

- **[R20]** Perçin et al. (2025), *Investigating the Robustness of Retrieval-Augmented Generation to Input Perturbations*.
  <https://aclanthology.org/2025.gem-1.38/>
  — Perturbaciones de input afectan consistentemente a RAG pipelines.

- **[R21]** Hu et al. (2024), *Prompt Perturbation in Retrieval-Augmented Generation based Large Language Models*.
  <https://arxiv.org/abs/2402.07179>
  — (Duplicado intencional del original; misma referencia que R18 en fuente original).

- **[R22]** Es et al. (2024), *RAGAs: Automated Evaluation of Retrieval Augmented Generation*.
  <https://aclanthology.org/2024.eacl-demo.16/>
  — Framework de evaluación automática. Faithfulness, relevance, context recall.

- **[R23]** Park et al. (2025), *MIRAGE: A Metric-Intensive Benchmark for Retrieval-Augmented Generation Evaluation*.
  <https://aclanthology.org/2025.findings-naacl.157/>
  — Benchmark con métricas de noise vulnerability, context acceptability, insensitivity.

- **[R24]** Li et al. (2026), *RAGPerf: An End-to-End Benchmarking Framework for Retrieval-Augmented Generation Systems*.
  <https://arxiv.org/abs/2603.10765>
  — Framework para benchmarking end-to-end con desacople de componentes.

- **[R25]** Wang et al. (2022), *Text Embeddings by Weakly-Supervised Contrastive Pre-training (E5)*.
  <https://arxiv.org/abs/2212.03533>
  — Familia E5. Embeddings single-vector fuertes para retrieval denso.

- **[R26]** Bruch et al. (2022/2024), *An Analysis of Fusion Functions for Hybrid Retrieval*.
  <https://arxiv.org/abs/2210.11934>
  — Learned convex fusion puede superar RRF con calibración. RRF robusto sin datos.

- **[R27]** Yoon et al. (2024), *ListT5: Listwise Reranking with Fusion-in-Decoder Improves Zero-shot Retrieval*.
  <https://aclanthology.org/2024.acl-long.125/>
  — Listwise reranking mejora zero-shot sobre pointwise/pairwise.

- **[R28]** Abdallah et al. (2025), *How Good are LLM-based Rerankers? An Empirical Analysis of State-of-the-Art Reranking Models*.
  <https://aclanthology.org/2025.findings-emnlp.305/>
  — LLM rerankers no universalmente superiores. Generalización variable.

- **[R29]** Jha et al. (2024), *Jina-ColBERT-v2: A General-Purpose Multilingual Late Interaction Retriever*.
  <https://aclanthology.org/2024.mrl-1.11/>
  — Retriever multilingual late-interaction.

- **[R30]** Yan et al. (2024), *Corrective Retrieval Augmented Generation (CRAG)*.
  <https://arxiv.org/abs/2401.15884>
  — Retrieval correctivo adaptativo. Base para confidence-gated loops.

- **[R31]** Asai et al. (2024), *Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection*.
  <https://openreview.net/forum?id=hSyW5go0v8>
  — Self-retrieval reflexivo. Útil como patrón pero requiere gating en producción.

- **[R32]** Ranaldi et al. (2025/2026), *Multilingual Retrieval-Augmented Generation for Knowledge-Intensive Task / CrossRAG*.
  <https://arxiv.org/abs/2504.03616>
  — RAG multilingüe. Unificación de idioma post-retrieval puede mejorar downstream.

---

## Semantic Compilation [SC##]

- **[SC1]** Lu et al. (2022), *UIE — Unified Structure Generation for Universal Information Extraction*. ACL 2022.
  <https://aclanthology.org/2022.acl-long.395/>
  — Extracción universal text-to-structure. Patrón base para schema-driven IE.

- **[SC2]** Liu et al. (2023), *RexUIE — A Recursive Method with Explicit Schema Instructor for Universal Information Extraction*. Findings EMNLP 2023.
  <https://aclanthology.org/2023.findings-emnlp.1024.pdf>
  — Schema instruction explícita mejora generalización del extractor.

- **[SC3]** Zaratiana et al. (2025), *GLiNER2: An Efficient Multi-Task Information Extraction System with Schema-Driven Interface*. arXiv 2025.
  <https://arxiv.org/abs/2507.18546>
  — Encoder compacto schema-driven. NER + clasificación + extracción jerárquica eficiente.

- **[SC4]** Liao et al. (2025), *RUIE: Retrieval-based Unified Information Extraction using Large Language Model*. COLING 2025.
  <https://aclanthology.org/2025.coling-main.645.pdf>
  — Retrieval de demostraciones mejora generalización a schemas no vistos.

- **[SC5]** Zhu et al. (2025), *Towards Robust Universal Information Extraction: Dataset, Evaluation, and Solution*. ACL 2025.
  <https://aclanthology.org/2025.acl-long.1360.pdf>
  — RUIE-Bench. 12,700 muestras, 14 perturbaciones. Extractores modernos se degradan sin hardening.

- **[SC6]** Shen et al. (2025), *SLOT — Structuring the Output of Large Language Models*. EMNLP Industry 2025.
  <https://aclanthology.org/2025.emnlp-industry.32.pdf>
  — Postprocesador de structured output. Modelo pequeño para repair.

- **[SC7]** Schall et al. (2025), *The Hidden Cost of Structure: How Constrained Decoding Affects Language Model Performance*. RANLP 2025.
  <https://aclanthology.org/2025.ranlp-1.124.pdf>
  — Constrained decoding puede degradar calidad semántica. No usar como única defensa.

- **[SC8]** Raspanti et al. (2025), *Grammar-Constrained Decoding Makes Large Language Models Better Problem Generators*. ACL Industry 2025.
  <https://aclanthology.org/2025.acl-industry.34.pdf>
  — Constrained decoding útil para generación, pero con trade-offs semánticos.

- **[SC9]** Shrimal et al. (2025), *PARSE: LLM Driven Schema Optimization for Reliable Structured Extraction*. EMNLP Industry 2025.
  <https://aclanthology.org/2025.emnlp-industry.184.pdf>
  — Schema optimization vía LLM. Guardrails de schema para extraction.

- **[SC10]** JSON Schema Draft 2020-12 — *JSON Schema Core*.
  <https://json-schema.org/draft/2020-12/json-schema-core>
  — Estándar de validación de esquemas JSON.

- **[SC11]** Bryan & Nottingham (2013), *RFC 6902 — JSON Patch*; JSON Schema Validation 2020-12.
  <https://datatracker.ietf.org/doc/html/rfc6902>
  <https://json-schema.org/draft/2020-12/json-schema-validation>
  — JSON Patch para modificaciones parciales auditables.

- **[SC12]** W3C, *Defining N-ary Relations on the Semantic Web*.
  <https://www.w3.org/TR/swbp-n-aryRelations/>
  — Patrones estándar para modelar hechos con más de dos participantes.

- **[SC13]** W3C, *RDF 1.2 Concepts and Abstract Data Model*.
  <https://www.w3.org/TR/rdf12-concepts/>
  — Triple terms, quoted triples, named graphs. Metadatos sobre aserciones.

- **[SC14]** W3C, *PROV-O: The PROV Ontology*.
  <https://www.w3.org/TR/prov-o/>
  — Ontología estándar para provenance. Compatible con OWL RL.

- **[SC15]** W3C, *SHACL 1.2 Core*.
  <https://www.w3.org/TR/shacl12-core/>
  — Restricciones estructurales sobre grafos RDF.

- **[SC16]** W3C, *SHACL 1.2 Rules*.
  <https://www.w3.org/TR/shacl12-rules/>
  — Inferencia declarativa controlada sobre grafos.

- **[SC17]** W3C, *OWL 2 Web Ontology Language Profiles (Second Edition)*.
  <https://www.w3.org/TR/owl2-profiles/>
  — OWL 2 RL: perfil para razonamiento escalable basado en reglas.

- **[SC18]** Ayoola et al. (2022), *ReFinED: An Efficient Zero-shot-capable Approach to End-to-End Entity Linking*. NAACL Industry 2022.
  <https://aclanthology.org/2022.naacl-industry.24.pdf>
  — Entity linking con tipos finos + descripciones. Escalable y zero-shot capable.

- **[SC19]** Agarwal et al. (2022), *Entity Linking via Explicit Mention-Mention Coreference Modeling*. NAACL 2022.
  <https://aclanthology.org/2022.naacl-main.343.pdf>
  — Joint mention-coreference mejora consistencia de linking.

- **[SC20]** Zaporojets et al. (2022), *Joint Models for Entity Linking and Coreference Resolution*. ACL 2022.
  <https://aclanthology.org/2022.acl-short.88.pdf>
  — Modelos conjuntos EL+coref para resolución global de identidad.

- **[SC21]** Chen et al. (2021), *Evaluating Entity Disambiguation and the Role of Popularity in Retrieval-Based NLP*. ACL 2021.
  <https://aclanthology.org/2021.acl-long.345.pdf>
  — Popularidad induce sesgo en EL. Restringir candidatos por tipo/contexto.

- **[SC22]** Pan et al. (2025), *Taxonomy-Driven Knowledge Graph Construction for Domain-Specific Scientific Applications*. Findings ACL 2025.
  <https://aclanthology.org/2025.findings-acl.223.pdf>
  — Taxonomías curadas reducen duplicación y mejoran consistencia en KG construction.

- **[SC23]** Chepurova et al. (2026), *Wikontic: Constructing Wikidata-Aligned, Ontology-Aware Knowledge Graphs with Large Language Models*. EACL 2026.
  <https://aclanthology.org/2026.eacl-long.388.pdf>
  — Ontology-aware KG construction. Qualifiers Wikidata-style + entity normalization.

- **[SC24]** Boylan et al. (2025), *GLiREL — Generalist Model for Zero-Shot Relation Extraction*. NAACL 2025.
  <https://aclanthology.org/2025.naacl-long.418.pdf>
  — Zero-shot RE generalista. Útil para candidate relation extraction.

- **[SC25]** Armingaud & Besançon (2025), *GLiDRE: Generalist Lightweight Model for Document-level Relation Extraction*. arXiv 2025.
  <https://arxiv.org/abs/2508.00757>
  — Document-level RE ligero. Candidate pruning para evitar O(n²).

- **[SC26]** Zhang et al. (2025), *CaDRL: Document-level Relation Extraction via Context-aware Differentiable Rule Learning*. COLING 2025.
  <https://aclanthology.org/2025.coling-main.551.pdf>
  — Aprendizaje de reglas doc-specific como complemento a RE neural.

- **[SC27]** Zhang et al. (2025), *Rethinking the Role of LLMs for Document-level Relation Extraction: a Refiner with Task Distribution and Probability Fusion*. NAACL 2025.
  <https://aclanthology.org/2025.naacl-long.319.pdf>
  — LLM como refiner sobre candidatos reducidos, no como extractor exhaustivo.

- **[SC28]** Huang et al. (2025), *GraphJudge: Can LLMs be Good Graph Judge for Knowledge Graph Construction?*. EMNLP 2025.
  <https://aclanthology.org/2025.emnlp-main.554.pdf>
  — LLM como graph judge: ayuda, pero no reemplaza validación formal.

- **[SC29]** Hao & Wu (2025), *Fact Verification on Knowledge Graph via Programmatic Graph Reasoning*. Findings EMNLP 2025.
  <https://aclanthology.org/2025.findings-emnlp.293.pdf>
  — PGR. Razonamiento programático sobre subgrafos mejora transparencia.

- **[SC30]** Semnani et al. (2025), *Detecting Corpus-Level Knowledge Inconsistencies in Wikipedia with Large Language Models*. EMNLP 2025.
  <https://aclanthology.org/2025.emnlp-main.1765.pdf>
  — CLAIRE. Inconsistencias corpus-level son frecuentes y detectables.

- **[SC31]** Yuan & Vlachos (2024), *Zero-Shot Fact-Checking with Semantic Triples and Knowledge Graphs*. KaLLM 2024.
  <https://aclanthology.org/2024.kallm-1.11.pdf>
  — Cascada multietapa para fact-checking con triples semánticos y KGs.

- **[SC32]** Anuyah et al. (2025), *Automated Knowledge Graph Construction using Large Language Models and Sentence Complexity Modelling / CoDe-KG*. EMNLP 2025.
  <https://aclanthology.org/2025.emnlp-main.783.pdf>
  — Sentence decomposition + complejidad mejora KG construction.

- **[SC33]** Li et al. (2025), *Efficient Document-level Event Relation Extraction*. RepL4NLP 2025.
  <https://aclanthology.org/2025.repl4nlp-1.7.pdf>
  — ERE doc-level eficiente. Retriever + classifier para event pairs.

- **[SC34]** Fan & Strube (2025), *Consistent Discourse-level Temporal Relation Extraction Using Large Language Models*. Findings EMNLP 2025.
  <https://aclanthology.org/2025.findings-emnlp.1010.pdf>
  — LLMs no fiables zero-shot para temporal. Consistencia global necesita estructura explícita.

- **[SC35]** Robertson et al. (2026), *KGHaluBench: A Knowledge Graph-Based Hallucination Benchmark*. Findings EACL 2026.
  <https://aclanthology.org/2026.findings-eacl.206.pdf>
  — Benchmark de hallucination en KG construction. Problema real y medible.

---

## Pipeline transversal / Memory / Context Engineering [GSP##]

- **[GSP1]** OpenAI Cookbook, *Context Engineering for Personalization - State Management with Long-Term Memory Notes using OpenAI Agents SDK*.
  <https://developers.openai.com/cookbook/examples/agents_sdk/context_personalization>
  — Patrones de estado persistente y memory notes para agentes con personalización.

- **[GSP2]** OpenAI Cookbook, *Context Engineering - Short-Term Memory Management with Sessions from OpenAI Agents SDK*.
  <https://developers.openai.com/cookbook/examples/agents_sdk/session_memory>
  — Gestión de memoria de corto plazo y sesiones para agentes.

- **[GSP3]** Chhikara et al. (2025), *Mem0: Building Production-Ready AI Agents with Scalable Long-Term Memory*.
  <https://arxiv.org/abs/2504.19413>
  — Memoria escalable para agentes en producción. Demuestra valor de memoria jerárquica persistente.

- **[GSP4]** Hu et al. (2025/2026), *Evaluating Memory in LLM Agents via Incremental Multi-Turn Interactions* (MemoryAgentBench).
  <https://arxiv.org/abs/2507.05257>
  — Benchmark de memoria en interacciones multi-turn incrementales. Referencia para evaluación de memory layer.

- **[GSP5]** Anthropic Engineering, *Effective context engineering for AI agents*.
  <https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents>
  — Prácticas de context engineering para agentes: trimming, compression, tool clearing, rehydration.

- **[GSP6]** *Beyond a Million Tokens: Benchmarking and Enhancing Long-Term Memory in LLMs* (LongMemEval).
  <https://arxiv.org/abs/2510.27246>
  — Benchmark de memoria de largo plazo. Evaluación de recall multi-sesión y knowledge update.

- **[GSP7]** Laban et al. (2025), *LLMs Get Lost In Multi-Turn Conversation*.
  <https://arxiv.org/abs/2505.06120>
  — Demuestra degradación de LLMs en conversaciones multi-turn largas. Justifica gestión activa de contexto.
