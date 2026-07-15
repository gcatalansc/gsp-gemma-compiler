# CI Logs

The CI route runs pytest, ruff, contract validation, fixture replay, and the mock provider benchmark.
The CI route must not require Ollama or external API keys.
If the default reports directory is mutated by tests, the run is invalid for publication.
The release owner must record the provider, model, dataset path, top-k value, and row count.
