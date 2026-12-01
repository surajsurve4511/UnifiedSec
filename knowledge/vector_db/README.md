# Knowledge Vector Database

This folder contains a local pipeline for turning the knowledge files in this repository into a high-quality retrieval corpus and then embedding that corpus into a local SQLite-backed vector store.

The pipeline is split into two stages on purpose:

1. Extract and chunk all local Markdown/PDF knowledge into `vector_db/corpus/chunks.jsonl`.
2. Embed those chunks into `vector_db/store/knowledge.sqlite` using a local Ollama embedding model.

This keeps the raw knowledge local and ensures absolute privacy since no data leaves your machine.

## Build The Corpus

```bash
python3 vector_db/build_corpus.py --root . --out vector_db/corpus
```

What this does:

- extracts Markdown and PDF text;
- preserves source path, page ranges, section headings, hashes, and chunk indexes;
- skips exact duplicate files, while recording duplicate paths;
- removes common repeated PDF header/footer lines;
- chunks text with overlap so retrieval keeps enough context.

Main output files:

- `vector_db/corpus/chunks.jsonl` - one JSON object per searchable chunk;
- `vector_db/corpus/sources.json` - per-source extraction status;
- `vector_db/corpus/manifest.json` - corpus summary and configuration.

## Embed Into SQLite

The script uses a local Ollama instance running the `qwen3-embedding:8b` model by default. Make sure you have Ollama installed and the model downloaded (`ollama pull qwen3-embedding:8b`).

```bash
python3 vector_db/embed_sqlite.py \
  --chunks vector_db/corpus/chunks.jsonl \
  --db vector_db/store/knowledge.sqlite
```

For a small test run first:

```bash
python3 vector_db/embed_sqlite.py \
  --chunks vector_db/corpus/chunks.jsonl \
  --db vector_db/store/knowledge.sqlite \
  --limit 25
```

By default the embedding model is read from `EMBEDDING_MODEL`, or falls back to `qwen3-embedding:8b`. You can override it:

```bash
python3 vector_db/embed_sqlite.py \
  --model nomic-embed-text \
  --chunks vector_db/corpus/chunks.jsonl \
  --db vector_db/store/knowledge.sqlite
```

If you prefer to use a hosted API (like OpenAI), you can pass `--base-url https://api.openai.com/v1`, pass `--model text-embedding-3-large`, and set `OPENAI_API_KEY`.

## Query The Store

```bash
python3 vector_db/query_sqlite.py \
  --db vector_db/store/knowledge.sqlite \
  --query "What should I study for OSCP web application testing?"
```

The query script embeds the question with the same model used for the database and ranks chunks by cosine similarity.

## Quality Notes

- Keep chunk size around 2,800-3,500 characters for book-style material.
- Keep overlap around 300-500 characters so definitions and procedures are not cut apart.
- Prefer page citations over file-only citations for PDFs; this pipeline stores `page_start` and `page_end`.
- Rebuild the corpus after adding or editing source files.
- Re-run embedding after rebuilding if chunk IDs changed.

