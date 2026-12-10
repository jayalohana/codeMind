# v1 QA record (CoWrite: https://github.com/jayalohana/CoWrite)

Method note: this environment has no Chrome/Chromium/Playwright, so true
in-browser click-through on desktop/mobile viewports was **blocked**;
verification used the production-served frontend (HTTP 200) plus live API
payloads with the exact derivations the UI performs (search ranking run
against the live payload; dependency filters on live `resolved_path`;
citation lines fetched from raw GitHub at the pinned SHA). Responsive
layout uses existing `sm:` breakpoints (search/ask inputs are visible
full-width on mobile, `flex-col sm:flex-row` forms).

| Criterion | Result | Evidence |
|---|---|---|
| A1 App.js ↔ Editor.jsx both directions | PASS | Live analyze: `./component/Editor` → `client/src/component/Editor.jsx`; imported-by = `client/src/App.js` only |
| A2 Search `updateDocument` → controller first, correct line | PASS | Ranking script on live payload: tier-0 `server/controller/document-controller.js:15` first; only `updateDocument` symbol in repo |
| A3 Ask save question, citations support answer @ commit | PASS | `updateDocument` controller:15 lead; raw file @ `e4ac3a8…` lines 15–17 show `Document.findByIdAndUpdate`; citation URLs pinned to SHA |
| A4 Overview entry points w/ reasons, likely labelled | PASS | `client/src/index.js` + `server/index.js`, both `likely/inferred` with plain-language reasons |
| A5 No AI key: full flow works | PASS | Ask with no key: 200, `provider_status=not_configured`, evidence answer |
| A6 Failed analysis + retry | PASS | Nonexistent repo → 404 `repository_not_found`; immediate retry analyze → 200 |
| A7 New analysis clears stale state | PASS (code-verified) | `setResult(null)` at submit unmounts results; ask/analyze AbortController + request-id guard ignore late responses |
| A8 Error/limit/security states | PASS | 400 invalid URL, 404 missing/private, warnings for limits; key only in backend env/headers, never in frontend; repo code never executed |
| A9 Tests/lint/types/build | PASS | Backend 85 passed (1 pre-existing httpx warning); frontend lint clean; production build succeeds |
| Browser desktop+mobile visual QA | BLOCKED | No browser/automation binary in environment (see method note) |

Provider-failure case (extra): bogus LLM key + unreachable base URL →
200 with `provider_status=unavailable`, evidence citations intact.
