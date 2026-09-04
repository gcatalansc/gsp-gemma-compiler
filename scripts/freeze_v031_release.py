from __future__ import annotations

import argparse
import json
from pathlib import Path

from gspgemma.evaluation.v031_release import freeze_v031_release


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Freeze compact, sanitized v0.3.1 specification-alignment evidence."
    )
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--agentic-report", required=True, type=Path)
    parser.add_argument("--agentic-markdown", required=True, type=Path)
    parser.add_argument("--benchmark-manifest", required=True, type=Path)
    parser.add_argument("--freeze-verification-report", required=True, type=Path)
    parser.add_argument("--alignment-report", required=True, type=Path)
    parser.add_argument("--wheel", required=True, type=Path)
    parser.add_argument("--sdist", required=True, type=Path)
    parser.add_argument("--distribution-audit", required=True, type=Path)
    parser.add_argument("--verification-report", required=True, type=Path)
    parser.add_argument("--clean-clone-verification", required=True, type=Path)
    parser.add_argument("--implementation-commit", required=True)
    args = parser.parse_args()
    manifest = freeze_v031_release(
        output=args.output,
        agentic_report=args.agentic_report,
        agentic_markdown=args.agentic_markdown,
        benchmark_manifest=args.benchmark_manifest,
        freeze_verification_report=args.freeze_verification_report,
        alignment_report=args.alignment_report,
        wheel=args.wheel,
        sdist=args.sdist,
        distribution_audit=args.distribution_audit,
        verification_report=args.verification_report,
        clean_clone_verification=args.clean_clone_verification,
        implementation_commit=args.implementation_commit,
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
