from __future__ import annotations

import copy
import json
import random
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from gspgemma.compiler.pipeline import claim_type_for, compile_evidence
from gspgemma.evaluation.benchmark import (
    COMPARABLE_PROTOCOL,
    FAILURE_REASONS,
    METRIC_FIELDS,
    answer_with_provider,
    benchmark_row,
    build_prompt,
    finalize_compiled_answer,
    mode_input_token_count,
    row_failure_counts,
    run_benchmark,
    sum_failure_counts,
    write_benchmark_reports,
)
from gspgemma.ingest.pipeline import build_corpus_index
from gspgemma.models.mock import answer_with_mock
from gspgemma.models.ollama import (
    DEFAULT_OLLAMA_BASE_URL,
    OllamaProvider,
    list_available_models,
)
from gspgemma.observability import (
    inspect_corpus,
    write_benchmark_trace_reports,
    write_corpus_inspection_reports,
)
from gspgemma.paths import (
    PROJECT_ROOT,
    reports_root,
    resolve_project_path,
    set_reports_root_override,
)
from gspgemma.projection.pipeline import (
    OLD_SELECTOR_STRATEGY,
    build_task_projection,
    route_auto_decision,
)
from gspgemma.reports import utc_now, write_report
from gspgemma.retrieval.pipeline import retrieve_evidence
from gspgemma.retrieval.sqlite_store import build_sqlite_store, retrieve_evidence_sqlite
from gspgemma.ui import write_ui_assets

REQUESTED_DEVELOPMENT_TOTAL = 60
DEVELOPMENT_TYPE_TARGETS = {
    "implementation_planning": 8,
    "e2e_audit": 8,
    "failure_diagnosis": 8,
    "fix_prioritization": 6,
    "insufficient_evidence": 6,
    "route_comparison": 6,
    "constraint_decision": 6,
    "version_contradiction": 6,
    "multi_stage_plan": 6,
    "recruiter_explanation": 6,
}
EXACT_DISTRIBUTION_TOTAL = sum(DEVELOPMENT_TYPE_TARGETS.values())
BOOTSTRAP_ITERATIONS = 1000
BOOTSTRAP_CONFIDENCE_LEVEL = 0.95
QUALITY_CI_GATE = "ci_low_gt_zero"
OUTLIER_INFLUENCE_THRESHOLD = 0.05
EXTERNAL_CORPUS_ADVANTAGE_THRESHOLDS = {
    "quality_delta_min": 0.05,
    "unsupported_max": 0.08,
    "claim_support_min": 0.90,
}
SPANISH_VERSION_MARKERS = [
    "version",
    "actual",
    "vigente",
    "nota antigua",
    "heredado",
    "obsoleto",
    "reemplaza",
    "prevalece",
    "diferido",
    "no validado",
    "contradiccion",
]


def mean(values: list[float]) -> float:
    return round(sum(values) / max(1, len(values)), 6)


