from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from gspgemma.evaluation.benchmark import COMPARABLE_PROTOCOL
from gspgemma.evaluation.robustness import (
    BOOTSTRAP_CONFIDENCE_LEVEL,
    BOOTSTRAP_ITERATIONS,
    bootstrap_ci,
    paired_delta_items,
    row_influence,
)
from gspgemma.paths import resolve_project_path
from gspgemma.reports import utc_now

PAIRED_METRICS = (
    "quality_score",
    "quality_content",
    "expected_claim_support_rate",
    "claim_support_rate",
    "unsupported_claim_rate",
    "quality_per_1k_input_tokens",
    "input_token_count",
    "prompt_token_count",
    "output_token_count",
    "pipeline_latency_ms",
)
MODE_METRICS = (
    "quality_score",
    "quality_content",
    "expected_claim_support_rate",
    "claim_support_rate",
    "unsupported_claim_rate",
    "quality_per_1k_input_tokens",
    "input_token_count",
    "prompt_token_count",
    "output_token_count",
    "pipeline_latency_ms",
)
METRIC_LABELS = {
    "quality_score": "calidad agregada",
    "quality_content": "calidad de contenido",
    "expected_claim_support_rate": "soporte de afirmaciones esperadas",
    "claim_support_rate": "soporte de afirmaciones respondidas",
    "unsupported_claim_rate": "afirmaciones sin respaldo",
    "quality_per_1k_input_tokens": "calidad por 1.000 tokens de entrada",
    "input_token_count": "tokens de contexto de entrada",
    "prompt_token_count": "tokens reales del prompt",
    "output_token_count": "tokens de salida",
    "pipeline_latency_ms": "latencia total de pipeline en ms",
}


def _failure(code: str, error: str, question_id: str | None = None) -> dict[str, str]:
    item = {"code": code, "error": error}
    if question_id:
        item["question_id"] = question_id
    return item


def _mean(values: list[float]) -> float:
    return round(sum(values) / len(values), 6) if values else 0.0


def _signal(ci: dict[str, float], *, lower_is_better: bool = False) -> str:
    if lower_is_better:
        if ci["ci_high"] < 0:
            return "positive"
        if ci["ci_low"] > 0:
            return "negative"
        return "inconclusive"
    if ci["ci_low"] > 0:
        return "positive"
    if ci["ci_high"] < 0:
        return "negative"
    return "inconclusive"


def build_semantic_heldout_report(
    metrics_path: Path | str,
    *,
    expected_pairs: int = 20,
) -> dict[str, Any]:
    source = resolve_project_path(metrics_path)
    payload = json.loads(source.read_text(encoding="utf-8"))
    rows = list(payload.get("rows", []))
    failures: list[dict[str, str]] = []

    if payload.get("status") != "pass":
        failures.append(_failure("benchmark_failed", "Source benchmark is not pass."))
    if payload.get("evaluation_split") != "heldout":
        failures.append(
            _failure("not_heldout", "Source benchmark did not select heldout rows.")
        )
    if payload.get("freeze_verification", {}).get("status") != "pass":
        failures.append(
            _failure(
                "freeze_verification_failed",
                "Source benchmark did not preserve the frozen artifact set.",
            )
        )

    by_question: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for row in rows:
        question_id = str(row.get("question_id", ""))
        mode = str(row.get("mode", ""))
        by_question[question_id][mode] = row
        if row.get("evaluation_split") != "heldout":
            failures.append(
                _failure("mixed_evaluation_split", "Row is not heldout.", question_id)
            )
        if row.get("uses_gold"):
            failures.append(
                _failure("gold_runtime_leak", "Comparable row used gold.", question_id)
            )
        if row.get("protocol") != COMPARABLE_PROTOCOL:
            failures.append(
                _failure(
                    "non_comparable_protocol",
                    "Row does not use the primary comparable protocol.",
                    question_id,
                )
            )
        if mode not in {"rag", "compiled"}:
            failures.append(
                _failure("unexpected_mode", f"Unexpected mode: {mode}.", question_id)
            )

    if len(by_question) != expected_pairs:
        failures.append(
            _failure(
                "pair_count_mismatch",
                f"Expected {expected_pairs} questions, found {len(by_question)}.",
            )
        )
    for question_id, modes in sorted(by_question.items()):
        if set(modes) != {"rag", "compiled"}:
            failures.append(
                _failure(
                    "unpaired_question",
                    f"Expected rag and compiled, found {sorted(modes)}.",
                    question_id,
                )
            )

    paired_metrics: dict[str, dict[str, Any]] = {}
    for metric in PAIRED_METRICS:
        items = paired_delta_items(rows, metric)
        ci = bootstrap_ci([float(item["delta"]) for item in items])
        paired_metrics[metric] = {
            **ci,
            "paired_count": len(items),
            "direction": (
                "negative_is_better"
                if metric
                in {
                    "unsupported_claim_rate",
                    "input_token_count",
                    "prompt_token_count",
                    "output_token_count",
                    "pipeline_latency_ms",
                }
                else "positive_is_better"
            ),
        }

    mode_metrics: dict[str, dict[str, float]] = {}
    for mode in ("rag", "compiled"):
        mode_rows = [row for row in rows if row.get("mode") == mode]
        mode_metrics[mode] = {
            metric: _mean([float(row.get(metric, 0.0) or 0.0) for row in mode_rows])
            for metric in MODE_METRICS
        }

    content_items = paired_delta_items(rows, "quality_content")
    content_deltas = [float(item["delta"]) for item in content_items]
    wins = sum(delta > 0 for delta in content_deltas)
    ties = sum(delta == 0 for delta in content_deltas)
    losses = sum(delta < 0 for delta in content_deltas)
    by_type: dict[str, dict[str, int]] = defaultdict(
        lambda: {"compiled_wins": 0, "ties": 0, "rag_wins": 0}
    )
    for item in content_items:
        key = str(item.get("development_type") or "unspecified")
        if item["delta"] > 0:
            by_type[key]["compiled_wins"] += 1
        elif item["delta"] < 0:
            by_type[key]["rag_wins"] += 1
        else:
            by_type[key]["ties"] += 1

    content_signal = _signal(paired_metrics["quality_content"])
    quality_signal = _signal(paired_metrics["quality_score"])
    unsupported_signal = _signal(
        paired_metrics["unsupported_claim_rate"], lower_is_better=True
    )
    efficiency_signal = _signal(paired_metrics["quality_per_1k_input_tokens"])
    integrity_pass = not failures
    return {
        "status": "pass" if integrity_pass else "fail",
        "generated_at": utc_now(),
        "source_metrics": str(source),
        "provider": payload.get("provider"),
        "model": payload.get("model"),
        "think": payload.get("think"),
        "compiled_prompt_style": payload.get("compiled_prompt_style"),
        "evaluation_split": payload.get("evaluation_split"),
        "expected_pairs": expected_pairs,
        "paired_count": len(content_items),
        "checked_count": len(rows),
        "failed_count": len(failures),
        "failures": failures,
        "bootstrap": {
            "iterations": BOOTSTRAP_ITERATIONS,
            "confidence_level": BOOTSTRAP_CONFIDENCE_LEVEL,
            "method": "paired_row_resampling",
            "delta": "compiled_minus_rag",
        },
        "mode_metrics": mode_metrics,
        "paired_metrics": paired_metrics,
        "wins_ties_losses": {
            "compiled_wins": wins,
            "ties": ties,
            "rag_wins": losses,
        },
        "wins_by_development_type": dict(sorted(by_type.items())),
        "quality_content_influence": row_influence(content_items, top_n=10),
        "verdict": {
            "integrity": "pass" if integrity_pass else "fail",
            "overall_quality_signal": quality_signal,
            "content_quality_signal": content_signal,
            "unsupported_claim_signal": unsupported_signal,
            "token_efficiency_signal": efficiency_signal,
            "public_claim_ready": bool(
                integrity_pass
                and expected_pairs >= 20
                and len(content_items) == expected_pairs
                and content_signal == "positive"
            ),
        },
    }


