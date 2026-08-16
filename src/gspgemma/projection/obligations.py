from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from gspgemma.paths import PROJECT_ROOT
from gspgemma.resources import obligation_profile_root

PROFILE_ENV = "GSPGEMMA_OBLIGATION_PROFILE"


def normalized(value: str) -> str:
    return " ".join(value.casefold().replace("_", " ").split())


def marker_present(surface: str, markers: list[str]) -> bool:
    return any(normalized(marker) in surface for marker in markers)


@lru_cache(maxsize=16)
def load_obligation_profile(profile_name: str | None = None) -> dict[str, Any]:
    profile_root = obligation_profile_root()
    names = ["default"]
    selected = profile_name or os.environ.get(PROFILE_ENV)
    if selected and selected != "default":
        names.append(selected)
    obligations: dict[str, dict[str, Any]] = {}
    sources = []
    for name in names:
        path = Path(name)
        if not path.suffix:
            path = profile_root / f"{name}.yaml"
        elif not path.is_absolute():
            path = (PROJECT_ROOT / path).resolve()
        payload = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        sources.append(str(path))
        for item in payload.get("obligations", []):
            obligations[str(item["key"])] = dict(item)
    return {
        "version": "obligation-profile-v1",
        "sources": sources,
        "obligations": list(obligations.values()),
    }


def infer_query_obligations(
    query: str,
    *,
    category: str | None = None,
    profile_name: str | None = None,
) -> list[dict[str, str]]:
    profile = load_obligation_profile(profile_name)
    surface = normalized(query)
    matches = [
        {"obligation_key": str(item["key"]), "label": str(item["label"])}
        for item in profile["obligations"]
        if marker_present(surface, [str(value) for value in item.get("query_markers", [])])
    ]
    if not matches and category == "development":
        fallback_keys = {"deliverable", "evidence", "verification", "uncertainty"}
        matches = [
            {"obligation_key": str(item["key"]), "label": str(item["label"])}
            for item in profile["obligations"]
            if str(item["key"]) in fallback_keys
        ]
    return matches


def infer_evidence_obligations(
    text: str,
    *,
    profile_name: str | None = None,
) -> set[str]:
    profile = load_obligation_profile(profile_name)
    surface = normalized(text)
    return {
        str(item["key"])
        for item in profile["obligations"]
        if marker_present(surface, [str(value) for value in item.get("evidence_markers", [])])
    }