def load_dataset_rows(dataset_path: Path | str) -> list[dict[str, Any]]:
    path = resolve_project_path(dataset_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("Benchmark dataset must be a JSON list.")
    return data


def source_exists_map(corpus_dir: Path | str) -> set[str]:
    root = resolve_project_path(corpus_dir)
    if not root.exists():
        return set()
    return {path.name for path in root.glob("*.md")}


def query_similarity(left: str, right: str) -> float:
    left_terms = {token for token in left.casefold().replace(",", " ").split() if len(token) > 3}
    right_terms = {token for token in right.casefold().replace(",", " ").split() if len(token) > 3}
    if not left_terms or not right_terms:
        return 0.0
    return round(len(left_terms & right_terms) / len(left_terms | right_terms), 6)


def dataset_robustness_audit(
    dataset_path: Path | str,
    *,
    corpus_dir: Path | str,
) -> dict[str, Any]:
    rows = load_dataset_rows(dataset_path)
    sources = source_exists_map(corpus_dir)
    type_counts = Counter(str(row.get("development_type", "missing")) for row in rows)
    difficulty_counts = Counter(str(row.get("difficulty", "missing")) for row in rows)
    failures: list[dict[str, Any]] = []
    row_audits: list[dict[str, Any]] = []

    for row in rows:
        expected_claims = row.get("expected_claims", [])
        relevant_sources = [str(item) for item in row.get("relevant_sources", [])]
        missing_sources = [item for item in relevant_sources if item not in sources]
        if row.get("category") != "development":
            failures.append(
                {
                    "question_id": row.get("id"),
                    "error": "category must be development",
                }
            )
        if not row.get("development_type"):
            failures.append(
                {
                    "question_id": row.get("id"),
                    "error": "development_type is required",
                }
            )
        if not row.get("difficulty"):
            failures.append({"question_id": row.get("id"), "error": "difficulty is required"})
        if len(expected_claims) < 5:
            failures.append(
                {
                    "question_id": row.get("id"),
                    "error": "expected_claims must contain at least 5 post-hoc claims",
                }
            )
        if missing_sources:
            failures.append(
                {
                    "question_id": row.get("id"),
                    "error": "relevant_sources reference missing corpus files",
                    "missing_sources": missing_sources,
                }
            )
        row_audits.append(
            {
                "question_id": row.get("id"),
                "development_type": row.get("development_type"),
                "difficulty": row.get("difficulty"),
                "expected_claim_count": len(expected_claims),
                "relevant_source_count": len(relevant_sources),
                "relevant_sources": relevant_sources,
            }
        )

    for development_type, target in DEVELOPMENT_TYPE_TARGETS.items():
        actual = type_counts.get(development_type, 0)
        if actual != target:
            failures.append(
                {
                    "development_type": development_type,
                    "error": "development_type count differs from exact target",
                    "expected": target,
                    "actual": actual,
                }
            )

    near_duplicates: list[dict[str, Any]] = []
    for index, row in enumerate(rows):
        for other in rows[index + 1 :]:
            score = query_similarity(str(row.get("query", "")), str(other.get("query", "")))
            if score >= 0.72:
                near_duplicates.append(
                    {
                        "left": row.get("id"),
                        "right": other.get("id"),
                        "similarity": score,
                    }
                )
    if len(rows) != EXACT_DISTRIBUTION_TOTAL:
        failures.append(
            {
                "error": (
                    "dataset row count follows neither the exact distribution total "
                    "nor the stated robustness target"
                ),
                "requested_total": REQUESTED_DEVELOPMENT_TOTAL,
                "exact_distribution_total": EXACT_DISTRIBUTION_TOTAL,
                "actual": len(rows),
            }
        )

    return {
        "status": "pass" if not failures else "fail",
        "generated_at": utc_now(),
        "dataset": str(resolve_project_path(dataset_path)),
        "corpus_dir": str(resolve_project_path(corpus_dir)),
        "requested_total": REQUESTED_DEVELOPMENT_TOTAL,
        "exact_distribution_total": EXACT_DISTRIBUTION_TOTAL,
        "implemented_total": len(rows),
        "distribution_note": (
            "The requested 60 rows conflict with the exact per-type distribution, "
            "which sums to 66. This audit enforces the exact distribution."
        ),
        "checked_count": len(rows),
        "failed_count": len(failures),
        "failures": failures,
        "development_type_counts": dict(sorted(type_counts.items())),
        "difficulty_counts": dict(sorted(difficulty_counts.items())),
        "near_duplicate_risks": near_duplicates,
        "expected_claim_distribution": {
            "first_20": expected_claim_distribution(rows[:20]),
            "added_rows": expected_claim_distribution(rows[20:]),
            "all_rows": expected_claim_distribution(rows),
            "interpretation": (
                "The first 20 rows and added rows have nearly identical expected-claim "
                "counts per row. Expected-support changes between v3 and v4 should not "
                "be explained as a simple increase in expected claims; inspect retrieval, "
                "selection, planning, and post-hoc matching difficulty."
            ),
        },
        "rows": row_audits,
    }


def write_dataset_robustness_audit(report: dict[str, Any], root: Path | None = None) -> None:
    target_root = root or reports_root()
    write_report("dataset_robustness_audit.json", report, target_root)
    lines = [
        "# Dataset Robustness Audit",
        "",
        f"- status: `{report['status']}`",
        f"- requested_total: `{report['requested_total']}`",
        f"- exact_distribution_total: `{report['exact_distribution_total']}`",
        f"- implemented_total: `{report['implemented_total']}`",
        f"- note: {report['distribution_note']}",
        "",
        "## Development Type Counts",
        "",
        "| development_type | count | target |",
        "| --- | ---: | ---: |",
    ]
    counts = report["development_type_counts"]
    for development_type, target in DEVELOPMENT_TYPE_TARGETS.items():
        lines.append(f"| {development_type} | {counts.get(development_type, 0)} | {target} |")
    distribution = report["expected_claim_distribution"]
    lines.extend(
        [
            "",
            "## Expected Claim Distribution",
            "",
            "| split | rows | total expected claims | mean | min | max | median |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for label in ["first_20", "added_rows", "all_rows"]:
        item = distribution[label]
        lines.append(
            f"| {label} | {item['row_count']} | {item['total_expected_claims']} | "
            f"{item['mean_expected_claims']} | {item['min_expected_claims']} | "
            f"{item['max_expected_claims']} | {item['median_expected_claims']} |"
        )
    lines.extend(["", distribution["interpretation"]])
    lines.extend(
        [
            "",
            "## Row Coverage",
            "",
            "| question | type | difficulty | expected claims | sources |",
            "| --- | --- | --- | ---: | ---: |",
        ]
    )
    for item in report["rows"]:
        lines.append(
            "| {question_id} | {development_type} | {difficulty} | "
            "{expected_claim_count} | {relevant_source_count} |".format(**item)
        )
    if report["near_duplicate_risks"]:
        lines.extend(
            [
                "",
                "## Near Duplicate Risks",
                "",
                "| left | right | similarity |",
                "| --- | --- | ---: |",
            ]
        )
        for item in report["near_duplicate_risks"]:
            lines.append(f"| {item['left']} | {item['right']} | {item['similarity']} |")
    if report["failures"]:
        lines.extend(
            [
                "",
                "## Failures",
                "",
                "```json",
                json.dumps(report["failures"], indent=2),
                "```",
            ]
        )
    (target_root / "REPORT_DATASET_ROBUSTNESS_AUDIT.md").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )


def safe_model_name(model: str) -> str:
    return model.replace(":", "_").replace("/", "_").replace("\\", "_")


def run_benchmark_in_report_root(
    *,
    report_root: Path,
    dataset: Path | str,
    provider: str,
    model: str,
    corpus_dir: Path | str,
    store: str,
    top_k: int,
    base_url: str,
    temperature: float,
    timeout: float,
    think: str,
) -> dict[str, Any]:
    parent_root = reports_root()
    set_reports_root_override(report_root)
    try:
        result = run_benchmark(
            dataset,
            provider=provider,
            model=model,
            base_url=base_url,
            temperature=temperature,
            timeout=timeout,
            think=think,
            corpus_dir=corpus_dir,
            top_k=top_k,
            store=store,
            protocol=COMPARABLE_PROTOCOL,
        )
        write_benchmark_reports(result, report_root)
        write_benchmark_trace_reports(result, report_root)
        corpus_report = inspect_corpus(corpus_dir=corpus_dir, store=store)
        write_corpus_inspection_reports(corpus_report, report_root)
        write_ui_assets(report_root)
        return result
    finally:
        set_reports_root_override(parent_root)


def pair_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_question: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for row in rows:
        by_question[str(row["question_id"])][str(row["mode"])] = row
    wins = ties = losses = 0
    deltas: list[float] = []
    degraded: list[dict[str, Any]] = []
    for question_id, modes in by_question.items():
        rag = modes.get("rag")
        compiled = modes.get("compiled")
        if not rag or not compiled:
            continue
        delta = round(float(compiled["quality_score"]) - float(rag["quality_score"]), 6)
        deltas.append(delta)
        if delta > 0.000001:
            wins += 1
        elif delta < -0.000001:
            losses += 1
            degraded.append(
                {
                    "question_id": question_id,
                    "development_type": compiled.get("development_type"),
                    "delta": delta,
                    "rag_quality": rag.get("quality_score"),
                    "compiled_quality": compiled.get("quality_score"),
                    "query": compiled.get("query"),
                }
            )
        else:
            ties += 1
    return {
        "compiled_wins": wins,
        "rag_wins": losses,
        "ties": ties,
        "mean_quality_delta": round(sum(deltas) / max(1, len(deltas)), 6),
        "degraded_rows": degraded,
    }


def run_topk_sensitivity(
    *,
    dataset: Path | str,
    corpus_dir: Path | str,
    provider: str,
    models: list[str],
    top_k_values: list[int],
    store: str,
    base_url: str = DEFAULT_OLLAMA_BASE_URL,
    temperature: float = 0.0,
    timeout: float = 120.0,
    think: str = "off",
    skip_missing_models: bool = True,
    root: Path | None = None,
) -> dict[str, Any]:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    available_models = (
        list_available_models(base_url=base_url, timeout=timeout)
        if provider == "ollama"
        else set(models)
    )
    runs: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    for model in models:
        if provider == "ollama" and model not in available_models:
            item = {"model": model, "reason": "skipped_missing_model"}
            skipped.append(item)
            if skip_missing_models:
                continue
        for top_k in top_k_values:
            report_root = target_root / "runs" / f"{safe_model_name(model)}__topk_{top_k}"
            result = run_benchmark_in_report_root(
                report_root=report_root,
                dataset=dataset,
                provider=provider,
                model=model,
                corpus_dir=corpus_dir,
                store=store,
                top_k=top_k,
                base_url=base_url,
                temperature=temperature,
                timeout=timeout,
                think=think,
            )
            summary = pair_summary(result["rows"])
            runs.append(
                {
                    "model": result["model"],
                    "top_k": top_k,
                    "report_root": str(report_root),
                    "metrics": result["metrics"],
                    "pair_summary": summary,
                }
            )
    return {
        "status": "pass",
        "generated_at": utc_now(),
        "dataset": str(resolve_project_path(dataset)),
        "corpus_dir": str(resolve_project_path(corpus_dir)),
        "provider": provider,
        "models": models,
        "top_k_values": top_k_values,
        "checked_count": len(runs),
        "failed_count": 0,
        "failures": [],
        "skipped": skipped,
        "runs": runs,
    }


def write_topk_sensitivity_report(report: dict[str, Any], root: Path | None = None) -> None:
    target_root = root or reports_root()
    write_report("topk_sensitivity.json", report, target_root)
    lines = [
        "# Top-k Sensitivity",
        "",
        (
            "| model | top_k | rag quality | compiled quality | delta | "
            "compiled unsupported | q/1k compiled | wins | rag wins | ties | verdict |"
        ),
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    stable_window = []
    for run in report["runs"]:
        metrics = run["metrics"]
        rag = metrics["rag"]
        compiled = metrics["compiled"]
        delta = round(compiled["quality_score"] - rag["quality_score"], 6)
        verdict = "stable_win" if delta > 0 and run["top_k"] in {5, 8, 12} else "inspect"
        if verdict == "stable_win":
            stable_window.append(run["top_k"])
        pair = run["pair_summary"]
        lines.append(
            f"| {run['model']} | {run['top_k']} | {rag['quality_score']} | "
            f"{compiled['quality_score']} | {delta} | {compiled['unsupported_claim_rate']} | "
            f"{compiled['quality_per_1k_input_tokens']} | {pair['compiled_wins']} | "
            f"{pair['rag_wins']} | {pair['ties']} | {verdict} |"
        )
    lines.extend(
        [
            "",
            "## Interpretation Rules",
            "",
            "- Stable if compiled wins across top_k 5, 8, and 12.",
            "- Fragile if compiled only wins at one top_k.",
            "- Noise-sensitive if compiled drops at top_k 20.",
            "- Recall-dependent if compiled drops sharply at top_k 3.",
        ]
    )
    if report["skipped"]:
        lines.extend(["", "## Skipped Models", "", "| model | reason |", "| --- | --- |"])
        for item in report["skipped"]:
            lines.append(f"| {item['model']} | {item['reason']} |")
    (target_root / "REPORT_TOPK_SENSITIVITY.md").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )


def remove_answer_blueprint_from_prompt(prompt: str) -> str:
    if "\nCLAIM_CARDS:" not in prompt or "\nANSWER_BLUEPRINT:" not in prompt:
        return prompt
    before, rest = prompt.split("\nANSWER_BLUEPRINT:", 1)
    _, after = rest.split("\nCLAIM_CARDS:", 1)
    return before.rstrip() + "\n\nCLAIM_CARDS:" + after


def answer_compiled_without_blueprint(
    *,
    provider: str,
    query: str,
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
    model: str,
    base_url: str,
    temperature: float,
    timeout: float,
    think: str,
) -> dict[str, Any]:
    prompt = remove_answer_blueprint_from_prompt(
        build_prompt(
            mode="compiled",
            query=query,
            evidence_bundle=evidence_bundle,
            projection_bundle=projection_bundle,
        )
    )
    if provider == "ollama":
        answer = OllamaProvider(
            model=model,
            base_url=base_url,
            temperature=temperature,
            timeout=timeout,
            think=think,
        ).generate(mode="compiled", query=query, prompt=prompt)
    else:
        answer = answer_with_mock(
            mode="compiled",
            query=query,
            evidence_bundle=evidence_bundle,
            projection_bundle=projection_bundle,
        )
        answer.update(
            {
                "model": "mock",
                "parse_status": "valid_json",
                "latency_ms": 0.0,
                "thinking_enabled": False,
                "thinking": "",
                "thinking_tokens_estimate": 0,
                "thinking_latency_ms": 0.0,
                "prompt_eval_count": None,
                "eval_count": None,
                "raw_provider_response": dict(answer),
            }
        )
    answer["prompt"] = answer.get("prompt_sent_to_provider", prompt)
    answer["ablation_prompt_modified"] = True
    return answer


def apply_ablation_projection(projection: dict[str, Any], ablation: str) -> dict[str, Any]:
    payload = copy.deepcopy(projection)
    profile = payload.setdefault("profile", {})
    if ablation in {"no_answer_units", "compiled_no_answer_units"}:
        profile["answer_units"] = []
        profile["answer_skeleton"] = {
            **profile.get("answer_skeleton", {}),
            "steps": [],
            "ablation_note": "answer_units removed",
        }
        profile["plan_summary"] = {
            **profile.get("plan_summary", {}),
            "required_unit_count": 0,
            "has_executable_answer_plan": False,
        }
    elif ablation in {"no_citation_bindings", "compiled_no_citation_bindings"}:
        payload["mandatory_citations"] = []
        for unit in profile.get("answer_units", []):
            unit["citation_ids"] = []
        for card in profile.get("claim_cards", []):
            card["evidence_id"] = ""
    elif ablation in {
        "claim_cards_without_local_context",
        "compiled_claim_cards_without_local_context",
    }:
        for collection_name in ["answer_units", "claim_cards"]:
            for item in profile.get(collection_name, []):
                item["local_context_before"] = ""
                item["local_context_after"] = ""
    elif ablation in {"planner_generic_slots", "compiled_planner_generic_slots"}:
        answer_plan = profile.get("answer_plan", {})
        for slot in answer_plan.get("question_slots", []):
            slot["label"] = "generic required unit"
        for unit in profile.get("answer_units", []):
            unit["slot_label"] = "generic required unit"
    return payload


def aggregate_variant_metrics(rows: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    variants = sorted({str(row["mode"]) for row in rows})
    result: dict[str, dict[str, float]] = {}
    for variant in variants:
        variant_rows = [row for row in rows if row["mode"] == variant]
        result[variant] = {
            field: round(
                sum(float(row.get(field, 0.0)) for row in variant_rows)
                / max(1, len(variant_rows)),
                6,
            )
            for field in METRIC_FIELDS
        }
    return result


def run_compiled_ablation(
    *,
    dataset: Path | str,
    corpus_dir: Path | str,
    provider: str,
    model: str,
    store: str,
    top_k: int,
    base_url: str = DEFAULT_OLLAMA_BASE_URL,
    temperature: float = 0.0,
    timeout: float = 120.0,
    think: str = "off",
    variants: list[str] | None = None,
    projection_card_target: int | None = None,
    retrieval_scoring: str = "length_penalty",
) -> dict[str, Any]:
    dataset_rows = load_dataset_rows(dataset)
    index = build_corpus_index(corpus_dir)
    sqlite_path = reports_root() / "corpus.sqlite"
    if store == "sqlite":
        build_sqlite_store(index, sqlite_path)
    rows: list[dict[str, Any]] = []
    allowed_ablations = [
        "compiled_full",
        "compiled_marginal_packer",
        "compiled_old_selector",
        "compiled_no_blueprint",
        "compiled_no_answer_units",
        "compiled_no_citation_bindings",
        "compiled_no_finalizer",
        "compiled_claim_cards_without_local_context",
        "compiled_planner_generic_slots",
        "router_auto",
    ]
    ablations = variants or allowed_ablations
    invalid = sorted(set(ablations) - set(allowed_ablations))
    if invalid:
        raise ValueError(f"Unknown ablation variant(s): {', '.join(invalid)}")
    for question in dataset_rows:
        query = question["query"]
        evidence_bundle = (
            retrieve_evidence_sqlite(
                query,
                db_path=sqlite_path,
                top_k=top_k,
                scoring=retrieval_scoring,
            )
            if store == "sqlite"
            else retrieve_evidence(
                query,
                index=index,
                top_k=top_k,
                scoring=retrieval_scoring,
            )
        )
        compiled = compile_evidence(evidence_bundle)
        projection = build_task_projection(
            compiled["compilation_bundle"],
            query=query,
            category=question.get("category"),
            expected_claims=None,
            projection_card_target=projection_card_target,
        )
        old_projection = build_task_projection(
            compiled["compilation_bundle"],
            query=query,
            category=question.get("category"),
            expected_claims=None,
            selector_strategy=OLD_SELECTOR_STRATEGY,
            projection_card_target=projection_card_target,
        )
        contradiction_count = len(
            compiled["compilation_bundle"].get("validation", {}).get(
                "contradiction_clusters", []
            )
        )
        raw_tokens = mode_input_token_count(
            mode="raw",
            evidence_bundle=evidence_bundle,
            projection_bundle=projection,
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
        )
        rag_row = benchmark_row(
            question=question,
            mode="rag",
            protocol=COMPARABLE_PROTOCOL,
            evidence_bundle=evidence_bundle,
            projection_bundle=projection,
            answer=rag_answer,
            raw_token_count=raw_tokens,
            contradiction_cluster_count=contradiction_count,
            compiled=compiled,
        )
        rows.append(rag_row)
        for ablation in ablations:
            route = None
            variant_mode = "compiled"
            if ablation == "compiled_old_selector":
                projection_for_variant = old_projection
            elif ablation in {
                "compiled_full",
                "compiled_marginal_packer",
                "compiled_no_blueprint",
                "compiled_no_finalizer",
                "router_auto",
            }:
                projection_for_variant = projection
            else:
                projection_for_variant = apply_ablation_projection(projection, ablation)

            if ablation == "router_auto":
                route = route_auto_decision(
                    query=query,
                    category=question.get("category"),
                    evidence_bundle=evidence_bundle,
                    contradiction_cluster_count=contradiction_count,
                )
                variant_mode = route["selected_mode"]

            if ablation == "compiled_no_blueprint":
                answer = answer_compiled_without_blueprint(
                    provider=provider,
                    query=query,
                    evidence_bundle=evidence_bundle,
                    projection_bundle=projection_for_variant,
                    model=model,
                    base_url=base_url,
                    temperature=temperature,
                    timeout=timeout,
                    think=think,
                )
            elif ablation == "router_auto" and variant_mode == "rag":
                answer = answer_with_provider(
                    provider=provider,
                    mode="rag",
                    query=query,
                    evidence_bundle=evidence_bundle,
                    projection_bundle=projection_for_variant,
                    model=model,
                    base_url=base_url,
                    temperature=temperature,
                    timeout=timeout,
                    think=think,
                )
            else:
                answer = answer_with_provider(
                    provider=provider,
                    mode=variant_mode,
                    query=query,
                    evidence_bundle=evidence_bundle,
                    projection_bundle=projection_for_variant,
                    model=model,
                    base_url=base_url,
                    temperature=temperature,
                    timeout=timeout,
                    think=think,
                )
            should_finalize = ablation != "compiled_no_finalizer" and not (
                ablation == "router_auto" and variant_mode == "rag"
            )
            if should_finalize:
                answer = finalize_compiled_answer(
                    answer=answer,
                    projection_bundle=projection_for_variant,
                )
            elif ablation == "compiled_no_finalizer":
                answer["compiled_finalization"] = {
                    "status": "disabled_for_ablation",
                    "applied_to_primary": False,
                }
                answer["primary_answer_before_finalization"] = copy.deepcopy(answer)
            row = benchmark_row(
                question=question,
                mode=variant_mode,
                protocol=COMPARABLE_PROTOCOL,
                evidence_bundle=evidence_bundle,
                projection_bundle=projection_for_variant,
                answer=answer,
                raw_token_count=raw_tokens,
                contradiction_cluster_count=contradiction_count,
                compiled=compiled,
            )
            row["mode"] = ablation
            row["ablation"] = ablation
            if route:
                row["route_label"] = route["route_label"]
                row["route_reason"] = route["route_reason"]
                row["router_selected_mode"] = route["selected_mode"]
            rows.append(row)

    metrics = aggregate_variant_metrics(rows)
    return {
        "status": "pass",
        "generated_at": utc_now(),
        "dataset": str(resolve_project_path(dataset)),
        "corpus_dir": str(resolve_project_path(corpus_dir)),
        "provider": provider,
        "model": model if provider == "ollama" else "mock",
        "top_k": top_k,
        "projection_card_target": projection_card_target,
        "retrieval_scoring": retrieval_scoring,
        "checked_count": len(rows),
        "failed_count": 0,
        "failures": [],
        "modes": ["rag", *ablations],
        "metrics": metrics,
        "rows": rows,
    }


def write_ablation_report(report: dict[str, Any], root: Path | None = None) -> None:
    target_root = root or reports_root()
    write_report(
        "compiled_ablation.json",
        {
            **report,
            "rows": [
                {key: value for key, value in row.items() if key != "raw_provider_response"}
                for row in report["rows"]
            ],
        },
        target_root,
    )
    lines = [
        "# Compiled Ablation",
        "",
        "Ablation diagnostica. No modifica el modo `compiled` principal ni sus gates comparables.",
        "",
        (
            "| variant | quality | content quality | expected support | claim support | "
            "unsupported | unit coverage | q/1k |"
        ),
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for mode in report["modes"]:
        metrics = report["metrics"].get(mode, {})
        lines.append(
            f"| {mode} | {metrics.get('quality_score', 0.0)} | "
            f"{metrics.get('quality_content', 0.0)} | "
            f"{metrics.get('expected_claim_support_rate', 0.0)} | "
            f"{metrics.get('claim_support_rate', 0.0)} | "
            f"{metrics.get('unsupported_claim_rate', 0.0)} | "
            f"{metrics.get('answer_unit_coverage_rate', 0.0)} | "
            f"{metrics.get('quality_per_1k_input_tokens', 0.0)} |"
        )
    full_quality = report["metrics"].get("compiled_full", {}).get("quality_score", 0.0)
    full_claim_support = report["metrics"].get("compiled_full", {}).get(
        "claim_support_rate", 0.0
    )
    blueprint_metrics = report["metrics"].get("compiled_no_blueprint", {})
    blueprint_quality_drop = round(
        full_quality - float(blueprint_metrics.get("quality_score", 0.0)),
        6,
    )
    blueprint_content_drop = round(
        float(report["metrics"].get("compiled_full", {}).get("quality_content", 0.0))
        - float(blueprint_metrics.get("quality_content", 0.0)),
        6,
    )
    blueprint_claim_support_drop = round(
        full_claim_support - float(blueprint_metrics.get("claim_support_rate", 0.0)),
        6,
    )
    non_degrading = [
        mode
        for mode in report["modes"]
        if mode not in {"rag", "compiled_full"}
        and report["metrics"].get(mode, {}).get("quality_score", 0.0) >= full_quality
    ]
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            (
                "- If `compiled_full` beats every ablation, GSP is behaving as a "
                "composed compiler system."
            ),
            (
                "- If an ablation matches `compiled_full`, that component needs "
                "simplification or stronger measurement."
            ),
            "- RAG remains the non-compiled baseline in this report.",
            "- `compiled_old_selector` isolates the previous slot-first selector.",
            "- `compiled_marginal_packer` isolates the Stage 12 marginal packer.",
            "- `router_auto` tests public route selection instead of forcing compiled.",
            "",
            "## Answer Blueprint Alignment Check",
            "",
            (
                "`answer_blueprint` is tested separately because it can improve real "
                "planning or merely align lexical output with the deterministic evaluator."
            ),
            "",
            f"- quality drop without blueprint: `{blueprint_quality_drop}`",
            f"- content-quality drop without blueprint: `{blueprint_content_drop}`",
            f"- claim-support drop without blueprint: `{blueprint_claim_support_drop}`",
            (
                "- If automatic quality drops but blind human preference does not, "
                "treat the gain as evaluator alignment rather than product value."
            ),
            (
                "- If both automatic quality and blind human preference drop, "
                "the blueprint is contributing genuine answer planning."
            ),
        ]
    )
    if non_degrading:
        lines.extend(
            [
                "",
                "## Diagnostic Warning",
                "",
                (
                    "Some ablations match or exceed `compiled_full`. With the mock provider, "
                    "this can indicate metric/proxy insensitivity rather than a real "
                    "recommendation to remove the component."
                ),
                "",
                f"- non-degrading variants: `{', '.join(non_degrading)}`",
            ]
        )
    (target_root / "REPORT_COMPILED_ABLATION.md").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )
    write_stage12_ceiling_report(report, target_root)
    write_selector_decision_log_audit(report, target_root)
    write_router_auto_evaluation(report, target_root)
    write_quality_content_diagnostic(report, target_root)


def metric_delta(report: dict[str, Any], left: str, right: str, metric: str) -> float:
    return round(
        float(report["metrics"].get(left, {}).get(metric, 0.0) or 0.0)
        - float(report["metrics"].get(right, {}).get(metric, 0.0) or 0.0),
        6,
    )


def write_stage12_ceiling_report(report: dict[str, Any], target_root: Path) -> None:
    compiled = report["metrics"].get("compiled_full", {})
    delta_metrics = [
        "quality_score",
        "quality_content",
        "expected_claim_support_rate",
        "unsupported_claim_rate",
        "quality_per_1k_input_tokens",
    ]

    def has_metrics(mode: str) -> bool:
        return mode in report["metrics"]

    def delta_row(label: str, left: str, right: str) -> str:
        values = [metric_delta(report, left, right, metric) for metric in delta_metrics]
        return f"| {label} | " + " | ".join(str(value) for value in values) + " |"

    marginal_vs_old_quality = metric_delta(
        report,
        "compiled_marginal_packer",
        "compiled_old_selector",
        "quality_score",
    )

    lines = [
        "# Stage 12 Ceiling Test",
        "",
        "Prueba de techo acotada para decidir si `compiled` mejora por selector/packer.",
        "",
        "## Executive Metrics",
        "",
        (
            "| variant | quality | content quality | expected support | claim support | "
            "unsupported | q/1k |"
        ),
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    stage12_modes = [
        mode
        for mode in [
            "rag",
            "compiled_full",
            "compiled_marginal_packer",
            "compiled_old_selector",
            "router_auto",
        ]
        if has_metrics(mode)
    ]
    for mode in stage12_modes:
        metrics = report["metrics"].get(mode, {})
        lines.append(
            f"| {mode} | {metrics.get('quality_score', 0.0)} | "
            f"{metrics.get('quality_content', 0.0)} | "
            f"{metrics.get('expected_claim_support_rate', 0.0)} | "
            f"{metrics.get('claim_support_rate', 0.0)} | "
            f"{metrics.get('unsupported_claim_rate', 0.0)} | "
            f"{metrics.get('quality_per_1k_input_tokens', 0.0)} |"
        )
    delta_lines = []
    if has_metrics("compiled_marginal_packer") and has_metrics("rag"):
        delta_lines.append(delta_row("marginal - RAG", "compiled_marginal_packer", "rag"))
    if has_metrics("compiled_marginal_packer") and has_metrics("compiled_old_selector"):
        delta_lines.append(
            delta_row(
                "marginal - old selector",
                "compiled_marginal_packer",
                "compiled_old_selector",
            )
        )
    if has_metrics("router_auto") and has_metrics("rag"):
        delta_lines.append(delta_row("router_auto - RAG", "router_auto", "rag"))
    if delta_lines:
        lines.extend(
            [
                "",
                "## Stage 12 Deltas",
                "",
                (
                    "| comparison | quality delta | content-quality delta | "
                    "expected support delta | unsupported delta | q/1k delta |"
                ),
                "| --- | ---: | ---: | ---: | ---: | ---: |",
                *delta_lines,
            ]
        )
    gate_lines = []
    if has_metrics("compiled_marginal_packer") and has_metrics("rag"):
        gate_lines.append(
            "- marginal quality vs RAG: "
            f"`{metric_delta(report, 'compiled_marginal_packer', 'rag', 'quality_score')}`"
        )
    if has_metrics("compiled_marginal_packer") and has_metrics("compiled_old_selector"):
        gate_lines.append(f"- marginal quality vs old selector: `{marginal_vs_old_quality}`")
    if has_metrics("router_auto") and has_metrics("rag"):
        gate_lines.append(
            "- router_auto quality vs RAG: "
            f"`{metric_delta(report, 'router_auto', 'rag', 'quality_score')}`"
        )
    if compiled:
        gate_lines.append(
            f"- compiled unsupported: `{compiled.get('unsupported_claim_rate', 0.0)}`"
        )
    if gate_lines:
        lines.extend(["", "## Gate Hints", "", *gate_lines])
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            (
                "- If marginal beats old selector without increasing unsupported, "
                "the ceiling is likely correctable."
            ),
            (
                "- If marginal does not improve external natural corpora, "
                "compiled should be framed as a selective layer."
            ),
            "- `router_auto` is product behavior, not proof that compiled alone beats RAG.",
        ]
    )
    (target_root / "REPORT_STAGE12_CEILING_TEST.md").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )


def write_selector_decision_log_audit(report: dict[str, Any], target_root: Path) -> None:
    rows = [
        row
        for row in report["rows"]
        if row.get("mode") in {"compiled_full", "compiled_marginal_packer", "compiled_old_selector"}
    ]
    rejection_counts: Counter[str] = Counter()
    selected_scores: list[float] = []
    rejected_scores: list[float] = []
    arbitration_counts: Counter[str] = Counter()
    evidence_strength_counts: Counter[str] = Counter()
    would_cover_missing = 0
    rejected_with_missing = 0
    for row in rows:
        log = row.get("selection_decision_log", {})
        rejection_counts.update(log.get("rejection_counts", {}))
        for decision in log.get("decisions", []):
            arbitration_counts.update([str(decision.get("arbitration_status", "unknown"))])
            evidence_strength_counts.update([str(decision.get("evidence_strength", "unknown"))])
            score = float(decision.get("score_total", 0.0) or 0.0)
            if decision.get("decision") == "selected":
                selected_scores.append(score)
            else:
                rejected_scores.append(score)
                rejected_with_missing += 1
                if decision.get("would_cover_missing_slot"):
                    would_cover_missing += 1
    lines = [
        "# Selector Decision Log Audit",
        "",
        "Auditoria del selector/packer Stage 12. No usa gold.",
        "",
        "| metric | value |",
        "| --- | ---: |",
        f"| rows inspected | {len(rows)} |",
        f"| selected avg score | {mean(selected_scores) if selected_scores else 0.0} |",
        f"| rejected avg score | {mean(rejected_scores) if rejected_scores else 0.0} |",
        f"| rejected candidates covering missing slot | {would_cover_missing} |",
        f"| rejected candidates total | {rejected_with_missing} |",
        "",
        "## Rejection Counts",
        "",
        "| reason | count |",
        "| --- | ---: |",
    ]
    for reason, count in sorted(rejection_counts.items()):
        lines.append(f"| {reason} | {count} |")
    lines.extend(
        [
            "",
            "## Evidence Arbitration",
            "",
            "| arbitration status | count |",
            "| --- | ---: |",
        ]
    )
    for status, count in sorted(arbitration_counts.items()):
        lines.append(f"| {status} | {count} |")
    lines.extend(
        [
            "",
            "## Evidence Strength",
            "",
            "| evidence strength | count |",
            "| --- | ---: |",
        ]
    )
    for strength, count in sorted(evidence_strength_counts.items()):
        lines.append(f"| {strength} | {count} |")
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            (
                "- `budget_lower_marginal_gain` means the candidate was plausible "
                "but lost under budget."
            ),
            (
                "- `noise_or_non_authoritative` means the selector protected the "
                "prompt from weak/noisy text."
            ),
            (
                "- `would_cover_missing_slot=True` on rejected rows is the main "
                "ceiling signal to inspect."
            ),
        ]
    )
    (target_root / "REPORT_SELECTOR_DECISION_LOG_AUDIT.md").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )


def write_router_auto_evaluation(report: dict[str, Any], target_root: Path) -> None:
    rows = [row for row in report["rows"] if row.get("mode") == "router_auto"]
    route_counts = Counter(str(row.get("router_selected_mode", "unknown")) for row in rows)
    reason_counts = Counter(
        str(row.get("route_reason", {}).get("reason", "unknown")) for row in rows
    )
    lines = [
        "# Router Auto Evaluation",
        "",
        (
            "`router_auto` decides between RAG and compiled. It is product routing, "
            "not a compiled-only benchmark."
        ),
        "",
        "## Route Counts",
        "",
        "| selected mode | count |",
        "| --- | ---: |",
    ]
    for mode, count in sorted(route_counts.items()):
        lines.append(f"| {mode} | {count} |")
    lines.extend(["", "## Route Reasons", "", "| reason | count |", "| --- | ---: |"])
    for reason, count in sorted(reason_counts.items()):
        lines.append(f"| {reason} | {count} |")
    lines.extend(
        [
            "",
            "## Row Overview",
            "",
            "| question | selected mode | quality | reason |",
            "| --- | --- | ---: | --- |",
        ]
    )
    for row in rows:
        lines.append(
            f"| {row.get('question_id')} | {row.get('router_selected_mode')} | "
            f"{row.get('quality_score')} | {row.get('route_reason', {}).get('reason')} |"
        )
    (target_root / "REPORT_ROUTER_AUTO_EVALUATION.md").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )


def write_quality_content_diagnostic(report: dict[str, Any], target_root: Path) -> None:
    lines = [
        "# Quality Content Diagnostic",
        "",
        (
            "`quality_content` excludes `claim_support` and `(1 - unsupported)` "
            "from the headline quality formula, then renormalizes the remaining "
            "content-facing components."
        ),
        "",
        "It is diagnostic, not a replacement gate yet.",
        "",
        "| variant | quality | quality_content | expected support | direct answer | extra claim |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for mode in report["modes"]:
        metrics = report["metrics"].get(mode, {})
        if not metrics:
            continue
        lines.append(
            f"| {mode} | {metrics.get('quality_score', 0.0)} | "
            f"{metrics.get('quality_content', 0.0)} | "
            f"{metrics.get('expected_claim_support_rate', 0.0)} | "
            f"{metrics.get('direct_answer_rate', 0.0)} | "
            f"{metrics.get('extra_claim_rate', 0.0)} |"
        )
    rag = report["metrics"].get("rag", {})
    if rag:
        lines.extend(
            [
                "",
                "## Pairwise Content Deltas",
                "",
                "| variant | quality delta vs RAG | content delta vs RAG | interpretation |",
                "| --- | ---: | ---: | --- |",
            ]
        )
        for mode in report["modes"]:
            if mode == "rag" or mode not in report["metrics"]:
                continue
            metrics = report["metrics"][mode]
            quality_delta = round(
                float(metrics.get("quality_score", 0.0))
                - float(rag.get("quality_score", 0.0)),
                6,
            )
            content_delta = round(
                float(metrics.get("quality_content", 0.0))
                - float(rag.get("quality_content", 0.0)),
                6,
            )
            interpretation = (
                "content_gain"
                if content_delta > 0.01
                else "content_tie"
                if content_delta >= -0.01
                else "structural_or_content_loss"
            )
            lines.append(
                f"| {mode} | {quality_delta} | {content_delta} | {interpretation} |"
            )
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            (
                "- If `quality_score` improves but `quality_content` drops, the "
                "gain is likely citation/support mechanics rather than content."
            ),
            (
                "- If both improve, the compiled package is improving information "
                "coverage, not just structural compliance."
            ),
        ]
    )
    (target_root / "REPORT_QUALITY_CONTENT_DIAGNOSTIC.md").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )


def rows_from_report(report_dir: Path | str) -> list[dict[str, Any]]:
    metrics_path = resolve_project_path(report_dir) / "metrics.json"
    payload = json.loads(metrics_path.read_text(encoding="utf-8"))
    return list(payload.get("rows", []))


def paired_deltas(rows: list[dict[str, Any]], metric: str) -> list[float]:
    return [item["delta"] for item in paired_delta_items(rows, metric)]


def paired_delta_items(rows: list[dict[str, Any]], metric: str) -> list[dict[str, Any]]:
    by_question: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for row in rows:
        by_question[str(row["question_id"])][str(row["mode"])] = row
    items = []
    for question_id, modes in sorted(by_question.items()):
        if "rag" not in modes or "compiled" not in modes:
            continue
        delta = round(float(modes["compiled"][metric]) - float(modes["rag"][metric]), 6)
        items.append(
            {
                "question_id": question_id,
                "development_type": modes["compiled"].get("development_type"),
                "metric": metric,
                "delta": delta,
                "rag_value": modes["rag"].get(metric),
                "compiled_value": modes["compiled"].get(metric),
            }
        )
    return items


def row_influence(items: list[dict[str, Any]], *, top_n: int = 8) -> list[dict[str, Any]]:
    if len(items) <= 1:
        return []
    deltas = [float(item["delta"]) for item in items]
    full_mean = sum(deltas) / len(deltas)
    influenced = []
    for index, item in enumerate(items):
        remaining = deltas[:index] + deltas[index + 1 :]
        leave_one_out_mean = sum(remaining) / len(remaining)
        influence = round(full_mean - leave_one_out_mean, 6)
        influenced.append(
            {
                **item,
                "full_mean": round(full_mean, 6),
                "leave_one_out_mean": round(leave_one_out_mean, 6),
                "influence": influence,
                "abs_influence": round(abs(influence), 6),
                "is_high_influence": abs(influence) >= OUTLIER_INFLUENCE_THRESHOLD,
            }
        )
    return sorted(influenced, key=lambda item: item["abs_influence"], reverse=True)[:top_n]


def bootstrap_ci(
    values: list[float],
    *,
    iterations: int = BOOTSTRAP_ITERATIONS,
    seed: int = 17,
) -> dict[str, float]:
    if not values:
        return {"mean": 0.0, "ci_low": 0.0, "ci_high": 0.0}
    rng = random.Random(seed)
    means = []
    for _ in range(iterations):
        sample = [rng.choice(values) for _ in values]
        means.append(sum(sample) / len(sample))
    means.sort()
    low_index = int(0.025 * (len(means) - 1))
    high_index = int(0.975 * (len(means) - 1))
    return {
        "mean": round(sum(values) / len(values), 6),
        "ci_low": round(means[low_index], 6),
        "ci_high": round(means[high_index], 6),
    }


def statistical_robustness_report(report_dirs: list[Path | str]) -> dict[str, Any]:
    report_items = []
    all_run_deltas: dict[str, list[float]] = defaultdict(list)
    for report_dir in report_dirs:
        rows = rows_from_report(report_dir)
        metric_reports = {}
        for metric in [
            "quality_score",
            "expected_claim_support_rate",
            "unsupported_claim_rate",
        ]:
            deltas = paired_deltas(rows, metric)
            metric_reports[metric] = {
                **bootstrap_ci(deltas),
                "paired_count": len(deltas),
            }
            all_run_deltas[metric].extend(deltas)
        quality_deltas = paired_deltas(rows, "quality_score")
        quality_items = paired_delta_items(rows, "quality_score")
        wins = sum(1 for delta in quality_deltas if delta > 0)
        ties = sum(1 for delta in quality_deltas if delta == 0)
        losses = sum(1 for delta in quality_deltas if delta < 0)
        report_items.append(
            {
                "report_dir": str(resolve_project_path(report_dir)),
                "paired_count": len(quality_deltas),
                "compiled_wins": wins,
                "rag_wins": losses,
                "ties": ties,
                "metrics": metric_reports,
                "quality_influence_top_rows": row_influence(quality_items),
            }
        )
    combined = {
        metric: {**bootstrap_ci(values), "paired_count": len(values)}
        for metric, values in all_run_deltas.items()
    }
    combined_quality = combined.get("quality_score", {})
    criteria = {
        "bootstrap_iterations": BOOTSTRAP_ITERATIONS,
        "confidence_level": BOOTSTRAP_CONFIDENCE_LEVEL,
        "quality_gate": QUALITY_CI_GATE,
        "quality_gate_pass": combined_quality.get("ci_low", 0.0) > 0.0,
        "outlier_method": "leave_one_out_influence_per_row",
        "outlier_influence_threshold": OUTLIER_INFLUENCE_THRESHOLD,
    }
    return {
        "status": "pass",
        "generated_at": utc_now(),
        "checked_count": len(report_items),
        "failed_count": 0,
        "failures": [],
        "reports": report_items,
        "combined": combined,
        "criteria": criteria,
    }


def write_statistical_robustness_report(report: dict[str, Any], root: Path | None = None) -> None:
    target_root = root or reports_root()
    write_report("statistical_robustness.json", report, target_root)
    lines = [
        "# Statistical Robustness",
        "",
        "Bootstrap pareado por fila sobre deltas `compiled - rag`.",
        "",
        f"- bootstrap iterations: `{report['criteria']['bootstrap_iterations']}`",
        f"- confidence level: `{report['criteria']['confidence_level']}`",
        f"- quality gate: `{report['criteria']['quality_gate']}`",
        f"- quality gate pass: `{report['criteria']['quality_gate_pass']}`",
        f"- outlier method: `{report['criteria']['outlier_method']}`",
        "",
        (
            "| report | pairs | wins | rag wins | ties | quality mean | quality ci | "
            "expected mean | unsupported mean |"
        ),
        "| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: |",
    ]
    for item in report["reports"]:
        q = item["metrics"]["quality_score"]
        e = item["metrics"]["expected_claim_support_rate"]
        u = item["metrics"]["unsupported_claim_rate"]
        lines.append(
            f"| {Path(item['report_dir']).name} | {item['paired_count']} | "
            f"{item['compiled_wins']} | {item['rag_wins']} | {item['ties']} | "
            f"{q['mean']} | [{q['ci_low']}, {q['ci_high']}] | {e['mean']} | {u['mean']} |"
        )
    combined = report["combined"].get("quality_score", {})
    lines.extend(
        [
            "",
            "## Combined Quality Delta",
            "",
            f"- mean: `{combined.get('mean', 0.0)}`",
            f"- 95% CI: `[{combined.get('ci_low', 0.0)}, {combined.get('ci_high', 0.0)}]`",
            "",
            "## Highest Influence Rows",
            "",
            "| report | question | type | delta | influence | high influence |",
            "| --- | --- | --- | ---: | ---: | --- |",
        ]
    )
    for item in report["reports"]:
        for row in item.get("quality_influence_top_rows", [])[:5]:
            lines.append(
                f"| {Path(item['report_dir']).name} | {row['question_id']} | "
                f"{row.get('development_type')} | {row['delta']} | {row['influence']} | "
                f"{row['is_high_influence']} |"
            )
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "- The public robust claim requires `ci_low > 0` for quality delta.",
            (
                "- A CI crossing zero means the result should be presented as "
                "directional, not conclusive."
            ),
            (
                "- If 2-3 rows have high influence, the narrative must inspect those "
                "rows before claiming robustness."
            ),
            (
                "- This report does not use LLM-as-judge; it summarizes deterministic "
                "benchmark row metrics."
            ),
        ]
    )
    (target_root / "REPORT_STATISTICAL_ROBUSTNESS.md").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )


def metrics_payload(report_dir: Path | str) -> dict[str, Any]:
    path = resolve_project_path(report_dir) / "metrics.json"
    return json.loads(path.read_text(encoding="utf-8"))


