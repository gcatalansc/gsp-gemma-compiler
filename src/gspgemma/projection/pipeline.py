from __future__ import annotations

from typing import Any


def estimate_tokens(text: str) -> int:
    return max(1, len(text.split()))


def accepted_frames(compilation_bundle: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        frame
        for frame in compilation_bundle.get("frames", [])
        if frame.get("validation_state", {}).get("final_status") == "accepted"
    ]


def build_task_projection(compilation_bundle: dict[str, Any], *, query: str) -> dict[str, Any]:
    frames = accepted_frames(compilation_bundle)
    mandatory_citations: list[str] = []
    injected_blocks: list[dict[str, Any]] = []

    for index, frame in enumerate(frames, start=1):
        supports = frame.get("provenance", {}).get("support", [])
        evidence_ids = [support["evidence_id"] for support in supports]
        mandatory_citations.extend(evidence_ids)
        surface = frame.get("qualifiers", {}).get("surface_text", frame["frame_id"])
        injected_blocks.append(
            {
                "block_id": f"blk-{index:03d}",
                "role": "evidence",
                "tokens": estimate_tokens(surface),
                "source_ref": f"frame://{frame['frame_id']}",
            }
        )

    uncertainty_notes = [
        {
            "frame_id": frame["frame_id"],
            "issue": "flagged",
            "description": "Frame was not accepted by validation.",
        }
        for frame in compilation_bundle.get("frames", [])
        if frame.get("validation_state", {}).get("final_status") != "accepted"
    ]
    uncertainty_notes.extend(
        {
            "frame_id": item["target_node"],
            "issue": "conflicted",
            "description": "; ".join(item.get("notes", [])) or "Conflict surfaced.",
        }
        for item in compilation_bundle.get("uncertainty_map", {}).get("items", [])
    )

    confidence_values = [
        frame.get("epistemic", {}).get("confidence", {}).get("final", 0.0) for frame in frames
    ]
    current_confidence = (
        round(sum(confidence_values) / len(confidence_values), 6) if confidence_values else 0.0
    )

    return {
        "request_id": compilation_bundle["request_id"],
        "task_type": "qa",
        "objective": query,
        "context_plan_ref": f"context://projection/{compilation_bundle['request_id']}",
        "profile": {
            "source": "compiled",
            "accepted_frame_count": len(frames),
            "total_frame_count": len(compilation_bundle.get("frames", [])),
            "require_citations": True,
        },
        "injected_blocks": injected_blocks,
        "mandatory_citations": sorted(set(mandatory_citations)),
        "abstention_policy": {
            "threshold": 0.7,
            "current_confidence": current_confidence,
            "should_abstain": current_confidence < 0.7,
            "abstention_scope": "partial",
        },
        "uncertainty_notes": uncertainty_notes,
        "output_contract": {
            "format": "verdict_with_evidence",
            "max_tokens": 700,
            "required_fields": ["answer", "citations"],
            "citation_format": "evidence_id",
        },
    }
