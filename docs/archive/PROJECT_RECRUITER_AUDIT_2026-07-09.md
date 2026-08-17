> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# Auditoria E2E GSP-Gemma Para Presentacion Profesional

Fecha: 2026-07-09

## Dictamen Ejecutivo

GSP ya demuestra una ventaja selectiva frente a RAG, pero el repositorio aun no
esta listo para publicarse como prueba profesional sin correcciones.

La afirmacion defendible es:

> GSP compiled ayuda a modelos pequenos en tareas de desarrollo, planificacion,
> restricciones y conflictos current-vs-legacy cuando es necesario convertir
> evidencia en obligaciones de respuesta citables. No reemplaza universalmente
> a RAG.

La ventaja mas creible esta en:

- development/planning del dominio conocido;
- evidencia ruidosa con packing adecuado;
- version conflict con evidencia current/legacy;
- control de afirmaciones sin respaldo y trazabilidad.

La ventaja no esta demostrada todavia en:

- factual QA breve general;
- Technical/Policy naturales como mejora de contenido;
- portabilidad uniforme entre familias de modelos;
- menor latencia end-to-end.

## Hallazgos Criticos

### P0 - La evaluacion humana no es realmente ciega

`human_eval_pack.json` incluye `answer_key`, aunque tambien se escribe un archivo
separado. El launcher HTML embebe el paquete completo. Un revisor puede descubrir
que respuesta es RAG o compiled desde DevTools o inspeccionando el JSON.

Impacto: invalida metodologicamente la prueba humana si se ejecuta asi.

Correccion:

1. eliminar `answer_key` del payload publico;
2. mantenerlo solo en `human_eval_answer_key.json`;
3. regenerar los paquetes y el HTML;
4. agregar test que falle si el paquete publico contiene labels de modo.

### P0 - El repo no es reproducible desde GitHub limpio

El upstream canonico vive fuera del repo. `paths.py` lo busca localmente o en una
carpeta hermana. El workflow de GitHub solo clona este repo y luego ejecuta los
gates upstream; no descarga ni configura la fuente canonica.

Impacto: CI puede fallar en un checkout limpio aunque localmente pase.

Correccion:

1. definir una fuente upstream reproducible e inmutable para CI;
2. descargar/verificar el paquete en workflow o usar submodule/release artifact;
3. configurar `GSPGEMMA_UPSTREAM_ROOT` en CI;
4. probar en un clone limpio, no en el workspace portfolio completo.

### P0 - El estado importante no esta versionado

El ultimo commit es `9ce868f`, de 2026-06-13. El codigo, datasets, reportes y
documentos que sostienen Stage 9-13 aparecen modificados o sin seguimiento.

Impacto: un recruiter no ve una historia de ingenieria confiable ni puede saber
que artefactos constituyen la version vigente.

Correccion:

1. congelar una release portfolio;
2. limpiar temporales y reportes descartados;
3. versionar codigo, tests, datasets y un conjunto pequeno de reportes canonicos;
4. crear tag `v0.2.0-portfolio` con changelog y comandos reproducibles.

### P1 - La eficiencia por tokens esta mal interpretada

`input_token_count` cuenta texto recuperado o injected blocks, no el prompt real
enviado al proveedor. En development E2B v7:

| modo | input_token_count reportado | prompt_eval_count real | eval_count salida | latencia ms |
| --- | ---: | ---: | ---: | ---: |
| RAG | 103.39 | 509.26 | 186.48 | 6195.33 |
| compiled | 57.32 | 1376.67 | 744.15 | 14426.19 |

Compiled parece mas eficiente con `quality_per_1k_input_tokens`, pero consume un
prompt real mayor y tarda 2.33 veces mas. El scaffolding repite informacion como
QUESTION_SLOTS, REQUIRED_UNITS, ANSWER_BLUEPRINT, CLAIM_CARDS y
CITATION_BINDINGS.

Correccion:

1. agregar `actual_prompt_tokens`, `output_tokens`, `total_tokens`, TTFT si esta
   disponible, tokens/s y latencia end-to-end;
2. medir tiempo de retrieval, compilation, projection y generation por separado;
3. redefinir calidad/1k usando tokens reales del proveedor;
4. ejecutar ablacion de prompt compacto.

### P1 - `quality_score` favorece propiedades estructurales de compiled

La formula asigna 0.30 a claim support y 0.05 a bajo unsupported. Compiled tiene
ventaja por construccion en esas dimensiones. `quality_content` elimina esos dos
componentes, pero aun incluye citation ID validity y valid JSON, tambien
favorecidos por el contrato compiled.

