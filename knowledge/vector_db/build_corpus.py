#!/usr/bin/env python3
"""Extract, clean, deduplicate, and chunk the local knowledge corpus."""

from __future__ import annotations

import argparse
import collections
import datetime as dt
import hashlib
import json
import math
import re
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Any


SOURCE_EXTENSIONS = {".md", ".markdown", ".txt", ".pdf"}
SKIP_DIRS = {".git", ".codex", ".agents", "__pycache__", "vector_db"}
PAGE_NUMBER_RE = re.compile(r"^\s*(?:page\s*)?\d{1,5}\s*$", re.IGNORECASE)
MARKDOWN_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")


def now_iso() -> str:
    return dt.datetime.now(dt.UTC).replace(microsecond=0).isoformat()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def relpath(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def is_skipped(path: Path, root: Path) -> bool:
    try:
        parts = path.relative_to(root).parts
    except ValueError:
        return True
    return any(part in SKIP_DIRS for part in parts)


def iter_source_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if is_skipped(path, root):
            continue
        if path.suffix.lower() in SOURCE_EXTENSIONS:
            files.append(path)
    return sorted(files, key=lambda item: item.relative_to(root).as_posix().lower())


def clean_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\u00a0", " ")
    text = "".join(ch for ch in text if ch == "\n" or ch == "\t" or ord(ch) >= 32)
    lines = [re.sub(r"[ \t]+$", "", line) for line in text.splitlines()]
    text = "\n".join(lines)
    text = re.sub(r"\n{4,}", "\n\n\n", text)
    return text.strip()


def normalize_line(line: str) -> str:
    line = unicodedata.normalize("NFKC", line)
    line = re.sub(r"\s+", " ", line.strip().lower())
    return line


def remove_repeated_pdf_lines(pages: list[str]) -> list[str]:
    if len(pages) < 5:
        return pages

    candidates: collections.Counter[str] = collections.Counter()
    for page in pages:
        lines = [line.strip() for line in page.splitlines() if line.strip()]
        edge_lines = lines[:3] + lines[-3:]
        for line in edge_lines:
            normalized = normalize_line(line)
            if not normalized or len(normalized) > 120:
                continue
            if PAGE_NUMBER_RE.match(normalized):
                continue
            candidates[normalized] += 1

    threshold = max(4, math.ceil(len(pages) * 0.25))
    repeated = {line for line, count in candidates.items() if count >= threshold}
    if not repeated:
        return pages

    cleaned_pages: list[str] = []
    for page in pages:
        kept_lines = []
        for line in page.splitlines():
            normalized = normalize_line(line)
            if normalized in repeated:
                continue
            if PAGE_NUMBER_RE.match(normalized):
                continue
            kept_lines.append(line)
        cleaned_pages.append("\n".join(kept_lines))
    return cleaned_pages


def split_paragraphs(text: str) -> list[str]:
    text = clean_text(text)
    if not text:
        return []

    paragraphs = [part.strip() for part in re.split(r"\n\s*\n+", text) if part.strip()]
    if len(paragraphs) == 1 and len(paragraphs[0]) > 1200:
        paragraphs = [part.strip() for part in text.splitlines() if part.strip()]
    return paragraphs


def split_long_text(text: str, max_chars: int) -> list[str]:
    text = text.strip()
    if len(text) <= max_chars:
        return [text] if text else []

    parts: list[str] = []
    remaining = text
    while len(remaining) > max_chars:
        window = remaining[:max_chars]
        cut = max(window.rfind("\n"), window.rfind(". "), window.rfind("; "), window.rfind(" "))
        if cut < max_chars * 0.55:
            cut = max_chars
        piece = remaining[:cut].strip()
        if piece:
            parts.append(piece)
        remaining = remaining[cut:].strip()
    if remaining:
        parts.append(remaining)
    return parts


def expand_units(units: list[dict[str, Any]], max_chars: int) -> list[dict[str, Any]]:
    expanded: list[dict[str, Any]] = []
    for unit in units:
        for piece in split_long_text(unit["text"], max_chars):
            copied = dict(unit)
            copied["text"] = piece
            expanded.append(copied)
    return expanded


def unit_length(units: list[dict[str, Any]]) -> int:
    return sum(len(unit["text"]) + 2 for unit in units)


def overlap_tail(units: list[dict[str, Any]], overlap_chars: int) -> list[dict[str, Any]]:
    if overlap_chars <= 0:
        return []
    tail: list[dict[str, Any]] = []
    total = 0
    for unit in reversed(units):
        tail.insert(0, unit)
        total += len(unit["text"]) + 2
        if total >= overlap_chars:
            break
    return tail


def chunk_units(
    units: list[dict[str, Any]],
    *,
    max_chars: int,
    overlap_chars: int,
    min_chars: int,
) -> list[dict[str, Any]]:
    chunks: list[dict[str, Any]] = []
    current: list[dict[str, Any]] = []
    current_len = 0

    for unit in expand_units(units, max_chars):
        add_len = len(unit["text"]) + 2
        if current and current_len + add_len > max_chars:
            chunks.append(make_chunk(current))
            current = overlap_tail(current, overlap_chars)
            current_len = unit_length(current)
        current.append(unit)
        current_len += add_len

    if current:
        chunks.append(make_chunk(current))

    filtered = [chunk for chunk in chunks if len(chunk["text"]) >= min_chars]
    if not filtered and chunks:
        return [max(chunks, key=lambda item: len(item["text"]))]
    return filtered


def make_chunk(units: list[dict[str, Any]]) -> dict[str, Any]:
    text = clean_text("\n\n".join(unit["text"] for unit in units if unit["text"].strip()))
    pages = [unit["page"] for unit in units if unit.get("page") is not None]
    sections = [unit["section"] for unit in units if unit.get("section")]
    section = ""
    if sections:
        section = sections[0]
        for candidate in sections[1:]:
            if candidate != section:
                section = f"{section} ..."
                break
    return {
        "text": text,
        "page_start": min(pages) if pages else None,
        "page_end": max(pages) if pages else None,
        "section": section,
    }


def extract_markdown_units(path: Path) -> list[dict[str, Any]]:
    raw = path.read_text(encoding="utf-8", errors="ignore")
    lines = raw.splitlines()
    heading_stack: list[str] = []
    section_lines: list[str] = []
    section_name = path.stem
    units: list[dict[str, Any]] = []

    def flush() -> None:
        nonlocal section_lines
        text = clean_text("\n".join(section_lines))
        section_lines = []
        if not text:
            return
        for paragraph in split_paragraphs(text):
            units.append({"text": paragraph, "page": None, "section": section_name})

    for line in lines:
        match = MARKDOWN_HEADING_RE.match(line)
        if match:
            flush()
            level = len(match.group(1))
            title = match.group(2).strip()
            heading_stack = heading_stack[: level - 1]
            heading_stack.append(title)
            section_name = " > ".join(heading_stack)
        section_lines.append(line)
    flush()

    return units


def extract_pdf_pages(path: Path, timeout_seconds: int) -> list[str]:
    command = ["pdftotext", "-layout", "-enc", "UTF-8", str(path), "-"]
    result = subprocess.run(
        command,
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout_seconds,
    )
    if result.returncode != 0:
        stderr = result.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(stderr or f"pdftotext exited with {result.returncode}")

    raw = result.stdout.decode("utf-8", errors="replace")
    pages = [clean_text(page) for page in raw.split("\f")]
    pages = [page for page in pages if page.strip()]
    return remove_repeated_pdf_lines(pages)


def extract_pdf_units(path: Path, timeout_seconds: int) -> list[dict[str, Any]]:
    pages = extract_pdf_pages(path, timeout_seconds)
    units: list[dict[str, Any]] = []
    for index, page in enumerate(pages, start=1):
        for paragraph in split_paragraphs(page):
            units.append({"text": paragraph, "page": index, "section": ""})
    return units


def extract_units(path: Path, timeout_seconds: int) -> tuple[list[dict[str, Any]], str]:
    suffix = path.suffix.lower()
    if suffix in {".md", ".markdown", ".txt"}:
        return extract_markdown_units(path), "markdown"
    if suffix == ".pdf":
        return extract_pdf_units(path, timeout_seconds), "pdf"
    raise ValueError(f"Unsupported source type: {suffix}")


def write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="Repository/content root to index.")
    parser.add_argument("--out", default="vector_db/corpus", help="Output directory.")
    parser.add_argument("--max-chars", type=int, default=3200, help="Maximum characters per chunk.")
    parser.add_argument("--overlap-chars", type=int, default=420, help="Approximate chunk overlap.")
    parser.add_argument("--min-chars", type=int, default=120, help="Skip smaller chunks unless they are the only chunk.")
    parser.add_argument("--pdf-timeout", type=int, default=240, help="Seconds before one PDF extraction times out.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = Path(args.root).resolve()
    out_dir = Path(args.out)
    if not out_dir.is_absolute():
        out_dir = root / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    source_files = iter_source_files(root)
    source_records: list[dict[str, Any]] = []
    chunks: list[dict[str, Any]] = []
    by_sha: dict[str, list[Path]] = collections.defaultdict(list)

    for path in source_files:
        by_sha[sha256_file(path)].append(path)

    seen_chunk_hashes: set[str] = set()
    errors = 0
    empty_sources = 0
    duplicate_sources = 0

    for source_sha, paths in sorted(by_sha.items(), key=lambda item: relpath(item[1][0], root).lower()):
        primary = sorted(paths, key=lambda item: relpath(item, root).lower())[0]
        duplicates = sorted((relpath(path, root) for path in paths), key=str.lower)
        duplicate_sources += max(0, len(paths) - 1)
        record: dict[str, Any] = {
            "source_path": relpath(primary, root),
            "duplicate_paths": duplicates[1:],
            "sha256": source_sha,
            "size_bytes": primary.stat().st_size,
            "status": "pending",
            "chunks": 0,
            "error": None,
        }

        try:
            units, source_type = extract_units(primary, args.pdf_timeout)
            record["source_type"] = source_type
            source_chunks = chunk_units(
                units,
                max_chars=args.max_chars,
                overlap_chars=args.overlap_chars,
                min_chars=args.min_chars,
            )
            if not source_chunks:
                empty_sources += 1
                record["status"] = "empty"
            else:
                record["status"] = "indexed"

            for chunk_index, chunk in enumerate(source_chunks):
                text = chunk["text"]
                content_sha = sha256_text(re.sub(r"\s+", " ", text).strip().lower())
                if content_sha in seen_chunk_hashes:
                    continue
                seen_chunk_hashes.add(content_sha)
                chunk_id = f"{source_sha[:12]}-{chunk_index:05d}-{content_sha[:8]}"
                metadata = {
                    "source_path": record["source_path"],
                    "duplicate_paths": record["duplicate_paths"],
                    "source_sha256": source_sha,
                    "source_type": source_type,
                    "title": primary.stem,
                    "page_start": chunk["page_start"],
                    "page_end": chunk["page_end"],
                    "section": chunk["section"],
                    "chunk_index": chunk_index,
                    "char_count": len(text),
                    "token_estimate": math.ceil(len(text) / 4),
                    "content_sha256": content_sha,
                }
                chunks.append({"id": chunk_id, "text": text, "metadata": metadata})
                record["chunks"] += 1
        except Exception as exc:  # noqa: BLE001 - keep indexing the rest of the corpus.
            errors += 1
            record["status"] = "error"
            record["error"] = str(exc)

        source_records.append(record)

    chunks_path = out_dir / "chunks.jsonl"
    with chunks_path.open("w", encoding="utf-8") as handle:
        for chunk in chunks:
            handle.write(json.dumps(chunk, ensure_ascii=False) + "\n")

    manifest = {
        "created_at": now_iso(),
        "root": str(root),
        "source_files_seen": len(source_files),
        "unique_sources": len(by_sha),
        "duplicate_sources_skipped": duplicate_sources,
        "indexed_sources": sum(1 for record in source_records if record["status"] == "indexed"),
        "empty_sources": empty_sources,
        "error_sources": errors,
        "chunks": len(chunks),
        "config": {
            "max_chars": args.max_chars,
            "overlap_chars": args.overlap_chars,
            "min_chars": args.min_chars,
            "pdf_timeout": args.pdf_timeout,
        },
        "outputs": {
            "chunks": str(chunks_path),
            "sources": str(out_dir / "sources.json"),
        },
    }
    write_json(out_dir / "manifest.json", manifest)
    write_json(out_dir / "sources.json", source_records)

    print(json.dumps(manifest, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

