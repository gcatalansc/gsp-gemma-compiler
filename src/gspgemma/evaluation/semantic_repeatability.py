from __future__ import annotations

import json
import random
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any

from gspgemma.evaluation.robustness import (
    BOOTSTRAP_CONFIDENCE_LEVEL,
    BOOTSTRAP_ITERATIONS,
    bootstrap_ci,
)
from gspgemma.evaluation.semantic_heldout import (
    METRIC_LABELS,
    PAIRED_METRICS,
    build_semantic_heldout_report,
)
from gspgemma.paths import resolve_project_path
from gspgemma.reports import utc_now


def _failure(code: str, error: str, report: str | None = None) -> dict[str, str]:
    item = {"code": code, "error": error}
    if report:
        item["report"] = report
    return item


def _metrics_path(report_dir: Path | str) -> Path:
    root = resolve_project_path(report_dir)
    return root if root.name == "metrics.json" else root / "metrics.json"


def _load_run(report_dir: Path | str, expected_pairs: int) -> dict[str, Any]:
    metrics_path = _metrics_path(report_dir)
    payload = json.loads(metrics_path.read_text(encoding="utf-8"))
    heldout = build_semantic_heldout_report(metrics_path, expected_pairs=expected_pairs)
    return {
        "report_dir": str(metrics_path.parent),
        "metrics_path": str(metrics_path),
        "payload": payload,
        "heldout": heldout,
    }


def _paired_delta_map(rows: list[dict[str, Any]], metric: str) -> dict[str, float]:
    by_question: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for row in rows:
        by_question[str(row.get("question_id", ""))][str(row.get("mode", ""))] = row
    return {
        question_id: round(
            float(modes["compiled"].get(metric, 0.0) or 0.0)
            - float(modes["rag"].get(metric, 0.0) or 0.0),
            6,
        )
        for question_id, modes in by_question.items()
        if {"rag", "compiled"} <= set(modes)
    }


def _single_run_predictive_bootstrap(
    run_delta_maps: list[dict[str, float]],
    question_ids: list[str],
    *,
    iterations: int = BOOTSTRAP_ITERATIONS,
    seed: int = 29,
) -> dict[str, Any]:
    if not run_delta_maps or not question_ids:
        return {
            "mean": 0.0,
            "ci_low": 0.0,
            "ci_high": 0.0,
            "question_count": 0,
            "run_count": len(run_delta_maps),
        }
    question_means = [
        statistics.mean(run_map[question_id] for run_map in run_delta_maps)
        for question_id in question_ids
    ]
    rng = random.Random(seed)
    bootstrap_means: list[float] = []
    for _ in range(iterations):
        sampled_questions = [rng.choice(question_ids) for _ in question_ids]
        sampled_values = [
            rng.choice(run_delta_maps)[question_id] for question_id in sampled_questions
        ]
        bootstrap_means.append(statistics.mean(sampled_values))
    bootstrap_means.sort()
    low_index = int(0.025 * (len(bootstrap_means) - 1))
    high_index = int(0.975 * (len(bootstrap_means) - 1))
    return {
        "mean": round(statistics.mean(question_means), 6),
        "ci_low": round(bootstrap_means[low_index], 6),
        "ci_high": round(bootstrap_means[high_index], 6),
        "question_count": len(question_ids),
        "run_count": len(run_delta_maps),
    }


def _run_variation(run_means: list[float]) -> dict[str, float]:
    if not run_means:
        return {"mean": 0.0, "stddev": 0.0, "minimum": 0.0, "maximum": 0.0, "range": 0.0}
    minimum = min(run_means)
    maximum = max(run_means)
    return {
        "mean": round(statistics.mean(run_means), 6),
        "stddev": round(statistics.pstdev(run_means), 6),
        "minimum": round(minimum, 6),
        "maximum": round(maximum, 6),
        "range": round(maximum - minimum, 6),
    }


def _exact_output_agreement(runs: list[dict[str, Any]]) -> dict[str, Any]:
    hashes: dict[tuple[str, str], set[str]] = defaultdict(set)
    for run in runs:
        for row in run["payload"].get("rows", []):
            key = (str(row.get("question_id", "")), str(row.get("mode", "")))
            value = str(row.get("model_output_hash", ""))
            if value:
                hashes[key].add(value)
    checked = len(hashes)
    exact = sum(len(values) == 1 for values in hashes.values())
    return {
        "checked_question_modes": checked,
        "exact_hash_matches": exact,
        "exact_hash_agreement_rate": round(exact / checked, 6) if checked else 0.0,
        "interpretation": "diagnostic_only_semantic_equivalence_not_measured",
    }


