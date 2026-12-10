"""End-to-end orchestration: clone -> discover -> parse -> summarise.

The HTTP layer calls :func:`analyze_repository`; tests call
:func:`analyze_path` directly on local fixture directories so the suite
needs no network. The clone lives in a ``TemporaryDirectory`` whose cleanup
runs on every exit path (success, timeout, parse failure).
"""

from __future__ import annotations

import json
import logging
import tempfile
from pathlib import Path

from app.analyzers.statistics import count_classes, count_functions, count_methods
from app.analyzers.tree_sitter_parser import ParsedFile, parse_source
from app.core.config import Settings
from app.models.analysis import (
    AnalysisResponse,
    EntryPointRef,
    ExportRef,
    FileAnalysis,
    ImportRef,
    RepositoryMetadata,
    RepositoryStatistics,
    SymbolRef,
)
from app.services.entry_points import detect_entry_points
from app.services.file_discovery import discover_files
from app.services.github_url import GitHubRepositoryRef
from app.services.import_resolution import resolve_import
from app.services.repository_ingestion import clone_repository

logger = logging.getLogger(__name__)

_LARGEST_FILES_LIMIT = 5


def analyze_repository_with_sources(
    ref: GitHubRepositoryRef, settings: Settings
) -> tuple[AnalysisResponse, list[ParsedFile], dict[str, str]]:
    """Clone + analyse, retaining sources (used by the ask endpoint)."""
    with tempfile.TemporaryDirectory(prefix="codemind-analysis-") as tmp:
        destination = Path(tmp) / "repo"
        commit_sha = clone_repository(
            ref, destination, timeout_seconds=settings.clone_timeout_seconds
        )
        metadata = RepositoryMetadata(
            owner=ref.owner, name=ref.repo, url=ref.web_url, commit_sha=commit_sha
        )
        return _analyze_path_internal(destination, metadata, settings)


def analyze_repository(ref: GitHubRepositoryRef, settings: Settings) -> AnalysisResponse:
    """Clone ``ref`` into a temporary directory and analyse it structurally."""
    with tempfile.TemporaryDirectory(prefix="codemind-analysis-") as tmp:
        destination = Path(tmp) / "repo"
        commit_sha = clone_repository(
            ref, destination, timeout_seconds=settings.clone_timeout_seconds
        )
        metadata = RepositoryMetadata(
            owner=ref.owner, name=ref.repo, url=ref.web_url, commit_sha=commit_sha
        )
        return analyze_path(destination, metadata, settings)


def analyze_path(root: Path, metadata: RepositoryMetadata, settings: Settings) -> AnalysisResponse:
    """Analyse an already-present local tree (cloned repo or test fixture)."""
    response, _parsed, _sources = _analyze_path_internal(root, metadata, settings)
    return response


def analyze_path_with_sources(
    root: Path, metadata: RepositoryMetadata, settings: Settings
) -> tuple[AnalysisResponse, list[ParsedFile], dict[str, str]]:
    """Like :func:`analyze_path` but also returns parsed files and sources.

    Used by the ask endpoint, whose retrieval scores source identifiers
    and quotes evidence snippets. Sources stay in memory only.
    """
    return _analyze_path_internal(root, metadata, settings)


def _analyze_path_internal(
    root: Path, metadata: RepositoryMetadata, settings: Settings
) -> tuple[AnalysisResponse, list[ParsedFile], dict[str, str]]:
    discovery = discover_files(
        root,
        max_files=settings.max_files,
        max_file_bytes=settings.max_file_bytes,
        max_total_bytes=settings.max_total_bytes,
    )
    warnings = list(discovery.warnings)
    parsed_files: list[ParsedFile] = []
    sources: dict[str, str] = {}

    for discovered in discovery.files:
        try:
            source = discovered.absolute_path.read_bytes()
        except OSError:
            warnings.append(f"Could not read file: {discovered.relative_path}")
            continue
        sources[discovered.relative_path] = source.decode("utf-8", errors="replace")
        parsed = parse_source(
            relative_path=discovered.relative_path,
            language=discovered.language,
            grammar=discovered.grammar,
            source=source,
        )
        if parsed.has_parse_error:
            warnings.append(
                f"Syntax errors while parsing {discovered.relative_path}; "
                "partial results may be incomplete."
            )
        parsed_files.append(parsed)

    logger.info(
        "Analysed %d files for %s/%s (%d warnings)",
        len(parsed_files), metadata.owner, metadata.name, len(warnings),
    )
    manifest = _read_manifest(root)
    response = _build_response(metadata, parsed_files, discovery.skipped_count, warnings, manifest)
    return response, parsed_files, sources


