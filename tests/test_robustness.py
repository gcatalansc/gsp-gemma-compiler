from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from gspgemma.cli import app
from gspgemma.evaluation.robustness import (
    BOOTSTRAP_ITERATIONS,
    DEVELOPMENT_TYPE_TARGETS,
    EXACT_DISTRIBUTION_TOTAL,
    dataset_robustness_audit,
    development_v4_interpretation_audit,
    spanish_version_lexicon_audit,
    write_development_v4_interpretation_audit,
)
from gspgemma.paths import PROJECT_ROOT

runner = CliRunner()


def development_subset(tmp_path: Path, count: int = 3) -> Path:
    rows = json.loads(
        (PROJECT_ROOT / "examples" / "qa_development.json").read_text(encoding="utf-8")
    )
    target = tmp_path / "qa_development_subset.json"
    target.write_text(json.dumps(rows[:count], indent=2) + "\n", encoding="utf-8")
    return target


def test_dataset_robustness_audit_enforces_exact_distribution() -> None:
    report = dataset_robustness_audit(
        PROJECT_ROOT / "examples" / "qa_development.json",
        corpus_dir=PROJECT_ROOT / "examples" / "eval_corpus_v2",
    )

    assert report["status"] == "pass"
    assert report["implemented_total"] == EXACT_DISTRIBUTION_TOTAL
    assert report["development_type_counts"] == DEVELOPMENT_TYPE_TARGETS
    assert report["requested_total"] == 60
    assert report["expected_claim_distribution"]["first_20"]["row_count"] == 20
    assert report["expected_claim_distribution"]["added_rows"]["row_count"] == 46


def test_external_natural_datasets_are_balanced_and_not_fixed_suffix_templated() -> None:
    forbidden_suffix = "while preserving citations, limits, and reportability."
    for corpus in ["technical", "policy", "noisy"]:
        rows = json.loads(
            (PROJECT_ROOT / "examples" / f"qa_robust_{corpus}_natural.json").read_text(
                encoding="utf-8"
            )
        )
        counts: dict[str, int] = {}
        queries = set()
        for row in rows:
            counts[row["development_type"]] = counts.get(row["development_type"], 0) + 1
            queries.add(row["query"])
            assert row["category"] == "development"
            assert row["natural_question"] is True
            assert row["template_risk"] == "low_no_fixed_suffix"
            assert not row["query"].endswith(forbidden_suffix)
            assert len(row["expected_claims"]) >= 5
        assert len(rows) == 20
        assert len(queries) == 20
        assert set(counts) == set(DEVELOPMENT_TYPE_TARGETS)
        assert all(count == 2 for count in counts.values())


def test_robustness_audit_cli_writes_report(tmp_path) -> None:
    result = runner.invoke(
        app,
        [
            "--reports-dir",
            str(tmp_path),
            "robustness-audit",
            "--dataset",
            str(PROJECT_ROOT / "examples" / "qa_development.json"),
            "--corpus-dir",
            str(PROJECT_ROOT / "examples" / "eval_corpus_v2"),
        ],
    )

    assert result.exit_code == 0, result.output
    report = (tmp_path / "REPORT_DATASET_ROBUSTNESS_AUDIT.md").read_text(
        encoding="utf-8"
    )
    assert "Dataset Robustness Audit" in report
    assert "exact_distribution_total" in report
    assert "Expected Claim Distribution" in report