def expected_claim_distribution(rows: list[dict[str, Any]]) -> dict[str, Any]:
    counts = [len(row.get("expected_claims", [])) for row in rows]
    return {
        "row_count": len(rows),
        "total_expected_claims": sum(counts),
        "mean_expected_claims": mean([float(item) for item in counts]),
        "min_expected_claims": min(counts) if counts else 0,
        "max_expected_claims": max(counts) if counts else 0,
        "median_expected_claims": sorted(counts)[len(counts) // 2] if counts else 0,
        "development_type_counts": dict(
            sorted(Counter(str(row.get("development_type", "missing")) for row in rows).items())
        ),
    }


def report_quality_delta(payload: dict[str, Any]) -> float:
    metrics = payload.get("metrics", {})
    compiled = metrics.get("compiled", {})
    rag = metrics.get("rag", {})
    return round(
        float(compiled.get("quality_score", 0.0)) - float(rag.get("quality_score", 0.0)),
        6,
    )


def report_pair_losses(payload: dict[str, Any]) -> list[dict[str, Any]]:
    by_question: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for row in payload.get("rows", []):
        if row.get("mode") in {"rag", "compiled"}:
            by_question[str(row["question_id"])][str(row["mode"])] = row
    losses = []
    for question_id, modes in sorted(by_question.items()):
        if "rag" not in modes or "compiled" not in modes:
            continue
        rag = modes["rag"]
        compiled = modes["compiled"]
        delta = round(float(compiled["quality_score"]) - float(rag["quality_score"]), 6)
        if delta < -0.000001:
            losses.append(
                {
                    "question_id": question_id,
                    "development_type": compiled.get("development_type"),
                    "delta": delta,
                    "rag_quality": rag.get("quality_score"),
                    "compiled_quality": compiled.get("quality_score"),
                    "query": compiled.get("query"),
                }
            )
    return losses


def development_v4_interpretation_audit(
    *,
    dataset: Path | str,
    current_reports: list[Path | str],
    baseline_reports: list[Path | str] | None = None,
) -> dict[str, Any]:
    rows = load_dataset_rows(dataset)
    first_20 = rows[:20]
    added_rows = rows[20:]
    dataset_comparison = {
        "first_20": expected_claim_distribution(first_20),
        "added_rows": expected_claim_distribution(added_rows),
        "all_rows": expected_claim_distribution(rows),
        "interpretation": (
            "The v4 expected_support drop is not explained by more expected_claims per row "
            "because first_20 and added_rows have nearly identical claim-count distributions. "
            "The likely causes are harder retrieval/selection/planning surfaces and stricter "
            "post-hoc matching on the expanded questions."
        ),
    }

    report_items = []
    for report_dir in current_reports:
        payload = metrics_payload(report_dir)
        metrics = payload.get("metrics", {})
        losses = report_pair_losses(payload)
        report_items.append(
            {
                "report_dir": str(resolve_project_path(report_dir)),
                "model": payload.get("model"),
                "quality_delta": report_quality_delta(payload),
                "rag_quality": metrics.get("rag", {}).get("quality_score"),
                "compiled_quality": metrics.get("compiled", {}).get("quality_score"),
                "rag_expected_support": metrics.get("rag", {}).get(
                    "expected_claim_support_rate"
                ),
                "compiled_expected_support": metrics.get("compiled", {}).get(
                    "expected_claim_support_rate"
                ),
                "compiled_claim_support": metrics.get("compiled", {}).get(
                    "claim_support_rate"
                ),
                "compiled_unsupported": metrics.get("compiled", {}).get(
                    "unsupported_claim_rate"
                ),
                "loss_count": len(losses),
                "losses": losses,
                "losses_by_type": dict(
                    sorted(Counter(str(item["development_type"]) for item in losses).items())
                ),
            }
        )

    baseline_items = []
    for report_dir in baseline_reports or []:
        payload = metrics_payload(report_dir)
        baseline_items.append(
            {
                "report_dir": str(resolve_project_path(report_dir)),
                "model": payload.get("model"),
                "quality_delta": report_quality_delta(payload),
                "rag_quality": payload.get("metrics", {}).get("rag", {}).get(
                    "quality_score"
                ),
                "compiled_quality": payload.get("metrics", {}).get("compiled", {}).get(
                    "quality_score"
                ),
                "compiled_expected_support": payload.get("metrics", {})
                .get("compiled", {})
                .get("expected_claim_support_rate"),
            }
        )

    compression = []
    baseline_by_model = {str(item["model"]): item for item in baseline_items}
    for item in report_items:
        baseline = baseline_by_model.get(str(item["model"]))
        if not baseline:
            continue
        compression.append(
            {
                "model": item["model"],
                "baseline_delta": baseline["quality_delta"],
                "current_delta": item["quality_delta"],
                "delta_change": round(item["quality_delta"] - baseline["quality_delta"], 6),
                "baseline_compiled_expected_support": baseline["compiled_expected_support"],
                "current_compiled_expected_support": item["compiled_expected_support"],
            }
        )

    compiled_qualities = [
        float(item["compiled_quality"])
        for item in report_items
        if item.get("compiled_quality") is not None
    ]
    rag_qualities = [
        float(item["rag_quality"]) for item in report_items if item.get("rag_quality") is not None
    ]
    model_size_note = (
        "In v4, compiled still reduces unsupported answers and improves structure, but E4B "
        "outperforms E2B in compiled quality and win count. The public narrative should say "
        "that compiled benefits models with stronger instruction following, not that it "
        "eliminates model-size dependence. RAG also varies more across E2B/E4B, which may "
        "indicate sensitivity to unstructured context or Ollama/model quantization effects."
    )

    return {
        "status": "pass",
        "generated_at": utc_now(),
        "checked_count": len(report_items),
        "failed_count": 0,
        "failures": [],
        "dataset": str(resolve_project_path(dataset)),
        "dataset_expected_claim_distribution": dataset_comparison,
        "current_reports": report_items,
        "baseline_reports": baseline_items,
        "delta_compression": compression,
        "model_consistency": {
            "compiled_quality_spread": round(max(compiled_qualities) - min(compiled_qualities), 6)
            if compiled_qualities
            else 0.0,
            "rag_quality_spread": round(max(rag_qualities) - min(rag_qualities), 6)
            if rag_qualities
            else 0.0,
            "interpretation": model_size_note,
        },
    }


def write_development_v4_interpretation_audit(
    report: dict[str, Any],
    root: Path | None = None,
) -> None:
    target_root = root or reports_root()
    write_report("development_v4_interpretation_audit.json", report, target_root)
    distribution = report["dataset_expected_claim_distribution"]
    lines = [
        "# Development v4 Interpretation Audit",
        "",
        (
            "Analisis de los puntos criticos detectados despues de ampliar el "
            "benchmark a 66 preguntas."
        ),
        "",
        "## Expected Support Comparability",
        "",
        "| split | rows | total expected claims | mean | min | max | median |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for label in ["first_20", "added_rows", "all_rows"]:
        item = distribution[label]
        lines.append(
            f"| {label} | {item['row_count']} | {item['total_expected_claims']} | "
            f"{item['mean_expected_claims']} | {item['min_expected_claims']} | "
            f"{item['max_expected_claims']} | {item['median_expected_claims']} |"
        )
    lines.extend(["", distribution["interpretation"], "", "## Quality Delta Compression", ""])
    if report["delta_compression"]:
        lines.extend(
            [
                (
                    "| model | baseline delta | v4 delta | change | "
                    "baseline expected support | v4 expected support |"
                ),
                "| --- | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for item in report["delta_compression"]:
            lines.append(
                f"| {item['model']} | {item['baseline_delta']} | {item['current_delta']} | "
                f"{item['delta_change']} | {item['baseline_compiled_expected_support']} | "
                f"{item['current_compiled_expected_support']} |"
            )
    else:
        lines.append("No baseline reports were provided.")
    lines.extend(
        [
            "",
            "## Current v4 Reports",
            "",
            (
                "| report | model | rag quality | compiled quality | delta | "
                "compiled expected support | claim support | unsupported | losses |"
            ),
            "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for item in report["current_reports"]:
        lines.append(
            f"| {Path(item['report_dir']).name} | {item['model']} | "
            f"{item['rag_quality']} | {item['compiled_quality']} | {item['quality_delta']} | "
            f"{item['compiled_expected_support']} | {item['compiled_claim_support']} | "
            f"{item['compiled_unsupported']} | {item['loss_count']} |"
        )
    lines.extend(["", "## All RAG Wins Over Compiled", ""])
    for item in report["current_reports"]:
        lines.extend(
            [
                f"### {Path(item['report_dir']).name}",
                "",
                f"- losses_by_type: `{item['losses_by_type']}`",
                "",
                "| question | type | delta | rag quality | compiled quality | query |",
                "| --- | --- | ---: | ---: | ---: | --- |",
            ]
        )
        for loss in item["losses"]:
            query = str(loss.get("query", "")).replace("|", "\\|")
            lines.append(
                f"| {loss['question_id']} | {loss['development_type']} | {loss['delta']} | "
                f"{loss['rag_quality']} | {loss['compiled_quality']} | {query} |"
            )
        if not item["losses"]:
            lines.append("| none | - | 0 | - | - | - |")
        lines.append("")
    consistency = report["model_consistency"]
    lines.extend(
        [
            "## Model Size And Instruction Following",
            "",
            f"- compiled quality spread: `{consistency['compiled_quality_spread']}`",
            f"- RAG quality spread: `{consistency['rag_quality_spread']}`",
            "",
            consistency["interpretation"],
            "",
            "## Public Narrative Adjustment",
            "",
            (
                "Use: `compiled helps Gemma 4 models follow development/planning obligations "
                "with fewer unsupported claims and better token efficiency.`"
            ),
            "",
            (
                "Avoid: `compiled eliminates dependence on model size.` The v4 data shows "
                "E4B benefits more than E2B in quality and win count."
            ),
        ]
    )
    (target_root / "REPORT_DEVELOPMENT_V4_INTERPRETATION_AUDIT.md").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )


def write_cross_model_generalization_report(
    result: dict[str, Any],
    root: Path | None = None,
) -> None:
    target_root = root or reports_root()
    lines = [
        "# Cross-model Generalization",
        "",
        "Comparacion de la ventaja `compiled` frente a RAG por familia de modelo.",
        "",
        (
            "| experiment | model | think | rag quality | compiled quality | delta | "
            "compiled unsupported | verdict |"
        ),
        "| --- | --- | --- | ---: | ---: | ---: | ---: | --- |",
    ]
    families_with_win: set[str] = set()
    for experiment in result.get("experiments", []):
        metrics = experiment.get("metrics", {})
        rag = metrics.get("rag", {})
        compiled = metrics.get("compiled", {})
        delta = round(
            float(compiled.get("quality_score", 0.0)) - float(rag.get("quality_score", 0.0)),
            6,
        )
        model = str(experiment.get("model", "unknown"))
        family = model.split(":")[0].split("-")[0].casefold()
        if delta > 0:
            families_with_win.add(family)
        verdict = "compiled_win" if delta > 0 else "rag_win_or_tie"
        lines.append(
            f"| {experiment.get('experiment_id')} | {model} | {experiment.get('think')} | "
            f"{rag.get('quality_score', 0.0)} | {compiled.get('quality_score', 0.0)} | "
            f"{delta} | {compiled.get('unsupported_claim_rate', 0.0)} | {verdict} |"
        )
    if result.get("skipped"):
        lines.extend(
            [
                "",
                "## Skipped Models",
                "",
                "| model | think | reason |",
                "| --- | --- | --- |",
            ]
        )
        for item in result["skipped"]:
            lines.append(f"| {item.get('model')} | {item.get('think')} | {item.get('reason')} |")
    conclusion = (
        "architecture_portable_signal"
        if len(families_with_win) >= 2
        else "gemma_specific_or_insufficient_external_signal"
    )
    payload = {
        "status": "pass",
        "generated_at": utc_now(),
        "checked_count": len(result.get("experiments", [])),
        "failed_count": 0,
        "failures": [],
        "families_with_compiled_win": sorted(families_with_win),
        "conclusion": conclusion,
    }
    write_report("cross_model_generalization.json", payload, target_root)
    lines.extend(["", "## Conclusion", "", f"- `{conclusion}`"])
    (target_root / "REPORT_CROSS_MODEL_GENERALIZATION.md").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )


def _stratified_question_sample(
    dataset_rows: list[dict[str, Any]],
    max_questions: int,
) -> list[dict[str, Any]]:
    if max_questions >= len(dataset_rows):
        return list(dataset_rows)
    by_type: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in dataset_rows:
        by_type[str(row.get("development_type", "unknown"))].append(row)
    selected: list[dict[str, Any]] = []
    type_names = sorted(by_type)
    while len(selected) < max_questions:
        added = False
        for type_name in type_names:
            bucket = by_type[type_name]
            if bucket:
                selected.append(bucket.pop(0))
                added = True
                if len(selected) >= max_questions:
                    break
        if not added:
            break
    order = {str(row.get("id")): index for index, row in enumerate(dataset_rows)}
    return sorted(selected, key=lambda row: order.get(str(row.get("id")), 10**9))


def run_cross_model_pairwise(
    *,
    dataset: Path | str,
    corpus_dir: Path | str,
    models: list[str],
    provider: str = "ollama",
    store: str = "sqlite",
    top_k: int = 8,
    base_url: str = DEFAULT_OLLAMA_BASE_URL,
    temperature: float = 0.0,
    timeout: float = 300.0,
    think: str = "off",
    skip_missing_models: bool = True,
    max_questions: int | None = None,
) -> dict[str, Any]:
    dataset_rows = load_dataset_rows(dataset)
    if max_questions is not None and max_questions > 0:
        dataset_rows = _stratified_question_sample(dataset_rows, max_questions)
    index = build_corpus_index(corpus_dir)
    sqlite_path = reports_root() / "corpus.sqlite"
    if store == "sqlite":
        build_sqlite_store(index, sqlite_path)
    available_models = (
        list_available_models(base_url=base_url, timeout=timeout)
        if provider == "ollama"
        else set(models)
    )
    rows: list[dict[str, Any]] = []
    experiments: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    failures: list[dict[str, Any]] = []
    for model in models:
        if provider == "ollama" and model not in available_models:
            skipped.append({"model": model, "reason": "skipped_missing_model"})
            if skip_missing_models:
                continue
        experiment_id = f"{safe_model_name(model)}__rag_compiled__topk_{top_k}"
        model_rows: list[dict[str, Any]] = []
        for question in dataset_rows:
            query = question["query"]
            try:
                question_rows: list[dict[str, Any]] = []
                evidence_bundle = (
                    retrieve_evidence_sqlite(query, db_path=sqlite_path, top_k=top_k)
                    if store == "sqlite"
                    else retrieve_evidence(query, index=index, top_k=top_k)
                )
                compiled = compile_evidence(evidence_bundle)
                projection = build_task_projection(
                    compiled["compilation_bundle"],
                    query=query,
                    category=question.get("category"),
                    expected_claims=None,
                )
                contradiction_count = len(
                    compiled["compilation_bundle"]
                    .get("validation", {})
                    .get("contradiction_clusters", [])
                )
                raw_tokens = mode_input_token_count(
                    mode="raw",
                    evidence_bundle=evidence_bundle,
                    projection_bundle=projection,
                )
                for mode in ["rag", "compiled"]:
                    answer = answer_with_provider(
                        provider=provider,
                        mode=mode,
                        query=query,
                        evidence_bundle=evidence_bundle,
                        projection_bundle=projection,
                        model=model,
                        base_url=base_url,
                        temperature=temperature,
                        timeout=timeout,
                        think=think,
                    )
                    if mode == "compiled":
                        answer = finalize_compiled_answer(
                            answer=answer,
                            projection_bundle=projection,
                        )
                    row = benchmark_row(
                        question=question,
                        mode=mode,
                        protocol=COMPARABLE_PROTOCOL,
                        evidence_bundle=evidence_bundle,
                        projection_bundle=projection,
                        answer=answer,
                        raw_token_count=raw_tokens,
                        contradiction_cluster_count=contradiction_count,
                        compiled=compiled,
                    )
                    row["experiment_id"] = experiment_id
                    row["experiment_model"] = model
                    row["experiment_think"] = think
                    question_rows.append(row)
                model_rows.extend(question_rows)
            except Exception as exc:  # pragma: no cover - exercised by local Ollama behavior
                failures.append(
                    {
                        "model": model,
                        "question_id": question.get("id"),
                        "error": str(exc),
                    }
                )
                continue
        rows.extend(model_rows)
        metrics = aggregate_variant_metrics(model_rows)
        experiments.append(
            {
                "experiment_id": experiment_id,
                "model": model,
                "think": think,
                "checked_count": len(model_rows),
                "metrics": metrics,
                "pair_summary": pair_summary(model_rows),
                "failure_count": len([item for item in failures if item["model"] == model]),
            }
        )
    return {
        "status": "pass" if experiments else "fail",
        "generated_at": utc_now(),
        "dataset": str(resolve_project_path(dataset)),
        "corpus_dir": str(resolve_project_path(corpus_dir)),
        "provider": provider,
        "models": models,
        "top_k": top_k,
        "think": think,
        "max_questions": max_questions,
        "question_count": len(dataset_rows),
        "question_ids": [row.get("id") for row in dataset_rows],
        "checked_count": len(rows),
        "failed_count": len(failures),
        "failures": failures,
        "skipped": skipped,
        "experiments": experiments,
        "rows": rows,
    }


def write_cross_model_pairwise_report(
    report: dict[str, Any],
    root: Path | None = None,
) -> None:
    target_root = root or reports_root()
    sanitized = {
        **report,
        "rows": [
            {key: value for key, value in row.items() if key != "raw_provider_response"}
            for row in report["rows"]
        ],
    }
    write_report("cross_model_pairwise.json", sanitized, target_root)
    lines = [
        "# Cross-model Pairwise RAG vs Compiled",
        "",
        (
            "Este reporte excluye `raw` y `graph-compiled` para medir portabilidad "
            "de la capa compiled sin mezclar la ruta de grafo pausada."
        ),
        "",
        f"- Dataset rows used: `{report.get('question_count', 0)}`",
        f"- Max questions option: `{report.get('max_questions')}`",
        "",
        (
            "| model | rows | rag quality | compiled quality | delta | "
            "compiled unsupported | wins | rag wins | ties | failures |"
        ),
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for experiment in report["experiments"]:
        metrics = experiment["metrics"]
        rag = metrics.get("rag", {})
        compiled = metrics.get("compiled", {})
        delta = round(
            float(compiled.get("quality_score", 0.0)) - float(rag.get("quality_score", 0.0)),
            6,
        )
        pair = experiment["pair_summary"]
        lines.append(
            f"| {experiment['model']} | {experiment['checked_count']} | "
            f"{rag.get('quality_score', 0.0)} | {compiled.get('quality_score', 0.0)} | "
            f"{delta} | {compiled.get('unsupported_claim_rate', 0.0)} | "
            f"{pair['compiled_wins']} | {pair['rag_wins']} | {pair['ties']} | "
            f"{experiment['failure_count']} |"
        )
    if report["failures"]:
        lines.extend(["", "## Failures", "", "| model | question | error |", "| --- | --- | --- |"])
        for item in report["failures"][:40]:
            error = str(item["error"]).replace("|", "\\|")
            lines.append(f"| {item['model']} | {item['question_id']} | {error} |")
    (target_root / "REPORT_CROSS_MODEL_PAIRWISE.md").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )
    matrix_like = {
        "experiments": report["experiments"],
        "skipped": [
            {**item, "think": report.get("think", "off")} for item in report.get("skipped", [])
        ],
    }
    write_cross_model_generalization_report(matrix_like, target_root)


def cross_model_pairwise_summary(report_dirs: list[Path | str]) -> dict[str, Any]:
    entries: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    for report_dir in report_dirs:
        directory = resolve_project_path(report_dir)
        path = directory / "cross_model_pairwise.json"
        if not path.exists():
            failures.append(
                {
                    "report_dir": str(directory),
                    "error": "missing_cross_model_pairwise_json",
                }
            )
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        for experiment in payload.get("experiments", []):
            metrics = experiment.get("metrics", {})
            rag = metrics.get("rag", {})
            compiled = metrics.get("compiled", {})
            pair = experiment.get("pair_summary", {})
            compiled_quality = compiled.get("quality_score")
            rag_quality = rag.get("quality_score")
            delta = (
                round(float(compiled_quality) - float(rag_quality), 6)
                if compiled_quality is not None and rag_quality is not None
                else None
            )
            checked_count = int(experiment.get("checked_count") or 0)
            failure_count = int(experiment.get("failure_count") or 0)
            question_count = int(payload.get("question_count") or 0)
            if question_count == 0 and checked_count > 0 and checked_count % 2 == 0:
                question_count = checked_count // 2
            expected_rows = question_count * 2 if question_count else 0
            if checked_count == expected_rows and failure_count == 0 and question_count >= 60:
                run_status = "complete_full"
            elif checked_count == expected_rows and failure_count == 0 and question_count >= 20:
                run_status = "complete_external_corpus"
            elif checked_count == expected_rows and failure_count == 0:
                run_status = "complete_subset"
            elif checked_count == 0 and failure_count > 0:
                run_status = "not_evaluable_timeout"
            else:
                run_status = "partial_or_failed"
            meets_external_criteria = (
                delta is not None
                and delta >= EXTERNAL_CORPUS_ADVANTAGE_THRESHOLDS["quality_delta_min"]
                and compiled.get("unsupported_claim_rate") is not None
                and float(compiled["unsupported_claim_rate"])
                <= EXTERNAL_CORPUS_ADVANTAGE_THRESHOLDS["unsupported_max"]
                and compiled.get("claim_support_rate") is not None
                and float(compiled["claim_support_rate"])
                >= EXTERNAL_CORPUS_ADVANTAGE_THRESHOLDS["claim_support_min"]
                and compiled.get("quality_per_1k_input_tokens") is not None
                and rag.get("quality_per_1k_input_tokens") is not None
                and float(compiled["quality_per_1k_input_tokens"])
                > float(rag["quality_per_1k_input_tokens"])
            )
            entries.append(
                {
                    "label": directory.name,
                    "report_dir": str(directory),
                    "model": experiment.get("model"),
                    "question_count": question_count,
                    "checked_count": checked_count,
                    "failure_count": failure_count,
                    "run_status": run_status,
                    "rag_quality": rag_quality,
                    "compiled_quality": compiled_quality,
                    "quality_delta": delta,
                    "rag_expected_support": rag.get("expected_claim_support_rate"),
                    "compiled_expected_support": compiled.get("expected_claim_support_rate"),
                    "rag_claim_support": rag.get("claim_support_rate"),
                    "compiled_claim_support": compiled.get("claim_support_rate"),
                    "rag_unsupported": rag.get("unsupported_claim_rate"),
                    "compiled_unsupported": compiled.get("unsupported_claim_rate"),
                    "rag_quality_per_1k": rag.get("quality_per_1k_input_tokens"),
                    "compiled_quality_per_1k": compiled.get("quality_per_1k_input_tokens"),
                    "meets_external_corpus_criteria": meets_external_criteria,
                    "compiled_wins": pair.get("compiled_wins"),
                    "rag_wins": pair.get("rag_wins"),
                    "ties": pair.get("ties"),
                }
            )
    evaluable_wins = [
        entry
        for entry in entries
        if entry["quality_delta"] is not None and float(entry["quality_delta"]) > 0
    ]
    external_criteria_passes = [
        entry for entry in entries if entry.get("meets_external_corpus_criteria")
    ]
    models = sorted({str(entry.get("model", "")) for entry in entries if entry.get("model")})
    labels = sorted({str(entry.get("label", "")) for entry in entries if entry.get("label")})
    summary_scope = (
        "cross_corpus_single_model"
        if len(models) == 1 and len(labels) > 1
        else "cross_model"
        if len(models) > 1
        else "single_run"
    )
    return {
        "status": "pass" if entries else "fail",
        "generated_at": utc_now(),
        "checked_count": len(entries),
        "failed_count": len(failures),
        "failures": failures,
        "entries": entries,
        "models": models,
        "summary_scope": summary_scope,
        "evaluable_compiled_win_count": len(evaluable_wins),
        "external_corpus_criteria_pass_count": len(external_criteria_passes),
        "interpretation": (
            "external_portability_criteria_met"
            if len(external_criteria_passes) >= 2
            else "portable_signal_with_operational_limits"
            if external_criteria_passes
            else "no_evaluable_external_portability_signal"
        ),
    }


def write_cross_model_pairwise_summary(
    report: dict[str, Any],
    root: Path | None = None,
) -> None:
    target_root = root or reports_root()
    write_report("cross_model_pairwise_summary.json", report, target_root)
    summary_scope = report.get("summary_scope", "cross_model")
    title = (
        "Cross-corpus Pairwise Summary"
        if summary_scope == "cross_corpus_single_model"
        else "Cross-model Pairwise Summary"
    )
    scope_note = (
        "Este reporte resume varios corpus con un solo modelo; por tanto prueba "
        "portabilidad cross-corpus, no portabilidad cross-model."
        if summary_scope == "cross_corpus_single_model"
        else "Este reporte resume resultados entre modelos/familias cuando hay "
        "mas de un modelo evaluable."
    )
    lines = [
        f"# {title}",
        "",
        f"Scope: `{summary_scope}`.",
        "",
        scope_note,
        "",
        (
            "Resumen consolidado de robustez pairwise. `complete_full` significa "
            "suite completa de 60+ preguntas; `complete_external_corpus` significa "
            "corpus externo completo de 20+ preguntas; `not_evaluable_timeout` "
            "significa que el modelo no produjo pares RAG/compiled completos bajo "
            "el timeout local."
        ),
        "",
        (
            "| report | model | status | criteria | questions | rows | failures | "
            "rag quality | compiled quality | delta | compiled unsupported | "
            "wins | rag wins | ties |"
        ),
        (
            "| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | "
            "---: | ---: | ---: | ---: | ---: |"
        ),
    ]
    for entry in report["entries"]:
        lines.append(
            f"| {entry['label']} | {entry['model']} | {entry['run_status']} | "
            f"{entry['meets_external_corpus_criteria']} | {entry['question_count']} | "
            f"{entry['checked_count']} | {entry['failure_count']} | "
            f"{entry['rag_quality']} | {entry['compiled_quality']} | "
            f"{entry['quality_delta']} | {entry['compiled_unsupported']} | "
            f"{entry['compiled_wins']} | {entry['rag_wins']} | {entry['ties']} |"
        )
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            (
                "- La evidencia externa completa existe para modelos con `complete_full` "
                "o `complete_external_corpus`; los modelos con timeout documentan "
                "limitaciones operativas locales, no una derrota de calidad."
            ),
            (
                "- Para una afirmacion publica fuerte de portabilidad se requieren al menos "
                "dos corpus externos evaluables con delta positivo, soporte suficiente, "
                "unsupported bajo y eficiencia por token superior."
            ),
        ]
    )
    if report["failures"]:
        lines.extend(["", "## Missing Inputs", "", "| report_dir | error |", "| --- | --- |"])
        for item in report["failures"]:
            lines.append(f"| {item['report_dir']} | {item['error']} |")
    (target_root / "REPORT_CROSS_MODEL_PAIRWISE_SUMMARY.md").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )


def _paired_rows(rows: list[dict[str, Any]]) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    by_question: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for row in rows:
        question_id = str(row.get("question_id"))
        mode = str(row.get("mode"))
        by_question[question_id][mode] = row
    pairs = []
    for question_modes in by_question.values():
        rag = question_modes.get("rag")
        compiled = question_modes.get("compiled")
        if rag and compiled:
            pairs.append((rag, compiled))
    return pairs


def external_corpus_failure_audit(report_dirs: list[Path | str]) -> dict[str, Any]:
    corpora: list[dict[str, Any]] = []
    all_loss_rows: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    for report_dir in report_dirs:
        directory = resolve_project_path(report_dir)
        path = directory / "cross_model_pairwise.json"
        if not path.exists():
            failures.append(
                {
                    "report_dir": str(directory),
                    "error": "missing_cross_model_pairwise_json",
                }
            )
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        pairs = _paired_rows(payload.get("rows", []))
        compiled_rows = [compiled for _rag, compiled in pairs]
        loss_rows = []
        win_rows = []
        tie_rows = []
        for rag, compiled in pairs:
            delta = round(
                float(compiled.get("quality_score", 0.0))
                - float(rag.get("quality_score", 0.0)),
                6,
            )
            if delta < 0:
                loss_rows.append((rag, compiled, delta))
            elif delta > 0:
                win_rows.append((rag, compiled, delta))
            else:
                tie_rows.append((rag, compiled, delta))
        counts = sum_failure_counts(compiled_rows)
        loss_counts = sum_failure_counts([compiled for _rag, compiled, _delta in loss_rows])
        by_type: dict[str, dict[str, Any]] = {}
        for _rag, compiled, delta in loss_rows:
            development_type = str(compiled.get("development_type", "unknown"))
            scoped = by_type.setdefault(
                development_type,
                {
                    "loss_count": 0,
                    "quality_delta_sum": 0.0,
                    "failure_counts": {reason: 0 for reason in FAILURE_REASONS},
                },
            )
            scoped["loss_count"] += 1
            scoped["quality_delta_sum"] += delta
            row_counts = row_failure_counts(compiled)
            for reason in FAILURE_REASONS:
                scoped["failure_counts"][reason] += row_counts[reason]
        loss_details = []
        for rag, compiled, delta in sorted(
            loss_rows,
            key=lambda item: item[2],
        ):
            row_counts = row_failure_counts(compiled)
            dominant = [
                reason
                for reason, count in sorted(
                    row_counts.items(),
                    key=lambda item: item[1],
                    reverse=True,
                )
                if count
            ][:3]
            detail = {
                "report": directory.name,
                "question_id": compiled.get("question_id"),
                "development_type": compiled.get("development_type"),
                "difficulty": compiled.get("difficulty"),
                "rag_quality": rag.get("quality_score"),
                "compiled_quality": compiled.get("quality_score"),
                "quality_delta": delta,
                "compiled_expected_support": compiled.get("expected_claim_support_rate"),
                "compiled_claim_support": compiled.get("claim_support_rate"),
                "compiled_unsupported": compiled.get("unsupported_claim_rate"),
                "dominant_failure_reasons": dominant,
                "failure_counts": row_counts,
                "query": compiled.get("query"),
            }
            loss_details.append(detail)
            all_loss_rows.append(detail)
        corpora.append(
            {
                "report": directory.name,
                "report_dir": str(directory),
                "question_count": len(pairs),
                "compiled_wins": len(win_rows),
                "rag_wins": len(loss_rows),
                "ties": len(tie_rows),
                "failure_counts": counts,
                "loss_failure_counts": loss_counts,
                "losses_by_development_type": {
                    key: {
                        **value,
                        "mean_quality_delta": round(
                            value["quality_delta_sum"] / max(1, value["loss_count"]),
                            6,
                        ),
                    }
                    for key, value in sorted(by_type.items())
                },
                "loss_details": loss_details,
            }
        )
    return {
        "status": "pass" if corpora else "fail",
        "generated_at": utc_now(),
        "checked_count": len(corpora),
        "failed_count": len(failures),
        "failures": failures,
        "corpora": corpora,
        "top_loss_rows": sorted(all_loss_rows, key=lambda item: item["quality_delta"])[:20],
    }


def write_external_corpus_failure_audit(
    report: dict[str, Any],
    root: Path | None = None,
) -> None:
    target_root = root or reports_root()
    write_report("external_corpus_failure_audit.json", report, target_root)
    lines = [
        "# External Corpus Failure Audit",
        "",
        (
            "Auditoria de por que `compiled` pierde frente a RAG en corpus externos. "
            "Las razones son post-hoc y no entran al runtime comparable."
        ),
        "",
        "## Failure Reason Legend",
        "",
        "| reason | traduccion |",
        "| --- | --- |",
        "| not_retrieved | no recuperado |",
        "| retrieved_not_extracted | recuperado pero no extraido |",
        "| extracted_not_selected | extraido pero no seleccionado |",
        "| selected_not_answered | seleccionado pero no respondido |",
        "| answered_not_cited | respondido pero no citado |",
        "| unsupported_answered | respondido sin soporte |",
        "",
        "## By Corpus",
        "",
        "| corpus | questions | compiled wins | RAG wins | ties | "
        + " | ".join(FAILURE_REASONS)
        + " |",
        "| --- | ---: | ---: | ---: | ---: | "
        + " | ".join(["---:"] * len(FAILURE_REASONS))
        + " |",
    ]
    for corpus in report["corpora"]:
        counts = corpus["failure_counts"]
        lines.append(
            f"| {corpus['report']} | {corpus['question_count']} | "
            f"{corpus['compiled_wins']} | {corpus['rag_wins']} | {corpus['ties']} | "
            + " | ".join(str(counts[reason]) for reason in FAILURE_REASONS)
            + " |"
        )
    lines.extend(["", "## Losses By Development Type", ""])
    lines.append(
        "| corpus | development_type | losses | mean delta | "
        + " | ".join(FAILURE_REASONS)
        + " |"
    )
    lines.append(
        "| --- | --- | ---: | ---: | "
        + " | ".join(["---:"] * len(FAILURE_REASONS))
        + " |"
    )
    for corpus in report["corpora"]:
        for development_type, value in corpus["losses_by_development_type"].items():
            counts = value["failure_counts"]
            lines.append(
                f"| {corpus['report']} | {development_type} | {value['loss_count']} | "
                f"{value['mean_quality_delta']} | "
                + " | ".join(str(counts[reason]) for reason in FAILURE_REASONS)
                + " |"
            )
    lines.extend(["", "## Worst Loss Rows", ""])
    lines.extend(
        [
            (
                "| corpus | question | type | delta | compiled expected | "
                "compiled unsupported | dominant reasons | query |"
            ),
            "| --- | --- | --- | ---: | ---: | ---: | --- | --- |",
        ]
    )
    for row in report["top_loss_rows"]:
        query = str(row.get("query", "")).replace("|", "\\|")
        reasons = ", ".join(row.get("dominant_failure_reasons", [])) or "none"
        lines.append(
            f"| {row['report']} | {row['question_id']} | {row['development_type']} | "
            f"{row['quality_delta']} | {row['compiled_expected_support']} | "
            f"{row['compiled_unsupported']} | {reasons} | {query} |"
        )
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            (
                "- Si dominan `extracted_not_selected`, el problema esta en selector/packer: "
                "la evidencia existe y se extrajo, pero no entra al plan."
            ),
            (
                "- Si dominan `not_retrieved`, el problema esta antes de compiled: retrieval "
                "no entrega suficiente evidencia."
            ),
            (
                "- Si dominan `unsupported_answered`, el problema esta en proyeccion/prompt "
                "o en obediencia del modelo."
            ),
        ]
    )
    (target_root / "REPORT_EXTERNAL_CORPUS_FAILURE_AUDIT.md").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )


