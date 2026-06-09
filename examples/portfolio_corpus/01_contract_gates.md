# Contract Gates

Upstream hash verification must pass before any benchmark is considered valid.

Contract validation must pass before benchmark execution.

Fixture replay must pass before benchmark execution.

Benchmark execution must not proceed when fixture replay fails.

The implementation must validate EvidenceBundle, CandidateBundle, CompilationBundle, ValidationReport, UncertaintyMap, and TaskProjectionBundle against upstream schemas.

## Noisy Notes

Recruiters may skim reports quickly, so the repository also keeps CSV and Markdown summaries. These notes mention benchmark execution, validation, reports, retrieval, and compilation repeatedly without adding new canonical requirements.
