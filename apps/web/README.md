# CodeMind — Web (apps/web)

Next.js (App Router) + TypeScript + Tailwind CSS frontend for CodeMind.
Milestone 1: the Analyze button submits a public GitHub URL to the backend
(`POST /api/v1/repos/analyze`) and renders the real structural results —
statistics, language distribution, files, symbols, imports, and exports —
with loading/cancel/error states. API base URL is configured with
`NEXT_PUBLIC_API_BASE_URL` (default `http://localhost:8000`).

## Run locally

```bash
npm install   # first time only
npm run dev   # http://localhost:3000
```

## Checks

```bash
npm run lint
npm run build
```

Layout: `src/app/` (pages/layout), `src/components/` (reusable UI),
`src/features/` and `src/lib/` (populated as milestones add features).