def _read_manifest(root: Path) -> dict | None:
    """Read package.json as inert JSON (size-capped); never execute anything."""
    manifest_path = root.resolve() / "package.json"
    try:
        if manifest_path.is_symlink() or manifest_path.stat().st_size > 1_000_000:
            return None
        data = json.loads(manifest_path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _build_response(
    metadata: RepositoryMetadata,
    parsed_files: list[ParsedFile],
    skipped_count: int,
    warnings: list[str],
    manifest: dict | None = None,
) -> AnalysisResponse:
    files = [_to_file_analysis(p) for p in parsed_files]
    files.sort(key=lambda f: f.path)

    symbols = [
        SymbolRef(
            id=s.id, file_path=s.file_path, name=s.name, kind=s.kind,
            start_line=s.start_line, end_line=s.end_line,
            exported=s.exported, parent=s.parent,
        )
        for p in parsed_files for s in p.symbols
    ]
    symbols.sort(key=lambda s: (s.file_path, s.start_line, s.name))

    analyzed_paths = {f.path for f in files}
    imports = [
        ImportRef(
            file_path=i.file_path, source=i.source, kind=i.kind,
            start_line=i.start_line, end_line=i.end_line,
            resolved_path=resolve_import(i.file_path, i.source, analyzed_paths),
        )
        for p in parsed_files for i in p.imports
    ]
    imports.sort(key=lambda i: (i.file_path, i.start_line, i.source))

    exports = [
        ExportRef(
            file_path=e.file_path, name=e.name, kind=e.kind,
            start_line=e.start_line, end_line=e.end_line,
        )
        for p in parsed_files for e in p.exports
    ]
    exports.sort(key=lambda e: (e.file_path, e.start_line, e.name))

    lines_total = sum(f.lines_total for f in files)
    lines_blank = sum(f.lines_blank for f in files)
    lines_comment = sum(f.lines_comment for f in files)
    largest = sorted(files, key=lambda f: (-f.lines_total, f.path))[:_LARGEST_FILES_LIMIT]

    statistics = RepositoryStatistics(
        total_files=len(files),
        javascript_files=sum(1 for f in files if f.language == "JavaScript"),
        typescript_files=sum(1 for f in files if f.language == "TypeScript"),
        lines_total=lines_total,
        lines_blank=lines_blank,
        lines_comment=lines_comment,
        lines_of_code=lines_total - lines_blank - lines_comment,
        function_count=sum(f.function_count for f in files),
        method_count=sum(count_methods(p) for p in parsed_files),
        class_count=sum(f.class_count for f in files),
        import_count=len(imports),
        export_count=len(exports),
        skipped_files=skipped_count,
        largest_files=largest,
    )

    imported_by_counts: dict[str, int] = {}
    local_import_counts: dict[str, int] = {}
    for imp in imports:
        if imp.resolved_path:
            imported_by_counts[imp.resolved_path] = imported_by_counts.get(imp.resolved_path, 0) + 1
            local_import_counts[imp.file_path] = local_import_counts.get(imp.file_path, 0) + 1
    entry_points = [
        EntryPointRef(path=c.path, reason=c.reason, confidence=c.confidence, source=c.source)
        for c in detect_entry_points(
            analyzed_paths=analyzed_paths,
            manifest=manifest,
            imported_by_counts=imported_by_counts,
            local_import_counts=local_import_counts,
        )
    ]

    return AnalysisResponse(
        repository=metadata,
        entry_points=entry_points,
        statistics=statistics,
        files=files,
        symbols=symbols,
        imports=imports,
        exports=exports,
        warnings=warnings,
    )


def _to_file_analysis(parsed: ParsedFile) -> FileAnalysis:
    return FileAnalysis(
        id=parsed.relative_path,
        path=parsed.relative_path,
        language=parsed.language,
        size_bytes=parsed.size_bytes,
        lines_total=parsed.lines_total,
        lines_blank=parsed.lines_blank,
        lines_comment=parsed.lines_comment,
        function_count=count_functions(parsed),
        class_count=count_classes(parsed),
        import_count=len(parsed.imports),
        export_count=len(parsed.exports),
        has_parse_error=parsed.has_parse_error,
    )
