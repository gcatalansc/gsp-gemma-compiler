# Mock Provider And CI

The mock provider must remain available so CI can run without GPU, local model server, or API keys.

GitHub Actions must use the mock provider for benchmark execution.

The CI workflow must run upstream hash verification, contract validation, fixture replay, pytest, ruff, and the portfolio benchmark.

The CI workflow must not require Ollama to be installed.

Mock benchmark output is deterministic and suitable for regression testing.

Real Ollama output is useful for demos but is not required for deterministic CI.
