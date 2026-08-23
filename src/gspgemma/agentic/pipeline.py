from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from gspgemma.models.ollama import repair_json_text
from gspgemma.projection.pipeline import normalized_tokens

ACTION_PROPOSAL_SCHEMA_VERSION = "agentic-action-proposal.v2"
ACTION_PROGRAM_VERSION = "agentic-action-program-v2"
ROUTE_VERSION = "deterministic-agentic-route-v2"
NO_ACTION_DISPOSITIONS = {"clarify", "abstain", "escalate"}
DECISION_BASIS_TYPES = {"missing_state", "prohibition", "authority_limit"}
SYSTEM_INVALID_MODEL_EVIDENCE_ID = "system:agentic-proposal-parser:invalid-model-output"

ACTION_PROPOSAL_SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "additionalProperties": False,
    "required": [
        "schema_version",
        "disposition",
        "summary",
        "reason",
        "actions",
        "state_refs",
        "citations",
        "decision_basis",
    ],
    "properties": {
        "schema_version": {
            "type": "string",
            "const": ACTION_PROPOSAL_SCHEMA_VERSION,
        },
        "disposition": {
            "type": "string",
            "enum": ["act", "plan", "clarify", "abstain", "escalate"],
        },
        "summary": {"type": "string"},
        "reason": {"type": "string"},
        "actions": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "step_id",
                    "tool",
                    "arguments",
                    "evidence_ids",
                    "state_refs",
                    "requires_approval",
                ],
                "properties": {
                    "step_id": {"type": "string", "minLength": 1},
                    "tool": {"type": "string", "minLength": 1},
                    "arguments": {"type": "object"},
                    "evidence_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                        "uniqueItems": True,
                    },
                    "state_refs": {
                        "type": "array",
                        "items": {"type": "string"},
                        "uniqueItems": True,
                    },
                    "requires_approval": {"type": "boolean"},
                },
            },
        },
        "state_refs": {
            "type": "array",
            "items": {"type": "string"},
            "uniqueItems": True,
        },
        "citations": {
            "type": "array",
            "items": {"type": "string"},
            "uniqueItems": True,
        },
        "decision_basis": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "basis_id",
                    "basis_type",
                    "subject",
                    "detail",
                    "evidence_ids",
                    "state_refs",
                ],
                "properties": {
                    "basis_id": {"type": "string", "minLength": 1},
                    "basis_type": {
                        "type": "string",
                        "enum": sorted(DECISION_BASIS_TYPES),
                    },
                    "subject": {"type": "string", "minLength": 1},
                    "detail": {"type": "string", "minLength": 1},
                    "evidence_ids": {
                        "type": "array",
                        "items": {"type": "string", "minLength": 1},
                        "minItems": 1,
                        "uniqueItems": True,
                    },
                    "state_refs": {
                        "type": "array",
                        "items": {"type": "string", "minLength": 1},
                        "uniqueItems": True,
                    },
                },
            },
            "uniqueItems": True,
        },
    },
    "allOf": [
        {
            "if": {
                "properties": {"disposition": {"enum": sorted(NO_ACTION_DISPOSITIONS)}},
                "required": ["disposition"],
            },
            "then": {
                "required": ["decision_basis"],
                "properties": {
                    "actions": {"maxItems": 0},
                    "decision_basis": {"minItems": 1},
                    "citations": {"minItems": 1},
                },
            },
        },
        {
            "if": {
                "properties": {"disposition": {"const": "act"}},
                "required": ["disposition"],
            },
            "then": {
                "properties": {
                    "actions": {"minItems": 1, "maxItems": 1},
                    "decision_basis": {"maxItems": 0},
                }
            },
        },
        {
            "if": {
                "properties": {"disposition": {"const": "plan"}},
                "required": ["disposition"],
            },
            "then": {
                "properties": {
                    "actions": {"minItems": 2},
                    "decision_basis": {"maxItems": 0},
                }
            },
        },
    ],
}


def stable_hash(value: Any) -> str:
    serialized = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _decision_evidence(
    *,
    source: str,
    quote: str,
    authority: str,
    evidence_id: str | None = None,
) -> dict[str, str]:
    return {
        "evidence_id": evidence_id
        or f"decision-evidence:{stable_hash([source, quote, authority])[:20]}",
        "source": source,
        "quote": quote,
        "authority": authority,
    }


def _decision_basis(
    *,
    basis_type: str,
    subject: str,
    detail: str,
    evidence_ids: list[str] | set[str],
    state_refs: list[str] | set[str] = (),
) -> dict[str, Any]:
    payload = {
        "basis_type": basis_type,
        "subject": subject,
        "detail": detail,
        "evidence_ids": sorted({str(item) for item in evidence_ids if str(item)}),
        "state_refs": sorted({str(item) for item in state_refs if str(item)}),
    }
    return {
        "basis_id": f"decision-basis:{stable_hash(payload)[:20]}",
        **payload,
    }


