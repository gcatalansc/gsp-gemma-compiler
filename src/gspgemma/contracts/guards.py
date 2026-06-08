from __future__ import annotations

from pathlib import Path
from typing import Any

from gspgemma.paths import PROJECT_ROOT, SCHEMA_ROOT


class NonDegradationError(ValueError):
    pass


def find_local_schema_shadows(project_root: Path = PROJECT_ROOT) -> list[Path]:
    upstream_names = {path.name for path in SCHEMA_ROOT.glob("*.schema.json")}
    shadows: list[Path] = []
    for path in project_root.rglob("*.schema.json"):
        if "upstream_gsp_exact" in path.parts:
            continue
        if path.name in upstream_names:
            shadows.append(path)
    return shadows


def assert_no_local_schema_shadows(project_root: Path = PROJECT_ROOT) -> None:
    shadows = find_local_schema_shadows(project_root)
    if shadows:
        names = ", ".join(str(path.relative_to(project_root)) for path in shadows)
        raise NonDegradationError(f"local public schema shadows upstream schema: {names}")


def assert_compilation_frames_have_provenance(bundle: dict[str, Any]) -> None:
    for frame in bundle.get("frames", []):
        support = frame.get("provenance", {}).get("support")
        if not support:
            frame_id = frame.get("frame_id", "<unknown>")
            raise NonDegradationError(f"frame {frame_id} has no provenance.support")


def assert_conflicts_are_surfaced(bundle: dict[str, Any]) -> None:
    frames = bundle.get("frames", [])
    relations = bundle.get("relations", [])
    declares_conflict = any(
        frame.get("epistemic", {}).get("status") == "conflicted"
        or frame.get("validation_state", {}).get("contradiction_status") not in {None, "none"}
        for frame in frames
    )
    declares_conflict = declares_conflict or any(
        relation.get("relation_type") == "contradicts" for relation in relations
    )
    clusters = bundle.get("validation", {}).get("contradiction_clusters", [])
    if declares_conflict and not clusters:
        raise NonDegradationError(
            "bundle declares contradictions but has no contradiction_clusters"
        )


def run_compilation_non_degradation_guards(bundle: dict[str, Any]) -> None:
    assert_compilation_frames_have_provenance(bundle)
    assert_conflicts_are_surfaced(bundle)
