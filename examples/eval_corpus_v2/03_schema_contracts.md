# Schema Contracts

EvidenceBundle must validate against the upstream `evidence.bundle` schema before compilation.

CandidateBundle must validate against the upstream `candidate.bundle` schema before benchmark scoring.

CompilationBundle must validate against the upstream `compilation.bundle` schema and must not omit required upstream fields.

ValidationReport and UncertaintyMap must be written when compilation runs.

TaskProjectionBundle must validate against the upstream `task.projection.bundle` schema before a compiled answer is requested.

No reduced local public schema may shadow an upstream schema name.