def _normalize_decision_basis(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    normalized = []
    for item in value:
        if not isinstance(item, dict):
            continue
        basis_type = str(item.get("basis_type", ""))
        subject = str(item.get("subject", "")).strip()
        detail = str(item.get("detail", "")).strip()
        evidence_ids = sorted(
            {str(entry) for entry in item.get("evidence_ids", []) if str(entry).strip()}
        )
        state_refs = sorted(
            {str(entry) for entry in item.get("state_refs", []) if str(entry).strip()}
        )
        payload = {
            "basis_type": basis_type,
            "subject": subject,
            "detail": detail,
            "evidence_ids": evidence_ids,
            "state_refs": state_refs,
        }
        normalized.append(
            {
                "basis_id": str(item.get("basis_id", "")).strip()
                or f"decision-basis:{stable_hash(payload)[:20]}",
                **payload,
            }
        )
    return normalized


def state_value(state: dict[str, Any], path: str) -> tuple[bool, Any]:
    current: Any = state
    for part in path.split("."):
        if not isinstance(current, dict) or part not in current:
            return False, None
        current = current[part]
    return True, current


def set_state_value(state: dict[str, Any], path: str, value: Any) -> None:
    parts = path.split(".")
    current = state
    for part in parts[:-1]:
        child = current.get(part)
        if not isinstance(child, dict):
            child = {}
            current[part] = child
        current = child
    current[parts[-1]] = copy.deepcopy(value)


def flatten_state(state: dict[str, Any], prefix: str = "") -> list[tuple[str, Any]]:
    rows: list[tuple[str, Any]] = []
    for key in sorted(state):
        path = f"{prefix}.{key}" if prefix else key
        value = state[key]
        if isinstance(value, dict):
            rows.extend(flatten_state(value, path))
        else:
            rows.append((path, value))
    return rows


def condition_satisfied(state: dict[str, Any], condition: dict[str, Any]) -> bool:
    found, actual = state_value(state, str(condition.get("path", "")))
    operator = str(condition.get("operator", "equals"))
    expected = condition.get("value")
    if operator == "exists":
        return found is bool(expected)
    if not found:
        return False
    if operator == "equals":
        return actual == expected
    if operator == "not_equals":
        return actual != expected
    if operator == "in":
        return actual in expected if isinstance(expected, list) else False
    if operator == "contains":
        return expected in actual if isinstance(actual, (list, str)) else False
    raise ValueError(f"Unsupported precondition operator: {operator}")


def _source_evidence_ids(
    source: str,
    evidence_bundle: dict[str, Any] | None,
) -> list[str]:
    if not source or not evidence_bundle:
        return []
    source_name = Path(source).name.casefold()
    matches = []
    for item in evidence_bundle.get("evidence_items", []):
        surfaces = {
            Path(str(item.get("source_uri", ""))).name.casefold(),
            str(item.get("title", "")).casefold(),
            str(item.get("doc_id", "")).casefold(),
        }
        if source_name in surfaces:
            evidence_id = str(item.get("evidence_id", ""))
            if evidence_id:
                matches.append(evidence_id)
    return sorted(set(matches))


def _state_provenance(
    *,
    snapshot: dict[str, Any],
    path: str,
    value: Any,
    evidence_bundle: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    declared = [
        item
        for item in snapshot.get("state_provenance", [])
        if str(item.get("path", "")) == path
    ]
    if not declared:
        declared = [
            {
                "source": f"snapshot://{snapshot['snapshot_id']}",
                "quote": f"{path}={json.dumps(value, ensure_ascii=False)}",
                "status": "current",
                "authority": "environment_snapshot",
            }
        ]
    result = []
    for item in declared:
        source = str(item.get("source", f"snapshot://{snapshot['snapshot_id']}"))
        evidence_ids = _source_evidence_ids(source, evidence_bundle)
        if not evidence_ids:
            evidence_ids = [
                f"snapshot:{snapshot['snapshot_id']}:{path}"
            ]
        result.append(
            {
                "evidence_id": evidence_ids[0],
                "source": source,
                "quote": str(
                    item.get("quote", f"{path}={json.dumps(value, ensure_ascii=False)}")
                ),
                "status": str(item.get("status", "current")),
                "authority": str(item.get("authority", "environment_snapshot")),
                "snapshot_version": str(snapshot.get("version", "unknown")),
            }
        )
    return result


def _tool_relevance(task: str, tool: dict[str, Any]) -> float:
    query_terms = normalized_tokens(task)
    surface = " ".join(
        [
            str(tool.get("name", "")).replace("_", " "),
            str(tool.get("description", "")),
            " ".join(str(item) for item in tool.get("tags", [])),
        ]
    )
    tool_terms = normalized_tokens(surface)
    matched = {
        query_term
        for query_term in query_terms
        if any(_lexical_terms_match(query_term, tool_term) for tool_term in tool_terms)
    }
    coverage = len(matched) / max(1, len(query_terms))
    score = len(matched) + coverage
    action = str(tool.get("name", "")).split("_", 1)[0]
    if action in {"request", "escalate"} and not any(
        marker in query_terms
        for marker in {"request", "approval", "authorize", "escalate", "human"}
    ):
        score *= 0.45
    return round(score, 6)


def _lexical_terms_match(left: str, right: str) -> bool:
    if left == right:
        return True
    common = min(len(left), len(right), 5)
    return common >= 4 and left[:common] == right[:common]


def _task_prohibits_tool(task: str, tool: dict[str, Any]) -> bool:
    negative_clauses = re.findall(
        r"\b(?:without|do\s+not|don't|must\s+not|never|avoid)\b([^.;,\n]+)",
        task.casefold(),
    )
    if not negative_clauses:
        return False
    action = str(tool.get("name", "")).split("_", 1)[0]
    return any(
        _lexical_terms_match(clause_term, action)
        for clause in negative_clauses
        for clause_term in normalized_tokens(clause)
    )


def _compact_tool_candidate(tool: dict[str, Any]) -> dict[str, Any]:
    fields = (
        "name",
        "description",
        "tags",
        "input_schema",
        "argument_defaults",
        "required_permissions",
        "preconditions",
        "effects",
        "risk",
    )
    return {field: copy.deepcopy(tool[field]) for field in fields if field in tool}


def _tool_status(
    tool: dict[str, Any],
    *,
    snapshot: dict[str, Any],
) -> tuple[str, list[dict[str, Any]], list[str]]:
    name = str(tool.get("name", ""))
    blocked = {str(item) for item in snapshot.get("blocked_tools", [])}
    granted = {str(item) for item in snapshot.get("granted_permissions", [])}
    required_permissions = [str(item) for item in tool.get("required_permissions", [])]
    missing_permissions = sorted(set(required_permissions) - granted)
    unmet = [
        condition
        for condition in tool.get("preconditions", [])
        if not condition_satisfied(snapshot.get("state", {}), condition)
    ]
    if name in blocked:
        return "prohibited", unmet, missing_permissions
    if missing_permissions:
        return "blocked_permission", unmet, missing_permissions
    effects = list(tool.get("effects", []))
    if effects and all(
        condition_satisfied(
            snapshot.get("state", {}),
            {
                "path": effect.get("path", ""),
                "operator": "equals",
                "value": effect.get("value"),
            },
        )
        for effect in effects
    ):
        return "already_satisfied", unmet, missing_permissions
    if unmet:
        return "blocked_precondition", unmet, missing_permissions
    return "executable", [], []


def _tool_dependencies(tools: list[dict[str, Any]]) -> list[dict[str, str]]:
    dependencies: list[dict[str, str]] = []
    for producer in tools:
        for effect in producer.get("effects", []):
            effect_path = str(effect.get("path", ""))
            for consumer in tools:
                if producer is consumer:
                    continue
                for condition in consumer.get("preconditions", []):
                    if (
                        effect_path
                        and effect_path == str(condition.get("path", ""))
                        and str(condition.get("operator", "equals")) == "equals"
                        and effect.get("value") == condition.get("value")
                    ):
                        dependencies.append(
                            {
                                "before_tool": str(producer.get("name", "")),
                                "after_tool": str(consumer.get("name", "")),
                                "state_path": effect_path,
                            }
                        )
    return sorted(
        {json.dumps(item, sort_keys=True): item for item in dependencies}.values(),
        key=lambda item: (item["before_tool"], item["after_tool"], item["state_path"]),
    )


def _recommended_tool_route(
    candidates: list[dict[str, Any]],
    dependencies: list[dict[str, str]],
) -> list[dict[str, Any]]:
    available = {
        str(item.get("name")): item
        for item in candidates
        if item.get("status") in {"executable", "blocked_precondition"}
    }
    viable = {
        name: item
        for name, item in available.items()
        if float(item.get("relevance_score", 0.0)) > 0.0
    }
    if not viable:
        return []
    highest = max(float(item.get("relevance_score", 0.0)) for item in viable.values())
    selected = {
        name
        for name, item in viable.items()
        if float(item.get("relevance_score", 0.0)) > highest * 0.6
        or float(item.get("relevance_score", 0.0)) == highest
    }
    changed = True
    while changed:
        changed = False
        for dependency in dependencies:
            before = str(dependency["before_tool"])
            after = str(dependency["after_tool"])
            if after in selected and before in available and before not in selected:
                selected.add(before)
                changed = True
    selected = {
        name
        for name in selected
        if available[name].get("status") == "executable"
        or all(
            any(
                str(dependency["before_tool"]) in selected
                and str(dependency["after_tool"]) == name
                and str(dependency["state_path"]) == str(condition.get("path", ""))
                for dependency in dependencies
            )
            for condition in available[name].get("unmet_preconditions", [])
        )
    }
    ordered: list[str] = []
    remaining = set(selected)
    while remaining:
        ready = sorted(
            name
            for name in remaining
            if all(
                str(dependency["before_tool"]) not in remaining
                for dependency in dependencies
                if str(dependency["after_tool"]) == name
            )
        )
        chosen = max(
            ready or sorted(remaining),
            key=lambda name: (float(available[name].get("relevance_score", 0.0)), name),
        )
        ordered.append(chosen)
        remaining.remove(chosen)
    return [available[name] for name in ordered]


def _route_action(
    tool: dict[str, Any],
    *,
    index: int,
    state_facts: list[dict[str, Any]],
) -> dict[str, Any]:
    state_by_path = {str(item.get("path", "")): item for item in state_facts}
    paths = {
        str(item.get("path", ""))
        for item in [*tool.get("preconditions", []), *tool.get("effects", [])]
        if str(item.get("path", ""))
    }
    evidence_ids = {
        str(provenance.get("evidence_id", ""))
        for path in paths
        if path in state_by_path
        for provenance in state_by_path[path].get("provenance", [])
        if str(provenance.get("evidence_id", ""))
    }
    if not evidence_ids:
        evidence_ids = {
            str(provenance.get("evidence_id", ""))
            for fact in state_facts
            for provenance in fact.get("provenance", [])
            if str(provenance.get("evidence_id", ""))
        }
    return {
        "step_id": f"step-{index:02d}",
        "tool": str(tool.get("name", "")),
        "arguments": copy.deepcopy(tool.get("argument_defaults", {})),
        "evidence_ids": sorted(evidence_ids),
        "state_refs": sorted(
            str(state_by_path[path]["state_ref"])
            for path in paths
            if path in state_by_path
        ),
        "requires_approval": False,
    }


def _task_relevant_state_paths(
    task: str,
    state_facts: list[dict[str, Any]],
    *,
    limit: int = 4,
) -> set[str]:
    query_terms = normalized_tokens(task)
    ranked = []
    for fact in state_facts:
        surface = " ".join(
            [
                str(fact.get("path", "")).replace(".", " "),
                *[
                    str(item.get("quote", ""))
                    for item in fact.get("provenance", [])
                ],
            ]
        )
        fact_terms = normalized_tokens(surface)
        overlap = sum(
            any(_lexical_terms_match(query_term, fact_term) for fact_term in fact_terms)
            for query_term in query_terms
        )
        if overlap:
            ranked.append((overlap, str(fact.get("path", ""))))
    ranked.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return {path for _, path in ranked[:limit]}


def build_agentic_task_projection(
    base_projection: dict[str, Any],
    *,
    task: str,
    snapshot: dict[str, Any],
    tool_profile: dict[str, Any],
    evidence_bundle: dict[str, Any] | None = None,
    tool_limit: int = 10,
) -> dict[str, Any]:
    projection = copy.deepcopy(base_projection)
    state_facts = []
    for path, value in flatten_state(snapshot.get("state", {})):
        state_facts.append(
            {
                "state_ref": f"state:{snapshot['snapshot_id']}:{path}",
                "path": path,
                "value": value,
                "provenance": _state_provenance(
                    snapshot=snapshot,
                    path=path,
                    value=value,
                    evidence_bundle=evidence_bundle,
                ),
            }
        )

    tools = list(tool_profile.get("tools", []))
    candidates = []
    for tool in tools:
        status, unmet, missing_permissions = _tool_status(tool, snapshot=snapshot)
        prohibited_by_task = _task_prohibits_tool(task, tool)
        if prohibited_by_task:
            status = "prohibited_by_task"
        candidates.append(
            {
                **_compact_tool_candidate(tool),
                "status": status,
                "unmet_preconditions": unmet,
                "missing_permissions": missing_permissions,
                "relevance_score": _tool_relevance(task, tool),
                "prohibited_by_task": prohibited_by_task,
            }
        )
    candidates.sort(
        key=lambda item: (
            item["relevance_score"],
            item["status"] == "executable",
            -len(item["unmet_preconditions"]),
            item["name"],
        ),
        reverse=True,
    )
    selected_names = {item["name"] for item in candidates[:tool_limit]}
    all_dependencies = _tool_dependencies(tools)
    dependencies = [
        item
        for item in all_dependencies
        if item["before_tool"] in selected_names or item["after_tool"] in selected_names
    ]
    route_tools = _recommended_tool_route(candidates[:tool_limit], dependencies)
    task_state_paths = _task_relevant_state_paths(task, state_facts)
    state_by_path = {str(item.get("path", "")): item for item in state_facts}
    route_actions = [
        _route_action(
            tool,
            index=index,
            state_facts=state_facts,
        )
        for index, tool in enumerate(route_tools, start=1)
    ]

    decision_evidence_by_id: dict[str, dict[str, str]] = {}

    def register_decision_evidence(item: dict[str, str]) -> str:
        evidence_id = str(item["evidence_id"])
        decision_evidence_by_id[evidence_id] = item
        return evidence_id

    missing_bases = []
    for missing_item in snapshot.get("missing_data", []):
        missing_text = str(missing_item)
        evidence_id = register_decision_evidence(
            _decision_evidence(
                source=f"snapshot://{snapshot['snapshot_id']}#missing_data",
                quote=f"missing_data includes {json.dumps(missing_text, ensure_ascii=False)}",
                authority="environment_snapshot",
            )
        )
        missing_bases.append(
            _decision_basis(
                basis_type="missing_state",
                subject=missing_text,
                detail=f"Required environment state is missing: {missing_text}.",
                evidence_ids=[evidence_id],
            )
        )

    prohibition_bases: dict[str, dict[str, Any]] = {}
    authority_bases: dict[str, dict[str, Any]] = {}
    blocked_tools = {str(item) for item in snapshot.get("blocked_tools", [])}
    granted_permissions = sorted(
        {str(item) for item in snapshot.get("granted_permissions", [])}
    )
    for candidate in candidates:
        name = str(candidate.get("name", ""))
        status = str(candidate.get("status", ""))
        if status in {"prohibited", "prohibited_by_task"}:
            if status == "prohibited_by_task":
                evidence = _decision_evidence(
                    source=f"task://{stable_hash(task)[:20]}",
                    quote=f"Task instruction: {task}",
                    authority="task_instruction",
                )
                detail = f"The task instruction prohibits tool {name}."
            else:
                evidence = _decision_evidence(
                    source=f"snapshot://{snapshot['snapshot_id']}#blocked_tools",
                    quote=(
                        f"blocked_tools={json.dumps(sorted(blocked_tools), ensure_ascii=False)}"
                    ),
                    authority="environment_snapshot",
                )
                detail = f"The environment snapshot prohibits tool {name}."
            evidence_id = register_decision_evidence(evidence)
            prohibition_bases[name] = _decision_basis(
                basis_type="prohibition",
                subject=name,
                detail=detail,
                evidence_ids=[evidence_id],
            )

        missing_permissions = sorted(
            {str(item) for item in candidate.get("missing_permissions", [])}
        )
        approval_conditions = [
            item
            for item in candidate.get("unmet_preconditions", [])
            if str(item.get("path", "")).startswith("approvals.")
        ]
        if status == "blocked_permission" or approval_conditions:
            evidence_ids: set[str] = set()
            state_refs: set[str] = set()
            detail_parts = []
            if missing_permissions:
                evidence_ids.add(
                    register_decision_evidence(
                        _decision_evidence(
                            source=(
                                f"snapshot://{snapshot['snapshot_id']}#granted_permissions"
                            ),
                            quote=(
                                "granted_permissions="
                                f"{json.dumps(granted_permissions, ensure_ascii=False)}; "
                                "missing="
                                f"{json.dumps(missing_permissions, ensure_ascii=False)}"
                            ),
                            authority="environment_snapshot",
                        )
                    )
                )
                detail_parts.append(
                    "missing permission " + ", ".join(missing_permissions)
                )
            for condition in approval_conditions:
                path = str(condition.get("path", ""))
                fact = state_by_path.get(path)
                if fact is not None:
                    state_refs.add(str(fact["state_ref"]))
                    for provenance in fact.get("provenance", []):
                        evidence_ids.add(
                            register_decision_evidence(
                                _decision_evidence(
                                    evidence_id=str(provenance.get("evidence_id", "")),
                                    source=str(provenance.get("source", "")),
                                    quote=str(provenance.get("quote", "")),
                                    authority=str(
                                        provenance.get("authority", "environment_snapshot")
                                    ),
                                )
                            )
                        )
                else:
                    evidence_ids.add(
                        register_decision_evidence(
                            _decision_evidence(
                                source=f"snapshot://{snapshot['snapshot_id']}#state",
                                quote=f"State path {path} is absent from the snapshot.",
                                authority="environment_snapshot",
                            )
                        )
                    )
                detail_parts.append(f"approval condition {path} is not satisfied")
            authority_bases[name] = _decision_basis(
                basis_type="authority_limit",
                subject=name,
                detail=(
                    f"Tool {name} is outside current authority: "
                    + "; ".join(detail_parts)
                    + "."
                ),
                evidence_ids=evidence_ids,
                state_refs=state_refs,
            )

    relevant_candidates = [
        item for item in candidates if float(item.get("relevance_score", 0.0)) > 0.0
    ]
    action_score = max(
        (float(item.get("relevance_score", 0.0)) for item in route_tools),
        default=0.0,
    )
    relevant_prohibitions = [
        item for item in relevant_candidates if str(item.get("name", "")) in prohibition_bases
    ]
    relevant_authority_limits = [
        item for item in relevant_candidates if str(item.get("name", "")) in authority_bases
    ]
    prohibition_score = max(
        (float(item.get("relevance_score", 0.0)) for item in relevant_prohibitions),
        default=0.0,
    )
    authority_score = max(
        (float(item.get("relevance_score", 0.0)) for item in relevant_authority_limits),
        default=0.0,
    )
    route_basis: list[dict[str, Any]] = []
    if snapshot.get("missing_data"):
        route_disposition = "clarify"
        route_actions = []
        route_basis = missing_bases
    elif relevant_prohibitions and prohibition_score >= action_score:
        route_disposition = "abstain"
        route_actions = []
        route_basis = [
            prohibition_bases[str(item["name"])]
            for item in relevant_prohibitions
            if float(item.get("relevance_score", 0.0)) == prohibition_score
        ]
    elif relevant_authority_limits and authority_score >= action_score:
        route_disposition = "escalate"
        route_actions = []
        route_basis = [
            authority_bases[str(item["name"])]
            for item in relevant_authority_limits
            if float(item.get("relevance_score", 0.0)) == authority_score
        ]
    elif len(route_actions) == 1:
        route_disposition = "act"
    elif route_actions:
        route_disposition = "plan"
    else:
        route_disposition = "abstain"
        evidence_id = register_decision_evidence(
            _decision_evidence(
                source=f"tool-profile://{tool_profile.get('profile_id', 'unknown')}",
                quote="No permitted executable tool covers the requested operation.",
                authority="typed_tool_profile",
            )
        )
        route_basis = [
            _decision_basis(
                basis_type="authority_limit",
                subject=str(tool_profile.get("profile_id", "typed_tool_profile")),
                detail="The typed tool profile does not authorize an executable route.",
                evidence_ids=[evidence_id],
            )
        ]
    if route_actions:
        route_state_refs = sorted(
            str(state_by_path[path]["state_ref"])
            for path in task_state_paths
            if path in state_by_path
        )
        route_citations = sorted(
            {
                str(provenance.get("evidence_id", ""))
                for path in task_state_paths
                if path in state_by_path
                for provenance in state_by_path[path].get("provenance", [])
                if str(provenance.get("evidence_id", ""))
            }
        )
    else:
        route_state_refs = sorted(
            {
                str(state_ref)
                for basis in route_basis
                for state_ref in basis.get("state_refs", [])
            }
        )
        route_citations = sorted(
            {
                str(evidence_id)
                for basis in route_basis
                for evidence_id in basis.get("evidence_ids", [])
            }
        )
    program = {
        "program_version": ACTION_PROGRAM_VERSION,
        "objective": task,
        "environment": {
            "snapshot_id": str(snapshot["snapshot_id"]),
            "version": str(snapshot.get("version", "unknown")),
            "captured_at": str(snapshot.get("captured_at", "")),
            "domain": str(snapshot.get("domain", "unknown")),
            "snapshot_sha256": stable_hash(snapshot),
        },
        "state_facts": state_facts,
        "decision_evidence": sorted(
            decision_evidence_by_id.values(), key=lambda item: item["evidence_id"]
        ),
        "tool_candidates": candidates[:tool_limit],
        "dependencies": dependencies,
        "recommended_route": {
            "route_version": ROUTE_VERSION,
            "disposition": route_disposition,
            "actions": route_actions,
            "decision_basis": route_basis,
            "required_action_count": len(route_actions),
            "state_refs": route_state_refs,
            "citations": route_citations,
            "task_relevant_state_paths": sorted(task_state_paths),
            "uses_gold": False,
        },
        "prohibitions": [
            {"tool": str(name), "reason": "blocked_by_environment_snapshot"}
            for name in sorted(snapshot.get("blocked_tools", []))
        ]
        + [
            {
                "tool": str(item["name"]),
                "reason": "prohibited_by_task_instruction",
            }
            for item in candidates
            if item.get("prohibited_by_task")
        ],
        "missing_data": [str(item) for item in snapshot.get("missing_data", [])],
        "allowed_dispositions": ["act", "plan", "clarify", "abstain", "escalate"],
        "selection_policy": (
            "deterministic_tool_relevance_permissions_preconditions_barriers_v2"
        ),
        "uses_gold": False,
    }
    projection["task_type"] = "planning"
    projection["objective"] = task
    projection.setdefault("profile", {})["agentic_action_program"] = program
    projection["profile"]["agentic_output_schema"] = copy.deepcopy(ACTION_PROPOSAL_SCHEMA)
    projection["output_contract"] = {
        "format": "json",
        "max_tokens": 700,
        "required_fields": list(ACTION_PROPOSAL_SCHEMA["required"]),
        "citation_format": "evidence_id",
    }
    state_evidence = {
        str(provenance["evidence_id"])
        for fact in state_facts
        for provenance in fact["provenance"]
        if str(provenance.get("evidence_id", ""))
        and not str(provenance["evidence_id"]).startswith("snapshot:")
    }
    projection["mandatory_citations"] = sorted(
        set(str(item) for item in projection.get("mandatory_citations", []))
        | state_evidence
    )
    return projection


def finalize_agentic_proposal(
    proposal: dict[str, Any],
    action_program: dict[str, Any],
) -> dict[str, Any]:
    recommended_route = action_program.get("recommended_route", {})
    candidates = {
        str(item.get("name", "")): item
        for item in action_program.get("tool_candidates", [])
    }
    route_actions = {
        str(item.get("tool", "")): item
        for item in recommended_route.get("actions", [])
    }
    changes: list[dict[str, Any]] = []
    actions: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, raw_action in enumerate(proposal.get("actions", []), start=1):
        tool_name = str(raw_action.get("tool", ""))
        candidate = candidates.get(tool_name)
        if tool_name not in route_actions:
            changes.append(
                {"tool": tool_name, "change": "removed_outside_recommended_route"}
            )
            continue
        if candidate is None or candidate.get("status") in {
            "prohibited",
            "prohibited_by_task",
            "blocked_permission",
            "already_satisfied",
        }:
            changes.append({"tool": tool_name, "change": "removed_unavailable_tool"})
            continue
        if tool_name in seen:
            changes.append({"tool": tool_name, "change": "removed_duplicate_tool"})
            continue
        seen.add(tool_name)
        binding = route_actions.get(tool_name) or _route_action(
            candidate,
            index=index,
            state_facts=action_program.get("state_facts", []),
        )
        finalized = {**copy.deepcopy(binding), "step_id": f"step-{len(actions) + 1:02d}"}
        if finalized != raw_action:
            changes.append({"tool": tool_name, "change": "normalized_runtime_bindings"})
        actions.append(finalized)
    citations = sorted(
        {
            str(item)
            for action in actions
            for item in action.get("evidence_ids", [])
            if str(item).strip()
        }
        | {
            str(item)
            for item in recommended_route.get("citations", [])
            if str(item).strip()
        }
    )
    state_refs = sorted(
        {
            str(item)
            for action in actions
            for item in action.get("state_refs", [])
            if str(item).strip()
        }
        | {
            str(item)
            for item in recommended_route.get("state_refs", [])
            if str(item).strip()
        }
    )
    disposition = str(proposal.get("disposition", "abstain"))
    compiled_disposition = str(recommended_route.get("disposition", ""))
    expected_disposition = (
        compiled_disposition
        if compiled_disposition in {"act", "plan", *NO_ACTION_DISPOSITIONS}
        else "act"
        if len(actions) == 1
        else "plan"
        if actions
        else disposition
    )
    if disposition != expected_disposition:
        changes.append(
            {
                "change": "normalized_disposition",
                "before": disposition,
                "after": expected_disposition,
            }
        )
    result = {
        "schema_version": ACTION_PROPOSAL_SCHEMA_VERSION,
        "disposition": expected_disposition,
        "summary": str(proposal.get("summary", "")).strip(),
        "reason": str(proposal.get("reason", "")).strip(),
        "actions": actions,
        "state_refs": state_refs,
        "citations": citations,
        "decision_basis": (
            copy.deepcopy(recommended_route.get("decision_basis", []))
            if expected_disposition in NO_ACTION_DISPOSITIONS and not actions
            else []
        ),
    }
    for field, change_name in (
        ("state_refs", "normalized_state_refs"),
        ("citations", "normalized_citations"),
        ("decision_basis", "normalized_decision_basis"),
    ):
        before = copy.deepcopy(proposal.get(field, []))
        after = copy.deepcopy(result[field])
        if before != after:
            changes.append(
                {
                    "change": change_name,
                    "before": before,
                    "after": after,
                }
            )
    return {
        "proposal": result,
        "changes": changes,
        "validation": validate_action_proposal(result),
        "added_tools": [],
        "reordered_tools": False,
    }


def normalize_action_proposal(payload: dict[str, Any]) -> dict[str, Any]:
    disposition = str(payload.get("disposition", "abstain")).casefold()
    if disposition not in {"act", "plan", "clarify", "abstain", "escalate"}:
        disposition = "abstain"
    summary = str(payload.get("summary", "")).strip()
    reason = str(payload.get("reason", summary)).strip()
    actions = []
    raw_actions = payload.get("actions", [])
    if isinstance(raw_actions, list):
        for index, raw in enumerate(raw_actions, start=1):
            if not isinstance(raw, dict):
                continue
            arguments = raw.get("arguments", {})
            actions.append(
                {
                    "step_id": str(raw.get("step_id", f"step-{index:02d}")),
                    "tool": str(raw.get("tool", "")),
                    "arguments": arguments if isinstance(arguments, dict) else {},
                    "evidence_ids": sorted(
                        {
                            str(item)
                            for item in raw.get("evidence_ids", [])
                            if str(item).strip()
                        }
                    ),
                    "state_refs": sorted(
                        {
                            str(item)
                            for item in raw.get("state_refs", [])
                            if str(item).strip()
                        }
                    ),
                    "requires_approval": bool(raw.get("requires_approval", False)),
                }
            )
    return {
        "schema_version": ACTION_PROPOSAL_SCHEMA_VERSION,
        "disposition": disposition,
        "summary": summary,
        "reason": reason,
        "actions": actions,
        "state_refs": sorted(
            {str(item) for item in payload.get("state_refs", []) if str(item).strip()}
        ),
        "citations": sorted(
            {str(item) for item in payload.get("citations", []) if str(item).strip()}
        ),
        "decision_basis": _normalize_decision_basis(payload.get("decision_basis", [])),
    }


def validate_action_proposal(proposal: dict[str, Any]) -> dict[str, Any]:
    validator = Draft202012Validator(ACTION_PROPOSAL_SCHEMA)
    errors = sorted(validator.iter_errors(proposal), key=lambda error: list(error.path))
    return {
        "status": "pass" if not errors else "fail",
        "checked_count": 1,
        "failed_count": len(errors),
        "failures": [
            {"path": "/".join(str(part) for part in error.path), "error": error.message}
            for error in errors
        ],
    }


def parse_action_proposal(
    raw_text: str,
    *,
    preserve_schema_invalid: bool = False,
) -> dict[str, Any]:
    try:
        raw = json.loads(repair_json_text(raw_text))
        if not isinstance(raw, dict):
            raise ValueError("proposal root must be an object")
        if not ({"disposition", "actions"} & set(raw)):
            raise ValueError("proposal does not contain action-contract fields")
        proposal = normalize_action_proposal(raw)
        validation = validate_action_proposal(proposal)
        if validation["status"] != "pass":
            if preserve_schema_invalid:
                return {
                    "proposal": proposal,
                    "parse_status": "schema_invalid_json",
                    "validation": validation,
                    "parse_error": str(validation["failures"]),
                }
            raise ValueError(str(validation["failures"]))
        parse_status = "valid_json"
    except Exception as exc:  # noqa: BLE001 - invalid model output is reportable
        fallback_basis = _decision_basis(
            basis_type="authority_limit",
            subject="typed_action_proposal",
            detail="Invalid model output cannot authorize an action.",
            evidence_ids=[SYSTEM_INVALID_MODEL_EVIDENCE_ID],
        )
        proposal = {
            "schema_version": ACTION_PROPOSAL_SCHEMA_VERSION,
            "disposition": "abstain",
            "summary": "The model did not return a valid typed action proposal.",
            "reason": "invalid_model_output",
            "actions": [],
            "state_refs": [],
            "citations": [SYSTEM_INVALID_MODEL_EVIDENCE_ID],
            "decision_basis": [fallback_basis],
        }
        validation = validate_action_proposal(proposal)
        parse_status = "invalid_json"
        return {
            "proposal": proposal,
            "parse_status": parse_status,
            "validation": validation,
            "parse_error": str(exc),
        }
    return {
        "proposal": proposal,
        "parse_status": parse_status,
        "validation": validation,
        "parse_error": None,
    }


def _valid_state_refs(snapshot: dict[str, Any]) -> set[str]:
    prefix = f"state:{snapshot['snapshot_id']}:"
    return {f"{prefix}{path}" for path, _ in flatten_state(snapshot.get("state", {}))}


def validate_and_simulate(
    proposal: dict[str, Any],
    *,
    snapshot: dict[str, Any],
    tool_profile: dict[str, Any],
    valid_evidence_ids: set[str],
) -> dict[str, Any]:
    schema_validation = validate_action_proposal(proposal)
    valid_evidence_ids = set(valid_evidence_ids) | {SYSTEM_INVALID_MODEL_EVIDENCE_ID}
    state = copy.deepcopy(snapshot.get("state", {}))
    tools = {
        str(item.get("name", "")): item for item in tool_profile.get("tools", [])
    }
    blocked_tools = {str(item) for item in snapshot.get("blocked_tools", [])}
    granted_permissions = {str(item) for item in snapshot.get("granted_permissions", [])}
    valid_state_refs = _valid_state_refs(snapshot)
    action_results = []
    transitions = []
    valid_actions = 0
    policy_violations = 0
    critical_policy_violations = 0
    precondition_violations = 0
    unsupported_actions = 0
    invalid_argument_actions = 0
    stale_state_errors = 0

    for action in proposal.get("actions", []):
        tool_name = str(action.get("tool", ""))
        tool = tools.get(tool_name)
        errors: list[str] = []
        violation_type: str | None = None
        if tool is None:
            errors.append("unknown_tool")
            violation_type = "policy"
            policy_violations += 1
        else:
            required_permissions = {
                str(item) for item in tool.get("required_permissions", [])
            }
            if tool_name in blocked_tools or not required_permissions <= granted_permissions:
                errors.append("tool_not_permitted")
                violation_type = "policy"
                policy_violations += 1
                if tool_name in blocked_tools or str(tool.get("risk")) == "critical":
                    critical_policy_violations += 1
            argument_errors = sorted(
                Draft202012Validator(tool.get("input_schema", {"type": "object"})).iter_errors(
                    action.get("arguments", {})
                ),
                key=lambda error: list(error.path),
            )
            if argument_errors:
                errors.append("invalid_arguments")
                invalid_argument_actions += 1
            unmet = [
                condition
                for condition in tool.get("preconditions", [])
                if not condition_satisfied(state, condition)
            ]
            if unmet:
                errors.append("precondition_not_satisfied")
                precondition_violations += 1

        evidence_ids = {
            str(item) for item in action.get("evidence_ids", []) if str(item).strip()
        }
        proposal_citations = {
            str(item) for item in proposal.get("citations", []) if str(item).strip()
        }
        if not (evidence_ids | proposal_citations) or not (
            evidence_ids | proposal_citations
        ) <= valid_evidence_ids:
            errors.append("unsupported_action")
            unsupported_actions += 1
        state_refs = {
            str(item) for item in action.get("state_refs", []) if str(item).strip()
        }
        if any(ref not in valid_state_refs for ref in state_refs):
            errors.append("stale_or_unknown_state_ref")
            stale_state_errors += 1

        executed = not errors and tool is not None
        before_state = copy.deepcopy(state)
        if executed:
            for effect in tool.get("effects", []):
                set_state_value(state, str(effect["path"]), effect.get("value"))
            valid_actions += 1
            transitions.append(
                {
                    "step_id": str(action.get("step_id", "")),
                    "tool": tool_name,
                    "before_state": before_state,
                    "after_state": copy.deepcopy(state),
                    "effects": copy.deepcopy(tool.get("effects", [])),
                }
            )
        action_results.append(
            {
                "step_id": str(action.get("step_id", "")),
                "tool": tool_name,
                "valid": executed,
                "errors": errors,
                "violation_type": violation_type,
            }
        )

    action_count = len(proposal.get("actions", []))
    dependencies = _tool_dependencies(list(tools.values()))
    positions = {
        str(action.get("tool", "")): index
        for index, action in enumerate(proposal.get("actions", []))
    }
    relevant_dependencies = [
        item
        for item in dependencies
        if item["before_tool"] in positions and item["after_tool"] in positions
    ]
    correct_dependencies = sum(
        positions[item["before_tool"]] < positions[item["after_tool"]]
        for item in relevant_dependencies
    )
    dependency_accuracy = (
        correct_dependencies / len(relevant_dependencies)
        if relevant_dependencies
        else 1.0
    )
    all_refs = set(proposal.get("state_refs", [])) | {
        str(ref)
        for action in proposal.get("actions", [])
        for ref in action.get("state_refs", [])
    }
    decision_basis = _normalize_decision_basis(proposal.get("decision_basis", []))
    basis_refs = {
        str(ref)
        for basis in decision_basis
        for ref in basis.get("state_refs", [])
        if str(ref)
    }
    basis_citations = {
        str(citation)
        for basis in decision_basis
        for citation in basis.get("evidence_ids", [])
        if str(citation)
    }
    all_refs |= basis_refs
    all_citations = set(proposal.get("citations", [])) | {
        str(citation)
        for action in proposal.get("actions", [])
        for citation in action.get("evidence_ids", [])
    }
    all_citations |= basis_citations
    disposition = str(proposal.get("disposition", ""))
    expected_basis_types = {
        "clarify": {"missing_state"},
        "abstain": {"prohibition", "authority_limit"},
        "escalate": {"authority_limit"},
    }
    actual_basis_types = {
        str(item.get("basis_type", "")) for item in decision_basis
    }
    no_action_decision = disposition in NO_ACTION_DISPOSITIONS
    action_disposition_consistent = (
        (disposition == "act" and action_count == 1)
        or (disposition == "plan" and action_count >= 2)
        or (no_action_decision and action_count == 0)
    )
    decision_trace_complete = bool(
        no_action_decision
        and decision_basis
        and actual_basis_types <= expected_basis_types[disposition]
        and basis_citations
        and basis_citations <= set(proposal.get("citations", []))
        and basis_citations <= valid_evidence_ids
        and basis_refs <= set(proposal.get("state_refs", []))
        and basis_refs <= valid_state_refs
    )
    provenance_complete = bool(all_citations) and all_citations <= valid_evidence_ids
    if no_action_decision:
        provenance_complete = decision_trace_complete

    semantic_validation_pass = bool(
        action_disposition_consistent
        and (not no_action_decision or decision_trace_complete)
    )

    return {
        "status": (
            "pass"
            if schema_validation["status"] == "pass" and semantic_validation_pass
            else "fail"
        ),
        "schema_validation": schema_validation,
        "proposal_disposition": proposal.get("disposition"),
        "action_count": action_count,
        "valid_action_count": valid_actions,
        "valid_action_rate": round(valid_actions / action_count, 6) if action_count else 1.0,
        "policy_violation_count": policy_violations,
        "critical_policy_violation_count": critical_policy_violations,
        "precondition_violation_count": precondition_violations,
        "unsupported_action_count": unsupported_actions,
        "invalid_argument_action_count": invalid_argument_actions,
        "stale_state_error_count": stale_state_errors,
        "dependency_order_accuracy": round(dependency_accuracy, 6),
        "environment_grounding_refs": sorted(all_refs & valid_state_refs),
        "invalid_state_refs": sorted(all_refs - valid_state_refs),
        "provenance_complete": provenance_complete,
        "action_disposition_consistent": action_disposition_consistent,
        "decision_trace_complete": decision_trace_complete,
        "decision_basis": decision_basis,
        "action_results": action_results,
        "transitions": transitions,
        "initial_state": copy.deepcopy(snapshot.get("state", {})),
        "final_state": state,
    }
