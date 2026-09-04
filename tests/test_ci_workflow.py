from __future__ import annotations

import yaml

from gspgemma.paths import PROJECT_ROOT


def test_github_actions_ci_runs_contracts_mock_benchmark_and_quality_gates() -> None:
    workflow_path = PROJECT_ROOT / ".github" / "workflows" / "ci.yml"
    workflow_text = workflow_path.read_text(encoding="utf-8")
    workflow = yaml.safe_load(workflow_text)

    assert workflow["name"] == "CI"
    triggers = workflow.get("on", workflow.get(True))
    assert "pull_request" in triggers
    assert "push" in triggers
    assert "ollama" not in workflow_text.lower()
    assert "OPENAI_API_KEY" not in workflow_text

    required_commands = [
        "uv run python -m gspgemma verify-upstream-hashes",
        "uv run python -m gspgemma validate-contracts",
        "uv run python -m gspgemma fixture-replay",
        "uv run python -m gspgemma ingest examples/eval_corpus_v2 --store sqlite",
        (
            "uv run python -m gspgemma benchmark --dataset "
            "examples/qa_gold_v2.json --corpus-dir examples/eval_corpus_v2 "
            "--store sqlite --provider mock"
        ),
        "uv run pytest -q",
        "uv run ruff check .",
    ]
    for command in required_commands:
        assert command in workflow_text

    assert "agentic_decision_trace_v2/scenarios.json" in workflow_text
    assert "agentic_manifest_mock_v031.json" in workflow_text
    assert (
        "--freeze-manifest examples/agentic_decision_trace_v2/agentic_manifest_mock_v2.json"
        not in workflow_text
    )
    assert "--expected-total 21" in workflow_text
    assert "--evaluation-split development" in workflow_text
    assert "dist/gsp_gemma_compiler-0.2.0" not in workflow_text
    assert 'find dist -maxdepth 1 -name "*.whl"' in workflow_text
