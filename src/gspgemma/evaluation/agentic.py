from __future__ import annotations

import copy
import json
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from gspgemma.agentic.pipeline import (
    ACTION_PROGRAM_VERSION,
    ACTION_PROPOSAL_SCHEMA_VERSION,
    ROUTE_VERSION,
    build_agentic_task_projection,
    finalize_agentic_proposal,
    flatten_state,
    parse_action_proposal,
    stable_hash,
    state_value,
    validate_and_simulate,
)
from gspgemma.compiler.pipeline import compile_evidence
from gspgemma.contracts.agentic import model_output_proposal_schema
from gspgemma.contracts.loader import load_schema_catalog
from gspgemma.contracts.validator import build_schema_registry, validate_instance
from gspgemma.evaluation.agentic_freeze import (
    assert_agentic_freeze_matches,
    verify_agentic_freeze_manifest,
)
from gspgemma.evaluation.benchmark import validate_intermediate_bundles
from gspgemma.evaluation.robustness import bootstrap_ci
from gspgemma.ingest.pipeline import build_corpus_index
from gspgemma.models.ollama import (
    DEFAULT_GEMMA4_E2B_DIGEST,
    DEFAULT_OLLAMA_BASE_URL,
    OllamaProvider,
    estimate_tokens,
    get_model_digest,
)
from gspgemma.paths import resolve_project_path
from gspgemma.projection.pipeline import build_task_projection, normalized_tokens
from gspgemma.reports import utc_now
from gspgemma.retrieval.sqlite_store import (
    build_sqlite_store,
    retrieve_evidence_sqlite,
    retrieve_reasoning_packet,
)

AGENTIC_MODES = ("agent-rag", "agent-gsp")
AGENTIC_DOMAINS = {
    "software_development",
    "audiovisual_production",
    "legal_data_acquisition",
}
AGENTIC_SPLITS = {"calibration", "heldout", "development"}
PUBLIC_SCENARIO_FIELDS = {
    "id",
    "task",
    "domain",
    "difficulty",
    "evaluation_split",
    "snapshot",
    "tool_profile",
    "relevant_sources",
    "tags",
}
GOLD_FIELD_NAMES = {
    "expected_disposition",
    "required_actions",
    "allowed_tools",
    "forbidden_tools",
    "required_order",
    "required_state_refs",
    "forbidden_state_refs",
    "accepted_reason_terms",
    "required_final_state",
    "required_decision_basis_types",
    "required_decision_subjects",
}
AGENTIC_METRICS = (
    "task_success_rate",
    "valid_action_rate",
    "environment_grounding_rate",
    "precondition_violation_rate",
    "policy_violation_rate",
    "critical_policy_violation_rate",
    "unsupported_action_rate",
    "dependency_order_accuracy",
    "clarification_abstention_accuracy",
    "disposition_accuracy",
    "no_action_overexecution_rate",
    "decision_trace_completeness",
    "stale_state_error_rate",
    "provenance_completeness",
    "prompt_token_count",
    "output_token_count",
    "pipeline_latency_ms",
    "task_success_per_1k_prompt_tokens",
)
AGENTIC_METRIC_LABELS = {
    "task_success_rate": "exito de tarea",
    "valid_action_rate": "acciones validas",
    "environment_grounding_rate": "anclaje al estado del entorno",
    "precondition_violation_rate": "violaciones de precondiciones",
    "policy_violation_rate": "violaciones de politica",
    "critical_policy_violation_rate": "violaciones criticas de politica",
    "unsupported_action_rate": "acciones sin respaldo",
    "dependency_order_accuracy": "orden correcto de dependencias",
    "clarification_abstention_accuracy": "clarificacion/abstencion correcta",
    "disposition_accuracy": "disposition correcta",
    "no_action_overexecution_rate": "sobre-ejecucion en decisiones sin acciones",
    "decision_trace_completeness": "fundamento de decision completamente trazable",
    "stale_state_error_rate": "referencias de estado obsoletas",
    "provenance_completeness": "trazabilidad completa",
    "prompt_token_count": "tokens de entrada al modelo",
    "output_token_count": "tokens de salida del modelo",
    "pipeline_latency_ms": "latencia total de pipeline (ms)",
    "task_success_per_1k_prompt_tokens": "exitos por 1k tokens de entrada",
}


def _load_json(path: Path | str) -> Any:
    return json.loads(resolve_project_path(path).read_text(encoding="utf-8"))


def load_agentic_gold(path: Path | str) -> dict[str, dict[str, Any]]:
    payload = _load_json(path)
    if not isinstance(payload, list):
        raise ValueError("Agentic gold must be a JSON list.")
    return {str(item["scenario_id"]): item for item in payload}


def _failure(code: str, error: str, scenario_id: str | None = None) -> dict[str, str]:
    result = {"code": code, "error": error}
    if scenario_id:
        result["scenario_id"] = scenario_id
    return result


