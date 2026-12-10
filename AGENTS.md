# AGENTS.md — CodeMind working rules

Instructions for any AI coding assistant (and human) working in this repo.
These rules are permanent unless the project owner changes them.

## Product

- CodeMind is an AI-powered codebase intelligence platform: it analyses
  GitHub repositories (JavaScript/TypeScript first), maps dependencies,
  explains code, flags issues, and eventually does change-impact analysis.
- **Primary user:** a developer exploring an unfamiliar JS/TS repository who
  needs architecture, dependencies, important files, and "where do I change
  X?" answers without reading everything.
- **Secondary audience:** technical reviewers/recruiters evaluating CodeMind
  as a portfolio project. Genuine engineering depth must be visible.
- **Initial support:** public GitHub repositories, no account required.
  Private repos + authentication come later.
- Prioritise actionable insights and explainability over decorative
  dashboards. Help users answer practical questions, not just show stats.
- See `GLOSSARY.md` for canonical domain language. Sharpen fuzzy terms
  (e.g. "analysis") instead of letting them drift.

## Architecture

- Monorepo: `apps/web` (Next.js + TypeScript + Tailwind) and `apps/api`
  (Python 3.12 + FastAPI). Frontend and backend stay decoupled; the browser
  talks only to the API, never to GitHub or a database directly.
- Backend is a modular monolith — **no microservices**.
  - `app/api/` — HTTP layer only (routes, request/response wiring).
  - `app/core/` — configuration and cross-cutting settings (env-based).
  - `app/services/` — orchestration (fetch → filter → parse → summarise).
  - `app/analyzers/` — pure, deterministic analysis (Tree-sitter, stats).
  - `app/models/` — Pydantic schemas / DTOs.
- Deterministic analysis (AST parsing, graphs, metrics) is the foundation.
  LLMs are for higher-level reasoning/explanation later — never for basic
  parsing. Not a "send code to a chatbot" app.
- Build incrementally, **one milestone at a time**. Do not implement future
  features early. Do not finish/start a milestone without owner approval.
- Avoid unnecessary dependencies and abstractions. No Docker, no database,
  no auth until the milestone that needs them.

## Security (non-negotiable)

- Never hardcode secrets. Secrets live in environment variables server-side
  only (`.env`, gitignored). `.env.example` holds variable *names* only.
- Never expose GitHub credentials or API keys in frontend code.
- Minimum GitHub permissions (fine-grained, read-only) when tokens arrive.
- **Never execute code from analysed repositories** — no running their
  scripts, installs, or hooks. Tree-sitter parsing reads text only.
- Enforce file-size limits, file-count limits, and request timeouts.
- Path-traversal protection: resolved paths must stay inside the analysis
  temp directory. Clean up temp clones after use.
- Exclude dependencies, build output, generated files, binaries, and
  secret-looking files (`.env*`, keys, credential files) from analysis.

## Code & testing

- Python: 3.12 (Homebrew `python3.12`), type hints everywhere, clear names,
  docstrings on important functions.
- TypeScript: strict types, App Router conventions.
- Write unit tests alongside implementation; run them and report *actual*
  results — never claim something works unverified.
- Explain unfamiliar concepts/commands to the owner (a CS student). Before
  running installers or significant commands, say what they do and why.
- Use the `grill-with-docs`, `grilling`, and `domain-modeling` skills for
  design/product decisions; record confirmed decisions in `GLOSSARY.md`
  and ADRs (in `docs/adr/`) when they meet the ADR bar (hard to reverse,
  surprising without context, real trade-off).

## Stack status

Installed: Next.js/React/TypeScript/Tailwind/Lucide React (frontend);
FastAPI + Tree-sitter JS/TS grammars (backend, Milestone 1).
Later milestones, not yet installed: React Flow (graphs), Recharts
(analytics), Sentence Transformers, PyTorch, scikit-learn, RAG.
Data (later): PostgreSQL + pgvector. Integrations: GitHub API, Git (clone).