def test_robustness_topk_and_ablation_cli_write_reports(tmp_path) -> None:
    dataset = development_subset(tmp_path, count=2)
    topk_root = tmp_path / "topk"
    ablation_root = tmp_path / "ablation"

    topk = runner.invoke(
        app,
        [
            "--reports-dir",
            str(topk_root),
            "robustness-topk",
            "--dataset",
            str(dataset),
            "--corpus-dir",
            str(PROJECT_ROOT / "examples" / "eval_corpus_v2"),
            "--provider",
            "mock",
            "--models",
            "mock",
            "--top-k-values",
            "3,5",
            "--store",
            "sqlite",
        ],
    )
    assert topk.exit_code == 0, topk.output
    assert "Top-k Sensitivity" in (topk_root / "REPORT_TOPK_SENSITIVITY.md").read_text(
        encoding="utf-8"
    )

    ablation = runner.invoke(
        app,
        [
            "--reports-dir",
            str(ablation_root),
            "robustness-ablation",
            "--dataset",
            str(dataset),
            "--corpus-dir",
            str(PROJECT_ROOT / "examples" / "eval_corpus_v2"),
            "--provider",
            "mock",
            "--model",
            "mock",
            "--store",
            "sqlite",
            "--top-k",
            "8",
            "--projection-card-target",
            "8",
            "--retrieval-scoring",
            "length_bonus",
        ],
    )
    assert ablation.exit_code == 0, ablation.output
    report = (ablation_root / "REPORT_COMPILED_ABLATION.md").read_text(encoding="utf-8")
    assert "Compiled Ablation" in report
    assert "compiled_no_answer_units" in report
    assert "compiled_old_selector" in report
    assert "compiled_marginal_packer" in report
    assert "router_auto" in report
    assert "compiled_full" in report
    assert (ablation_root / "REPORT_STAGE12_CEILING_TEST.md").exists()
    assert (ablation_root / "REPORT_SELECTOR_DECISION_LOG_AUDIT.md").exists()
    assert (ablation_root / "REPORT_ROUTER_AUTO_EVALUATION.md").exists()
    assert (ablation_root / "REPORT_QUALITY_CONTENT_DIAGNOSTIC.md").exists()
    payload = json.loads((ablation_root / "compiled_ablation.json").read_text(encoding="utf-8"))
    assert payload["projection_card_target"] == 8
    assert payload["retrieval_scoring"] == "length_bonus"
    assert "quality_content" in payload["metrics"]["compiled_full"]


def test_robustness_stats_and_human_eval_pack(tmp_path) -> None:
    dataset = development_subset(tmp_path, count=2)
    source = tmp_path / "source"
    stats_root = tmp_path / "stats"
    human_root = tmp_path / "human"

    runner.invoke(app, ["--reports-dir", str(source), "validate-contracts"])
    runner.invoke(app, ["--reports-dir", str(source), "fixture-replay"])
    benchmark = runner.invoke(
        app,
        [
            "--reports-dir",
            str(source),
            "benchmark",
            "--dataset",
            str(dataset),
            "--corpus-dir",
            str(PROJECT_ROOT / "examples" / "eval_corpus_v2"),
            "--store",
            "sqlite",
            "--provider",
            "mock",
            "--top-k",
            "8",
        ],
    )
    assert benchmark.exit_code == 0, benchmark.output
    benchmark_metrics = json.loads((source / "metrics.json").read_text(encoding="utf-8"))
    compiled_rows = [
        row for row in benchmark_metrics["rows"] if row["mode"] == "compiled"
    ]
    assert compiled_rows[0]["selection_decision_log"]["version"] == (
        "selection-decision-log-v4"
    )

    stats = runner.invoke(
        app,
        [
            "--reports-dir",
            str(stats_root),
            "robustness-stats",
            "--reports",
            str(source),
        ],
    )
    assert stats.exit_code == 0, stats.output
    assert "Statistical Robustness" in (
        stats_root / "REPORT_STATISTICAL_ROBUSTNESS.md"
    ).read_text(encoding="utf-8")
    stats_payload = json.loads(
        (stats_root / "statistical_robustness.json").read_text(encoding="utf-8")
    )
    assert stats_payload["criteria"]["bootstrap_iterations"] == BOOTSTRAP_ITERATIONS
    assert stats_payload["criteria"]["quality_gate"] == "ci_low_gt_zero"
    assert "quality_influence_top_rows" in stats_payload["reports"][0]

    human = runner.invoke(
        app,
        [
            "--reports-dir",
            str(human_root),
            "human-eval-pack",
            "--source-report",
            str(source),
            "--sample-size",
            "2",
        ],
    )
    assert human.exit_code == 0, human.output
    public_pack = json.loads((human_root / "human_eval_pack.json").read_text(encoding="utf-8"))
    assert public_pack["checked_count"] == 2
    assert public_pack["sampling_strategy"]["method"] == "stratified_by_development_type"
    assert public_pack["sampling_strategy"]["no_quality_based_selection"] is True
    assert "hidden_labels" not in public_pack["examples"][0]
    assert "answer_key" not in public_pack
    assert not (human_root / "human_eval_answer_key.json").exists()
    private_key = human_root / "private" / "human_eval_answer_key.json"
    assert private_key.exists()
    answer_key = json.loads(private_key.read_text(encoding="utf-8"))
    assert len(answer_key["answer_key"]) == 2


