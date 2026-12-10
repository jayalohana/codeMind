"""Resolution of relative imports against the analysed file set.

Only specifiers starting with ``./`` or ``../`` (or exactly ``.``/``..``)
can resolve; package names (``react``, ``@scope/pkg``) and absolute paths
return ``None`` and stay plain text in the UI. Resolution mirrors common
JS/TS bundler behaviour, deterministically:

1. the specifier as-is (e.g. ``./Editor.jsx``),
2. with each source extension appended (``./component/Editor`` ->
   ``Editor.jsx`` / ``Editor.tsx`` / ...),
3. TypeScript-style ``.js`` -> ``.ts`` substitution (``./foo.js`` ->
   ``foo.ts``),
4. as a directory index (``./components`` -> ``components/index.*``).

The first candidate present in the analysed set wins; extension order is
fixed, so results are stable across runs.
"""

from __future__ import annotations

import posixpath
from urllib.parse import unquote

SOURCE_EXTENSIONS = (".tsx", ".ts", ".jsx", ".js", ".mts", ".cts", ".mjs", ".cjs")

# A specifier may carry an explicit .js/.mjs/.cjs extension while the real
# file is TypeScript (NodeNext/TS convention).
_EXTENSION_SUBSTITUTIONS: dict[str, tuple[str, ...]] = {
    ".js": (".ts", ".tsx", ".mts", ".cts"),
    ".mjs": (".mts",),
    ".cjs": (".cts",),
}


def is_relative_specifier(source: str) -> bool:
    return source in {".", ".."} or source.startswith(("./", "../"))


def resolve_import(
    importer_path: str,
    source: str,
    analyzed_paths: frozenset[str] | set[str],
) -> str | None:
    """Resolve one import specifier to an analysed relative path, or None."""
    if not is_relative_specifier(source):
        return None

    specifier = unquote(source.split("?", 1)[0].split("#", 1)[0])
    importer_dir = posixpath.dirname(importer_path)
    base = posixpath.normpath(posixpath.join(importer_dir, specifier))
    if base.startswith("../") or base == "..":
        return None  # escapes the repository root

    for candidate in _candidates(base):
        if candidate in analyzed_paths:
            return candidate
    return None


def _candidates(base: str):
    yield base
    for ext in SOURCE_EXTENSIONS:
        yield f"{base}{ext}"
    for from_ext, to_exts in _EXTENSION_SUBSTITUTIONS.items():
        if base.endswith(from_ext):
            stem = base[: -len(from_ext)]
            for to_ext in to_exts:
                yield f"{stem}{to_ext}"
    for ext in SOURCE_EXTENSIONS:
        yield f"{base}/index{ext}"
