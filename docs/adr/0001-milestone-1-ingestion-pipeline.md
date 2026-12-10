# ADR 0001 — Milestone 1 ingestion and structural-analysis pipeline

Status: accepted (Milestone 1 implementation)

## Context

Milestone 1 must turn a pasted public GitHub URL into real structural
analysis in the UI, without ever executing untrusted repository code and
without network-dependent tests.

## Decision

- **Validation before subprocess.** Only canonical
  `https://github.com/<owner>/<repo>` URLs (optional `.git`/trailing slash)
  pass; the clone URL is rebuilt from validated parts and executed as an
  argv list (`shell=False`). Credentials, ports, queries, SSH forms, and
  non-GitHub hosts are rejected with 400.
- **Shallow, inert clone.** `git clone --depth 1 --single-branch --no-tags
  --recurse-submodules=no`, hooks path pointed at an empty directory,
  `GIT_TERMINAL_PROMPT=0`, hard timeout, into a `TemporaryDirectory` that is
  cleaned up on every exit path. Git stderr is mapped to 404/502/504 and
  never returned to clients.
- **Filtering before reading.** Symlinks are never followed, resolved paths
  must stay inside the clone root, and secrets/lockfiles/generated/binary
  files are excluded by name/path before a single byte is read. Limits
  (file count, per-file bytes, total bytes) truncate deterministically
  (sorted by relative POSIX path) with warnings.
- **Tree-sitter walking, not regex, not queries.** Symbols/imports/exports
  are extracted by walking concrete syntax trees from the official
  JavaScript/TypeScript/TSX grammars. Warnings (not failures) cover syntax
  errors; `lines_of_code = total − blank − comment-only`, measured from
  comment node spans.
- **Layered services.** `github_url` (validation) → `repository_ingestion`
  (clone) → `file_discovery` (filtering) → `analyzers/tree_sitter_parser`
  + `statistics` (pure) → `analysis_pipeline` (orchestration, also exposes
  `analyze_path` for network-free local fixtures/tests).
- **Synchronous request.** Analysis runs inside the POST request (bounded
  by the clone timeout and size limits). No queue/database yet; background
  jobs are a later milestone.

## Consequences

- Tests need no network: unit tests cover validation/filtering/parsing,
  pipeline/integration tests run against `tests/fixtures/sample_repo`.
- Known limits: only the latest commit is analysed; CommonJS export
  detection covers `module.exports`/`exports.x` assignments; re-export
  chains are reported per-file, not resolved; the `httpx`/`TestClient`
  Starlette deprecation warning remains (test-only, deferred).
