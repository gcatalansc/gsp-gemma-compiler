# Activos ontológicos y de validación

Este directorio materializa la familia resoluble usada por `SemanticCompilationRequest.ontology_snapshot`.

## Contenido

- `registry.json` resuelve referencias lógicas a paths literales del árbol.
- `snapshots/core/ontology.snapshot.manifest.json` fija el snapshot ontológico consumible por el compilador.
- `snapshots/core/predicate_registry.json` publica el mapping 1:1 entre IDs contractuales y predicados ontológicos.
- `shapes/` publica shapes SHACL para validación estructural en RDF.
- `rules/` publica reglas declarativas para inferencia controlada.
- `rdf/` publica el perfil de proyección RDF y named graphs.
- `provenance/` publica el perfil PROV-O usado por la proyección persistente.

## Convención de resolución

Una referencia de `ontology_snapshot` **MUST** resolverse mediante `core/gsp/ontology/registry.json`.

## Convención canónica de IDs

Los assets ontológicos usan **CURIEs canónicos `gsp:*`** como identificadores primarios. Los IDs contractuales (`project`, `decision.adopted`, `depends_on`) solo sobreviven como aliases explícitos dentro de `alias_maps.json` y `predicate_registry.json`.

Ejemplos:

- `ontology://types` → `core/gsp/ontology/snapshots/core/type_hierarchy.ttl`
- `ontology://predicates` → `core/gsp/ontology/snapshots/core/predicate_registry.json`
- `ontology://relations` → `core/gsp/ontology/snapshots/core/relation_constraints.ttl`
- `ontology://aliases` → `core/gsp/ontology/snapshots/core/alias_maps.json`
- `ontology://kb` → `core/gsp/ontology/snapshots/core/kb_snapshot.json`
- `ontology://shacl-shapes` → `core/gsp/ontology/shapes/core-validation.shacl.ttl`
- `ontology://shacl-rules` → `core/gsp/ontology/rules/core-inference.rules.ttl`
- `ontology://rdf-projection` → `core/gsp/ontology/rdf/projection-profile.ttl`
- `ontology://prov-profile` → `core/gsp/ontology/provenance/prov-profile.ttl`