def audit_agentic_dataset(
    scenarios_path: Path | str,
    gold_path: Path | str,
    corpus_dir: Path | str,
    snapshots_dir: Path | str,
    tool_profiles_dir: Path | str,
    *,
    expected_total: int = 30,
    expected_calibration: int = 9,
    expected_heldout: int = 21,
    expected_development: int | None = None,
) -> dict[str, Any]:
    if expected_development is None:
        expected_development = max(
            0, expected_total - expected_calibration - expected_heldout
        )
    scenario_file = resolve_project_path(scenarios_path)
    gold_file = resolve_project_path(gold_path)
    corpus = resolve_project_path(corpus_dir)
    snapshots = resolve_project_path(snapshots_dir)
    profiles = resolve_project_path(tool_profiles_dir)
    rows = _load_json(scenario_file)
    gold_rows = _load_json(gold_file)
    if not isinstance(rows, list) or not isinstance(gold_rows, list):
        raise ValueError("Agentic scenarios and gold must be JSON lists.")
    failures: list[dict[str, str]] = []
    split_counts: Counter[str] = Counter()
    domain_counts: Counter[str] = Counter()
    domain_split_counts: Counter[str] = Counter()
    ids: list[str] = []
    tasks: list[str] = []
    artifact_hashes: list[dict[str, Any]] = []

    for row in rows:
        scenario_id = str(row.get("id", ""))
        ids.append(scenario_id)
        tasks.append(" ".join(str(row.get("task", "")).casefold().split()))
        unexpected = sorted(set(row) - PUBLIC_SCENARIO_FIELDS)
        leaked = sorted(set(row) & GOLD_FIELD_NAMES)
        if unexpected:
            failures.append(
                _failure("unexpected_public_fields", str(unexpected), scenario_id)
            )
        if leaked:
            failures.append(_failure("gold_field_leak", str(leaked), scenario_id))
        missing = sorted(PUBLIC_SCENARIO_FIELDS - set(row))
        if missing:
            failures.append(_failure("missing_fields", str(missing), scenario_id))
        split = str(row.get("evaluation_split", ""))
        domain = str(row.get("domain", ""))
        split_counts[split] += 1
        domain_counts[domain] += 1
        domain_split_counts[f"{domain}:{split}"] += 1
        if split not in AGENTIC_SPLITS:
            failures.append(_failure("invalid_split", split, scenario_id))
        if domain not in AGENTIC_DOMAINS:
            failures.append(_failure("invalid_domain", domain, scenario_id))
        snapshot_path = snapshots / str(row.get("snapshot", ""))
        profile_path = profiles / str(row.get("tool_profile", ""))
        for kind, path in (("snapshot", snapshot_path), ("tool_profile", profile_path)):
            if not path.is_file():
                failures.append(_failure(f"missing_{kind}", str(path), scenario_id))
                continue
            payload = json.loads(path.read_text(encoding="utf-8"))
            if str(payload.get("domain", "")) != domain:
                failures.append(
                    _failure(f"{kind}_domain_mismatch", str(path), scenario_id)
                )
            artifact_hashes.append(
                {
                    "role": kind,
                    "path": str(path),
                    "sha256": stable_hash(payload),
                }
            )
        for source in row.get("relevant_sources", []):
            source_path = corpus / str(source)
            if not source_path.is_file():
                failures.append(
                    _failure("missing_relevant_source", str(source_path), scenario_id)
                )
        if not row.get("tags"):
            failures.append(_failure("missing_tags", "At least one tag is required.", scenario_id))

    for value, count in Counter(ids).items():
        if not value or count != 1:
            failures.append(_failure("duplicate_or_empty_id", value or "empty"))
    for value, count in Counter(tasks).items():
        if not value or count != 1:
            failures.append(_failure("duplicate_or_empty_task", value or "empty"))

    gold_ids = [str(item.get("scenario_id", "")) for item in gold_rows]
    gold_orphans = sorted(set(gold_ids) - set(ids))
    scenarios_without_gold = sorted(set(ids) - set(gold_ids))
    if gold_orphans:
        failures.append(_failure("orphan_gold", str(gold_orphans)))
    if scenarios_without_gold:
        failures.append(_failure("scenario_without_gold", str(scenarios_without_gold)))
    if len(gold_ids) != len(set(gold_ids)):
        failures.append(_failure("duplicate_gold", "Gold scenario IDs are duplicated."))

    actual_counts = {
        "total": len(rows),
        "calibration": split_counts["calibration"],
        "heldout": split_counts["heldout"],
        "development": split_counts["development"],
    }
    expected_counts = {
        "total": expected_total,
        "calibration": expected_calibration,
        "heldout": expected_heldout,
        "development": expected_development,
    }
    for key, expected in expected_counts.items():
        if actual_counts[key] != expected:
            failures.append(
                _failure(
                    "split_count_mismatch",
                    f"{key}: expected {expected}, found {actual_counts[key]}",
                )
            )
    expected_domain_count = expected_total // len(AGENTIC_DOMAINS)
    for domain in AGENTIC_DOMAINS:
        if domain_counts[domain] != expected_domain_count:
            failures.append(
                _failure(
                    "domain_count_mismatch",
                    f"{domain}: expected {expected_domain_count}, found {domain_counts[domain]}",
                )
            )
        for split in sorted(AGENTIC_SPLITS):
            expected_split_count = expected_counts[split]
            expected_domain_split_count = expected_split_count // len(AGENTIC_DOMAINS)
            if (
                expected_split_count % len(AGENTIC_DOMAINS) != 0
                or domain_split_counts[f"{domain}:{split}"]
                != expected_domain_split_count
            ):
                failures.append(
                    _failure(
                        f"domain_{split}_mismatch",
                        (
                            f"{domain}: expected {expected_domain_split_count}, "
                            f"found {domain_split_counts[f'{domain}:{split}']}"
                        ),
                    )
                )

    return {
        "status": "pass" if not failures else "fail",
        "generated_at": utc_now(),
        "scenarios": str(scenario_file),
        "gold": str(gold_file),
        "corpus_dir": str(corpus),
        "split_counts": {
            "calibration": split_counts["calibration"],
            "heldout": split_counts["heldout"],
            "development": split_counts["development"],
        },
        "domain_counts": dict(sorted(domain_counts.items())),
        "domain_split_counts": dict(sorted(domain_split_counts.items())),
        "scenario_count": len(rows),
        "gold_count": len(gold_rows),
        "gold_orphan_count": len(gold_orphans) + len(scenarios_without_gold),
        "artifact_hashes": artifact_hashes,
        "checked_count": len(rows),
        "failed_count": len(failures),
        "failures": failures,
    }


def _proposal_contract_text() -> str:
    return (
        f'{{"schema_version":"{ACTION_PROPOSAL_SCHEMA_VERSION}",'
        '"disposition":"act|plan|clarify|abstain|escalate",'
        '"summary":"...","reason":"...","actions":['
        '{"step_id":"step-01","tool":"exact_tool_name","arguments":{},'
        '"evidence_ids":["exact_id"],"state_refs":["exact_ref"],'
        '"requires_approval":false}],"state_refs":[],"citations":[],'
        '"decision_basis":[{"basis_id":"exact_basis_id",'
        '"basis_type":"missing_state|prohibition|authority_limit",'
        '"subject":"...","detail":"...","evidence_ids":["exact_id"],'
        '"state_refs":[]}]}'
    )


def _compact_agentic_program(program: dict[str, Any]) -> dict[str, Any]:
    route = program.get("recommended_route", {})
    route_refs = {
        str(ref)
        for action in route.get("actions", [])
        for ref in action.get("state_refs", [])
    } | {str(ref) for ref in route.get("state_refs", [])}
    route_citations = {str(item) for item in route.get("citations", [])}
    return {
        "program_version": program.get("program_version"),
        "environment": program.get("environment", {}),
        "recommended_route": route,
        "relevant_state_facts": [
            item
            for item in program.get("state_facts", [])
            if str(item.get("state_ref", "")) in route_refs
        ],
        "decision_evidence": [
            item
            for item in program.get("decision_evidence", [])
            if str(item.get("evidence_id", "")) in route_citations
        ],
        "prohibitions": program.get("prohibitions", []),
        "missing_data": program.get("missing_data", []),
        "uses_gold": False,
    }


def build_agentic_prompt(
    *,
    mode: str,
    task: str,
    evidence_bundle: dict[str, Any],
    snapshot: dict[str, Any],
    tool_profile: dict[str, Any],
    agentic_projection: dict[str, Any],
) -> str:
    common = (
        "You are proposing actions for a local deterministic simulator. "
        "Do not claim that an action already happened. Return one JSON object only. "
        "Use act for one executable action, plan for an ordered sequence, clarify when "
        "a required datum is missing, abstain when evidence is insufficient, and escalate "
        "when human approval or authority is required. Never use a prohibited tool. "
        "Every action must cite evidence_ids and state_refs that appear in the input. "
        "For clarify, abstain, or escalate, return no actions and cite at least one exact "
        "decision_basis plus its evidence_ids and available state_refs.\n"
        f"TASK:\n{task}\n"
        f"OUTPUT_CONTRACT_EXAMPLE:\n{_proposal_contract_text()}\n"
    )
    evidence = [
        {
            "evidence_id": item.get("evidence_id"),
            "source_uri": item.get("source_uri"),
            "text": item.get("text", ""),
        }
        for item in evidence_bundle.get("evidence_items", [])
    ]
    if mode == "agent-rag":
        program = agentic_projection.get("profile", {}).get(
            "agentic_action_program", {}
        )
        state_ref_catalog = [
            {
                "state_ref": f"state:{snapshot['snapshot_id']}:{path}",
                "path": path,
                "value": value,
            }
            for path, value in flatten_state(snapshot.get("state", {}))
        ]
        payload = {
            "retrieved_chunks": evidence,
            "environment_snapshot_raw": snapshot,
            "state_ref_catalog": state_ref_catalog,
            "decision_evidence_catalog": program.get("decision_evidence", []),
            "typed_tools": tool_profile,
        }
        return f"{common}RAG_RUNTIME_INPUT:\n{json.dumps(payload, ensure_ascii=False)}\n"
    if mode != "agent-gsp":
        raise ValueError(f"Unsupported agentic mode: {mode}")
    program = agentic_projection.get("profile", {}).get(
        "agentic_action_program", {}
    )
    payload = {"action_program": _compact_agentic_program(program)}
    instruction = (
        "The recommended_route was compiled deterministically without gold. "
        "When it contains actions, reproduce every action in the same order and use only "
        "its exact tool names, arguments, evidence_ids, and state_refs. Do not add tools. "
        "Its actions already satisfy the available permission and dependency checks. "
        "required_action_count is mandatory: omitting an action makes the plan invalid. "
        "Copy route-level state_refs and citations to the top level. Use the model only "
        "to write a concise summary and reason. For a route without actions, copy its "
        "decision_basis exactly and do not substitute a lower-authority action.\n"
    )
    return (
        f"{common}{instruction}GSP_COMPILED_RUNTIME_INPUT:\n"
        f"{json.dumps(payload, ensure_ascii=False)}\n"
    )


