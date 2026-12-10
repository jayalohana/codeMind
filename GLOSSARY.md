# CodeMind Glossary

Canonical domain language for CodeMind. Implementation details do not belong
here — this file defines *what things mean*, not how they are built.
Maintained with the `domain-modeling` skill.

## Terms

### Primary User
A developer who has just encountered an unfamiliar JavaScript or TypeScript
repository and needs to understand its architecture, navigate dependencies,
identify important files, and determine where to make changes — without
manually reading the entire codebase.

### Secondary Audience
Technical reviewers, recruiters, and developers evaluating CodeMind itself as
a portfolio project. They judge whether the engineering shows genuine depth:
structural code analysis, dependency reasoning, and (later) ML-powered
retrieval and explanation.

### Repository
A GitHub repository (initially public only) submitted for analysis. Username
and repository name together, plus a specific revision (commit), identify one
unit of analysis. A *repository* is not the same as a *project*: one GitHub
repository may contain several projects (e.g. a monorepo).

### Analysis
_(provisional — overloaded term, to be sharpened during grilling)_
Currently used for three distinct things: (1) deterministic structural
parsing, (2) derived statistics/health findings, (3) AI-generated explanation.
These will likely become separate canonical terms.

### Structural analysis (Milestone 1)
Deterministic Tree-sitter parsing of a repository's JS/TS sources into
measured facts: files, symbols (functions, arrow functions, function
expressions, classes, methods), imports, exports, and line statistics.
It is *not* execution and *not* AI explanation. Code health (Milestone 5)
and explanation (Milestone 6) build on it but are separate concepts.

### Symbol
One extracted declaration in a source file, identified by a stable id
(relative path + start byte + kind + name) with 1-based line range and
export status where determinable. Anonymous functions are named
`<anonymous>`; nested symbols record their parent chain.

### Ingestion
The step that turns a submitted repository URL into a local tree: strict
URL validation, shallow clone with timeouts and hooks/submodules disabled,
into a temporary directory that is always cleaned up. Analysed code is
never executed during ingestion or any later step.

## Confirmed product decisions

- Primary user and secondary audience as defined above.
- Initial support: **public GitHub repositories only**, no account required.
- Private repositories and authentication come in a later milestone.
- Prioritise actionable insight and explainability over decorative dashboards.
