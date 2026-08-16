from __future__ import annotations

import argparse
import json
import zipfile
from pathlib import Path

from gspgemma.contracts.hashes import verify_upstream_hashes
from gspgemma.reports import utc_now
from gspgemma.resources import upstream_lock_payload
from gspgemma.upstream import sha256


def build_asset(upstream_root: Path, output: Path) -> dict[str, object]:
    upstream = upstream_root.expanduser().resolve()
    manifest = upstream / "HASH_MANIFEST.csv"
    lock = upstream_lock_payload()
    actual_manifest = sha256(manifest)
    expected_manifest = str(lock["hash_manifest_sha256"])
    if actual_manifest != expected_manifest:
        raise RuntimeError(
            f"Manifest digest mismatch: expected={expected_manifest} actual={actual_manifest}"
        )
    hash_report = verify_upstream_hashes(manifest, upstream_root=upstream, write=False)
    if hash_report["status"] != "pass":
        raise RuntimeError(json.dumps(hash_report, indent=2, sort_keys=True))
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(item for item in upstream.rglob("*") if item.is_file()):
            archive.write(path, Path("upstream_gsp_exact") / path.relative_to(upstream))
    return {
        "status": "pass",
        "generated_at": utc_now(),
        "upstream_root": str(upstream),
        "asset": str(output.resolve()),
        "asset_sha256": sha256(output),
        "manifest_sha256": actual_manifest,
        "checked_count": hash_report["checked_count"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build a verified external upstream ZIP for a public release asset."
    )
    parser.add_argument("--upstream-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    report = build_asset(args.upstream_root, args.output)
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