def build_semantic_repeatability_report(
    e2b_reports: list[Path | str],
    *,
    e4b_report: Path | str | None = None,
    expected_pairs: int = 20,
) -> dict[str, Any]:
    failures: list[dict[str, str]] = []
    e2b_runs = [_load_run(report, expected_pairs) for report in e2b_reports]
    if len(e2b_runs) != 3:
        failures.append(_failure("e2b_run_count", f"Expected 3 E2B runs, found {len(e2b_runs)}."))

    question_sets: list[set[str]] = []
    manifest_hashes: set[str] = set()
    for run in e2b_runs:
        heldout = run["heldout"]
        payload = run["payload"]
        if heldout["status"] != "pass":
            failures.append(
                _failure(
                    "heldout_integrity_failed",
                    "Held-out integrity failed.",
                    run["report_dir"],
                )
            )
        if payload.get("model") != "gemma4:e2b":
            failures.append(
                _failure(
                    "unexpected_e2b_model",
                    f"Expected gemma4:e2b, found {payload.get('model')}.",
                    run["report_dir"],
                )
            )
        question_sets.append({str(row.get("question_id")) for row in payload.get("rows", [])})
        manifest_hash = str(payload.get("freeze_verification", {}).get("manifest_sha256", ""))
        if manifest_hash:
            manifest_hashes.add(manifest_hash)
    if question_sets and any(items != question_sets[0] for items in question_sets[1:]):
        failures.append(
            _failure(
                "question_set_mismatch",
                "E2B runs do not contain the same question IDs.",
            )
        )
    if len(manifest_hashes) != 1:
        failures.append(
            _failure(
                "mixed_freeze_manifests",
                "E2B runs do not share one frozen artifact manifest.",
            )
        )

    question_ids = sorted(question_sets[0]) if question_sets else []
    question_mean_metrics: dict[str, dict[str, Any]] = {}
    single_run_predictive_metrics: dict[str, dict[str, Any]] = {}
    run_variation: dict[str, dict[str, float]] = {}
    run_summaries: list[dict[str, Any]] = []
    for run_index, run in enumerate(e2b_runs, start=1):
        heldout = run["heldout"]
        run_summaries.append(
            {
                "run": run_index,
                "report_dir": run["report_dir"],
                "paired_count": heldout["paired_count"],
                "mode_metrics": heldout["mode_metrics"],
                "paired_metrics": heldout["paired_metrics"],
                "wins_ties_losses": heldout["wins_ties_losses"],
            }
        )
    for metric in PAIRED_METRICS:
        delta_maps = [
            _paired_delta_map(list(run["payload"].get("rows", [])), metric)
            for run in e2b_runs
        ]
        if question_ids and any(set(delta_map) != set(question_ids) for delta_map in delta_maps):
            failures.append(
                _failure(
                    "metric_pair_mismatch",
                    f"Metric {metric} is not paired in every E2B run.",
                )
            )
        question_means = [
            statistics.mean(delta_map[question_id] for delta_map in delta_maps)
            for question_id in question_ids
        ]
        question_mean_metrics[metric] = {
            **bootstrap_ci(question_means),
            "question_count": len(question_ids),
            "run_count": len(delta_maps),
        }
        single_run_predictive_metrics[metric] = _single_run_predictive_bootstrap(
            delta_maps, question_ids
        )
        run_variation[metric] = _run_variation(
            [run["heldout"]["paired_metrics"][metric]["mean"] for run in e2b_runs]
        )

    e4b: dict[str, Any] | None = None
    if e4b_report is not None:
        run = _load_run(e4b_report, expected_pairs)
        if run["payload"].get("model") != "gemma4:e4b":
            failures.append(
                _failure(
                    "unexpected_e4b_model",
                    f"Expected gemma4:e4b, found {run['payload'].get('model')}.",
                    run["report_dir"],
                )
            )
        if run["heldout"]["status"] != "pass":
            failures.append(
                _failure(
                    "e4b_integrity_failed",
                    "E4B held-out integrity failed.",
                    run["report_dir"],
                )
            )
        if question_ids and {
            str(row.get("question_id")) for row in run["payload"].get("rows", [])
        } != set(question_ids):
            failures.append(
                _failure(
                    "e4b_question_set_mismatch",
                    "E4B does not use the E2B held-out question set.",
                )
            )
        e4b = {
            "model": run["payload"].get("model"),
            "report_dir": run["report_dir"],
            "heldout": run["heldout"],
        }

    aggregate_mode_metrics: dict[str, dict[str, float]] = {}
    for mode in ("rag", "compiled"):
        aggregate_mode_metrics[mode] = {
            metric: round(
                statistics.mean(
                    run["heldout"]["mode_metrics"][mode][metric] for run in e2b_runs
                ),
                6,
            )
            for metric in PAIRED_METRICS
        }

    content = question_mean_metrics.get("quality_content", {})
    predictive_content = single_run_predictive_metrics.get("quality_content", {})
    content_run_means = [
        run["heldout"]["paired_metrics"]["quality_content"]["mean"]
        for run in e2b_runs
    ]
    integrity_pass = not failures
    e4b_complete = bool(e4b and e4b["heldout"]["status"] == "pass")
    gate_pass = bool(
        integrity_pass
        and len(e2b_runs) == 3
        and len(question_ids) == expected_pairs
        and content.get("ci_low", 0.0) > 0.0
        and all(mean > 0.0 for mean in content_run_means)
        and e4b_complete
    )
    return {
        "status": "pass" if integrity_pass else "fail",
        "generated_at": utc_now(),
        "expected_pairs": expected_pairs,
        "failed_count": len(failures),
        "failures": failures,
        "method": {
            "bootstrap_iterations": BOOTSTRAP_ITERATIONS,
            "confidence_level": BOOTSTRAP_CONFIDENCE_LEVEL,
            "unit": "question",
            "primary_resampling": "average_runs_per_question_then_resample_questions",
            "predictive_resampling": "sample_questions_then_one_observed_run_per_question",
            "avoids_pseudoreplication": True,
        },
        "e2b": {
            "model": "gemma4:e2b",
            "run_count": len(e2b_runs),
            "question_count": len(question_ids),
            "manifest_sha256": next(iter(manifest_hashes)) if len(manifest_hashes) == 1 else None,
            "runs": run_summaries,
            "aggregate_mode_metrics": aggregate_mode_metrics,
            "question_mean_metrics": question_mean_metrics,
            "single_run_predictive_metrics": single_run_predictive_metrics,
            "run_variation": run_variation,
            "exact_output_agreement": _exact_output_agreement(e2b_runs),
        },
        "e4b": e4b,
        "verdict": {
            "integrity": "pass" if integrity_pass else "fail",
            "content_quality_repeatable": content.get("ci_low", 0.0) > 0.0,
            "all_e2b_run_means_positive": all(mean > 0.0 for mean in content_run_means),
            "future_single_run_signal": (
                "positive" if predictive_content.get("ci_low", 0.0) > 0.0 else "inconclusive"
            ),
            "e4b_validation_complete": e4b_complete,
            "e4b_content_signal": (
                e4b["heldout"]["verdict"]["content_quality_signal"]
                if e4b_complete
                else "not_run"
            ),
            "repeatability_gate_pass": gate_pass,
            "e4b_is_secondary": True,
        },
    }


