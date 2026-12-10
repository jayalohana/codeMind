# CodeMind v1 tickets

Convention: each ticket = user-visible outcome + verification. Status
marked against the code as found at grill time.

| # | Ticket (user-visible outcome) | Verify by | Status at grill |
|---|---|---|---|
| T1 | Results show the analysed **commit** and a **Start here** list of entry points with plain-language reasons (inferred = "likely") | API fixture + live CoWrite: `commit_sha`, `entry_points[].reason/confidence` present | Done — v1 implementation |
| T2 | `/api/v1/repos/ask` answers "where do I change X?" with cited evidence, unverified parts, weak-evidence labelling; works with **no AI key**; LLM optional & failure-proof | Unit retrieval tests + live CoWrite question with no key set | Done — v1 implementation |
| T3 | Results page: Overview section, unified exact-first **search** (files+symbols, keyboard accessible), **Ask** panel with clickable citations (in-app line view + GitHub `@sha` link), dependency detail reused; new analysis clears stale state | Frontend build/lint + browser QA on CoWrite (desktop+mobile) | Done — v1 implementation (deps detail pre-existing) |
| T4 | Release hardening: error/limits/provider-failure states, secrets never exposed, setup docs updated | Error-path tests; grep response payloads; README run-through | Done — v1 implementation |
| T5 | Regression: bidirectional dependency navigation (App.js ↔ Editor.jsx on CoWrite) still works | Live CoWrite check (see QA) | Verified live in v1 QA (docs/qa-v1.md) |

Order: T1 → T2 → T3 → T4, with T5 re-verified at QA. Spec: `docs/v1-spec.md`.