def spanish_version_lexicon_audit() -> dict[str, Any]:
    rows = []
    failures = []
    for marker in SPANISH_VERSION_MARKERS:
        text = f"La regla {marker} debe revisarse contra la politica actual."
        claim_type = claim_type_for("es", text, is_requirement=False)
        passed = claim_type == "version_policy"
        rows.append(
            {
                "marker": marker,
                "text": text,
                "claim_type": claim_type,
                "expected_claim_type": "version_policy",
                "passed": passed,
            }
        )
        if not passed:
            failures.append(
                {
                    "marker": marker,
                    "error": "Spanish version marker is not classified as version_policy",
                    "actual": claim_type,
                }
            )
    return {
        "status": "pass" if not failures else "fail",
        "generated_at": utc_now(),
        "checked_count": len(rows),
        "failed_count": len(failures),
        "failures": failures,
        "markers": rows,
    }


def write_spanish_version_lexicon_audit(
    report: dict[str, Any],
    root: Path | None = None,
) -> None:
    target_root = root or reports_root()
    write_report("spanish_version_lexicon_audit.json", report, target_root)
    lines = [
        "# Spanish Version Lexicon Audit",
        "",
        (
            "Prerequisito para robustez en espanol: los marcadores de version, "
            "vigencia, legado y contradiccion deben entrar como `version_policy`."
        ),
        "",
        f"- status: `{report['status']}`",
        f"- checked_count: `{report['checked_count']}`",
        f"- failed_count: `{report['failed_count']}`",
        "",
        "| marker | claim_type | expected | passed |",
        "| --- | --- | --- | --- |",
    ]
    for item in report["markers"]:
        lines.append(
            f"| {item['marker']} | {item['claim_type']} | "
            f"{item['expected_claim_type']} | {item['passed']} |"
        )
    if report["failures"]:
        lines.extend(
            [
                "",
                "## Failures",
                "",
                "```json",
                json.dumps(report["failures"], indent=2),
                "```",
            ]
        )
    (target_root / "REPORT_SPANISH_VERSION_LEXICON_AUDIT.md").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )


def build_human_eval_pack(
    *,
    source_report: Path | str,
    sample_size: int = 30,
    root: Path | None = None,
) -> dict[str, Any]:
    target_root = root or reports_root()
    rows = rows_from_report(source_report)
    by_question: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for row in rows:
        if row.get("mode") in {"rag", "compiled"}:
            by_question[str(row["question_id"])][str(row["mode"])] = row
    rng = random.Random(23)
    eligible_by_type: dict[str, list[str]] = defaultdict(list)
    for question_id, pair in by_question.items():
        if "rag" not in pair or "compiled" not in pair:
            continue
        development_type = str(
            pair["compiled"].get("development_type")
            or pair["rag"].get("development_type")
            or "unknown"
        )
        eligible_by_type[development_type].append(question_id)
    for question_ids in eligible_by_type.values():
        rng.shuffle(question_ids)
    type_names = sorted(eligible_by_type)
    target_per_type = (
        max(1, sample_size // max(1, len(type_names))) if type_names else sample_size
    )
    selected_question_ids: list[str] = []
    for development_type in type_names:
        selected_question_ids.extend(eligible_by_type[development_type][:target_per_type])
    remaining = [
        question_id
        for development_type in type_names
        for question_id in eligible_by_type[development_type][target_per_type:]
    ]
    rng.shuffle(remaining)
    selected_question_ids.extend(remaining[: max(0, sample_size - len(selected_question_ids))])
    selected_question_ids = selected_question_ids[:sample_size]

    examples = []
    for question_id in selected_question_ids:
        pair = by_question[question_id]
        if "rag" not in pair or "compiled" not in pair:
            continue
        order = ["rag", "compiled"]
        rng.shuffle(order)
        labels = {"A": order[0], "B": order[1]}
        first = pair[order[0]]
        second = pair[order[1]]
        evidence = first.get("evidence_items", [])[:5]
        examples.append(
            {
                "question_id": question_id,
                "query": first.get("query"),
                "development_type": first.get("development_type"),
                "evidence": [
                    {
                        "evidence_id": item.get("evidence_id"),
                        "source_uri": item.get("source_uri"),
                        "text": item.get("text"),
                    }
                    for item in evidence
                ],
                "answer_a": (
                    first.get("answer")
                    if labels["A"] == order[0]
                    else second.get("answer")
                ),
                "answer_b": (
                    second.get("answer")
                    if labels["B"] == order[1]
                    else first.get("answer")
                ),
                "hidden_labels": labels,
            }
        )
    public_examples = [
        {key: value for key, value in item.items() if key != "hidden_labels"}
        for item in examples
    ]
    answer_key = [
        {
            "question_id": item["question_id"],
            "answer_a_mode": item["hidden_labels"]["A"],
            "answer_b_mode": item["hidden_labels"]["B"],
        }
        for item in examples
    ]
    payload = {
        "status": "pass",
        "generated_at": utc_now(),
        "source_report": str(resolve_project_path(source_report)),
        "checked_count": len(public_examples),
        "failed_count": 0,
        "failures": [],
        "sampling_strategy": {
            "method": "stratified_by_development_type",
            "target_per_type": target_per_type,
            "requested_sample_size": sample_size,
            "no_quality_based_selection": True,
            "development_type_counts": dict(
                sorted(
                    Counter(
                        str(item.get("development_type", "unknown"))
                        for item in public_examples
                    ).items()
                )
            ),
        },
        "rubric": [
            "completitud",
            "soporte en evidencia",
            "utilidad practica",
            "claridad",
            "fidelidad de citas",
            "exceso de estructura",
            "errores o afirmaciones sin respaldo",
        ],
        "examples": public_examples,
    }
    write_report("human_eval_pack.json", payload, target_root)
    lines = [
        "# Human Blind Eval",
        "",
        (
            "Paquete para evaluacion humana ciega. No mostrar "
            "`human_eval_answer_key.json` a evaluadores."
        ),
        "",
        "## Sampling",
        "",
        "- method: `stratified_by_development_type`",
        f"- requested_sample_size: `{sample_size}`",
        f"- target_per_type: `{target_per_type}`",
        "- no_quality_based_selection: `True`",
        "",
        "## Rubric",
        "",
    ]
    for item in payload["rubric"]:
        lines.append(f"- {item}")
    lines.extend(["", "## Examples", ""])
    for item in public_examples:
        lines.extend(
            [
                f"### {item['question_id']} - {item.get('development_type')}",
                "",
                f"Query: {item['query']}",
                "",
                "Answer A:",
                "",
                str(item["answer_a"]),
                "",
                "Answer B:",
                "",
                str(item["answer_b"]),
                "",
            ]
        )
    (target_root / "REPORT_HUMAN_BLIND_EVAL.md").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )
    private_root = target_root / "private"
    private_root.mkdir(parents=True, exist_ok=True)
    write_report(
        "human_eval_answer_key.json",
        {"answer_key": answer_key, "generated_at": payload["generated_at"]},
        private_root,
    )
    return payload


