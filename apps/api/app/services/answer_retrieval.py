"""Deterministic evidence retrieval for natural-language questions.

Scores extracted symbols (name/parent/path tokens) and source lines
(identifier tokens) against the tokenized question, with light stemming
and a small synonym map (save/saving/store/persist...). No embeddings, no
network: the same analysed tree always yields the same evidence ranking.

The extractive answer only claims what the top evidence shows. Facets of
the implied flow that retrieval could not verify (caller, persistence,
client trigger) are reported as ``unverified_parts`` instead of being
invented.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.analyzers.tree_sitter_parser import ParsedFile

_STOPWORDS = {
    "where", "how", "what", "when", "which", "who", "do", "does", "is", "are",
    "the", "a", "an", "in", "on", "of", "to", "for", "i", "you", "we", "me",
    "my", "change", "make", "made", "code", "codebase", "repository", "repo",
    "app", "application", "happens", "happen", "takes", "take", "place",
    "located", "find", "show", "tell", "please", "can", "this", "that",
}

_SYNONYMS: dict[str, set[str]] = {
    "sav": {"save", "saved", "saving", "store", "stored", "persist", "write", "update"},
    "stor": {"store", "storage", "save", "persist", "database", "db"},
    "persist": {"persist", "save", "store", "database", "db"},
    "updat": {"update", "save", "edit", "modify", "change"},
    "creat": {"create", "add", "new", "insert"},
    "delet": {"delete", "remove"},
    "document": {"document", "doc"},
    "doc": {"doc", "document"},
    "auth": {"auth", "login", "session", "user"},
    "user": {"user", "account", "auth"},
    "ui": {"ui", "page", "component", "screen", "view"},
    "page": {"page", "screen", "view", "component"},
    "api": {"api", "route", "endpoint", "controller", "request"},
    "route": {"route", "router", "endpoint", "api"},
}

_WRITE_TOKENS = {"sav", "stor", "persist", "updat", "creat", "delet", "writ", "insert"}
_CLIENT_TOKENS = {"ui", "page", "screen", "click", "button", "client", "front end", "frontend"}
_PERSISTENCE_MARKERS = (
    ".save(", "insert", "update(", "create(", "findbyidandupdate", "findoneandupdate",
    "upsert", "collection(", ".insertone", ".updateone", "repo.save", "repository.save",
    "db.", "database", "insert into", "update set",
)

_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9]*")
_CAMEL_RE = re.compile(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z0-9]*|[a-z][a-z0-9]*|[0-9]+")


def stem(token: str) -> str:
    """Crude suffix stemming so saving/saved/save share the query stem 'sav'."""
    word = token.lower()
    if word == "save":
        return "sav"
    if word == "store":
        return "stor"
    if word == "update":
        return "updat"
    for suffix in ("ing", "edly", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


def tokenize(text: str) -> set[str]:
    tokens: set[str] = set()
    for raw in _TOKEN_RE.findall(text):
        for piece in _CAMEL_RE.findall(raw) or [raw]:
            stemmed = stem(piece)
            if len(stemmed) >= 2 and stemmed not in _STOPWORDS:
                tokens.add(stemmed)
    return tokens


def _expand(query_tokens: set[str]) -> set[str]:
    expanded = set(query_tokens)
    for token in query_tokens:
        expanded |= _SYNONYMS.get(token, set())
        expanded |= {stem(s) for s in _SYNONYMS.get(token, set())}
    return expanded


@dataclass(frozen=True)
class Evidence:
    file_path: str
    start_line: int
    end_line: int
    label: str
    snippet: str
    score: int
    symbol_name: str | None = None


@dataclass
class RetrievalResult:
    primary: list[Evidence]
    matches: list[Evidence]
    unverified_parts: list[str]
    evidence_strength: str  # strong | weak


def _snippet(source_lines: list[str], start: int, end: int, max_lines: int = 3) -> str:
    chosen = source_lines[start - 1 : min(end, start - 1 + max_lines)]
    text = "\n".join(line.strip() for line in chosen if line.strip())
    return text[:300]


def retrieve(
    *,
    question: str,
    parsed_files: list[ParsedFile],
    sources: dict[str, str],
) -> RetrievalResult:
    """Score symbols and source lines against the question."""
    query = _expand(tokenize(question))
    if not query:
        return RetrievalResult([], [], ["the question had no searchable terms"], "weak")

    symbol_evidence: list[Evidence] = []
    line_evidence: list[Evidence] = []

    for parsed in parsed_files:
        source_lines = sources.get(parsed.relative_path, "").splitlines()
        path_tokens = tokenize(parsed.relative_path)
        for symbol in parsed.symbols:
            name_tokens = tokenize(symbol.name) | tokenize(symbol.parent or "")
            score = 3 * len(name_tokens & query) + len(path_tokens & query)
            if symbol.name.lower() in question.lower():
                score += 4
            if score > 0:
                symbol_evidence.append(
                    Evidence(
                        file_path=parsed.relative_path,
                        start_line=symbol.start_line,
                        end_line=symbol.end_line,
                        label=f"{symbol.name} ({symbol.kind.replace('_', ' ')})",
                        snippet=_snippet(source_lines, symbol.start_line, symbol.end_line),
                        score=score,
                        symbol_name=symbol.name,
                    )
                )
        for offset, line in enumerate(source_lines):
            line_tokens = tokenize(line)
            hits = len(line_tokens & query)
            if hits >= 2:
                line_evidence.append(
                    Evidence(
                        file_path=parsed.relative_path,
                        start_line=offset + 1,
                        end_line=offset + 1,
                        label=f"line {offset + 1}",
                        snippet=line.strip()[:300],
                        score=hits,
                    )
                )

    symbol_evidence.sort(key=lambda e: (-e.score, e.file_path, e.start_line))
    line_evidence.sort(key=lambda e: (-e.score, e.file_path, e.start_line))

    primary = symbol_evidence[:3]
    rest: list[Evidence] = []
    seen_ranges = {(e.file_path, e.start_line) for e in primary}
    for evidence in symbol_evidence[3:] + line_evidence:
        key = (evidence.file_path, evidence.start_line)
        if key in seen_ranges:
            continue
        seen_ranges.add(key)
        rest.append(evidence)
        if len(rest) >= 5:
            break

    top_score = primary[0].score if primary else 0
    strength = "strong" if top_score >= 5 else "weak"

    unverified = _unverified_parts(query, primary, parsed_files, sources)
    return RetrievalResult(primary, rest, unverified, strength)


def _unverified_parts(
    query: set[str],
    primary: list[Evidence],
    parsed_files: list[ParsedFile],
    sources: dict[str, str],
) -> list[str]:
    if not primary:
        return ["no analysed code matched the question"]
    parts: list[str] = []
    top = primary[0]

    # Caller facet: does any other file reference the top symbol by name?
    if top.symbol_name:
        referenced_elsewhere = any(
            path != top.file_path and re.search(rf"\b{re.escape(top.symbol_name)}\b", text)
            for path, text in sources.items()
        )
        if not referenced_elsewhere:
            parts.append(
                f"what calls `{top.symbol_name}` (no caller found in the analysed files)"
            )

    # Persistence facet (only when the question is about writing data).
    if query & _WRITE_TOKENS:
        top_files_text = " ".join(sources.get(e.file_path, "").lower() for e in primary)
        if not any(marker in top_files_text for marker in _PERSISTENCE_MARKERS):
            parts.append("the actual persistence/storage call")

    # Client-trigger facet (only when the question mentions UI/client).
    if query & {stem(t) for t in _CLIENT_TOKENS}:
        client_evidence = any(
            token in (_top_path_text(e) )
            for e in primary
            for token in ("client", "component", "page", "screen", "view")
        )
        if not client_evidence:
            parts.append("the client/UI code that triggers this")

    return parts


def _top_path_text(evidence: Evidence) -> str:
    return evidence.file_path.lower()


def compose_extractive_answer(
    question: str, result: RetrievalResult
) -> str:
    """Template answer over retrieved evidence only."""
    if not result.primary and not result.matches:
        return (
            "I could not find analysed code matching that question. "
            "Try naming a feature, file, or function (for example \"documents\" or \"save\")."
        )
    top = (result.primary or result.matches)[0]
    lines: list[str] = []
    if result.evidence_strength == "weak":
        lines.append("Low-confidence best matches — check these first:")
    else:
        lines.append(f"Start with `{top.label}` in `{top.file_path}:{top.start_line}`.")
    for evidence in result.primary[:3]:
        lines.append(f"- `{evidence.label}` — {evidence.file_path}:{evidence.start_line}")
    if result.unverified_parts:
        lines.append(
            "Still unverified: " + "; ".join(result.unverified_parts) + "."
        )
    return "\n".join(lines)