def write_semantic_heldout_report(
    report: dict[str, Any],
    root: Path | str,
) -> dict[str, Path]:
    target_root = resolve_project_path(root)
    target_root.mkdir(parents=True, exist_ok=True)
    json_path = target_root / "semantic_heldout_benchmark.json"
    markdown_path = target_root / "REPORT_SEMANTIC_HELDOUT_BENCHMARK.md"
    json_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    lines = [
        "# Held-out Semantic Benchmark",
        "",
        "Evaluacion reservada; deltas pareados `compiled - rag`.",
        "",
        f"- Integridad: `{report['verdict']['integrity']}`",
        f"- Modelo: `{report.get('model')}`",
        f"- Preguntas pareadas: `{report['paired_count']}`",
        f"- Bootstrap: `{report['bootstrap']['iterations']}` iteraciones al 95%",
        f"- Senal de calidad de contenido: `{report['verdict']['content_quality_signal']}`",
        f"- Lista para afirmacion publica: `{report['verdict']['public_claim_ready']}`",
        "",
        "## Resultados Absolutos",
        "",
        "| metrica (traduccion) | RAG | compiled | delta | IC 95% |",
        "| --- | ---: | ---: | ---: | --- |",
    ]
    for metric in MODE_METRICS:
        paired = report["paired_metrics"][metric]
        lines.append(
            f"| `{metric}` ({METRIC_LABELS[metric]}) | "
            f"{report['mode_metrics']['rag'][metric]} | "
            f"{report['mode_metrics']['compiled'][metric]} | "
            f"{paired['mean']} | [{paired['ci_low']}, {paired['ci_high']}] |"
        )
    wins = report["wins_ties_losses"]
    lines.extend(
        [
            "",
            "## Victorias Por Calidad De Contenido",
            "",
            f"- compiled: `{wins['compiled_wins']}`",
            f"- empates: `{wins['ties']}`",
            f"- RAG: `{wins['rag_wins']}`",
            "",
            "## Interpretacion",
            "",
            "- `quality_content` excluye las ventajas estructurales de citacion de compiled.",
            "- Una senal positiva requiere que el limite inferior del IC 95% sea mayor que cero.",
            "- Para `unsupported`, tokens y latencia, un delta negativo favorece a compiled.",
            (
                "- Un resultado inconcluso se publica como limite; no se reajusta "
                "el conjunto reservado."
            ),
            "",
            "## Fallos De Integridad",
            "",
        ]
    )
    if report["failures"]:
        lines.extend(
            f"- `{failure['code']}`: {failure['error']}"
            for failure in report["failures"]
        )
    else:
        lines.append("- Ninguno.")
    markdown_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"json": json_path, "markdown": markdown_path}
