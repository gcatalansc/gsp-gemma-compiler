# Contratos De Schema

EvidenceBundle debe validar contra el schema upstream `evidence.bundle` antes de la compilación.

CandidateBundle debe validar contra el schema upstream `candidate.bundle` antes de puntuar el benchmark.

CompilationBundle debe validar contra el schema upstream `compilation.bundle` y no debe omitir campos upstream requeridos.

ValidationReport y UncertaintyMap deben escribirse cuando corre la compilación.

TaskProjectionBundle debe validar contra el schema upstream `task.projection.bundle` antes de pedir una respuesta compilada.

Ningún schema público local reducido puede sombrear un nombre de schema upstream.
