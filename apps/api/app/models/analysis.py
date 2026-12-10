"""Request/response schemas for repository structural analysis (Milestone 1)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class AnalyzeRepositoryRequest(BaseModel):
    """Input for ``POST /api/v1/repos/analyze``."""

    url: str = Field(description="Public GitHub repository URL")


class RepositoryMetadata(BaseModel):
    """Identity of the analysed repository (from the validated URL only)."""

    owner: str
    name: str
    url: str
    commit_sha: str | None = Field(
        default=None,
        description="HEAD commit of the shallow clone; citations pin to it",
    )


class EntryPointRef(BaseModel):
    """A suggested place to start reading, with its plain-language reason."""

    path: str
    reason: str
    confidence: str  # confirmed | likely
    source: str  # manifest | convention | inferred


class FileAnalysis(BaseModel):
    """Per-file structural summary. Counts are measured by Tree-sitter."""

    id: str
    path: str
    language: str
    size_bytes: int
    lines_total: int
    lines_blank: int
    lines_comment: int
    function_count: int
    class_count: int
    import_count: int
    export_count: int
    has_parse_error: bool


class SymbolRef(BaseModel):
    """One extracted declaration (function, method, class, or variable-held function)."""

    id: str
    file_path: str
    name: str
    kind: str  # function | arrow_function | function_expression | class | method
    start_line: int
    end_line: int
    exported: bool
    parent: str | None = None


class ImportRef(BaseModel):
    """One import statement, ``require(...)`` call, or dynamic ``import(...)``."""

    file_path: str
    source: str
    kind: str  # import | require | dynamic_import
    start_line: int
    end_line: int
    resolved_path: str | None = Field(
        default=None,
        description="Analysed file this relative import resolves to, if any",
    )


class ExportRef(BaseModel):
    """One export. ``name`` is ``"default"`` for default exports."""

    file_path: str
    name: str
    kind: str  # named | default | declaration | commonjs
    start_line: int
    end_line: int


class RepositoryStatistics(BaseModel):
    """Aggregated measured statistics (not estimates) for the repository."""

    total_files: int
    javascript_files: int
    typescript_files: int
    lines_total: int
    lines_blank: int
    lines_comment: int
    lines_of_code: int
    function_count: int
    method_count: int
    class_count: int
    import_count: int
    export_count: int
    skipped_files: int
    largest_files: list[FileAnalysis]


class AskRequest(BaseModel):
    """Input for ``POST /api/v1/repos/ask``."""

    url: str = Field(description="Public GitHub repository URL")
    question: str = Field(
        min_length=3, max_length=500,
        description="Natural-language question about the code",
    )


class CitationRef(BaseModel):
    """One piece of retrieved evidence supporting (or matching) an answer."""

    file_path: str
    start_line: int
    end_line: int
    label: str
    snippet: str
    url: str | None = Field(
        default=None,
        description="GitHub blob URL pinned to the analysed commit, if known",
    )


class AskResponse(BaseModel):
    """Evidence-first answer: extractive by default, LLM-phrased if configured."""

    question: str
    answer: str
    citations: list[CitationRef]
    matches: list[CitationRef]
    unverified_parts: list[str]
    evidence_strength: str  # strong | weak
    provider_status: str  # ok (llm used) | not_configured | unavailable
    repository: RepositoryMetadata


class AnalysisResponse(BaseModel):
    """Full structural analysis result returned to the frontend."""

    repository: RepositoryMetadata
    entry_points: list[EntryPointRef] = Field(default_factory=list)
    statistics: RepositoryStatistics
    files: list[FileAnalysis]
    symbols: list[SymbolRef]
    imports: list[ImportRef]
    exports: list[ExportRef]
    warnings: list[str]
