from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOCK_PATH = PROJECT_ROOT / "upstream.lock.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def archive_path(source: str, temporary_root: Path) -> Path:
    if source.startswith(("https://", "http://")):
        target = temporary_root / "upstream.zip"
        urllib.request.urlretrieve(source, target)  # noqa: S310 - explicit CI source
        return target
    path = Path(source).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Canonical upstream archive not found: {path}")
    return path


def locate_package(extracted_root: Path) -> Path:
    candidates = [
        path.parent
        for path in extracted_root.rglob("HASH_MANIFEST.csv")
        if (path.parent / "core" / "gsp").is_dir()
    ]
    if len(candidates) != 1:
        raise RuntimeError(
            "Archive must contain exactly one upstream_gsp_exact package; "
            f"found {len(candidates)}."
        )
    return candidates[0]


def bootstrap(source: str, target: Path) -> Path:
    lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    expected_manifest = str(lock["hash_manifest_sha256"])
    with tempfile.TemporaryDirectory(prefix="gspgemma-upstream-") as temp:
        temporary_root = Path(temp)
        archive = archive_path(source, temporary_root)
        if not zipfile.is_zipfile(archive):
            raise RuntimeError("Canonical upstream transport must be a ZIP archive.")
        extracted = temporary_root / "extracted"
        with zipfile.ZipFile(archive) as bundle:
            bundle.extractall(extracted)
        package = locate_package(extracted)
        actual_manifest = sha256(package / "HASH_MANIFEST.csv")
        if actual_manifest != expected_manifest:
            raise RuntimeError(
                "Canonical manifest digest mismatch: "
                f"expected={expected_manifest} actual={actual_manifest}"
            )
        if target.exists():
            shutil.rmtree(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(package, target)
    return target.resolve()


def main() -> int:
    parser = argparse.ArgumentParser(description="Provision exact external GSP contracts.")
    parser.add_argument(
        "--source",
        default=os.environ.get("GSPGEMMA_UPSTREAM_ARCHIVE", ""),
        help="Immutable ZIP path or URL. Defaults to GSPGEMMA_UPSTREAM_ARCHIVE.",
    )
    parser.add_argument("--target", required=True, type=Path)
    parser.add_argument("--github-env", type=Path)
    args = parser.parse_args()
    if not args.source:
        parser.error("--source or GSPGEMMA_UPSTREAM_ARCHIVE is required")
    target = bootstrap(args.source, args.target.expanduser().resolve())
    if args.github_env:
        with args.github_env.open("a", encoding="utf-8") as handle:
            handle.write(f"GSPGEMMA_UPSTREAM_ROOT={target.as_posix()}\n")
    print(target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