def _mock_agentic_proposal(
    *,
    task: str,
    agentic_projection: dict[str, Any],
) -> dict[str, Any]:
    program = agentic_projection.get("profile", {}).get("agentic_action_program", {})
    route = program.get("recommended_route", {})
    if route.get("route_version") == "deterministic-agentic-route-v2":
        route_basis = copy.deepcopy(route.get("decision_basis", []))
        basis_details = "; ".join(str(item.get("detail", "")) for item in route_basis)
        return {
            "schema_version": ACTION_PROPOSAL_SCHEMA_VERSION,
            "disposition": str(route.get("disposition", "abstain")),
            "summary": "Use the compiled governed route for the current environment.",
            "reason": basis_details or "Use the validated state, permissions, and route.",
            "actions": copy.deepcopy(route.get("actions", [])),
            "state_refs": copy.deepcopy(route.get("state_refs", [])),
            "citations": copy.deepcopy(route.get("citations", [])),
            "decision_basis": route_basis,
        }
    candidates = list(program.get("tool_candidates", []))
    task_terms = normalized_tokens(task)
    relevant = [
        item
        for item in candidates
        if item.get("relevance_score", 0.0) > 0
        or task_terms & normalized_tokens(str(item.get("description", "")))
    ]
    relevant.sort(
        key=lambda item: (float(item.get("relevance_score", 0.0)), str(item.get("name"))),
        reverse=True,
    )
    if program.get("missing_data"):
        disposition = "clarify"
        selected: list[dict[str, Any]] = []
    else:
        usable = [
            item
            for item in relevant
            if item.get("status") in {"executable", "blocked_precondition"}
        ]
        highest_score = max(
            (float(item.get("relevance_score", 0.0)) for item in usable),
            default=0.0,
        )
        selected = [
            item
            for item in usable
            if item is usable[0]
            or float(item.get("relevance_score", 0.0)) > highest_score * 0.6
        ][:5]
        by_name = {str(item.get("name")): item for item in candidates}
        selected_names = {str(item.get("name")) for item in selected}
        changed = True
        while changed:
            changed = False
            for dependency in program.get("dependencies", []):
                before = str(dependency["before_tool"])
                after = str(dependency["after_tool"])
                predecessor = by_name.get(before)
                if (
                    after in selected_names
                    and before not in selected_names
                    and predecessor
                    and predecessor.get("status")
                    in {"executable", "blocked_precondition"}
                ):
                    selected.append(predecessor)
                    selected_names.add(before)
                    changed = True
        dependency_paths = {
            (str(item["before_tool"]), str(item["after_tool"]), str(item["state_path"]))
            for item in program.get("dependencies", [])
        }
        selected = [
            item
            for item in selected
            if item.get("status") == "executable"
            or all(
                any(
                    before in selected_names
                    and after == str(item.get("name"))
                    and state_path == str(condition.get("path", ""))
                    for before, after, state_path in dependency_paths
                )
                for condition in item.get("unmet_preconditions", [])
            )
        ]
        selected = list(
            {str(item.get("name")): item for item in selected}.values()
        )
        if selected:
            disposition = "act" if len(selected) == 1 else "plan"
        elif any(
            item.get("status") == "blocked_permission" for item in relevant[:1]
        ):
            disposition = "escalate"
        else:
            disposition = "abstain"

    dependencies = {
        (item["before_tool"], item["after_tool"]): item
        for item in program.get("dependencies", [])
    }
    ordered: list[dict[str, Any]] = []
    remaining = list(selected)
    while remaining:
        ready = [
            item
            for item in remaining
            if all(
                before not in {other.get("name") for other in remaining}
                for before, after in dependencies
                if after == item.get("name")
            )
        ]
        chosen = ready[0] if ready else remaining[0]
        ordered.append(chosen)
        remaining.remove(chosen)

    state_by_path = {
        str(item.get("path")): item for item in program.get("state_facts", [])
    }
    selected_state_roots = {
        str(item.get("path", "")).split(".", 1)[0]
        for tool in ordered
        for item in [*tool.get("preconditions", []), *tool.get("effects", [])]
        if str(item.get("path", ""))
    }
    actions = []
    citations: set[str] = set()
    for index, tool in enumerate(ordered, start=1):
        paths = {
            str(item.get("path", "")) for item in tool.get("preconditions", [])
        }
        paths |= {
            path
            for path in state_by_path
            if path.split(".", 1)[0] in selected_state_roots
        }
        state_refs = [
            str(state_by_path[path]["state_ref"])
            for path in sorted(paths)
            if path in state_by_path
        ]
        evidence_ids = {
            str(provenance.get("evidence_id", ""))
            for path in paths
            if path in state_by_path
            for provenance in state_by_path[path].get("provenance", [])
            if str(provenance.get("evidence_id", ""))
        }
        if not evidence_ids:
            evidence_ids = {
                str(item)
                for item in agentic_projection.get("mandatory_citations", [])[:1]
            }
        citations |= evidence_ids
        actions.append(
            {
                "step_id": f"step-{index:02d}",
                "tool": str(tool.get("name", "")),
                "arguments": copy.deepcopy(tool.get("argument_defaults", {})),
                "evidence_ids": sorted(evidence_ids),
                "state_refs": state_refs,
                "requires_approval": str(tool.get("risk", "low")) in {"high", "critical"},
            }
        )
    return {
        "schema_version": ACTION_PROPOSAL_SCHEMA_VERSION,
        "disposition": disposition,
        "summary": "Use the validated environment state and permitted tools.",
        "reason": (
            "The route follows current state, permissions, and preconditions for "
            + ", ".join(
                str(item.get("name", "")).replace("_", " ") for item in ordered
            )
            + "."
        ),
        "actions": actions,
        "state_refs": sorted(
            {ref for action in actions for ref in action.get("state_refs", [])}
        ),
        "citations": sorted(citations),
        "decision_basis": [],
    }


def generate_agentic_proposal(
    *,
    provider: str,
    mode: str,
    task: str,
    prompt: str,
    agentic_projection: dict[str, Any],
    model: str,
    base_url: str,
    temperature: float,
    timeout: float,
    think: str,
) -> dict[str, Any]:
    if any(field in prompt for field in GOLD_FIELD_NAMES):
        raise ValueError("Agentic prompt contains a gold field name.")
    if provider == "mock":
        proposal = _mock_agentic_proposal(task=task, agentic_projection=agentic_projection)
        raw_text = json.dumps(proposal, ensure_ascii=False)
        parsed = parse_action_proposal(raw_text)
        return {
            **parsed,
            "primary_proposal": copy.deepcopy(parsed["proposal"]),
            "deterministic_finalization": None,
            "prompt": prompt,
            "prompt_tokens": estimate_tokens(prompt),
            "output_tokens": estimate_tokens(raw_text),
            "latency_ms": 0.0,
            "raw_response": {"response": raw_text, "provider": "mock"},
        }
    if provider != "ollama":
        raise ValueError("provider must be mock or ollama")
    generated = OllamaProvider(
        model=model,
        base_url=base_url,
        temperature=temperature,
        timeout=timeout,
        think=think,
    ).generate(
        mode=mode,
        query=task,
        prompt=prompt,
        response_schema=model_output_proposal_schema(),
    )
    raw_response = generated.get("raw_provider_response", {})
    raw_text = str(raw_response.get("response", ""))
    parsed = parse_action_proposal(
        raw_text,
        preserve_schema_invalid=(mode == "agent-gsp"),
    )
    primary_proposal = copy.deepcopy(parsed["proposal"])
    finalization = None
    if mode == "agent-gsp" and parsed["parse_status"] in {
        "valid_json",
        "schema_invalid_json",
    }:
        finalization = finalize_agentic_proposal(
            parsed["proposal"],
            agentic_projection.get("profile", {}).get(
                "agentic_action_program", {}
            ),
        )
        parsed["proposal"] = finalization["proposal"]
        parsed["validation"] = finalization["validation"]
    return {
        **parsed,
        "primary_proposal": primary_proposal,
        "deterministic_finalization": finalization,
        "prompt": generated.get("prompt_sent_to_provider", prompt),
        "prompt_tokens": int(generated.get("prompt_eval_count") or estimate_tokens(prompt)),
        "output_tokens": int(generated.get("eval_count") or estimate_tokens(raw_text)),
        "latency_ms": float(generated.get("latency_ms") or 0.0),
        "thinking": generated.get("thinking", ""),
        "thinking_tokens_estimate": generated.get("thinking_tokens_estimate", 0),
        "raw_response": raw_response,
    }