Impacto: el headline no equivale completamente a mejor contenido.

Correccion:

1. mantener calidad estructural como metrica de seguridad/trazabilidad;
2. separar una metrica de contenido independiente;
3. incluir cobertura semantica diagnostica y evaluacion humana ciega;
4. publicar ambas, sin fusionarlas en una unica afirmacion.

### P1 - El headline vigente no representa el codigo actual

`reports-development-e2b-v7/metrics.json` fue generado antes de la incorporacion
de `quality_content` y antes del cierre Stage 13. La narrativa mezcla v7, v4,
v13 y Stage 13.

Correccion:

1. definir una unica version de codigo/datasets/prompts;
2. regenerar todos los reportes canonicos con esa version;
3. persistir hashes de dataset, prompt, codigo/model config y upstream;
4. retirar del README resultados superseded.

### P1 - Slot inference y extractor siguen acoplados al dominio

`extract_question_slots` contiene una gran cantidad de ramas y labels especificos
del portfolio GSP. `generic_development_slots` sigue siendo un diccionario
lexico manual. El extractor depende de listas regex y patrones documentales como
ADR, CI route y Version X added.

Evidencia:

- Technical Natural: compiled casi empata headline, pero pierde contenido
  `0.586611` vs RAG `0.669002` y expected support `0.192857` vs `0.414286`.
- Policy Natural: compiled pierde contenido `0.633933` vs RAG `0.676191`.
- Noisy Natural budget 10: compiled si gana contenido `0.684088` vs RAG
  `0.662546`.

Correccion:

1. representar obligaciones genericas desde la consulta: deliverable, audience,
   constraints, evidence needs, decision criteria, uncertainty y output shape;
2. mover lexicos de dominio a YAML versionado y declarativo;
3. mantener un fallback generic-domain sin labels GSP;
4. probar transferencia en un dominio que no describa el propio proyecto.

### P1 - El decision log no reproduce la decision real

El log recalcula el score de todos los candidatos despues de conocer la seleccion
final y con slots/entidades/fuentes ya cubiertos. Por eso Technical reporta score
promedio seleccionado `2.96` y rechazado `14.94`.

Impacto: no se puede afirmar de forma forense por que gano o perdio una card.

Correccion:

1. registrar cada iteracion dentro del loop del selector;
2. persistir estado antes de elegir: candidates, score breakdown, winner y
   budget restante;
3. distinguir `decision_time_score` de `post_hoc_score`;
4. agregar replay determinista del selector.

### P1 - El selector marginal no es universal

El packer marginal solo se activa para development externo no-boundary y parte
de la seleccion vieja. Stage 12 muestra:

- Noisy mejora con packer marginal;
- Technical no mejora expected support;
- Policy degrada ligeramente;
- rejected candidates covering missing slot aparece en cero, en parte por el
  problema del decision log y en parte por slots insuficientes.

Correccion:

1. no seguir agregando bonos puntuales;
2. separar inferencia de obligaciones de ranking de evidencia;
3. optimizar cobertura de obligaciones genericas y suficiencia, no labels de
   corpus;
4. permitir RAG fallback cuando la suficiencia del plan compiled sea baja.

### P2 - La suite de complejidad no mide una curva

Las 66 preguntas development y las tres suites natural externas estan marcadas
como `hard`. Esto prueba tareas complejas, pero no que la calidad se mantenga al
subir de simple a media y hard.

Correccion:

- crear familias pareadas por intencion con tres niveles de complejidad;
- medir retencion por nivel y no solo promedio hard;
- separar factual lookup, multi-document synthesis, plan y contradiction.

### P2 - Portabilidad de modelo es irregular

- Gemma 4 E2B/E4B: positivo en development.
- Llama 3.2 3B: delta positivo `+0.27641`, pero unsupported `0.159343` supera el
  objetivo `<= 0.08`.
- Qwen3 4B: smoke Stage 13 pierde `-0.087164`, unsupported `0.625`.
- Phi: no evaluable de forma robusta con el prompt actual.

Correccion:

- definir adapters de prompt por capacidades del proveedor;
- validar formato/citacion en smoke antes de benchmarks largos;
- no declarar portabilidad hasta pasar al menos dos familias con los mismos
  gates de contenido y unsupported.

## Resultados Que Si Son Defendibles

