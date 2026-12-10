"""Pipeline + statistics over a local fixture repository (no network)."""

from pathlib import Path

from app.core.config import Settings
from app.models.analysis import RepositoryMetadata
from app.services.analysis_pipeline import analyze_path

FIXTURE_REPO = Path(__file__).resolve().parents[1] / "fixtures" / "sample_repo"


def _metadata() -> RepositoryMetadata:
    return RepositoryMetadata(
        owner="codemind-fixture", name="sample_repo",
        url="https://github.com/codemind-fixture/sample_repo",
    )


def test_analyzes_fixture_repo_without_network():
    result = analyze_path(FIXTURE_REPO, _metadata(), Settings())

    paths = [f.path for f in result.files]
    assert paths == ["src/Widget.tsx", "src/broken.js", "src/greet.js", "src/index.ts"]
    assert "node_modules/pkg/index.js" not in paths
    assert not any(".env" in p for p in paths)

    stats = result.statistics
    assert stats.total_files == 4
    assert stats.javascript_files == 2
    assert stats.typescript_files == 2
    assert stats.lines_of_code > 0
    assert stats.lines_of_code == stats.lines_total - stats.lines_blank - stats.lines_comment
    assert stats.function_count >= 3  # greet, main, shout
    assert stats.class_count == 1  # Widget
    assert stats.import_count >= 3
    assert stats.export_count >= 4
    assert stats.largest_files, "largest_files should be populated"

    symbol_names = {s.name for s in result.symbols}
    assert {"main", "greet", "shout", "Widget", "render"} <= symbol_names

    # Broken file produces a warning and is flagged, others still analysed.
    broken = next(f for f in result.files if f.path == "src/broken.js")
    assert broken.has_parse_error is True
    assert any("broken.js" in w for w in result.warnings)

    # Secrets never leak into any part of the response payload.
    payload = result.model_dump_json()
    assert "do-not-leak" not in payload
    assert "shouldNotAppear" not in payload


def test_pipeline_resolves_relative_imports():
    result = analyze_path(FIXTURE_REPO, _metadata(), Settings())
    resolved = {
        (i.file_path, i.source): i.resolved_path for i in result.imports
    }
    # Extensionless imports resolve to the real analysed files.
    assert resolved[("src/index.ts", "./greet")] == "src/greet.js"
    assert resolved[("src/index.ts", "./Widget")] == "src/Widget.tsx"
    # Package imports never resolve.
    assert resolved[("src/Widget.tsx", "react")] is None


def test_pipeline_respects_file_limit(tmp_path):
    for i in range(5):
        (tmp_path / f"f{i}.js").write_text("export const x = 1;\n", encoding="utf-8")
    settings = Settings(max_files=2)
    result = analyze_path(tmp_path, _metadata(), settings)
    assert result.statistics.total_files == 2
    assert result.statistics.skipped_files >= 3
