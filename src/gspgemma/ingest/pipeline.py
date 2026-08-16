from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

from gspgemma.paths import reports_root, resolve_project_path
from gspgemma.reports import utc_now
from gspgemma.semantic.pipeline import build_semantic_index

SUPPORTED_EXTENSIONS = {".md", ".txt"}
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")


def stable_id(prefix: str, value: str, length: int = 12) -> str:
    digest = hashlib.sha256(value.encode("utf-8")).hexdigest()[:length]
    return f"{prefix}-{digest}"


def flush_paragraph(
    chunks: list[dict[str, Any]],
    *,
    doc_id: str,
    source_path: Path,
    section_path: list[str],
    lines: list[str],
    start: int | None,
    end: int,
) -> None:
    text = " ".join(line.strip() for line in lines).strip()
    if not text or start is None:
        return
    chunk_no = len(chunks) + 1
    chunks.append(
        {
            "chunk_id": f"{doc_id}-chunk-{chunk_no:03d}",
            "doc_id": doc_id,
            "source_uri": source_path.resolve().as_uri(),
            "title": section_path[0] if section_path else source_path.stem,
            "section_path": list(section_path),
            "modality": "text",
            "span_start": start,
            "span_end": end,
            "text": text,
        }
    )


def chunk_document(path: Path, doc_id: str) -> list[dict[str, Any]]:
    text = path.read_text(encoding="utf-8")
    chunks: list[dict[str, Any]] = []
    section_levels: dict[int, str] = {}
    paragraph_lines: list[str] = []
    paragraph_start: int | None = None
    paragraph_end = 0
    offset = 0

    for raw_line in text.splitlines(keepends=True):
        line = raw_line.rstrip("\r\n")
        line_start = offset
        line_end = offset + len(raw_line)
        offset = line_end

        heading = HEADING_RE.match(line) if path.suffix.lower() == ".md" else None
        if heading:
            flush_paragraph(
                chunks,
                doc_id=doc_id,
                source_path=path,
                section_path=current_section_path(section_levels),
                lines=paragraph_lines,
                start=paragraph_start,
                end=paragraph_end,
            )
            paragraph_lines = []
            paragraph_start = None
            level = len(heading.group(1))
            section_levels = {key: value for key, value in section_levels.items() if key < level}
            section_levels[level] = heading.group(2).strip()
            continue

        if not line.strip():
            flush_paragraph(
                chunks,
                doc_id=doc_id,
                source_path=path,
                section_path=current_section_path(section_levels),
                lines=paragraph_lines,
                start=paragraph_start,
                end=paragraph_end,
            )
            paragraph_lines = []
            paragraph_start = None
            continue

        if paragraph_start is None:
            paragraph_start = line_start
        paragraph_lines.append(line)
        paragraph_end = line_end

    flush_paragraph(
        chunks,
        doc_id=doc_id,
        source_path=path,
        section_path=current_section_path(section_levels),
        lines=paragraph_lines,
        start=paragraph_start,
        end=paragraph_end,
    )
    return chunks


def current_section_path(section_levels: dict[int, str]) -> list[str]:
    return [section_levels[level] for level in sorted(section_levels)]


def build_corpus_index(corpus_dir: Path | str) -> dict[str, Any]:
    root = resolve_project_path(corpus_dir)
    files = sorted(
        path
        for path in root.rglob("*")
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    )
    documents: list[dict[str, Any]] = []
    chunks: list[dict[str, Any]] = []

    for path in files:
        relative = path.relative_to(root).as_posix()
        content = path.read_text(encoding="utf-8")
        doc_id = stable_id("doc", relative)
        doc_chunks = chunk_document(path, doc_id)
        documents.append(
            {
                "doc_id": doc_id,
                "source_uri": path.resolve().as_uri(),
                "relative_path": relative,
                "title": path.stem,
                "sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
                "chunk_count": len(doc_chunks),
            }
        )
        chunks.extend(doc_chunks)

    semantic_index = build_semantic_index({"documents": documents, "chunks": chunks})
    return {
        "schema_version": "gspgemma.corpus-index.v1",
        "generated_at": utc_now(),
        "corpus_dir": root.resolve().as_uri() if root.exists() else str(root),
        "documents": documents,
        "chunks": chunks,
        "semantic_index_version": semantic_index["version"],
        "propositions": semantic_index["propositions"],
        "proposition_relations": semantic_index["relations"],
    }


def default_corpus_index_path() -> Path:
    return reports_root() / "corpus_index.json"
