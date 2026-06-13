# GSP Non-Degradation Contract — current package

## 1. Dictamen normativo

Este paquete **no redefine GSP**. La modularización para `GSP-Gemma Compiler` conserva el GSP original de `canonical upstream platform package` como autoridad byte-for-byte en un paquete externo bajo:

```text
upstream_gsp_exact/
```

Cualquier implementación derivada debe tratar ese árbol externo como **read-only canonical upstream**. El slice portfolio puede implementar una ruta V1 reducida y mantener copias operativas locales de workflow/documentación, pero **no puede degradar, renombrar, eliminar ni reinterpretar** contratos, campos, estados, provenance, ontología, validación, fixtures ni OpenAPI del GSP original.

## 2. Regla de autoridad

La autoridad se separa en dos planos.

### 2.1 Autoridad semántica / contractual

Orden de precedencia para contratos, schemas, IR, estados, provenance, ontology, fixtures y OpenAPI:

1. `upstream_gsp_exact/core/gsp/schemas/*.schema.json`
2. `upstream_gsp_exact/core/gsp/spec/*.md`
3. `upstream_gsp_exact/core/gsp/ontology/**`
4. `upstream_gsp_exact/core/gsp/fixtures/**`
5. `upstream_gsp_exact/core/gsp/openapi/**`
6. documentación local del slice

Si un documento local contradice al upstream exacto en semántica GSP, **prevalece el upstream exacto** y el documento local debe corregirse.

### 2.2 Autoridad operativa del slice

Orden de precedencia para alcance de implementación, read order, gates, comandos y no-goals del portfolio MVP:

1. `AGENTS.md`
2. `CODEX_HANDOFF.md`
3. `docs/10_OPERATIONAL_PRECEDENCE.md`
4. `skills/gsp-gemma/SKILL.md`
5. `harnesses/HARNESS_CONTRACT.md`
6. `prompts/01_CODEX_MASTER_PROMPT.md`
7. resto de documentación local del slice

Los archivos `upstream_gsp_exact/AGENTS.md` y `upstream_gsp_exact/CODEX_HANDOFF.md` se preservan como referencia upstream exacta, pero **no son el plan operativo activo del slice**.

## 3. Diferencia permitida: alcance implementativo, no semántico

Permitido:

- implementar primero Markdown/TXT antes que PDF/DOCX/HTML;
- usar almacenamiento local antes de infraestructura distribuida;
- usar mock de Gemma para CI;
- diferir RDF/SHACL/OWL/GraphJudge/PGR como capacidades ejecutables si se preservan sus contratos y puntos de extensión;
- implementar un subconjunto de comandos mientras los outputs sigan validando contra los schemas exactos.

Prohibido:

- eliminar campos obligatorios del upstream;
- reducir `CompilationBundle` a un formato local simplificado;
- reemplazar `ontology_snapshot` por una versión parcial;
- degradar `relations.provenance` a strings;
- omitir `uncertainty_map`;
- retirar estados epistemológicos;
- quitar predicados/relaciones canónicas como `blocks` si existen en el contrato upstream;
- convertir Semantic Compilation en prompt/JSON libre;
- usar un LLM libre como árbitro primario de canonización.

## 4. Regla de implementación V1

La V1 puede ser pequeña, pero sus artefactos deben ser contractualmente completos:

```text
RetrievalRequest
  -> EvidenceBundle       # schema exacto canonical upstream GSP
  -> CandidateBundle      # schema exacto canonical upstream GSP
  -> CompilationBundle    # schema exacto canonical upstream GSP
  -> ValidationReport     # schema exacto canonical upstream GSP
  -> UncertaintyMap       # schema exacto canonical upstream GSP
  -> TaskProjectionBundle # schema exacto canonical upstream GSP
```

Los campos que una V1 no pueda poblar con capacidades avanzadas deben completarse con valores válidos, explícitos y no engañosos (`unknown`, `partial`, `local_only`, `unsupported`, `deferred`, etc. según schema/enum), **nunca eliminados**.

## 5. Criterio de cierre

No hay degradación si y solo si:

1. los archivos canónicos copiados desde `canonical upstream GSP` tienen hash idéntico;
2. cada reporte emitido valida contra los schemas exactos;
3. los fixtures válidos/invalidos del upstream se respetan;
4. las capacidades diferidas quedan declaradas como diferidas, no removidas;
5. la documentación local no sustituye el canon.
