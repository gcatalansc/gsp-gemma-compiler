from __future__ import annotations

import shlex

from typer.testing import CliRunner

from gspgemma.cli import app
from gspgemma.paths import PROJECT_ROOT

runner = CliRunner()


def test_readme_demo_commands_match_current_cli() -> None:
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")

    assert "answer --mode compiled --model gemma" not in readme
    required_commands = [
        "uv run python -m gspgemma verify-upstream-hashes",
        "uv run python -m gspgemma validate-contracts",
        "uv run python -m gspgemma fixture-replay",
        "uv run python -m gspgemma ingest examples/corpus",
        'uv run python -m gspgemma retrieve --query "What must pass before benchmark execution?"',
        'uv run python -m gspgemma compile --query "What must pass before benchmark execution?"',
        'uv run python -m gspgemma project --query "What must pass before benchmark execution?"',
        "uv run python -m gspgemma answer --mode compiled --provider mock",
        "uv run python -m gspgemma benchmark --dataset examples/qa_gold.json --provider mock",
        "uv run pytest -q",
        "uv run ruff check .",
    ]
    for command in required_commands:
        assert command in readme


def test_readme_preserves_scope_boundaries() -> None:
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")

    assert "upstream_gsp_exact/core/gsp/" in readme
    assert "The slice does not copy or reduce public schemas." in readme
    assert "MCP server implementation" in readme
    assert "GSPGEMMA_REPORTS_DIR" in readme
    assert "docs/METRICS_REFERENCE.md" in readme
    assert "docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md" in readme
    assert "https://github.com/gcatalansc/gsp-spec" in readme


def test_readme_cli_commands_execute_with_temp_reports(tmp_path, monkeypatch) -> None:
    reports_dir = tmp_path / "reports"
    monkeypatch.setenv("GSPGEMMA_REPORTS_DIR", str(reports_dir))
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    prefix = "uv run python -m gspgemma "
    commands = [
        shlex.split(line.removeprefix(prefix))
        for line in readme.splitlines()
        if line.startswith(prefix)
    ]

    assert commands
    for command in commands:
        if command and command[0].startswith("robustness-"):
            continue
        if command and command[0] in {"human-eval-pack", "spanish-development-robustness"}:
            continue
        if "--provider" in command and command[command.index("--provider") + 1] == "ollama":
            continue
        if "--reports-dir" in command:
            command[command.index("--reports-dir") + 1] = str(reports_dir)
        if command and command[0] == "ui":
            command = ["ui", "--reports", str(reports_dir), "--build-only"]
        result = runner.invoke(app, command)
        assert result.exit_code == 0, f"{command}: {result.output}"

    assert (reports_dir / "metrics.json").exists()
    assert (reports_dir / "benchmark.md").exists()
    assert (reports_dir / "ui" / "index.html").exists()


def test_metrics_profile_documents_report_fields() -> None:
    profile = (PROJECT_ROOT / "docs" / "METRICS_REFERENCE.md").read_text(encoding="utf-8")

    for field in [
        "input_token_count",
        "citation_id_validity",
        "citation_validity",
        "claim_support_rate",
        "unsupported_claim_rate",
        "answer_relevance",
        "context_compression_ratio",
        "contradiction_cluster_count",
        "latency_ms",
        "valid_json_rate",
        "abstention_rate",
        "supported_claims_per_100_input_tokens",
        "answer_quality_per_input_token",
        "noise_filtering_gain",
        "prompt_workload_score",
        "direct_answer_rate",
        "small_model_efficiency_score",
        "semantic_support_similarity",
        "quality_score",
        "quality_content",
        "certainty_score",
        "complexity_score",
        "answer_unit_coverage_rate",
        "post_answer_verifier_pass_rate",
        "repair_needed_rate",
        "repair_candidate_unit_coverage_rate",
        "model_repair_run_rate",
        "model_repair_candidate_unit_coverage_rate",
        "expected_claim_coverage",
        "expected_claim_support_rate",
        "extra_claim_rate",
        "abstention_correctness",
        "thinking_enabled_rate",
        "thinking_tokens_estimate",
        "thinking_overhead_ratio",
        "thinking_quality_gain",
        "graph_node_recall",
        "graph_edge_support_rate",
        "path_coverage",
        "multi_hop_path_success",
        "quality_per_1k_input_tokens",
        "hard_question_retention",
        "contradiction_surface_rate",
    ]:
        assert field in profile
    assert "raw" in profile
    assert "rag" in profile
    assert "compiled" in profile
    assert "graph-compiled" in profile


def test_local_demo_docs_reference_ollama_sqlite_and_portfolio_dataset() -> None:
    guide = (PROJECT_ROOT / "docs" / "USER_GUIDE_ES.md").read_text(encoding="utf-8")
    results = (PROJECT_ROOT / "docs" / "CURRENT_RESULTS.md").read_text(encoding="utf-8")
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")

    for content in [guide, readme]:
        assert "ollama" in content.lower()
        assert "gemma4:e2b" in content
        assert "gemma4:e4b" in content
    assert "--store sqlite" in guide
    assert "quality_content" in results
    assert "examples/qa_gold_v2.json" in readme
    assert "examples/eval_corpus_v2" in readme


def test_readme_has_recruiter_inspection_path() -> None:
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")

    assert "**Probar**" in readme
    assert "**Integrar**" in readme
    assert "**Entender**" in readme
    assert "**Auditar**" in readme
    assert "demo-reports/demo.html" in readme
    assert "no utiliza prompts LLM ocultos" in readme
    assert "18 documentos" in readme
    assert "24 preguntas categorizadas" in readme
