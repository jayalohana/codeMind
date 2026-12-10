# CodeMind v1 spec

Release goal: a developer can paste a public GitHub URL, see where to
start, follow file dependencies, find a symbol, and ask where to make a
change — with every claim traceable to the analysed commit.

## User flow

1. Paste a public GitHub repo URL → **Analyze Repository**.
2. Results open on an **Overview**: "Start here" entry points (each with
   one plain-language reason; inferred ones labelled *likely*), repository
   metadata incl. analysed commit, statistics, language distribution.
3. **Unified search** (visible desktop + mobile, keyboard accessible):
   file paths and symbol names, exact matches first. A result opens the
   file detail at the symbol's line range.
4. **File dependencies**: clicking a file row opens its detail view —
   Imports (resolved paths clickable; package/unresolved plain text) and
   Imported by (clickable back-links). *(Already shipped; regression QA.)*
5. **Ask**: natural question ("Where do I change how documents are
   saved?") → short evidence-based answer leading with the most relevant
   place, up to 3 primary citations, more matches below, and any
   unverified parts of the flow named explicitly. Citations open the
   cited lines in-app and link to GitHub at the analysed commit SHA.
6. A new analysis clears the previous repo's results immediately and
   ignores late responses from superseded requests.

## Answers behaviour (settled in grill Q2/Q6/Q7)

- Retrieval over extracted structure + source identifiers runs always;
  **no AI key is required** — evidence-only answers are the normal path.
- If `LLM_API_KEY` is configured (server-side only), the LLM may rephrase
  the answer **strictly from retrieved evidence**, keeping citations.
  Provider failure → evidence shown with a short "AI explanation
  unavailable" notice. Never a hard error.
- Only describe a flow the cited code supports. Weak retrieval is
  labelled low-confidence best matches, never confident invention.
- No embeddings/vector store in v1; retrieval is deterministic scoring.

## Acceptance criteria

A1. CoWrite: App.js → `./component/Editor` → `Editor.jsx`; reverse link
    under Imported by both ways. *(Regression)*
A2. Search `updateDocument`: the controller definition is the first
    result and opens at the correct line.
A3. Ask "where document saving happens": answer leads with the most
    relevant cited place; every citation opens source that supports the
    claim at the analysed commit; unverified flow parts are named.
A4. Overview lists entry points with plain-language reasons; inferred
    ones labelled likely; weak evidence said to be weak.
A5. No AI key configured: full flow incl. Answers works (evidence-only).
A6. Failed analysis (dead repo / network) shows a clear error; retry works.
A7. Starting a second analysis clears the first repo's results and
    ignores late responses from the superseded request.
A8. Invalid URL / private-or-missing repo / limits all surface clear
    errors or warnings; no secrets in responses; keys server-side only;
    analysed code never executed.
A9. Backend tests, frontend lint/types, production build pass.

## Failure states

Invalid URL → 400 message. Missing/private → 404. Clone timeout → 504,
clone failure → 502. Limits → warnings + partial results. LLM failure →
evidence fallback + notice. Weak evidence → low-confidence framing.

## Outside v1

Embeddings/RAG store, dependency-graph visualisation (React Flow),
command palette, auth/private repos, background jobs, databases, chat
history/persistence, multi-repo comparison.
