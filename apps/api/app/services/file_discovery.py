"""Deterministic discovery and filtering of JS/TS files in a cloned tree.

Every path is treated as untrusted: symlinks are never followed, resolved
paths must stay inside the clone root, and secret-looking, generated,
lock, binary, and dependency files are excluded *before* any byte of them
is read. Ordering is sorted by relative POSIX path so results are stable
across runs and machines. Limits produce warnings, not silent loss.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

# Extension -> (language label, tree-sitter grammar family)
EXTENSION_LANGUAGES: dict[str, tuple[str, str]] = {
    ".js": ("JavaScript", "javascript"),
    ".jsx": ("JavaScript", "javascript"),
    ".mjs": ("JavaScript", "javascript"),
    ".cjs": ("JavaScript", "javascript"),
    ".ts": ("TypeScript", "typescript"),
    ".mts": ("TypeScript", "typescript"),
    ".cts": ("TypeScript", "typescript"),
    ".tsx": ("TypeScript", "tsx"),
}

EXCLUDED_DIR_NAMES = {
    ".git", "node_modules", "dist", "build", "coverage", "vendor",
    ".next", ".turbo", "out", "__pycache__",
}

EXCLUDED_FILE_NAMES = {
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb",
    "Cargo.lock", "Gemfile.lock", "poetry.lock",
}

# Secret/credential patterns — never read, never even stat beyond name match.
_SECRET_PATTERNS = [
    re.compile(r"^\.env($|\.)"),          # .env, .env.local, ...
    re.compile(r"\.(pem|key|p12|pfx|keystore|jks)$", re.IGNORECASE),
    re.compile(r"^(id_rsa|id_ed25519|id_ecdsa|id_dsa)(\..*)?$"),
    re.compile(r"(credentials|secrets?|token|passwd|password)", re.IGNORECASE),
    re.compile(r"\.(credentials|netrc)$", re.IGNORECASE),
]

_GENERATED_NAME_RE = re.compile(r"(\.min\.(js|mjs|cjs)$|\.generated\.|\.gen\.)", re.IGNORECASE)
_GENERATED_MARKER_RE = re.compile(r"@generated", re.IGNORECASE)
_HEADER_BYTES = 512


@dataclass(frozen=True)
class DiscoveredFile:
    """One analysable file inside the clone root."""

    absolute_path: Path
    relative_path: str  # POSIX-style, relative to the clone root
    language: str
    grammar: str  # javascript | typescript | tsx
    size_bytes: int


@dataclass
class DiscoveryResult:
    files: list[DiscoveredFile]
    skipped_count: int
    warnings: list[str]


def _is_secret_name(name: str) -> bool:
    return any(p.search(name) for p in _SECRET_PATTERNS)


def discover_files(
    root: Path,
    *,
    max_files: int,
    max_file_bytes: int,
    max_total_bytes: int,
) -> DiscoveryResult:
    """Find analysable JS/TS files under ``root`` subject to the limits."""
    root = root.resolve()
    warnings: list[str] = []
    candidates: list[DiscoveredFile] = []
    skipped = 0
    truncated_by_count = False

    def exceeds_limits() -> bool:
        return len(candidates) >= max_files

    for dirpath, dirnames, filenames in _walk(root):
        # Prune excluded and symlinked directories in-place (topdown walk).
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in EXCLUDED_DIR_NAMES and not (Path(dirpath) / d).is_symlink()
        )
        for name in sorted(filenames):
            if exceeds_limits():
                truncated_by_count = True
                skipped += 1
                continue
            discovered = _consider_file(
                root, Path(dirpath) / name,
                max_file_bytes=max_file_bytes,
                warnings=warnings,
            )
            if discovered is None:
                skipped += 1
            else:
                candidates.append(discovered)

    candidates.sort(key=lambda f: f.relative_path)

    total = 0
    kept: list[DiscoveredFile] = []
    for cand in candidates:
        if total + cand.size_bytes > max_total_bytes:
            warnings.append(
                f"Stopped after {len(kept)} files: combined size limit "
                f"({max_total_bytes} bytes) reached; remaining files were skipped."
            )
            skipped += len(candidates) - len(kept)
            break
        total += cand.size_bytes
        kept.append(cand)

    if truncated_by_count:
        warnings.insert(
            0,
            f"More than {max_files} JavaScript/TypeScript files found; "
            "only the first files (sorted by path) were analysed.",
        )

    if not kept:
        warnings.append("No JavaScript or TypeScript files were found in this repository.")

    logger.info("Discovered %d analysable files (%d skipped)", len(kept), skipped)
    return DiscoveryResult(files=kept, skipped_count=skipped, warnings=warnings)


def _walk(root: Path):
    """Yield (dirpath, dirnames, filenames) without following symlinks.

    Implemented via os.walk with followlinks=False; discovery also prunes
    symlinked dirs explicitly, so symlinked content is never entered.
    """
    import os

    yield from os.walk(root, topdown=True, followlinks=False)


def _consider_file(
    root: Path,
    path: Path,
    *,
    max_file_bytes: int,
    warnings: list[str],
) -> DiscoveredFile | None:
    """Return a DiscoveredFile, or None (with a warning when noteworthy)."""
    name = path.name
    suffix = path.suffix.lower()
    if suffix not in EXTENSION_LANGUAGES or name in EXCLUDED_FILE_NAMES:
        return None
    if _is_secret_name(name):
        return None  # silently excluded; never read

    # Path-traversal / symlink defence: refuse anything that is a symlink
    # or resolves outside the clone root.
    if path.is_symlink():
        warnings.append(f"Skipped symlinked file: {name}")
        return None
    try:
        resolved = path.resolve()
        resolved.relative_to(root)
    except (OSError, ValueError):
        warnings.append(f"Skipped file outside repository root: {name}")
        return None

    try:
        size = resolved.stat().st_size
    except OSError:
        return None
    if size > max_file_bytes:
        warnings.append(
            f"Skipped oversized file ({size} bytes > {max_file_bytes} limit): "
            f"{resolved.relative_to(root).as_posix()}"
        )
        return None

    language, grammar = EXTENSION_LANGUAGES[suffix]
    relative = resolved.relative_to(root).as_posix()

    if _GENERATED_NAME_RE.search(name):
        return None
    # Peek at the header only to detect generated markers / binary content.
    try:
        with resolved.open("rb") as fh:
            header = fh.read(_HEADER_BYTES)
    except OSError:
        return None
    if b"\x00" in header:
        return None  # binary content wearing a .js name
    if _GENERATED_MARKER_RE.search(header.decode("utf-8", errors="ignore")):
        return None

    return DiscoveredFile(
        absolute_path=resolved,
        relative_path=relative,
        language=language,
        grammar=grammar,
        size_bytes=size,
    )
