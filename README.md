# Lynk

Lynk is a local, evidence-governed research agent. It is designed to ingest
personal documents and approved public sources, preserve provenance, identify
research gaps, and produce reviewable, cited briefings before information is
promoted to long-term RAG.

> **Status: unfinished.** Built in September 2026 and paused there. Document
> ingestion and the PostgreSQL evidence store work today. Local-model chat and
> citation-checked drafting are implemented and covered by tests that use
> stand-in models, but haven't been re-checked against a live model since the
> pause. Embeddings, web research and the review-and-promote workflow don't
> exist yet. On 2026-12-12 it was picked back up: it installs,
> its 25 tests pass, and the duplicate-detection bug below was fixed.

**Why it exists.** Research assistants that answer from your documents usually
send those documents to someone else's servers, and will happily cite sources
that don't exist. Lynk keeps everything on your machine, treats every document
as untrusted data rather than instructions, and withholds any draft that cites
evidence it wasn't given.

## Milestone 1: local document ingestion

This release creates the foundation for trustworthy retrieval:

- copies original files into local storage without modifying the source;
- hashes every document for provenance and refuses duplicates before copying
  anything (identical content under another name counts as a duplicate);
- extracts text page by page from text, Markdown, and PDF files;
- flags image-only PDF pages for a pluggable OCR fallback;
- persists document metadata and extracted pages in local SQLite;
- exposes a local CLI and has deterministic tests.

This is not yet a complete RAG agent. The repository now includes the
versioned PostgreSQL/pgvector retrieval schema; embeddings, retrieval, web
research, review/promotion, and a local model adapter follow in later
milestones.

## Quick start

Requires Python 3.11+.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
lynk ingest /path/to/document.pdf --data-dir ./data
lynk documents --data-dir ./data
pytest
```

## Local PostgreSQL and pgvector

The long-term RAG store is local PostgreSQL with pgvector. Start the local
database, then use the PostgreSQL catalog explicitly:

```bash
cp .env.example .env
docker compose --env-file .env up -d postgres
export LYNK_DATABASE_URL='postgresql://lynk:change-me-for-local-development@localhost:5433/lynk'
lynk ingest /path/to/document.pdf --data-dir ./data --storage postgres
lynk documents --storage postgres
```

On macOS only, avoid typing or copying a cloud-storage path by using the native
file picker instead:

```bash
lynk ingest --choose --data-dir ./data --storage postgres
```

Choose a file in the window that opens. Lynk receives the exact filesystem path
from macOS, which avoids fragile iCloud/Finder path copying.

The schema uses relational columns for frequent filters, JSONB for evolving
metadata, pgvector for future semantic embeddings, and full-text indexes for
keyword retrieval. The agent will access these only through safe, parameterized
retrieval tools described by a schema registry; it will not generate arbitrary
SQL.

## Local Gemma and Qwen models

Lynk does not download models or silently use a cloud fallback. It can call an
already-running local Ollama or Open WebUI runtime. Set the model ID exposed by
your runtime, then verify the connection:

```bash
export LYNK_MODEL_PROVIDER=ollama
export LYNK_MODEL_BASE_URL=http://localhost:11434
export LYNK_MODEL_NAME='your-gemma-or-qwen-model-id'
lynk models
lynk chat 'Reply with the word ready.'
```

## Governed research

Research drafts require a principal with an explicit collection grant. PostgreSQL
ingestion grants the supplied principal access to its private collection; use
the same identity when drafting. The model receives only policy-authorized
evidence and a draft with missing or invented `[S#]` citations is withheld.

```bash
lynk ingest /path/to/document.pdf --storage postgres --principal local-owner
lynk research 'What does this document establish?' --principal local-owner
```

For a new local database, Compose applies the governed-evidence migration during
initialization. Existing database volumes require applying
`infra/postgres/migrations/002_governed_evidence.sql` once before using the
governed research command.

For a locally running Open WebUI service, use `LYNK_MODEL_PROVIDER=open_webui`
and its local base URL. Set `LYNK_MODEL_API_KEY` only if the local instance
requires it. The adapter sends conservative `temperature` and `top_p` settings
from the environment on every request.

## Local evidence drafting

After PostgreSQL is running and a document is ingested with `--storage postgres`,
Lynk can retrieve authorized local chunks and have the configured local model
produce a citation-bound draft. It does not perform web research or promote
new RAG evidence.

```bash
lynk research 'What does this document say about the project?' --resource private_context
```

By default, `data/` is intentionally ignored by Git. Keep private documents,
database files, model weights, and secrets local. Commit only synthetic or
public fixtures and reproducible scripts.

## Architecture

```text
user document
  -> immutable local copy + SHA-256
  -> text/PDF extractor -> OCR fallback when needed
  -> page-level provenance + SQLite catalog
  -> [next] chunking, embeddings, hybrid retrieval, review-gated RAG
```

See [docs/architecture.md](docs/architecture.md),
[docs/build-log.md](docs/build-log.md), [docs/decisions](docs/decisions), and
[the archived AI build files](docs/archive/ai-build-process/).

## Fixed: duplicate detection (2026-12-12)

Until this fix, the claim above was only half true. Lynk computed each
document's SHA-256 hash but never checked it in the default SQLite mode, so
ingesting the same file twice stored it twice. In PostgreSQL mode the database
rejected the duplicate, but the command crashed with a raw constraint error and
left an orphaned copy in `data/raw/`.

Lynk now fingerprints the file **before** copying it and checks the catalog in
both modes. A duplicate is reported (`Already ingested: ... Nothing was copied.`)
and nothing is written. Five tests in `tests/test_duplicates.py` cover it; with
the fix removed, four of them fail. The PostgreSQL path was checked against a
real pgvector database.

## License

Not yet chosen. Until a license is added, all rights are reserved.
