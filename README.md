# CodeMind

AI-powered codebase intelligence: analyse a GitHub repository (JavaScript /
TypeScript first) to understand its architecture, map dependencies, find the
important files, and figure out where to make changes — without reading the
whole codebase by hand.

CodeMind combines deterministic code analysis (Tree-sitter AST parsing,
dependency graphs, code-health metrics) with retrieval and ML-powered
explanation, rather than simply sending code to an LLM.

**Primary user:** a developer exploring an unfamiliar JS/TS repo.
**Secondary audience:** technical reviewers evaluating this project.
See [`GLOSSARY.md`](GLOSSARY.md) for canonical terms and [`AGENTS.md`](AGENTS.md)
for the architecture/security rules every contributor (human or AI) follows.

> Status: **Milestone 1 — repository ingestion + structural analysis.**
> Paste a public GitHub URL and CodeMind shallow-clones it, parses every
> JavaScript/TypeScript file with Tree-sitter, and returns measured
> structure (files, functions, classes, imports, exports, statistics).
> Analysed code is never executed.

## Prerequisites

| Tool | Version | Notes |
|---|---|---|
| Node.js + npm | recent LTS | frontend (`apps/web`) |
| Python | **3.12** | backend (`apps/api`) — on macOS: `brew install python@3.12` |
| Git | any recent | repo management |

## Run the backend (FastAPI, port 8000)

```bash
cd apps/api
python3.12 -m venv .venv            # create an isolated Python environment
source .venv/bin/activate           # activate it (your prompt shows (.venv))
pip install -r requirements.txt     # install backend dependencies
uvicorn app.main:app --reload --port 8000
```

Then visit:

- Health check: http://localhost:8000/health → `{"status": "ok", ...}`
- Interactive API docs (Swagger): http://localhost:8000/docs

Run backend tests (no network needed — they use a local fixture repo):

```bash
cd apps/api
source .venv/bin/activate
pytest
```

Frontend checks:

```bash
cd apps/web
npm run lint
npm run build
```

## Run the frontend (Next.js, port 3000)

```bash
cd apps/web
npm install        # first time only — installs Node dependencies
npm run dev
```

Then open http://localhost:3000. The landing page has a GitHub URL input and
an **Analyze Repository** button wired to the backend (with loading,
cancel, and error states). Results show repository metadata, measured
statistics, language distribution, largest files, the file table, and
filterable symbols/imports/exports with file paths and line numbers.

## Environment variables

Copy `.env.example` to `apps/api/.env` and fill in values locally (the
backend reads `.env` from its working directory, `apps/api`). Never commit
a real `.env`. Variables used in Milestone 1: `CORS_ORIGINS` (default
`http://localhost:3000`) and the analysis limits `CLONE_TIMEOUT_SECONDS`
(120), `MAX_FILES` (2000), `MAX_FILE_BYTES` (1,000,000),
`MAX_TOTAL_BYTES` (50,000,000). The frontend reads
`NEXT_PUBLIC_API_BASE_URL` (default `http://localhost:8000`).

## API

`POST /api/v1/repos/analyze` with `{"url": "https://github.com/<owner>/<repo>"}`.
Only canonical public `github.com` HTTPS URLs are accepted (optional `.git`
suffix / trailing slash); credentials, other hosts, SSH forms, ports, and
extra path segments are rejected with 400. Success (200) returns repository
metadata, measured statistics, per-file summaries, extracted symbols
(functions, arrow functions, classes, methods with 1-based line ranges),
imports, exports, and warnings (parse errors, skipped/limited files).
Relative imports carry `resolved_path` when they resolve to an analysed
file (extensionless and directory-index forms included); the UI's file
rows open a dependency detail view (Imports / Imported by) with clickable
resolved paths. Results also include the analysed `commit_sha` and
`entry_points` ("Start here" suggestions with reasons), and the UI adds a
unified exact-first search over files/symbols.

`POST /api/v1/repos/ask` with `{"url", "question"}` returns an
evidence-first answer: up to three primary citations (in-app line view +
GitHub links pinned to the analysed commit), more matches below, and any
unverified parts named. It works with **no AI key** (evidence-only is the
normal path); set `LLM_API_KEY` server-side and an LLM may rephrase from
the same evidence, falling back safely on provider failure. See
`docs/v1-spec.md` and `docs/v1-tickets.md`.
Errors are JSON `{"code", "message"}`: 400 invalid URL, 404 repository not
found/not public, 502 clone failure, 504 clone timeout.

Supported sources: `.js .jsx .ts .tsx .mjs .cjs .mts .cts`. Excluded before
reading: `node_modules`, `.git`, `dist`, `build`, `coverage`, `vendor`,
lockfiles, minified/generated files (name or `@generated` marker),
binaries, symlinks, and secret-looking files (`.env*`, keys, credential
files). The clone is shallow (`--depth 1`), hook-free, submodule-free,
time-boxed, argv-only (no shell), and always cleaned up. See
`docs/adr/0001-milestone-1-ingestion-pipeline.md`.

## Project layout

```
apps/
  web/    Next.js frontend (TypeScript, Tailwind, App Router)
  api/    FastAPI backend (Python 3.12)
    app/
      api/        HTTP routes only
      core/       env-based configuration
      services/   orchestration (later milestones)
      analyzers/  deterministic analysis (later milestones)
      models/     Pydantic schemas / DTOs
    tests/        pytest tests
```

## Roadmap

0. Foundation (this milestone) → 1. Repo ingestion + filtering →
2. Tree-sitter extraction + stats → 3. End-to-end analysis UI →
4. Dependency graph → 5. Code health → 6. RAG assistant →
7. Change impact + background jobs → 8. PostgreSQL/pgvector, private repos.