def test_expected_claims_review_pack_cli_writes_stratified_pending_review(tmp_path) -> None:
    result = runner.invoke(
        app,
        [
            "--reports-dir",
            str(tmp_path),
            "expected-claims-review-pack",
            "--dataset",
            str(PROJECT_ROOT / "examples" / "qa_development.json"),
            "--sample-size",
            "12",
        ],
    )

    assert result.exit_code == 0, result.output
    payload = json.loads(
        (tmp_path / "expected_claims_second_review_pack.json").read_text(
            encoding="utf-8"
        )
    )
    assert payload["status"] == "pending_human_review"
    assert payload["checked_count"] == 12
    assert payload["sampling_strategy"]["method"] == "stratified_by_development_type"
    assert payload["sampling_strategy"]["no_runtime_prompt_material"] is True
    assert "source_excerpts" in payload["items"][0]
    forbidden_runtime_fields = {
        "answer",
        "prompt_sent_to_model",
        "task_projection_bundle",
        "projection_bundle",
        "model_output",
    }
    for item in payload["items"]:
        assert not (forbidden_runtime_fields & set(item))
    assert (tmp_path / "REPORT_EXPECTED_CLAIMS_SECOND_REVIEW.md").exists()


def test_spanish_lexicon_audit_passes() -> None:
    report = spanish_version_lexicon_audit()

    assert report["status"] == "pass"
    assert report["failed_count"] == 0


def write_metrics_fixture(
    root: Path,
    *,
    model: str,
    rag_quality: float,
    compiled_quality: float,
    compiled_expected: float,
    compiled_loss: bool = False,
) -> None:
    root.mkdir(parents=True, exist_ok=True)
    rag_row = {
        "question_id": "dev-q01",
        "mode": "rag",
        "development_type": "implementation_planning",
        "quality_score": rag_quality,
        "query": "Plan the release audit.",
    }
    compiled_row = {
        "question_id": "dev-q01",
        "mode": "compiled",
        "development_type": "implementation_planning",
        "quality_score": compiled_quality if not compiled_loss else rag_quality - 0.1,
        "query": "Plan the release audit.",
    }
    payload = {
        "model": model,
        "metrics": {
            "rag": {
                "quality_score": rag_quality,
                "expected_claim_support_rate": 0.2,
            },
            "compiled": {
                "quality_score": compiled_row["quality_score"],
                "expected_claim_support_rate": compiled_expected,
                "claim_support_rate": 0.9,
                "unsupported_claim_rate": 0.05,
            },
        },
        "rows": [rag_row, compiled_row],
    }
    (root / "metrics.json").write_text(json.dumps(payload), encoding="utf-8")


def test_development_v4_interpretation_audit_writes_loss_and_distribution(tmp_path) -> None:
    current = tmp_path / "current"
    baseline = tmp_path / "baseline"
    write_metrics_fixture(
        current,
        model="gemma4:e2b",
        rag_quality=0.7,
        compiled_quality=0.6,
        compiled_expected=0.35,
        compiled_loss=True,
    )
    write_metrics_fixture(
        baseline,
        model="gemma4:e2b",
        rag_quality=0.5,
        compiled_quality=0.8,
        compiled_expected=0.65,
    )

    report = development_v4_interpretation_audit(
        dataset=PROJECT_ROOT / "examples" / "qa_development.json",
        current_reports=[current],
        baseline_reports=[baseline],
    )
    write_development_v4_interpretation_audit(report, tmp_path)

    assert report["dataset_expected_claim_distribution"]["first_20"]["row_count"] == 20
    assert report["current_reports"][0]["loss_count"] == 1
    assert report["delta_compression"][0]["delta_change"] < 0
    text = (tmp_path / "REPORT_DEVELOPMENT_V4_INTERPRETATION_AUDIT.md").read_text(
        encoding="utf-8"
    )
    assert "Expected Support Comparability" in text
    assert "Public Narrative Adjustment" in text


