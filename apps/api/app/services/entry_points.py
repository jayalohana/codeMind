"""Deterministic entry-point detection with plain-language reasons.

Three evidence tiers, strongest first:

1. ``manifest`` (confirmed): paths named by ``package.json``
   (``main``/``module``/``browser``/``bin``/string-``exports``) that resolve
   to analysed files.
2. ``convention`` (likely): root or ``src/`` ``index.*`` files.
3. ``inferred`` (likely): analysed files imported by nobody whose own
   outgoing imports fan out — plausible app roots that nothing points at.

Each file gets at most one entry, from its strongest evidence. Weak/absent
evidence yields an empty list (the UI says so) rather than a guess dressed
up as fact. Manifest data is read as inert JSON; nothing is executed.
"""

from __future__ import annotations

import posixpath
from dataclasses import dataclass

from app.services.import_resolution import resolve_import

_MANIFEST_FIELDS = ("main", "module", "browser", "bin", "exports")
_INDEX_BASENAMES = {"index.js", "index.jsx", "index.ts", "index.tsx",
                    "index.mjs", "index.cjs", "index.mts", "index.cts"}
_MAX_ENTRY_POINTS = 5
_MIN_FANOUT = 2


@dataclass(frozen=True)
class EntryPointCandidate:
    path: str
    reason: str
    confidence: str  # confirmed | likely
    source: str  # manifest | convention | inferred
    rank: int  # lower = stronger evidence


def _manifest_paths(manifest: dict | None) -> list[tuple[str, str]]:
    """(field, specifier) pairs named by package.json, in field order."""
    if not manifest:
        return []
    found: list[tuple[str, str]] = []
    for field_name in _MANIFEST_FIELDS:
        value = manifest.get(field_name)
        specifiers: list[str] = []
        if isinstance(value, str):
            specifiers.append(value)
        elif isinstance(value, dict):
            # bin/exports maps: take string values (exports "." preferred).
            items = value.get(".") if field_name == "exports" else None
            candidates = [items] if items else list(value.values())
            queue = list(candidates)
            while queue:
                item = queue.pop(0)
                if isinstance(item, str):
                    specifiers.append(item)
                elif isinstance(item, dict):
                    queue.extend(item.values())
        for specifier in specifiers:
            if "://" not in specifier and not specifier.startswith("/"):
                found.append((field_name, specifier))
    return found


def detect_entry_points(
    *,
    analyzed_paths: set[str],
    manifest: dict | None,
    imported_by_counts: dict[str, int],
    local_import_counts: dict[str, int],
) -> list[EntryPointCandidate]:
    """Return up to five entry points, strongest evidence first."""
    chosen: dict[str, EntryPointCandidate] = {}

    def offer(candidate: EntryPointCandidate) -> None:
        existing = chosen.get(candidate.path)
        if existing is None or candidate.rank < existing.rank:
            chosen[candidate.path] = candidate

    for field_name, specifier in _manifest_paths(manifest):
        # Manifest paths are package-root relative and often omit "./"
        # (e.g. "main": "server/index.js"); normalize to a relative form.
        normalized = specifier if specifier.startswith(("./", "../")) else f"./{specifier}"
        resolved = resolve_import("package.json", normalized, analyzed_paths)
        if resolved:
            offer(
                EntryPointCandidate(
                    path=resolved,
                    reason=f'`package.json` points here via "{field_name}" — the declared entry point.',
                    confidence="confirmed",
                    source="manifest",
                    rank=0,
                )
            )

    for path in sorted(analyzed_paths):
        basename = posixpath.basename(path)
        if basename not in _INDEX_BASENAMES:
            continue
        directory = posixpath.dirname(path)
        if directory in {"", "src", "app"}:
            label = "at the repository root" if not directory else f"in `{directory}/`"
            offer(
                EntryPointCandidate(
                    path=path,
                    reason=f"Conventional entry point {label} (`{basename}`).",
                    confidence="likely",
                    source="convention",
                    rank=1,
                )
            )

    for path in sorted(analyzed_paths):
        if path in chosen:
            continue
        if imported_by_counts.get(path, 0) > 0:
            continue
        fanout = local_import_counts.get(path, 0)
        if fanout >= _MIN_FANOUT:
            offer(
                EntryPointCandidate(
                    path=path,
                    reason=(
                        "Not imported by any analysed file, and it pulls in "
                        f"{fanout} local files — a likely place the app starts."
                    ),
                    confidence="likely",
                    source="inferred",
                    rank=2,
                )
            )

    ordered = sorted(chosen.values(), key=lambda c: (c.rank, c.path))
    return ordered[:_MAX_ENTRY_POINTS]