def write_semantic_repeatability_report(
    report: dict[str, Any], root: Path | str
) -> dict[str, Path]:
    target = resolve_project_path(root)
    target.mkdir(parents=True, exist_ok=True)
    json_path = target / "semantic_repeatability.json"
    markdown_path = target / "REPORT_SEMANTIC_REPEATABILITY.md"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# Semantic Repeatability",
        "",
        (
            "Evaluacion con bootstrap jerarquico por pregunta; no trata "
            "repeticiones como filas independientes."
        ),
        "",
        f"- Integridad: `{report['verdict']['integrity']}`",
        f"- Gate de repetibilidad: `{report['verdict']['repeatability_gate_pass']}`",
        f"- Corridas E2B: `{report['e2b']['run_count']}`",
        f"- Preguntas por corrida: `{report['e2b']['question_count']}`",
        "",
        "## Gemma 4 E2B",
        "",
        (
            "| metrica (traduccion) | delta medio | IC95 promedio por pregunta | "
            "IC95 corrida individual | rango entre corridas |"
        ),
        "| --- | ---: | --- | --- | ---: |",
    ]
    for metric in PAIRED_METRICS:
        question_mean = report["e2b"]["question_mean_metrics"][metric]
        predictive = report["e2b"]["single_run_predictive_metrics"][metric]
        variation = report["e2b"]["run_variation"][metric]
        lines.append(
            f"| `{metric}` ({METRIC_LABELS[metric]}) | {question_mean['mean']} | "
            f"[{question_mean['ci_low']}, {question_mean['ci_high']}] | "
            f"[{predictive['ci_low']}, {predictive['ci_high']}] | "
            f"{variation['range']} |"
        )
    if report.get("e4b"):
        heldout = report["e4b"]["heldout"]
        content = heldout["paired_metrics"]["quality_content"]
        lines.extend(
            [
                "",
                "## Gemma 4 E4B Secundario",
                "",
                f"- Delta de calidad de contenido: `{content['mean']}`",
                f"- IC95: `[{content['ci_low']}, {content['ci_high']}]`",
                f"- Senal: `{heldout['verdict']['content_quality_signal']}`",
            ]
        )
    lines.extend(["", "## Fallos", ""])
    if report["failures"]:
        lines.extend(f"- `{item['code']}`: {item['error']}" for item in report["failures"])
    else:
        lines.append("- Ninguno.")
    markdown_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"json": json_path, "markdown": markdown_path}
