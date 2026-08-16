from __future__ import annotations

import hashlib
import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

from gspgemma.paths import PROJECT_ROOT
from gspgemma.resources import upstream_lock_payload


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def obtain_archive(source: str, temporary_root: Path) -> Path:
    if source.startswith(("https://", "http://")):
        target = temporary_root / "upstream.zip"
        urllib.request.urlretrieve(source, target)  # noqa: S310 - explicit operator source
        return target
    path = Path(source).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Canonical upstream archive not found: {path}")
    return path


def safe_extract(archive: zipfile.ZipFile, target: Path) -> None:
    target_resolved = target.resolve()
    for member in archive.infolist():
        normalized = PurePosixPath(member.filename.replace("\\", "/"))
        if normalized.is_absolute() or ".." in normalized.parts:
            raise RuntimeError(f"Unsafe ZIP member: {member.filename}")
        destination = (target / Path(*normalized.parts)).resolve()
        if target_resolved != destination and target_resolved not in destination.parents:
            raise RuntimeError(f"Unsafe ZIP destination: {member.filename}")
    archive.extractall(target)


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


def bootstrap_upstream(source: str, target: Path | str, *, force: bool = False) -> Path:
    destination = Path(target).expanduser().resolve()
    if destination == PROJECT_ROOT or PROJECT_ROOT in destination.parents:
        raise ValueError(
            "Canonical upstream must remain external to the implementation workspace."
        )
    if destination.exists() and not force:
        raise FileExistsError(f"Target already exists: {destination}")
    lock = upstream_lock_payload()
    expected_manifest = str(lock["hash_manifest_sha256"])
    with tempfile.TemporaryDirectory(prefix="gspgemma-upstream-") as temp:
        temporary_root = Path(temp)
        archive_path = obtain_archive(source, temporary_root)
        if not zipfile.is_zipfile(archive_path):
            raise RuntimeError("Canonical upstream transport must be a ZIP archive.")
        extracted = temporary_root / "extracted"
        with zipfile.ZipFile(archive_path) as archive:
            safe_extract(archive, extracted)
        package = locate_package(extracted)
        actual_manifest = sha256(package / "HASH_MANIFEST.csv")
        if actual_manifest != expected_manifest:
            raise RuntimeError(
                "Canonical manifest digest mismatch: "
                f"expected={expected_manifest} actual={actual_manifest}"
            )
        staged = destination.with_name(f".{destination.name}.staged")
        if staged.exists():
            shutil.rmtree(staged)
        shutil.copytree(package, staged)
        if destination.exists():
            shutil.rmtree(destination)
        staged.replace(destination)
    return destination