def build_expected_claims_review_pack(
    *,
    dataset: Path | str,
    corpus_dir: Path | str = PROJECT_ROOT / "examples" / "eval_corpus_v2",
    sample_size: int = 15,
    root: Path | None = None,
) -> dict[str, Any]:
    target_root = root or reports_root()
    rows = json.loads(resolve_project_path(dataset).read_text(encoding="utf-8"))
    corpus_root = resolve_project_path(corpus_dir)
    by_type: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_type[str(row.get("development_type", "unknown"))].append(row)
    rng = random.Random(41)
    for typed_rows in by_type.values():
        rng.shuffle(typed_rows)
    type_names = sorted(by_type)
    target_per_type = max(1, sample_size // max(1, len(type_names))) if type_names else sample_size
    selected: list[dict[str, Any]] = []
    for development_type in type_names:
        selected.extend(by_type[development_type][:target_per_type])
    remaining = [
        row
        for development_type in type_names
        for row in by_type[development_type][target_per_type:]
    ]
    rng.shuffle(remaining)
    selected.extend(remaining[: max(0, sample_size - len(selected))])
    selected = selected[:sample_size]

    review_items = []
    for row in selected:
        source_excerpts = []
        for source in row.get("relevant_sources", []):
            source_name = Path(str(source)).name
            candidates = [corpus_root / str(source), corpus_root / source_name]
            source_path = next((item for item in candidates if item.is_file()), None)
            source_excerpts.append(
                {
                    "source": str(source),
                    "status": "available" if source_path else "missing",
                    "text": source_path.read_text(encoding="utf-8") if source_path else "",
                }
            )
        review_items.append(
            {
                "question_id": row.get("id"),
                "development_type": row.get("development_type"),
                "difficulty": row.get("difficulty"),
                "query": row.get("query"),
                "relevant_sources": row.get("relevant_sources", []),
                "source_excerpts": source_excerpts,
                "expected_claims": row.get("expected_claims", []),
                "review_fields": {
                    "claim_is_supported_by_sources": "pending_second_reviewer",
                    "claim_granularity": "pending_second_reviewer",
                    "missing_expected_claims": [],
                    "over_specific_or_leaky_claims": [],
                    "notes": "",
                },
            }
        )
    payload = {
        "status": "pending_human_review",
        "generated_at": utc_now(),
        "dataset": str(resolve_project_path(dataset)),
        "corpus_dir": str(corpus_root),
        "checked_count": len(review_items),
        "failed_count": 0,
        "failures": [],
        "sampling_strategy": {
            "method": "stratified_by_development_type",
            "requested_sample_size": sample_size,
            "target_per_type": target_per_type,
            "no_runtime_prompt_material": True,
            "no_quality_based_selection": True,
            "development_type_counts": dict(
                sorted(
                    Counter(str(item["development_type"]) for item in review_items).items()
                )
            ),
        },
        "review_protocol": [
            "Verify each expected claim is supported by the listed corpus sources.",
            "Flag claims that are too granular, too broad, duplicated, or semantically redundant.",
            "Flag any claim that encodes an answer format rather than factual ground truth.",
            "Do not use model answers or benchmark scores during this review.",
        ],
        "items": review_items,
    }
    write_report("expected_claims_second_review_pack.json", payload, target_root)
    lines = [
        "# Expected Claims Second Review Pack",
        "",
        "Estado: `pending_human_review`.",
        "",
        (
            "Este paquete es para una segunda revision humana de `expected_claims` "
            "(claims esperados). No contiene respuestas de modelos ni resultados de benchmark."
        ),
        "",
        "## Sampling",
        "",
        "- method: `stratified_by_development_type`",
        f"- requested_sample_size: `{sample_size}`",
        f"- target_per_type: `{target_per_type}`",
        "- no_runtime_prompt_material: `True`",
        "- no_quality_based_selection: `True`",
        "",
        "## Protocol",
        "",
    ]
    lines.extend(f"- {item}" for item in payload["review_protocol"])
    lines.extend(["", "## Items", ""])
    for item in review_items:
        lines.extend(
            [
                f"### {item['question_id']} - {item['development_type']}",
                "",
                f"Difficulty: `{item['difficulty']}`",
                "",
                f"Query: {item['query']}",
                "",
                "Expected claims:",
                "",
            ]
        )
        for claim in item["expected_claims"]:
            lines.append(f"- [ ] {claim}")
        lines.extend(
            [
                "",
                "Reviewer notes:",
                "",
                "- supported_by_sources:",
                "- granularity:",
                "- missing_expected_claims:",
                "- over_specific_or_leaky_claims:",
                "",
            ]
        )
    (target_root / "REPORT_EXPECTED_CLAIMS_SECOND_REVIEW.md").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )
    return payload


def write_spanish_development_robustness_report(
    result: dict[str, Any],
    root: Path | None = None,
) -> None:
    target_root = root or reports_root()
    compiled = result["metrics"]["compiled"]
    rag = result["metrics"]["rag"]
    paired: dict[str, dict[str, Any]] = defaultdict(dict)
    for row in result.get("rows", []):
        mode = str(row.get("mode", ""))
        if mode in {"rag", "compiled"}:
            paired[str(row.get("question_id"))][mode] = row
    wins = {"compiled": 0, "rag": 0, "tie": 0}
    rag_win_rows = []
    for question_id, pair in sorted(paired.items()):
        if "rag" not in pair or "compiled" not in pair:
            continue
        rag_quality = float(pair["rag"].get("quality_score", 0.0) or 0.0)
        compiled_quality = float(pair["compiled"].get("quality_score", 0.0) or 0.0)
        delta = round(compiled_quality - rag_quality, 6)
        if delta > 0:
            wins["compiled"] += 1
        elif delta < 0:
            wins["rag"] += 1
            rag_win_rows.append(
                {
                    "question_id": question_id,
                    "development_type": pair["compiled"].get("development_type")
                    or pair["rag"].get("development_type"),
                    "rag_quality": rag_quality,
                    "compiled_quality": compiled_quality,
                    "delta": delta,
                }
            )
        else:
            wins["tie"] += 1
    payload = {
        "status": "pass",
        "generated_at": utc_now(),
        "checked_count": result["checked_count"],
        "failed_count": 0,
        "failures": [],
        "modes": result.get("modes", []),
        "rag_quality": rag["quality_score"],
        "compiled_quality": compiled["quality_score"],
        "quality_delta": round(compiled["quality_score"] - rag["quality_score"], 6),
        "compiled_unsupported": compiled["unsupported_claim_rate"],
        "compiled_claim_support": compiled["claim_support_rate"],
        "wins": wins,
        "rag_win_rows": rag_win_rows,
    }
    write_report("spanish_development_robustness.json", payload, target_root)
    lines = [
        "# Spanish Development Robustness",
        "",
        "| mode | quality | expected support | claim support | unsupported | q/1k |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for mode in ["rag", "compiled"]:
        metrics = result["metrics"][mode]
        lines.append(
            f"| {mode} | {metrics['quality_score']} | {metrics['expected_claim_support_rate']} | "
            f"{metrics['claim_support_rate']} | {metrics['unsupported_claim_rate']} | "
            f"{metrics['quality_per_1k_input_tokens']} |"
        )
    lines.extend(
        [
            "",
            "## Pairwise Outcome",
            "",
            "| compiled wins | RAG wins | ties | quality delta |",
            "| ---: | ---: | ---: | ---: |",
            (
                f"| {wins['compiled']} | {wins['rag']} | {wins['tie']} | "
                f"{payload['quality_delta']} |"
            ),
            "",
            "## RAG Win Rows",
            "",
            "| question | development_type | RAG quality | compiled quality | delta |",
            "| --- | --- | ---: | ---: | ---: |",
            *[
                (
                    f"| {item['question_id']} | {item['development_type']} | "
                    f"{item['rag_quality']} | {item['compiled_quality']} | {item['delta']} |"
                )
                for item in rag_win_rows
            ],
            "",
            "## Interpretation",
            "",
            (
                "- This report checks whether compiled support/citation behavior "
            "survives Spanish development questions."
        ),
        (
            "- The default Spanish robustness route compares only `rag` and "
            "`compiled`, because graph-compiled is paused and raw is not part "
            "of the current claim."
        ),
        (
            "- If Spanish falls behind English, classify the loss as retrieval, "
            "extraction, planner, or prompt localization."
        ),
        ]
    )
    (target_root / "REPORT_SPANISH_DEVELOPMENT_ROBUSTNESS.md").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )
