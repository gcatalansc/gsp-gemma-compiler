from __future__ import annotations

import copy
import json
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from gspgemma.compiler.pipeline import compile_evidence
from gspgemma.evaluation.benchmark import (
    COMPARABLE_PROTOCOL,
    METRIC_FIELDS,
    aggregate_metrics,
    answer_with_provider,
    benchmark_row,
    load_dataset,
    mode_input_token_count,
    stage_compiled_final_candidate,
    validate_intermediate_bundles,
)
from gspgemma.evaluation.robustness import bootstrap_ci
from gspgemma.evaluation.semantic_dataset import verify_semantic_freeze_manifest
from gspgemma.evaluation.semantic_heldout import METRIC_LABELS, PAIRED_METRICS
from gspgemma.ingest.pipeline import build_corpus_index
from gspgemma.paths import resolve_project_path
from gspgemma.projection.pipeline import build_task_projection, route_auto_decision
from gspgemma.reports import utc_now
from gspgemma.retrieval.pipeline import deterministic_uuid
from gspgemma.retrieval.sqlite_store import (
    build_sqlite_store,
    retrieve_evidence_sqlite,
    retrieve_reasoning_packet,
)


def _signal(ci: dict[str, float], *, lower_is_better: bool = False) -> str:
    if lower_is_better:
        if ci["ci_high"] <= 0:
            return "positive"
        if ci["ci_low"] > 0:
            return "negative"
        return "inconclusive"
    if ci["ci_low"] > 0:
        return "positive"
    if ci["ci_high"] < 0:
        return "negative"
    return "inconclusive"


def apply_pre_generation_utility_gate(
    route: dict[str, Any],
    *,
    model: str,
    rag_input_tokens: int,
    compiled_input_tokens: int,
    compilation_cost_ms: float,
) -> dict[str, Any]:
    result = copy.deepcopy(route)
    selected_mode = str(result.get("selected_mode", "rag"))
    token_savings = rag_input_tokens - compiled_input_tokens
    compression_ratio = round(
        rag_input_tokens / max(1, compiled_input_tokens),
        6,
    )
    utility_status = "not_required"
    utility_reason = "router_selected_rag"
    if selected_mode == "compiled":
        utility_status = "pass"
        utility_reason = "compiled_context_smaller_and_packet_sufficient"
        if token_savings <= 0:
            selected_mode = "rag"
            utility_status = "fail"
            utility_reason = "compiled_context_not_smaller"
            result["route_label"] = "rag_recommended"
            result.setdefault("route_reason", {})["reason"] = (
                "compiled_utility_insufficient_fallback_to_rag"
            )
    result["selected_mode"] = selected_mode
    result["utility"] = {
        "status": utility_status,
        "reason": utility_reason,
        "model": model,
        "rag_input_tokens": rag_input_tokens,
        "compiled_input_tokens": compiled_input_tokens,
        "input_token_savings": token_savings,
        "context_compression_ratio": compression_ratio,
        "compilation_cost_ms": round(compilation_cost_ms, 3),
        "uses_answer_metrics": False,
        "uses_expected_claims": False,
    }
    return result