def test_spanish_development_and_cross_model_reports(tmp_path) -> None:
    spanish_root = tmp_path / "spanish"
    matrix_root = tmp_path / "matrix"

    spanish = runner.invoke(
        app,
        [
            "--reports-dir",
            str(spanish_root),
            "spanish-development-robustness",
            "--dataset",
            str(PROJECT_ROOT / "examples" / "qa_development_es.json"),
            "--corpus-dir",
            str(PROJECT_ROOT / "examples" / "eval_corpus_v2_es"),
            "--provider",
            "mock",
            "--store",
            "sqlite",
            "--top-k",
            "8",
        ],
    )
    assert spanish.exit_code == 0, spanish.output
    assert (spanish_root / "REPORT_SPANISH_VERSION_LEXICON_AUDIT.md").exists()
    spanish_payload = json.loads(
        (spanish_root / "spanish_development_robustness.json").read_text(
            encoding="utf-8"
        )
    )
    assert spanish_payload["modes"] == ["rag", "compiled"]
    assert spanish_payload["checked_count"] == 40
    assert "Spanish Development Robustness" in (
        spanish_root / "REPORT_SPANISH_DEVELOPMENT_ROBUSTNESS.md"
    ).read_text(encoding="utf-8")

    matrix = runner.invoke(
        app,
        [
            "--reports-dir",
            str(matrix_root),
            "benchmark-matrix",
            "--dataset",
            str(PROJECT_ROOT / "examples" / "qa_development_es.json"),
            "--corpus-dir",
            str(PROJECT_ROOT / "examples" / "eval_corpus_v2_es"),
            "--store",
            "sqlite",
            "--provider",
            "mock",
            "--models",
            "mock",
            "--thinking-modes",
            "off",
            "--top-k",
            "8",
        ],
    )
    assert matrix.exit_code == 0, matrix.output
    assert "Cross-model Generalization" in (
        matrix_root / "matrix" / "REPORT_CROSS_MODEL_GENERALIZATION.md"
    ).read_text(encoding="utf-8")


def test_robustness_cross_model_pairwise_mock(tmp_path) -> None:
    dataset = development_subset(tmp_path, count=2)
    result = runner.invoke(
        app,
        [
            "--reports-dir",
            str(tmp_path),
            "robustness-cross-model",
            "--dataset",
            str(dataset),
            "--corpus-dir",
            str(PROJECT_ROOT / "examples" / "eval_corpus_v2"),
            "--provider",
            "mock",
            "--models",
            "mock",
            "--store",
            "sqlite",
            "--top-k",
            "8",
            "--max-questions",
            "1",
        ],
    )

    assert result.exit_code == 0, result.output
    assert "Cross-model Pairwise" in (
        tmp_path / "REPORT_CROSS_MODEL_PAIRWISE.md"
    ).read_text(encoding="utf-8")
    payload = json.loads((tmp_path / "cross_model_pairwise.json").read_text(encoding="utf-8"))
    assert payload["top_k"] == 8
    assert payload["max_questions"] == 1
    assert payload["question_count"] == 1
    assert payload["experiments"][0]["metrics"]["compiled"]["quality_score"] > 0

    summary_root = tmp_path / "summary"
    summary = runner.invoke(
        app,
        [
            "--reports-dir",
            str(summary_root),
            "robustness-cross-model-summary",
            "--reports",
            str(tmp_path),
        ],
    )
    assert summary.exit_code == 0, summary.output
    assert (summary_root / "REPORT_CROSS_MODEL_PAIRWISE_SUMMARY.md").exists()
    summary_payload = json.loads(
        (summary_root / "cross_model_pairwise_summary.json").read_text(encoding="utf-8")
    )
    assert summary_payload["summary_scope"] == "single_run"

    audit_root = tmp_path / "external-audit"
    audit = runner.invoke(
        app,
        [
            "--reports-dir",
            str(audit_root),
            "robustness-external-corpus-audit",
            "--reports",
            str(tmp_path),
        ],
    )
    assert audit.exit_code == 0, audit.output
    assert (audit_root / "REPORT_EXTERNAL_CORPUS_FAILURE_AUDIT.md").exists()
