# Incident Report May

On May 18, a mock benchmark was accidentally presented as an Ollama benchmark in a draft note.

The correction required regenerating reports with provider `ollama` and checking that `rows=24` appeared in the Trace Explorer.

The incident showed that tests can mutate the default reports directory if `GSPGEMMA_REPORTS_DIR` is not isolated.

After the correction, tests should use a temporary reports directory when possible.

The project log must be updated when report semantics or benchmark data changes materially.

The release checklist now requires checking provider, model, row count, and dataset path before publication.