def _verify_frozen_router_config(
    manifest: Path | str,
    *,
    dataset: Path | str,
    corpus_dir: Path | str,
    provider: str,
    model: str,
    think: str,
    top_k: int,
    evaluation_split: str,
) -> dict[str, Any]:
    verification = verify_semantic_freeze_manifest(manifest)
    if verification["status"] != "pass":
        raise ValueError(f"Frozen router verification failed: {verification['failures']}")
    expected_inputs = verification.get("inputs", {})
    dataset_input_key = f"{evaluation_split}_dataset"
    if dataset_input_key not in expected_inputs:
        dataset_input_key = "dataset"
    actual_inputs = {
        dataset_input_key: resolve_project_path(dataset).resolve(),
        "corpus_dir": resolve_project_path(corpus_dir).resolve(),
    }
    mismatched_inputs = [
        name
        for name, path in actual_inputs.items()
        if expected_inputs.get(name)
        and resolve_project_path(expected_inputs[name]).resolve() != path
    ]
    actual_config = {
        "provider": provider,
        "model": model,
        "think": think,
        "top_k": top_k,
        "modes": ["rag", "auto"],
        "compiled_prompt_style": "reasoning",
        "evaluation_split": evaluation_split,
        "protocol": COMPARABLE_PROTOCOL,
    }
    expected_config = verification.get("benchmark_config", {})
    mismatched_config = [
        name
        for name, expected in expected_config.items()
        if name in actual_config and actual_config[name] != expected
    ]
    if mismatched_inputs or mismatched_config:
        raise ValueError(
            "Frozen router configuration mismatch: "
            f"inputs={mismatched_inputs}, config={mismatched_config}."
        )
    return verification


