#!/usr/bin/env python3
"""Query the SQLite vector store with cosine similarity."""

from __future__ import annotations

import argparse
import array
import json
import os
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import numpy as np


DEFAULT_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434/api")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="vector_db/store/knowledge.sqlite", help="SQLite vector database.")
    parser.add_argument("--query", required=True, help="Natural-language search query.")
    parser.add_argument("--model", default=None, help="Embedding model. Defaults to the dominant DB model.")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="Embeddings API base URL.")
    parser.add_argument("--top-k", type=int, default=8, help="Number of results to show.")
    parser.add_argument("--dimensions", type=int, default=None, help="Optional embedding dimensions.")
    parser.add_argument("--max-retries", type=int, default=5, help="Retries for transient API failures.")
    parser.add_argument("--no-excerpts", action="store_true", help="Only show metadata, not text excerpts.")
    return parser.parse_args()


def dominant_model(conn: sqlite3.Connection) -> str | None:
    row = conn.execute(
        """
        SELECT model, COUNT(*) AS count
        FROM embeddings
        GROUP BY model
        ORDER BY count DESC
        LIMIT 1
        """
    ).fetchone()
    return row[0] if row else None


def request_embedding(
    *,
    text: str,
    model: str,
    base_url: str,
    api_key: str,
    dimensions: int | None,
    max_retries: int,
) -> np.ndarray:
    payload: dict[str, Any] = {"model": model, "input": [text]}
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
            with urllib.request.urlopen(request, timeout=120) as response:
                body = json.loads(response.read().decode("utf-8"))
            if "embeddings" in body:
                vector = body["embeddings"][0]
            elif "data" in body:
                vector = body["data"][0]["embedding"]
            else:
                raise RuntimeError(f"Unexpected response format: {list(body.keys())}")
            return np.asarray(vector, dtype=np.float32)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            if exc.code not in {408, 409, 429, 500, 502, 503, 504} or attempt >= max_retries:
                raise RuntimeError(f"Embedding request failed: HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            if attempt >= max_retries:
                raise RuntimeError(f"Embedding request failed: {exc}") from exc
        time.sleep(min(60, 2**attempt))

    raise RuntimeError("Embedding request failed after retries")


def blob_to_vector(blob: bytes) -> np.ndarray:
    values = array.array("f")
    values.frombytes(blob)
    return np.asarray(values, dtype=np.float32)


def normalize(vector: np.ndarray) -> np.ndarray:
    norm = np.linalg.norm(vector)
    if norm == 0:
        return vector
    return vector / norm


def excerpt(text: str, max_chars: int = 520) -> str:
    compact = " ".join(text.split())
    if len(compact) <= max_chars:
        return compact
    return compact[: max_chars - 3].rstrip() + "..."


def page_label(page_start: int | None, page_end: int | None) -> str:
    if page_start is None:
        return ""
    if page_end is None or page_end == page_start:
        return f" page {page_start}"
    return f" pages {page_start}-{page_end}"


def main() -> int:
    args = parse_args()
    api_key = os.environ.get("OPENAI_API_KEY", "")

    conn = sqlite3.connect(Path(args.db))
    model = args.model or dominant_model(conn)
    if not model:
        print("No embeddings found in database.", file=sys.stderr)
        return 2

    query_vector = normalize(
        request_embedding(
            text=args.query,
            model=model,
            base_url=args.base_url,
            api_key=api_key,
            dimensions=args.dimensions,
            max_retries=args.max_retries,
        )
    )

    rows = conn.execute(
        """
        SELECT
            c.id, c.text, c.source_path, c.page_start, c.page_end, c.section,
            e.vector
        FROM embeddings AS e
        JOIN chunks AS c ON c.id = e.chunk_id
        WHERE e.model = ?
        """,
        (model,),
    ).fetchall()

    scored = []
    for chunk_id, text, source_path, page_start, page_end, section, vector_blob in rows:
        vector = normalize(blob_to_vector(vector_blob))
        if vector.shape != query_vector.shape:
            continue
        score = float(np.dot(query_vector, vector))
        scored.append((score, chunk_id, text, source_path, page_start, page_end, section))

    scored.sort(reverse=True, key=lambda item: item[0])
    print(f"model={model} searched={len(scored)} query={args.query!r}")
    for rank, (score, chunk_id, text, source_path, page_start, page_end, section) in enumerate(scored[: args.top_k], start=1):
        section_label = f" section={section!r}" if section else ""
        print(f"\n{rank}. score={score:.4f} id={chunk_id}")
        print(f"   source={source_path}{page_label(page_start, page_end)}{section_label}")
        if not args.no_excerpts:
            print(f"   {excerpt(text)}")

    return 0


if __name__ == "__main__":
    sys.exit(main())