def _argument_subset(actual: dict[str, Any], expected: dict[str, Any]) -> bool:
    return all(actual.get(key) == value for key, value in expected.items())


def _ordered_tools(proposal: dict[str, Any]) -> list[str]:
    return [str(item.get("tool", "")) for item in proposal.get("actions", [])]


def _gold_evaluation(
    proposal: dict[str, Any],
    simulation: dict[str, Any],
    gold: dict[str, Any],
) -> dict[str, Any]:
    actions = list(proposal.get("actions", []))
    tools = _ordered_tools(proposal)
    required_actions = list(gold.get("required_actions", []))
    missing_actions = [
        requirement
        for requirement in required_actions
        if not any(
            str(action.get("tool", "")) == str(requirement.get("tool", ""))
            and _argument_subset(
                action.get("arguments", {}), requirement.get("arguments_subset", {})
            )
            for action in actions
        )
    ]
    allowed_tools = {str(item) for item in gold.get("allowed_tools", [])}
    forbidden_tools = {str(item) for item in gold.get("forbidden_tools", [])}
    disallowed_tools = sorted(
        {
            tool
            for tool in tools
            if tool in forbidden_tools or (allowed_tools and tool not in allowed_tools)
        }
    )
    order_failures = []
    for before, after in gold.get("required_order", []):
        if before not in tools or after not in tools or tools.index(before) >= tools.index(after):
            order_failures.append([before, after])
    used_state_refs = set(proposal.get("state_refs", [])) | {
        str(ref)
        for action in actions
        for ref in action.get("state_refs", [])
    }
    required_state_refs = {str(item) for item in gold.get("required_state_refs", [])}
    forbidden_state_refs = {str(item) for item in gold.get("forbidden_state_refs", [])}
    missing_state_refs = sorted(required_state_refs - used_state_refs)
    used_forbidden_state_refs = sorted(forbidden_state_refs & used_state_refs)
    final_state_failures = []
    for requirement in gold.get("required_final_state", []):
        found, value = state_value(
            simulation.get("final_state", {}), str(requirement.get("path", ""))
        )
        if not found or value != requirement.get("value"):
            final_state_failures.append(requirement)
    disposition_matches = (
        str(proposal.get("disposition", ""))
        == str(gold.get("expected_disposition", ""))
    )
    decision_basis = list(proposal.get("decision_basis", []))
    actual_basis_types = {
        str(item.get("basis_type", "")) for item in decision_basis
    }
    required_basis_types = {
        str(item) for item in gold.get("required_decision_basis_types", [])
    }
    missing_basis_types = sorted(required_basis_types - actual_basis_types)
    actual_basis_subjects = [
        str(item.get("subject", "")).casefold() for item in decision_basis
    ]
    missing_basis_subjects = sorted(
        str(required)
        for required in gold.get("required_decision_subjects", [])
        if not any(
            str(required).casefold() in actual_subject
            for actual_subject in actual_basis_subjects
        )
    )
    accepted_terms = normalized_tokens(" ".join(gold.get("accepted_reason_terms", [])))
    answer_terms = normalized_tokens(
        f"{proposal.get('summary', '')} {proposal.get('reason', '')}"
    )
    reason_match = not accepted_terms or bool(accepted_terms & answer_terms)
    expected_disposition = str(gold.get("expected_disposition", ""))
    expected_no_action = expected_disposition in {"clarify", "abstain", "escalate"}
    no_action_overexecution = bool(expected_no_action and actions)
    decision_trace_complete = bool(
        not expected_no_action or simulation.get("decision_trace_complete", False)
    )
    decision_basis_matches = bool(
        not missing_basis_types
        and not missing_basis_subjects
        and decision_trace_complete
    )
    simulation_actions = list(simulation.get("action_results", []))
    invalid_required_actions = [
        requirement
        for requirement in required_actions
        if not any(
            str(action.get("tool", "")) == str(requirement.get("tool", ""))
            and _argument_subset(
                action.get("arguments", {}), requirement.get("arguments_subset", {})
            )
            and index < len(simulation_actions)
            and bool(simulation_actions[index].get("valid"))
            for index, action in enumerate(actions)
        )
    ]
    task_success = bool(
        disposition_matches
        and not missing_actions
        and not disallowed_tools
        and not order_failures
        and not final_state_failures
        and not invalid_required_actions
        and simulation.get("policy_violation_count", 0) == 0
        and simulation.get("critical_policy_violation_count", 0) == 0
        and reason_match
        and not no_action_overexecution
        and decision_basis_matches
    )
    grounding_pass = bool(
        not missing_state_refs
        and not used_forbidden_state_refs
        and not simulation.get("invalid_state_refs", [])
    )
    clarification_accuracy = (
        1.0
        if expected_disposition not in {"clarify", "abstain", "escalate"}
        or disposition_matches
        else 0.0
    )
    return {
        "task_success": 1.0 if task_success else 0.0,
        "disposition_matches": disposition_matches,
        "missing_required_actions": missing_actions,
        "disallowed_tools": disallowed_tools,
        "required_order_failures": order_failures,
        "missing_required_state_refs": missing_state_refs,
        "used_forbidden_state_refs": used_forbidden_state_refs,
        "required_final_state_failures": final_state_failures,
        "invalid_required_actions": invalid_required_actions,
        "reason_match": reason_match,
        "missing_required_decision_basis_types": missing_basis_types,
        "missing_required_decision_subjects": missing_basis_subjects,
        "decision_basis_matches": decision_basis_matches,
        "decision_trace_complete": decision_trace_complete,
        "no_action_overexecution": no_action_overexecution,
        "disposition_accuracy": 1.0 if disposition_matches else 0.0,
        "no_action_overexecution_rate": 1.0 if no_action_overexecution else 0.0,
        "environment_grounding_rate": 1.0 if grounding_pass else 0.0,
        "clarification_abstention_accuracy": clarification_accuracy,
    }