def _paired_router_metrics(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    by_question: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for row in rows:
        by_question[str(row.get("question_id", ""))][str(row.get("mode", ""))] = row
    result: dict[str, dict[str, Any]] = {}
    for metric in PAIRED_METRICS:
        deltas = [
            round(
                float(modes["auto"].get(metric, 0.0) or 0.0)
                - float(modes["rag"].get(metric, 0.0) or 0.0),
                6,
            )
            for modes in by_question.values()
            if {"rag", "auto"} <= set(modes)
        ]
        result[metric] = {
            **bootstrap_ci(deltas),
            "paired_count": len(deltas),
            "delta": "auto_minus_rag",
        }
    return result


def _aggregate_router_metrics(rows: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    metrics = {"rag": aggregate_metrics(rows)["rag"]}
    auto_rows = [
        row
        for row in rows
        if row.get("mode") == "auto"
        and row.get("aggregate_eligibility", {}).get(
            "comparable_aggregate_eligible",
            True,
        )
    ]
    metrics["auto"] = {
        field: round(
            sum(float(row.get(field, 0.0) or 0.0) for row in auto_rows)
            / max(1, len(auto_rows)),
            6,
        )
        for field in METRIC_FIELDS
    }
    return metrics


def run_semantic_router_benchmark(
    *,
    dataset: Path | str,
    corpus_dir: Path | str,
    reports_dir: Path | str,
    provider: str,
    model: str,
    top_k: int = 8,
    base_url: str = "http://localhost:11434",
    temperature: float = 0.0,
    timeout: float = 180.0,
    think: str = "off",
    evaluation_split: str = "heldout",
    freeze_manifest: Path | str,
) -> dict[str, Any]:
    verification = _verify_frozen_router_config(
        freeze_manifest,
        dataset=dataset,
        corpus_dir=corpus_dir,
        provider=provider,
        model=model,
        think=think,
        top_k=top_k,
        evaluation_split=evaluation_split,
    )
    questions = load_dataset(dataset, evaluation_split=evaluation_split)
    index = build_corpus_index(corpus_dir)
    root = resolve_project_path(reports_dir)
    root.mkdir(parents=True, exist_ok=True)
    sqlite_path = root / "corpus.sqlite"
    build_sqlite_store(index, sqlite_path)
    rows: list[dict[str, Any]] = []
    route_records: list[dict[str, Any]] = []

    for question in questions:
        query = str(question["query"])
        started = time.perf_counter()
        evidence_bundle = retrieve_evidence_sqlite(
            query,
            db_path=sqlite_path,
            top_k=top_k,
        )
        retrieval_ms = round((time.perf_counter() - started) * 1000, 3)

        started = time.perf_counter()
        compiled = compile_evidence(evidence_bundle)
        compilation_ms = round((time.perf_counter() - started) * 1000, 3)
        started = time.perf_counter()
        reasoning_packet = retrieve_reasoning_packet(
            query,
            db_path=sqlite_path,
            evidence_bundle=evidence_bundle,
        )
        projection = build_task_projection(
            compiled["compilation_bundle"],
            query=query,
            category=question.get("category"),
            expected_claims=None,
            reasoning_packet=reasoning_packet,
        )
        projection_ms = round((time.perf_counter() - started) * 1000, 3)
        validate_intermediate_bundles(evidence_bundle, compiled, projection)
        contradiction_count = len(
            compiled["compilation_bundle"]
            .get("validation", {})
            .get("contradiction_clusters", [])
        )
        rag_input_tokens = mode_input_token_count(
            mode="rag",
            evidence_bundle=evidence_bundle,
            projection_bundle=projection,
        )
        compiled_input_tokens = mode_input_token_count(
            mode="compiled",
            evidence_bundle=evidence_bundle,
            projection_bundle=projection,
        )

        route_started = time.perf_counter()
        base_route = route_auto_decision(
            query=query,
            category=question.get("category"),
            evidence_bundle=evidence_bundle,
            contradiction_cluster_count=contradiction_count,
            projection_bundle=projection,
        )
        route = apply_pre_generation_utility_gate(
            base_route,
            model=model,
            rag_input_tokens=rag_input_tokens,
            compiled_input_tokens=compiled_input_tokens,
            compilation_cost_ms=compilation_ms + projection_ms,
        )
        routing_ms = round((time.perf_counter() - route_started) * 1000, 3)
        selected_mode = str(route["selected_mode"])
        route_records.append(
            {
                "question_id": question["id"],
                "selected_mode": selected_mode,
                "route_label": route.get("route_label"),
                "route_reason": route.get("route_reason", {}),
                "utility": route["utility"],
                "routing_latency_ms": routing_ms,
                "decided_before_generation": True,
            }
        )

        rag_answer = answer_with_provider(
            provider=provider,
            mode="rag",
            query=query,
            evidence_bundle=evidence_bundle,
            projection_bundle=projection,
            model=model,
            base_url=base_url,
            temperature=temperature,
            timeout=timeout,
            think=think,
            compiled_prompt_style="reasoning",
        )
        evaluation_started = time.perf_counter()
        rag_row = benchmark_row(
            question=question,
            mode="rag",
            protocol=COMPARABLE_PROTOCOL,
            evidence_bundle=evidence_bundle,
            projection_bundle=projection,
            answer=rag_answer,
            raw_token_count=rag_input_tokens,
            contradiction_cluster_count=contradiction_count,
            compiled=compiled,
            pipeline_timings_ms={
                "retrieval": retrieval_ms,
                "generation": float(rag_answer.get("latency_ms") or 0.0),
            },
        )
        rag_evaluation_ms = round((time.perf_counter() - evaluation_started) * 1000, 3)
        rag_pipeline_ms = round(
            retrieval_ms
            + float(rag_answer.get("latency_ms") or 0.0)
            + rag_evaluation_ms,
            3,
        )
        rag_row["evaluation_latency_ms"] = rag_evaluation_ms
        rag_row["pipeline_latency_ms"] = rag_pipeline_ms
        rag_row["pipeline_timings_ms"] = {
            "retrieval": retrieval_ms,
            "compilation": 0.0,
            "projection": 0.0,
            "routing": 0.0,
            "generation": float(rag_answer.get("latency_ms") or 0.0),
            "finalization": 0.0,
            "evaluation": rag_evaluation_ms,
            "total": rag_pipeline_ms,
        }
        rows.append(rag_row)

        if selected_mode == "rag":
            selected_answer = copy.deepcopy(rag_answer)
            finalization_ms = 0.0
        else:
            selected_answer = answer_with_provider(
                provider=provider,
                mode="compiled",
                query=query,
                evidence_bundle=evidence_bundle,
                projection_bundle=projection,
                model=model,
                base_url=base_url,
                temperature=temperature,
                timeout=timeout,
                think=think,
                compiled_prompt_style="reasoning",
            )
            started = time.perf_counter()
            selected_answer = stage_compiled_final_candidate(
                answer=selected_answer,
                projection_bundle=projection,
            )
            finalization_ms = round((time.perf_counter() - started) * 1000, 3)

        evaluation_started = time.perf_counter()
        auto_row = benchmark_row(
            question=question,
            mode=selected_mode,
            protocol=COMPARABLE_PROTOCOL,
            evidence_bundle=evidence_bundle,
            projection_bundle=projection,
            answer=selected_answer,
            raw_token_count=rag_input_tokens,
            contradiction_cluster_count=contradiction_count,
            compiled=compiled,
            pipeline_timings_ms={
                "retrieval": retrieval_ms,
                "compilation": compilation_ms,
                "projection": projection_ms,
                "routing": routing_ms,
                "generation": float(selected_answer.get("latency_ms") or 0.0),
                "finalization": finalization_ms,
            },
        )
        auto_evaluation_ms = round((time.perf_counter() - evaluation_started) * 1000, 3)
        auto_pipeline_ms = round(
            retrieval_ms
            + compilation_ms
            + projection_ms
            + routing_ms
            + float(selected_answer.get("latency_ms") or 0.0)
            + finalization_ms
            + auto_evaluation_ms,
            3,
        )
        auto_row["mode"] = "auto"
        auto_row["row_id"] = deterministic_uuid(
            "gspgemma:benchmark-row",
            f"{question['id']}:auto:{COMPARABLE_PROTOCOL}:{model}",
        )
        auto_row["router_selected_mode"] = selected_mode
        auto_row["route_label"] = route.get("route_label")
        auto_row["route_reason"] = route.get("route_reason", {})
        auto_row["pre_generation_utility"] = route["utility"]
        auto_row["routing_decided_before_generation"] = True
        auto_row["routing_latency_ms"] = routing_ms
        auto_row["evaluation_latency_ms"] = auto_evaluation_ms
        auto_row["pipeline_latency_ms"] = auto_pipeline_ms
        auto_row["pipeline_timings_ms"] = {
            "retrieval": retrieval_ms,
            "compilation": compilation_ms,
            "projection": projection_ms,
            "routing": routing_ms,
            "generation": float(selected_answer.get("latency_ms") or 0.0),
            "finalization": finalization_ms,
            "evaluation": auto_evaluation_ms,
            "total": auto_pipeline_ms,
        }
        rows.append(auto_row)

    paired_metrics = _paired_router_metrics(rows)
    content_signal = _signal(paired_metrics["quality_content"])
    unsupported_signal = _signal(
        paired_metrics["unsupported_claim_rate"], lower_is_better=True
    )
    efficiency_signal = _signal(paired_metrics["quality_per_1k_input_tokens"])
    route_counts = Counter(record["selected_mode"] for record in route_records)
    reason_counts = Counter(
        str(record["route_reason"].get("reason", "unknown"))
        for record in route_records
    )
    operational_gate = bool(
        verification["status"] == "pass"
        and len(route_records) == len(questions)
        and all(record["decided_before_generation"] for record in route_records)
        and all(not row.get("uses_gold") for row in rows)
    )
    return {
        "status": "pass" if operational_gate else "fail",
        "generated_at": utc_now(),
        "dataset": str(resolve_project_path(dataset)),
        "corpus_dir": str(resolve_project_path(corpus_dir)),
        "provider": provider,
        "model": model,
        "think": think,
        "protocol": COMPARABLE_PROTOCOL,
        "compiled_prompt_style": "reasoning",
        "evaluation_split": evaluation_split,
        "freeze_verification": verification,
        "dataset_question_count": len(questions),
        "uses_gold": False,
        "modes": ["rag", "auto"],
        "checked_count": len(rows),
        "failed_count": 0 if operational_gate else 1,
        "failures": [] if operational_gate else ["operational_router_gate_failed"],
        "metrics": _aggregate_router_metrics(rows),
        "paired_metrics": paired_metrics,
        "route_summary": {
            "selected_mode_counts": dict(sorted(route_counts.items())),
            "route_reason_counts": dict(sorted(reason_counts.items())),
            "mean_compilation_cost_ms": round(
                sum(record["utility"]["compilation_cost_ms"] for record in route_records)
                / max(1, len(route_records)),
                6,
            ),
            "all_decisions_pre_generation": all(
                record["decided_before_generation"] for record in route_records
            ),
            "records": route_records,
        },
        "verdict": {
            "operational_gate_pass": operational_gate,
            "content_quality_signal": content_signal,
            "unsupported_claim_signal": unsupported_signal,
            "token_efficiency_signal": efficiency_signal,
            "content_non_degradation_margin": -0.02,
            "content_non_degradation_pass": (
                paired_metrics["quality_content"]["ci_low"] >= -0.02
            ),
            "public_router_claim_ready": bool(
                operational_gate
                and content_signal == "positive"
                and unsupported_signal == "positive"
                and efficiency_signal == "positive"
            ),
        },
        "rows": rows,
    }


def _sanitized_result(result: dict[str, Any]) -> dict[str, Any]:
    return {
        **result,
        "rows": [
            {key: value for key, value in row.items() if key != "raw_provider_response"}
            for row in result.get("rows", [])
        ],
    }


def write_semantic_router_report(
    result: dict[str, Any], root: Path | str
) -> dict[str, Path]:
    target = resolve_project_path(root)
    target.mkdir(parents=True, exist_ok=True)
    payload = _sanitized_result(result)
    json_path = target / "semantic_router_benchmark.json"
    metrics_path = target / "metrics.json"
    markdown_path = target / "REPORT_SEMANTIC_ADAPTIVE_ROUTER.md"
    serialized = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    json_path.write_text(serialized, encoding="utf-8")
    metrics_path.write_text(serialized, encoding="utf-8")
    counts = result["route_summary"]["selected_mode_counts"]
    lines = [
        "# Semantic Adaptive Router",
        "",
        "El router decide antes de generar y no consulta respuestas ni gold.",
        "",
        f"- Gate operativo: `{result['verdict']['operational_gate_pass']}`",
        f"- Senal de contenido: `{result['verdict']['content_quality_signal']}`",
        (
            "- Senal de unsupported: "
            f"`{result['verdict'].get('unsupported_claim_signal', 'not_available')}`"
        ),
        f"- Lista para afirmacion publica: `{result['verdict']['public_router_claim_ready']}`",
        f"- Rutas RAG: `{counts.get('rag', 0)}`",
        f"- Rutas compiled: `{counts.get('compiled', 0)}`",
        (
            "- Costo medio de compilacion/proyeccion: "
            f"`{result['route_summary']['mean_compilation_cost_ms']} ms`"
        ),
        "",
        "## Auto Frente A RAG",
        "",
        "| metrica (traduccion) | RAG | auto | delta | IC95 |",
        "| --- | ---: | ---: | ---: | --- |",
    ]
    available_metrics = [
        metric
        for metric in PAIRED_METRICS
        if metric in result.get("paired_metrics", {})
        and metric in result.get("metrics", {}).get("rag", {})
        and metric in result.get("metrics", {}).get("auto", {})
    ]
    for metric in available_metrics:
        paired = result["paired_metrics"][metric]
        lines.append(
            f"| `{metric}` ({METRIC_LABELS[metric]}) | "
            f"{result['metrics']['rag'][metric]} | {result['metrics']['auto'][metric]} | "
            f"{paired['mean']} | [{paired['ci_low']}, {paired['ci_high']}] |"
        )
    lines.extend(
        [
            "",
            "## Interpretacion",
            "",
            "- El costo de compilacion se incluye en la latencia de `auto`.",
            "- Una ruta RAG reutiliza la unica generacion RAG de control.",
            "- `public_router_claim_ready=false` se publica como limite, no se oculta.",
        ]
    )
    markdown_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"json": json_path, "metrics": metrics_path, "markdown": markdown_path}
