# Current Release Gates

Contract validation must pass before any benchmark report is accepted for publication.

Fixture replay must pass before benchmark execution is considered valid.

Upstream hash verification must pass before release tagging because the repository claims exact GSP preservation.

The release owner must attach `reports/benchmark.md`, `reports/metrics.json`, and the Trace Explorer screenshot to the release checklist.

If any contract report fails, benchmark results must be treated as invalid even when the model answer looks correct.

The current release gate replaced older manual review notes that only checked Markdown summaries.

Current release policy supersedes legacy manual review notes for publication decisions.

Current release policy requires contract validation, fixture replay, and upstream hash verification before publication.
