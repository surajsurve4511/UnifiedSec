#!/usr/bin/env python3
"""Embed corpus chunks into a local SQLite-backed vector store."""

from __future__ import annotations

import argparse
import array
import datetime as dt
import json
import os
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


DEFAULT_MODEL = os.environ.get("EMBEDDING_MODEL", "qwen3-embedding:8b")
DEFAULT_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434/api")


def now_iso() -> str:
    return dt.datetime.now(dt.UTC).replace(microsecond=0).isoformat()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chunks", default="vector_db/corpus/chunks.jsonl", help="Chunk JSONL file.")
    parser.add_argument("--db", default="vector_db/store/knowledge.sqlite", help="SQLite output database.")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Embedding model.")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="Embeddings API base URL.")
    parser.add_argument("--batch-size", type=int, default=1, help="Embeddings per API request.")
    parser.add_argument("--limit", type=int, default=None, help="Only embed the first N chunks.")
    parser.add_argument("--dimensions", type=int, default=None, help="Optional embedding dimensions.")
    parser.add_argument("--max-retries", type=int, default=5, help="Retries for transient API failures.")
    return parser.parse_args()


def load_chunks(path: Path, limit: int | None) -> list[dict[str, Any]]:
    chunks: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            chunks.append(json.loads(line))
            if limit is not None and len(chunks) >= limit:
                break
    return chunks


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS chunks (
            id TEXT PRIMARY KEY,
            text TEXT NOT NULL,
            source_path TEXT NOT NULL,
            source_type TEXT NOT NULL,
            page_start INTEGER,
            page_end INTEGER,
            section TEXT,
            metadata_json TEXT NOT NULL,
            content_sha256 TEXT NOT NULL,
            char_count INTEGER NOT NULL,
            token_estimate INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS embeddings (
            chunk_id TEXT NOT NULL,
            model TEXT NOT NULL,
            dimensions INTEGER NOT NULL,
            vector BLOB NOT NULL,
            created_at TEXT NOT NULL,
            PRIMARY KEY (chunk_id, model),
            FOREIGN KEY (chunk_id) REFERENCES chunks(id)
        );

        CREATE INDEX IF NOT EXISTS idx_chunks_source_path ON chunks(source_path);
        CREATE INDEX IF NOT EXISTS idx_embeddings_model ON embeddings(model);

        CREATE TABLE IF NOT EXISTS store_metadata (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        """
    )
    return conn


def upsert_chunk(conn: sqlite3.Connection, chunk: dict[str, Any]) -> None:
    metadata = chunk["metadata"]
    conn.execute(
        """
        INSERT INTO chunks (
            id, text, source_path, source_type, page_start, page_end, section,
            metadata_json, content_sha256, char_count, token_estimate
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            text = excluded.text,
            source_path = excluded.source_path,
            source_type = excluded.source_type,
            page_start = excluded.page_start,
            page_end = excluded.page_end,
            section = excluded.section,
            metadata_json = excluded.metadata_json,
            content_sha256 = excluded.content_sha256,
            char_count = excluded.char_count,
            token_estimate = excluded.token_estimate
        """,
        (
            chunk["id"],
            chunk["text"],
            metadata["source_path"],
            metadata["source_type"],
            metadata.get("page_start"),
            metadata.get("page_end"),
            metadata.get("section") or "",
            json.dumps(metadata, ensure_ascii=False, sort_keys=True),
            metadata["content_sha256"],
            metadata["char_count"],
            metadata["token_estimate"],
        ),
    )


def existing_embedding_ids(conn: sqlite3.Connection, model: str) -> set[str]:
    rows = conn.execute("SELECT chunk_id FROM embeddings WHERE model = ?", (model,)).fetchall()
    return {row[0] for row in rows}


def vector_to_blob(vector: list[float]) -> bytes:
    return array.array("f", vector).tobytes()


def request_embeddings(
    *,
    texts: list[str],
    model: str,
    base_url: str,
    api_key: str,
    dimensions: int | None,
    max_retries: int,
) -> list[list[float]]:
    payload: dict[str, Any] = {"model": model, "input": texts}
    if dimensions is not None:
        payload["dimensions"] = dimensions

    url = base_url.rstrip("/") + "/embed"
    data = json.dumps(payload).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
    }
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    for attempt in range(max_retries + 1):
        request = urllib.request.Request(url, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=3600) as response:
                body = json.loads(response.read().decode("utf-8"))
            if "embeddings" in body:
                return body["embeddings"]
            elif "data" in body:
                return [item["embedding"] for item in sorted(body["data"], key=lambda item: item["index"])]
            raise RuntimeError(f"Unexpected response format: {list(body.keys())}")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            if exc.code not in {408, 409, 429, 500, 502, 503, 504} or attempt >= max_retries:
                raise RuntimeError(f"Embedding request failed: HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            if attempt >= max_retries:
                raise RuntimeError(f"Embedding request failed: {exc}") from exc
        sleep_seconds = min(60, 2**attempt)
        time.sleep(sleep_seconds)

    raise RuntimeError("Embedding request failed after retries")


def batched(items: list[dict[str, Any]], batch_size: int) -> list[list[dict[str, Any]]]:
    return [items[index : index + batch_size] for index in range(0, len(items), batch_size)]


def main() -> int:
    args = parse_args()
    api_key = os.environ.get("OPENAI_API_KEY", "")

    chunks = load_chunks(Path(args.chunks), args.limit)
    if not chunks:
        print("No chunks found. Run vector_db/build_corpus.py first.", file=sys.stderr)
        return 2

    conn = connect(Path(args.db))
    for chunk in chunks:
        upsert_chunk(conn, chunk)
    conn.commit()

    done = existing_embedding_ids(conn, args.model)
    pending = [chunk for chunk in chunks if chunk["id"] not in done]
    print(f"chunks={len(chunks)} already_embedded={len(chunks) - len(pending)} pending={len(pending)} model={args.model}")

    embedded = 0
    for batch in batched(pending, args.batch_size):
        vectors = request_embeddings(
            texts=[chunk["text"] for chunk in batch],
            model=args.model,
            base_url=args.base_url,
            api_key=api_key,
            dimensions=args.dimensions,
            max_retries=args.max_retries,
        )
        created_at = now_iso()
        for chunk, vector in zip(batch, vectors, strict=True):
            conn.execute(
                """
                INSERT OR REPLACE INTO embeddings (chunk_id, model, dimensions, vector, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (chunk["id"], args.model, len(vector), vector_to_blob(vector), created_at),
            )
        conn.execute(
            "INSERT OR REPLACE INTO store_metadata (key, value) VALUES (?, ?)",
            ("last_embedding_run", now_iso()),
        )
        conn.execute(
            "INSERT OR REPLACE INTO store_metadata (key, value) VALUES (?, ?)",
            ("embedding_model", args.model),
        )
        conn.commit()
        embedded += len(batch)
        print(f"embedded={embedded}/{len(pending)}")

    print(f"done db={Path(args.db)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