| pista | RAG quality | compiled quality | delta | lectura |
| --- | ---: | ---: | ---: | --- |
| Development E2B v7, 66 preguntas | 0.629796 | 0.800829 | +0.171033 | positivo, pero requiere rerun con metricas actuales |
| Development E4B v4, 66 preguntas | 0.541263 | 0.813005 | +0.271742 | positivo y consistente con mejor instruction following |
| Espanol E2B v13, 20 preguntas | 0.564223 | 0.732738 | +0.168515 | senal bilingue, dataset pequeno |
| Native version conflict, 6 preguntas | 0.601190 | 0.755555 | +0.154365 | caso selectivo fuerte |
| Noisy version conflict, 2 preguntas | 0.608928 | 0.825476 | +0.216548 | caso fuerte, muestra muy pequena |
| Noisy Natural budget 10, 20 preguntas | 0.739821 | 0.776254 | +0.036433 | unico externo natural con ganancia de contenido |

Resultados templados v13 deben presentarse como stress controlado, no como
generalizacion natural:

- Technical `+0.157724`;
- Policy `+0.118268`;
- Noisy `+0.211534`.

## Techo Del Enfoque Actual

El nucleo determinista actual tiene buen techo cuando:

- el dominio contiene modalidades, restricciones y versionado detectables;
- la consulta se puede convertir en obligaciones conocidas;
- hay suficiente evidencia extraible;
- la respuesta debe ser citable y auditable.

El techo baja cuando:

- la pregunta requiere conceptos no cubiertos por slots/lexicos;
- el valor esta en contexto narrativo rico que la claim card comprime;
- el prompt compiled repite demasiado scaffolding;
- el modelo no sigue el contrato de salida.

Esto no invalida GSP. Define el producto correcto: una capa selectiva despues de
RAG, con router de suficiencia, no una sustitucion universal.

## Orden De Correccion Recomendado

### Fase A - Credibilidad y publicacion

1. Corregir fuga del answer key humano.
2. Hacer CI reproducible con upstream inmutable.
3. Limpiar Git y congelar release portfolio.
4. Mantener solo reportes canonicos pequenos y manifests; publicar artefactos
   grandes como release assets.

Gate: clone limpio ejecuta contratos, tests, mock benchmark y UI.

### Fase B - Medicion honesta

5. Medir tokens reales, salida, latencia y tiempo por etapa.
6. Separar quality estructural de quality de contenido.
7. Regenerar Development, Natural y Version Conflict con el codigo actual.

Gate: ninguna afirmacion de eficiencia usa tokens parciales.

### Fase C - Mejora algoritmica decisiva

8. Crear `compact_compiled_prompt_v1` sin duplicar slots/units/blueprint/cards.
9. Registrar decision-time trace real del selector.
10. Reemplazar slots GSP por obligaciones genericas + profiles YAML opcionales.
11. Implementar sufficiency gate: si compiled carece de cobertura suficiente,
    router selecciona RAG.

Gates:

- Noisy Natural: compiled gana quality_content y unsupported;
- Technical Natural: compiled queda a menos de `0.01` de RAG en contenido;
- Policy Natural: router elige RAG salvo que compiled pase suficiencia;
- prompt tokens reales compiled <= RAG o calidad/total-token mejora;
- latencia compiled no supera 1.25x RAG en la ruta headline.

### Fase D - Validacion humana y narrativa

12. Regenerar paquete humano realmente ciego.
13. Ejecutar 30 pares con dos revisores tecnicos.
14. Completar segunda revision de expected claims.
15. Publicar narrativa con dos pistas: factual RAG y complex/controlled compiled.

Gate: preferencia humana por compiled en la pista objetivo, con ejemplos de
desacuerdo y limitaciones.

## Estado De Salud Verificado

Ejecutado el 2026-07-09:

- upstream hashes: pass;
- contract registry: pass;
- fixture replay: pass;
- ruff: pass;
- pytest: `147 passed in 523.55s`.

## Veredicto Para Contratacion

El proyecto ya muestra competencias valiosas de ingenieria IA: contratos,
provenance, evaluacion por capas, anti-gold-leakage, modelos locales,
observabilidad y analisis de fallos. La idea GSP tiene un caso de uso real.

No debe publicarse aun como "GSP supera RAG". Debe cerrarse como:

> Un router RAG/GSP que usa RAG para lectura simple o contexto claro y activa
> compilacion semantica verificable para planificacion, restricciones,
> contradicciones y evidencia ruidosa, mostrando exactamente por que eligio la
> ruta y cuanto costo.

Esa tesis es tecnicamente honesta, diferenciadora y suficientemente concreta
para una entrevista de ingenieria IA.
