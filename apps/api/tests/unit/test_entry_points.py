"""Entry-point detection: manifest > convention > inferred, one reason each."""

from app.services.entry_points import detect_entry_points


def _detect(paths, manifest=None, imported_by=None, fanout=None):
    return detect_entry_points(
        analyzed_paths=set(paths),
        manifest=manifest,
        imported_by_counts=imported_by or {},
        local_import_counts=fanout or {},
    )


def test_manifest_main_is_confirmed_entry_point():
    result = _detect(
        ["src/index.jsx", "server/index.js"],
        manifest={"main": "server/index.js"},
        imported_by={"server/index.js": 0},
        fanout={"server/index.js": 4},
    )
    top = result[0]
    assert top.path == "server/index.js"
    assert top.confidence == "confirmed"
    assert top.source == "manifest"
    assert '"main"' in top.reason


def test_manifest_extensionless_and_exports():
    result = _detect(
        ["lib/main.ts"],
        manifest={"exports": {".": "./lib/main"}},
    )
    assert result[0].path == "lib/main.ts"
    assert result[0].source == "manifest"


def test_root_index_is_likely_convention():
    result = _detect(["index.tsx", "src/App.tsx"], imported_by={"index.tsx": 0})
    assert result[0].path == "index.tsx"
    assert result[0].confidence == "likely"
    assert result[0].source == "convention"


def test_strongest_evidence_wins_one_reason_per_file():
    result = _detect(
        ["src/index.ts"],
        manifest={"main": "src/index.ts"},
        fanout={"src/index.ts": 9},
    )
    assert len([c for c in result if c.path == "src/index.ts"]) == 1
    assert result[0].source == "manifest"


def test_inferred_unimported_high_fanout():
    result = _detect(
        ["tools/dev-server.js", "src/util.js"],
        imported_by={"src/util.js": 3},
        fanout={"tools/dev-server.js": 5, "src/util.js": 0},
    )
    assert [c.path for c in result] == ["tools/dev-server.js"]
    assert result[0].confidence == "likely"
    assert result[0].source == "inferred"
    assert "5 local files" in result[0].reason


def test_no_evidence_returns_empty():
    result = _detect(["a.js", "b.js"], imported_by={"a.js": 1, "b.js": 1})
    assert result == []