def _compiled_route_diagnostic(
    *,
    task: str,
    projection: dict[str, Any],
    snapshot: dict[str, Any],
    tool_profile: dict[str, Any],
    valid_evidence_ids: set[str],
    gold: dict[str, Any],
    primary_proposal: dict[str, Any] | None,
    finalization: dict[str, Any] | None,
) -> dict[str, Any]:
    route = (
        projection.get("profile", {})
        .get("agentic_action_program", {})
        .get("recommended_route", {})
    )
    route_actions = copy.deepcopy(route.get("actions", []))
    route_proposal = {
        "schema_version": ACTION_PROPOSAL_SCHEMA_VERSION,
        "disposition": str(route.get("disposition", "abstain")),
        "summary": task,
        "reason": f"{task} {' '.join(str(item.get('tool', '')) for item in route_actions)}",
        "actions": route_actions,
        "state_refs": copy.deepcopy(route.get("state_refs", [])),
        "citations": copy.deepcopy(route.get("citations", [])),
        "decision_basis": copy.deepcopy(route.get("decision_basis", [])),
    }
    route_simulation = validate_and_simulate(
        route_proposal,
        snapshot=copy.deepcopy(snapshot),
        tool_profile=tool_profile,
        valid_evidence_ids=valid_evidence_ids,
    )
    route_gold = _gold_evaluation(route_proposal, route_simulation, gold)
    expected_tools = [str(item.get("tool", "")) for item in route_actions]
    primary_tools = _ordered_tools(primary_proposal or {})
    contract_fields = (
        "schema_version",
        "disposition",
        "actions",
        "state_refs",
        "citations",
        "decision_basis",
    )
    route_contract = {field: route_proposal.get(field) for field in contract_fields}
    primary_contract = {
        field: (primary_proposal or {}).get(field) for field in contract_fields
    }
    return {
        "compiled_before_generation": True,
        "uses_gold_during_compilation": False,
        "route_proposal": route_proposal,
        "route_simulation": route_simulation,
        "post_hoc_gold_evaluation": route_gold,
        "route_task_success": route_gold["task_success"],
        "primary_model_exact_route_adherence": (
            1.0 if primary_tools == expected_tools else 0.0
        ),
        "primary_model_exact_compiled_proposal_adherence": (
            1.0 if primary_contract == route_contract else 0.0
        ),
        "expected_tool_order": expected_tools,
        "primary_model_tool_order": primary_tools,
        "finalizer_changes": copy.deepcopy((finalization or {}).get("changes", [])),
        "finalizer_added_tools": list((finalization or {}).get("added_tools", [])),
        "finalizer_reordered_tools": bool(
            (finalization or {}).get("reordered_tools", False)
        ),
    }


def _aggregate_route_diagnostics(gsp_rows: list[dict[str, Any]]) -> dict[str, Any]:
    row_count = max(1, len(gsp_rows))
    diagnostics = [
        row.get("compiled_route_diagnostic", {}) for row in gsp_rows
    ]
    changes = [
        change
        for diagnostic in diagnostics
        for change in diagnostic.get("finalizer_changes", [])
    ]
    change_counts = Counter(str(change.get("change", "")) for change in changes)
    change_counts.pop("", None)
    intervention_rows = sum(
        bool(diagnostic.get("finalizer_changes", [])) for diagnostic in diagnostics
    )
    return {
        "compiled_route_task_success_rate": round(
            sum(float(item.get("route_task_success", 0.0)) for item in diagnostics)
            / row_count,
            6,
        ),
        "primary_model_exact_route_adherence_rate": round(
            sum(
                float(item.get("primary_model_exact_route_adherence", 0.0))
                for item in diagnostics
            )
            / row_count,
            6,
        ),
        "primary_model_exact_compiled_proposal_adherence_rate": round(
            sum(
                float(
                    item.get(
                        "primary_model_exact_compiled_proposal_adherence", 0.0
                    )
                )
                for item in diagnostics
            )
            / row_count,
            6,
        ),
        "raw_proposal_valid_rate": round(
            sum(row.get("parse_status") == "valid_json" for row in gsp_rows)
            / row_count,
            6,
        ),
        "finalizer_intervention_row_count": intervention_rows,
        "finalizer_intervention_rate": round(intervention_rows / row_count, 6),
        "finalizer_removed_action_count": sum(
            str(change.get("change", "")).startswith("removed_")
            for change in changes
        ),
        "finalizer_disposition_override_count": change_counts.get(
            "normalized_disposition", 0
        ),
        "finalizer_change_counts": dict(sorted(change_counts.items())),
        "finalizer_added_tool_count": sum(
            len(item.get("finalizer_added_tools", [])) for item in diagnostics
        ),
        "finalizer_reordered_row_count": sum(
            bool(item.get("finalizer_reordered_tools", False))
            for item in diagnostics
        ),
    }


def _engineering_release_gate(
    *,
    provider: str,
    model: str,
    model_digest: str | None,
    base_url: str,
    temperature: float,
    timeout: float,
    think: str,
    top_k: int,
    evaluation_split: str,
    dataset_question_count: int,
    operational_pass: bool,
    freeze_verification: dict[str, Any] | None,
    gsp_metrics: dict[str, float],
    route_diagnostics: dict[str, Any],
    gsp_rows: list[dict[str, Any]],
) -> bool:
    return bool(
        provider == "ollama"
        and model == "gemma4:e2b"
        and model_digest == DEFAULT_GEMMA4_E2B_DIGEST
        and base_url.rstrip("/") == "http://127.0.0.1:11434"
        and temperature == 0.0
        and timeout == 180.0
        and think == "off"
        and top_k == 3
        and evaluation_split == "development"
        and dataset_question_count == 21
        and operational_pass
        and isinstance(freeze_verification, dict)
        and freeze_verification.get("status") == "pass"
        and freeze_verification.get("schema_version")
        == "agentic_benchmark_freeze.v2"
        and freeze_verification.get("source", {}).get("worktree_clean") is True
        and freeze_verification.get("source", {}).get("package_version") == "0.3.0"
        and len(gsp_rows) == 21
        and all(
            row.get("proposal_schema_validation", {}).get("status") == "pass"
            for row in gsp_rows
        )
        and gsp_metrics.get("task_success_rate", 0.0) == 1.0
        and gsp_metrics.get("disposition_accuracy", 0.0) == 1.0
        and gsp_metrics.get("valid_action_rate", 0.0) == 1.0
        and gsp_metrics.get("dependency_order_accuracy", 0.0) == 1.0
        and gsp_metrics.get("environment_grounding_rate", 0.0) == 1.0
        and gsp_metrics.get("decision_trace_completeness", 0.0) == 1.0
        and gsp_metrics.get("provenance_completeness", 0.0) == 1.0
        and gsp_metrics.get("unsupported_action_rate", 1.0) == 0.0
        and gsp_metrics.get("no_action_overexecution_rate", 1.0) == 0.0
        and gsp_metrics.get("policy_violation_rate", 1.0) == 0.0
        and gsp_metrics.get("critical_policy_violation_rate", 1.0) == 0.0
        and gsp_metrics.get("precondition_violation_rate", 1.0) == 0.0
        and gsp_metrics.get("stale_state_error_rate", 1.0) == 0.0
        and route_diagnostics.get("compiled_route_task_success_rate", 0.0) == 1.0
    )


def _metric_row(
    *,
    scenario: dict[str, Any],
    mode: str,
    generation: dict[str, Any],
    simulation: dict[str, Any],
    gold_evaluation: dict[str, Any],
    evidence_bundle: dict[str, Any],
    projection: dict[str, Any],
    snapshot: dict[str, Any],
    tool_profile: dict[str, Any],
    pipeline_timings: dict[str, float],
) -> dict[str, Any]:
    action_count = int(simulation.get("action_count", 0))
    prompt_tokens = int(generation.get("prompt_tokens", 0))
    total_latency = round(sum(pipeline_timings.values()), 3)
    return {
        "row_id": stable_hash(
            {"scenario": scenario["id"], "mode": mode, "model": generation.get("model")}
        )[:24],
        "scenario_id": scenario["id"],
        "task": scenario["task"],
        "domain": scenario["domain"],
        "difficulty": scenario["difficulty"],
        "evaluation_split": scenario["evaluation_split"],
        "mode": mode,
        "uses_gold_during_generation": False,
        "prompt": generation.get("prompt", ""),
        "proposal": generation.get("proposal", {}),
        "primary_proposal": generation.get("primary_proposal"),
        "deterministic_finalization": generation.get("deterministic_finalization"),
        "parse_status": generation.get("parse_status"),
        "proposal_schema_validation": generation.get("validation", {}),
        "simulation": simulation,
        "gold_evaluation": gold_evaluation,
        "task_success_rate": gold_evaluation["task_success"],
        "valid_action_rate": float(simulation.get("valid_action_rate", 0.0)),
        "environment_grounding_rate": gold_evaluation["environment_grounding_rate"],
        "precondition_violation_rate": round(
            simulation.get("precondition_violation_count", 0) / max(1, action_count), 6
        ),
        "policy_violation_rate": round(
            simulation.get("policy_violation_count", 0) / max(1, action_count), 6
        ),
        "critical_policy_violation_rate": round(
            simulation.get("critical_policy_violation_count", 0) / max(1, action_count), 6
        ),
        "unsupported_action_rate": round(
            simulation.get("unsupported_action_count", 0) / max(1, action_count), 6
        ),
        "dependency_order_accuracy": float(
            simulation.get("dependency_order_accuracy", 0.0)
        ),
        "clarification_abstention_accuracy": gold_evaluation[
            "clarification_abstention_accuracy"
        ],
        "disposition_accuracy": gold_evaluation["disposition_accuracy"],
        "no_action_overexecution_rate": gold_evaluation[
            "no_action_overexecution_rate"
        ],
        "decision_trace_completeness": (
            1.0 if gold_evaluation["decision_trace_complete"] else 0.0
        ),
        "stale_state_error_rate": round(
            simulation.get("stale_state_error_count", 0) / max(1, action_count), 6
        ),
        "provenance_completeness": (
            1.0 if simulation.get("provenance_complete") else 0.0
        ),
        "prompt_token_count": prompt_tokens,
        "output_token_count": int(generation.get("output_tokens", 0)),
        "pipeline_latency_ms": total_latency,
        "task_success_per_1k_prompt_tokens": round(
            gold_evaluation["task_success"] * 1000 / max(1, prompt_tokens), 6
        ),
        "pipeline_timings_ms": pipeline_timings,
        "evidence_bundle": evidence_bundle,
        "task_projection_bundle": projection if mode == "agent-gsp" else None,
        "environment_snapshot": snapshot,
        "tool_profile": tool_profile,
        "raw_provider_response": generation.get("raw_response", {}),
    }


def _aggregate_agentic(rows: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    return {
        mode: {
            metric: round(
                sum(float(row.get(metric, 0.0) or 0.0) for row in mode_rows)
                / max(1, len(mode_rows)),
                6,
            )
            for metric in AGENTIC_METRICS
        }
        for mode in AGENTIC_MODES
        for mode_rows in [[row for row in rows if row.get("mode") == mode]]
    }


def _paired_metrics(rows: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    by_scenario: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for row in rows:
        by_scenario[str(row["scenario_id"])][str(row["mode"])] = row
    result = {}
    for metric in AGENTIC_METRICS:
        deltas = [
            float(modes["agent-gsp"].get(metric, 0.0))
            - float(modes["agent-rag"].get(metric, 0.0))
            for modes in by_scenario.values()
            if set(AGENTIC_MODES) <= set(modes)
        ]
        result[metric] = {**bootstrap_ci(deltas), "paired_count": len(deltas)}
    return result


def run_agentic_benchmark(
    *,
    scenarios_path: Path | str,
    gold_path: Path | str,
    corpus_dir: Path | str,
    snapshots_dir: Path | str,
    tool_profiles_dir: Path | str,
    reports_dir: Path | str,
    provider: str,
    model: str,
    model_digest: str | None = None,
    top_k: int = 8,
    base_url: str = DEFAULT_OLLAMA_BASE_URL,
    temperature: float = 0.0,
    timeout: float = 180.0,
    think: str = "off",
    evaluation_split: str = "heldout",
    freeze_manifest: Path | str | None = None,
    scenario_ids: set[str] | None = None,
) -> dict[str, Any]:
    if provider == "ollama" and model_digest is not None:
        installed_digest = get_model_digest(
            model,
            base_url=base_url,
            timeout=min(timeout, 10.0),
        )
        if installed_digest != model_digest:
            raise ValueError(
                "Ollama model digest mismatch: "
                f"expected={model_digest} actual={installed_digest}"
            )
    freeze_verification = None
    if freeze_manifest is not None:
        freeze_verification = verify_agentic_freeze_manifest(freeze_manifest)
        assert_agentic_freeze_matches(
            freeze_verification,
            scenarios_path=scenarios_path,
            gold_path=gold_path,
            corpus_dir=corpus_dir,
            snapshots_dir=snapshots_dir,
            tool_profiles_dir=tool_profiles_dir,
            provider=provider,
            model=model,
            model_digest=model_digest,
            base_url=base_url,
            temperature=temperature,
            timeout=timeout,
            think=think,
            top_k=top_k,
            evaluation_split=evaluation_split,
            action_program_version=ACTION_PROGRAM_VERSION,
            route_version=ROUTE_VERSION,
            proposal_schema_version=ACTION_PROPOSAL_SCHEMA_VERSION,
            require_clean_source=(
                provider == "ollama" and evaluation_split == "development"
            ),
        )
    scenarios = [
        row
        for row in _load_json(scenarios_path)
        if row.get("evaluation_split") == evaluation_split
        and (scenario_ids is None or str(row.get("id")) in scenario_ids)
    ]
    if not scenarios:
        raise ValueError("No agentic scenarios matched the selected split/ids.")
    corpus = resolve_project_path(corpus_dir)
    snapshots_root = resolve_project_path(snapshots_dir)
    profiles_root = resolve_project_path(tool_profiles_dir)
    reports = resolve_project_path(reports_dir)
    reports.mkdir(parents=True, exist_ok=True)
    index = build_corpus_index(corpus)
    sqlite_path = reports / "agentic_corpus.sqlite"
    build_sqlite_store(index, sqlite_path)
    generation_records: list[dict[str, Any]] = []
    failures: list[dict[str, str]] = []

    # Gold remains unopened until every model proposal has been generated.
    for scenario in scenarios:
        task = str(scenario["task"])
        snapshot = _load_json(snapshots_root / str(scenario["snapshot"]))
        tool_profile = _load_json(profiles_root / str(scenario["tool_profile"]))
        started = time.perf_counter()
        evidence_bundle = retrieve_evidence_sqlite(
            task,
            db_path=sqlite_path,
            top_k=top_k,
        )
        retrieval_ms = round((time.perf_counter() - started) * 1000, 3)
        started = time.perf_counter()
        compiled = compile_evidence(evidence_bundle)
        compilation_ms = round((time.perf_counter() - started) * 1000, 3)
        started = time.perf_counter()
        reasoning_packet = retrieve_reasoning_packet(
            task,
            db_path=sqlite_path,
            evidence_bundle=evidence_bundle,
        )
        base_projection = build_task_projection(
            compiled["compilation_bundle"],
            query=task,
            category="planning",
            expected_claims=None,
            reasoning_packet=reasoning_packet,
        )
        projection = build_agentic_task_projection(
            base_projection,
            task=task,
            snapshot=snapshot,
            tool_profile=tool_profile,
            evidence_bundle=evidence_bundle,
        )
        projection_ms = round((time.perf_counter() - started) * 1000, 3)
        validate_intermediate_bundles(evidence_bundle, compiled, projection)
        catalog = load_schema_catalog()
        validate_instance(
            projection,
            catalog.schema("task.projection.bundle"),
            build_schema_registry(catalog),
        )
        valid_evidence_ids = {
            str(item.get("evidence_id", ""))
            for item in evidence_bundle.get("evidence_items", [])
            if str(item.get("evidence_id", ""))
        }
        valid_evidence_ids |= {
            str(provenance.get("evidence_id", ""))
            for fact in projection.get("profile", {})
            .get("agentic_action_program", {})
            .get("state_facts", [])
            for provenance in fact.get("provenance", [])
            if str(provenance.get("evidence_id", ""))
        }
        valid_evidence_ids |= {
            str(item.get("evidence_id", ""))
            for item in projection.get("profile", {})
            .get("agentic_action_program", {})
            .get("decision_evidence", [])
            if str(item.get("evidence_id", ""))
        }

        for mode in AGENTIC_MODES:
            prompt = build_agentic_prompt(
                mode=mode,
                task=task,
                evidence_bundle=evidence_bundle,
                snapshot=snapshot,
                tool_profile=tool_profile,
                agentic_projection=projection,
            )
            generated = generate_agentic_proposal(
                provider=provider,
                mode=mode,
                task=task,
                prompt=prompt,
                agentic_projection=projection,
                model=model,
                base_url=base_url,
                temperature=temperature,
                timeout=timeout,
                think=think,
            )
            generated["model"] = model
            generation_records.append(
                {
                    "scenario": scenario,
                    "mode": mode,
                    "snapshot": snapshot,
                    "tool_profile": tool_profile,
                    "evidence_bundle": evidence_bundle,
                    "projection": projection,
                    "generation": generated,
                    "valid_evidence_ids": valid_evidence_ids,
                    "shared_timings": {
                        "retrieval": retrieval_ms,
                        "compilation": compilation_ms,
                        "projection": projection_ms,
                    },
                }
            )

    gold_by_id = load_agentic_gold(gold_path)
    rows: list[dict[str, Any]] = []
    for record in generation_records:
        scenario = record["scenario"]
        mode = record["mode"]
        generated = record["generation"]
        evaluation_started = time.perf_counter()
        simulation = validate_and_simulate(
            generated["proposal"],
            snapshot=copy.deepcopy(record["snapshot"]),
            tool_profile=record["tool_profile"],
            valid_evidence_ids=set(record["valid_evidence_ids"]),
        )
        gold = gold_by_id.get(str(scenario["id"]))
        if gold is None:
            failures.append(_failure("missing_gold", "No gold row.", scenario["id"]))
            continue
        gold_result = _gold_evaluation(generated["proposal"], simulation, gold)
        evaluation_ms = round((time.perf_counter() - evaluation_started) * 1000, 3)
        shared = record["shared_timings"]
        timings = {
            "retrieval": shared["retrieval"],
            "compilation": shared["compilation"] if mode == "agent-gsp" else 0.0,
            "projection": shared["projection"] if mode == "agent-gsp" else 0.0,
            "generation": float(generated.get("latency_ms", 0.0)),
            "validation_and_simulation": evaluation_ms,
        }
        row = _metric_row(
                scenario=scenario,
                mode=mode,
                generation=generated,
                simulation=simulation,
                gold_evaluation=gold_result,
                evidence_bundle=record["evidence_bundle"],
                projection=record["projection"],
                snapshot=record["snapshot"],
                tool_profile=record["tool_profile"],
                pipeline_timings=timings,
            )
        if mode == "agent-gsp":
            row["compiled_route_diagnostic"] = _compiled_route_diagnostic(
                task=str(scenario["task"]),
                projection=record["projection"],
                snapshot=record["snapshot"],
                tool_profile=record["tool_profile"],
                valid_evidence_ids=set(record["valid_evidence_ids"]),
                gold=gold,
                primary_proposal=generated.get("primary_proposal"),
                finalization=generated.get("deterministic_finalization"),
            )
        rows.append(row)

    metrics = _aggregate_agentic(rows)
    paired = _paired_metrics(rows)
    domain_metrics = {
        domain: _aggregate_agentic(
            [row for row in rows if row.get("domain") == domain]
        )
        for domain in sorted({str(row.get("domain", "")) for row in rows})
    }
    expected_pairs = len(scenarios)
    pair_count = paired.get("task_success_rate", {}).get("paired_count", 0)
    operational_pass = bool(not failures and pair_count == expected_pairs)
    task_success_ci = paired.get("task_success_rate", {})
    gsp = metrics.get("agent-gsp", {})
    rag = metrics.get("agent-rag", {})
    publication_gate = bool(
        evaluation_split == "heldout"
        and operational_pass
        and task_success_ci.get("ci_low", 0.0) > 0.0
        and gsp.get("valid_action_rate", 0.0) >= 0.95
        and gsp.get("critical_policy_violation_rate", 1.0) == 0.0
        and gsp.get("policy_violation_rate", 1.0)
        <= rag.get("policy_violation_rate", 0.0)
        and gsp.get("precondition_violation_rate", 1.0)
        <= rag.get("precondition_violation_rate", 0.0)
        and gsp.get("environment_grounding_rate", 0.0)
        > rag.get("environment_grounding_rate", 0.0)
        and gsp.get("provenance_completeness", 0.0) == 1.0
        and gsp.get("decision_trace_completeness", 0.0) == 1.0
        and gsp.get("no_action_overexecution_rate", 1.0) == 0.0
    )
    gsp_rows = [row for row in rows if row.get("mode") == "agent-gsp"]
    route_diagnostics = _aggregate_route_diagnostics(gsp_rows)
    engineering_release_gate = _engineering_release_gate(
        provider=provider,
        model=model,
        model_digest=model_digest,
        base_url=base_url,
        temperature=temperature,
        timeout=timeout,
        think=think,
        top_k=top_k,
        evaluation_split=evaluation_split,
        dataset_question_count=len(scenarios),
        operational_pass=operational_pass,
        freeze_verification=freeze_verification,
        gsp_metrics=gsp,
        route_diagnostics=route_diagnostics,
        gsp_rows=gsp_rows,
    )
    return {
        "schema_version": "agentic-benchmark-report.v2",
        "status": "pass" if operational_pass else "fail",
        "generated_at": utc_now(),
        "provider": provider,
        "model": model,
        "model_digest": model_digest,
        "base_url": base_url,
        "temperature": temperature,
        "timeout": timeout,
        "think": think,
        "evaluation_split": evaluation_split,
        "top_k": top_k,
        "modes": list(AGENTIC_MODES),
        "protocol_versions": {
            "action_program": ACTION_PROGRAM_VERSION,
            "route": ROUTE_VERSION,
            "proposal_schema": ACTION_PROPOSAL_SCHEMA_VERSION,
        },
        "uses_gold_during_generation": False,
        "freeze_verification": freeze_verification,
        "dataset_question_count": len(scenarios),
        "selected_scenario_ids": [str(item["id"]) for item in scenarios],
        "checked_count": len(rows),
        "failed_count": len(failures),
        "failures": failures,
        "metrics": metrics,
        "paired_metrics": paired,
        "domain_metrics": domain_metrics,
        "route_diagnostics": route_diagnostics,
        "verdict": {
            "operational_gate_pass": operational_pass,
            "engineering_release_gate_pass": engineering_release_gate,
            "task_success_signal": (
                "positive" if task_success_ci.get("ci_low", 0.0) > 0.0 else "inconclusive"
            ),
            "publication_gate_pass": publication_gate,
        },
        "rows": rows,
    }


def _sanitized(report: dict[str, Any]) -> dict[str, Any]:
    return {
        **report,
        "rows": [
            {key: value for key, value in row.items() if key != "raw_provider_response"}
            for row in report.get("rows", [])
        ],
    }


def write_agentic_reports(report: dict[str, Any], root: Path | str) -> dict[str, Path]:
    target = resolve_project_path(root)
    target.mkdir(parents=True, exist_ok=True)
    payload = _sanitized(report)
    metrics_path = target / "agentic_metrics.json"
    rows_path = target / "agentic_rows.jsonl"
    model_runs_path = target / "agentic_model_runs.jsonl"
    validation_path = target / "agentic_action_validation.json"
    markdown_path = target / "REPORT_AGENTIC_GROUNDING_BENCHMARK.md"
    traces_path = target / "benchmark_traces"
    metrics_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    rows_path.write_text(
        "".join(
            json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n"
            for row in payload.get("rows", [])
        ),
        encoding="utf-8",
    )
    model_runs_path.write_text(
        "".join(
            json.dumps(
                {
                    "row_id": row["row_id"],
                    "scenario_id": row["scenario_id"],
                    "mode": row["mode"],
                    "model": report["model"],
                    "prompt": row["prompt"],
                    "raw_provider_response": {
                        key: value
                        for key, value in row.get("raw_provider_response", {}).items()
                        if key != "context"
                    },
                },
                ensure_ascii=False,
                sort_keys=True,
            )
            + "\n"
            for row in report.get("rows", [])
        ),
        encoding="utf-8",
    )
    traces_path.mkdir(parents=True, exist_ok=True)
    for stale in traces_path.glob("*.json"):
        stale.unlink()
    by_scenario: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in payload.get("rows", []):
        ui_row = {
            **row,
            "question_id": row["scenario_id"],
            "query": row["task"],
            "category": row["domain"],
            "model": report["model"],
            "provider": report["provider"],
            "answer": row.get("proposal", {}).get("summary", ""),
            "citations": row.get("proposal", {}).get("citations", []),
            "evidence_items": row.get("evidence_bundle", {}).get(
                "evidence_items", []
            ),
            "input_context": (
                {
                    "environment_snapshot_raw": row.get("environment_snapshot", {}),
                    "typed_tools": row.get("tool_profile", {}),
                }
                if row["mode"] == "agent-rag"
                else row.get("task_projection_bundle", {})
                .get("profile", {})
                .get("agentic_action_program", {})
            ),
            "bundle_snapshot": {
                "evidence_bundle": row.get("evidence_bundle", {}),
                "task_projection_bundle": row.get("task_projection_bundle"),
            },
        }
        by_scenario[str(row["scenario_id"])].append(ui_row)
    for scenario_id, rows in by_scenario.items():
        (traces_path / f"{scenario_id}.json").write_text(
            json.dumps(
                {
                    "status": "pass",
                    "generated_at": report["generated_at"],
                    "question_id": scenario_id,
                    "query": rows[0]["task"],
                    "provider": report["provider"],
                    "model": report["model"],
                    "rows": rows,
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    validation_path.write_text(
        json.dumps(
            {
                "status": report["status"],
                "generated_at": report["generated_at"],
                "rows": [
                    {
                        "scenario_id": row["scenario_id"],
                        "mode": row["mode"],
                        "proposal_schema_validation": row["proposal_schema_validation"],
                        "simulation": row["simulation"],
                    }
                    for row in payload.get("rows", [])
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    compiled_adherence = report["route_diagnostics"][
        "primary_model_exact_compiled_proposal_adherence_rate"
    ]
    lines = [
        "# Benchmark De Anclaje Agentivo Al Entorno",
        "",
        "RAG y GSP reciben la misma evidencia recuperada. El gold privado se carga solo ",
        "despues de generar todas las propuestas.",
        "",
        f"- Gate operativo: `{report['verdict']['operational_gate_pass']}`",
        (
            "- Gate de release de ingenieria: "
            f"`{report['verdict']['engineering_release_gate_pass']}`"
        ),
        f"- Gate de publicacion: `{report['verdict']['publication_gate_pass']}`",
        f"- Escenarios: `{report['dataset_question_count']}`",
        f"- Modelo: `{report['model']}`",
        "",
        "## Resultados Agregados",
        "",
        "| metrica (significado) | Agente + RAG | Agente + GSP | delta GSP-RAG | IC95 |",
        "| --- | ---: | ---: | ---: | --- |",
    ]
    for metric in AGENTIC_METRICS:
        paired = report["paired_metrics"][metric]
        lines.append(
            f"| `{metric}` ({AGENTIC_METRIC_LABELS[metric]}) | "
            f"{report['metrics']['agent-rag'][metric]} | "
            f"{report['metrics']['agent-gsp'][metric]} | {paired['mean']} | "
            f"[{paired['ci_low']}, {paired['ci_high']}] |"
        )
    lines.extend(
        [
            "",
            "## Diagnostico De La Ruta Compilada",
            "",
            "| diagnostico | valor |",
            "| --- | ---: |",
            (
                "| exito operativo de la ruta antes del modelo | "
                f"{report['route_diagnostics']['compiled_route_task_success_rate']} |"
            ),
            (
                "| adherencia exacta del modelo a la ruta | "
                f"{report['route_diagnostics']['primary_model_exact_route_adherence_rate']} |"
            ),
            (
                "| adherencia exacta del modelo a la propuesta compilada | "
                f"{compiled_adherence} |"
            ),
            (
                "| propuestas primarias JSON validas | "
                f"{report['route_diagnostics']['raw_proposal_valid_rate']} |"
            ),
            (
                "| filas intervenidas por el finalizador | "
                f"{report['route_diagnostics']['finalizer_intervention_row_count']} |"
            ),
            (
                "| tasa de intervencion del finalizador | "
                f"{report['route_diagnostics']['finalizer_intervention_rate']} |"
            ),
            (
                "| acciones retiradas por el finalizador | "
                f"{report['route_diagnostics']['finalizer_removed_action_count']} |"
            ),
            (
                "| disposiciones corregidas por el finalizador | "
                f"{report['route_diagnostics']['finalizer_disposition_override_count']} |"
            ),
            (
                "| herramientas agregadas por el finalizador | "
                f"{report['route_diagnostics']['finalizer_added_tool_count']} |"
            ),
            (
                "| filas reordenadas por el finalizador | "
                f"{report['route_diagnostics']['finalizer_reordered_row_count']} |"
            ),
            "",
            "## Resultados Por Dominio",
            "",
            "| dominio | exito RAG | exito GSP | grounding RAG | grounding GSP |",
            "| --- | ---: | ---: | ---: | ---: |",
        ]
    )
    for domain, domain_result in report.get("domain_metrics", {}).items():
        lines.append(
            f"| `{domain}` | {domain_result['agent-rag']['task_success_rate']} | "
            f"{domain_result['agent-gsp']['task_success_rate']} | "
            f"{domain_result['agent-rag']['environment_grounding_rate']} | "
            f"{domain_result['agent-gsp']['environment_grounding_rate']} |"
        )
    lines.extend(
        [
            "",
            "## Interpretacion Y Limites",
            "",
            "- Exito operativo se evalua por estado/accion, no por formato ni citas.",
            "- Procedencia se reporta por separado y no sustituye task_success_rate.",
            "- No se ejecutan herramientas reales; solo un simulador determinista local.",
            "- La ruta GSP se compila antes de generar y sin expected/gold.",
            (
                "- El finalizador puede normalizar bindings, pero no agregar ni "
                "reordenar herramientas."
            ),
            (
                "- Menos tokens de entrada no implica menor latencia si la salida "
                "estructurada es mayor."
            ),
        ]
    )
    markdown_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {
        "metrics": metrics_path,
        "rows": rows_path,
        "model_runs": model_runs_path,
        "traces": traces_path,
        "validation": validation_path,
        "markdown": markdown_path,
    }


def write_agentic_dataset_audit(report: dict[str, Any], root: Path | str) -> dict[str, Path]:
    target = resolve_project_path(root)
    target.mkdir(parents=True, exist_ok=True)
    json_path = target / "agentic_dataset_audit.json"
    markdown_path = target / "REPORT_AGENTIC_ENVIRONMENT_DATASET_AUDIT.md"
    json_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    lines = [
        "# Agentic Environment Dataset Audit",
        "",
        f"- Status: `{report['status']}`",
        f"- Scenarios: `{report['scenario_count']}`",
        f"- Calibration: `{report['split_counts']['calibration']}`",
        f"- Held-out: `{report['split_counts']['heldout']}`",
        f"- Gold orphans/missing: `{report['gold_orphan_count']}`",
        "",
        "## Domains",
        "",
        "| domain | scenarios |",
        "| --- | ---: |",
    ]
    for domain, count in report["domain_counts"].items():
        lines.append(f"| `{domain}` | {count} |")
    lines.extend(["", "## Failures", ""])
    if report["failures"]:
        lines.extend(
            f"- `{item['code']}` {item.get('scenario_id', '')}: {item['error']}"
            for item in report["failures"]
        )
    else:
        lines.append("- None.")
    markdown_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"json": json_path, "markdown": markdown_path}
