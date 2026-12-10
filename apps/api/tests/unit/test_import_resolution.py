"""Relative import resolution: extensionless, index, packages, escapes."""

from app.services.import_resolution import is_relative_specifier, resolve_import

ANALYZED = {
    "client/src/App.js",
    "client/src/component/Editor.jsx",
    "src/index.ts",
    "src/components/index.tsx",
    "src/lib/util.ts",
    "src/plain.js",
}


def test_extensionless_jsx_import():
    # The CoWrite verification case.
    assert (
        resolve_import("client/src/App.js", "./component/Editor", ANALYZED)
        == "client/src/component/Editor.jsx"
    )


def test_explicit_extension_and_parent_traversal():
    assert (
        resolve_import("client/src/App.js", "./component/Editor.jsx", ANALYZED)
        == "client/src/component/Editor.jsx"
    )
    assert (
        resolve_import("src/components/index.tsx", "../lib/util", ANALYZED)
        == "src/lib/util.ts"
    )


def test_directory_index_resolution():
    assert (
        resolve_import("src/index.ts", "./components", ANALYZED)
        == "src/components/index.tsx"
    )


def test_js_extension_resolves_to_ts_file():
    assert resolve_import("src/index.ts", "./lib/util.js", ANALYZED) == "src/lib/util.ts"


def test_package_and_absolute_specifiers_do_not_resolve():
    for source in ("react", "@scope/pkg", "node:fs", "/abs/path.js"):
        assert resolve_import("client/src/App.js", source, ANALYZED) is None
        assert not is_relative_specifier(source)


def test_unresolved_relative_import_returns_none():
    assert resolve_import("client/src/App.js", "./component/Missing", ANALYZED) is None


def test_import_escaping_repo_root_returns_none():
    assert resolve_import("src/index.ts", "../../etc/passwd", ANALYZED) is None
    assert resolve_import("src/index.ts", "../outside", ANALYZED) is None


def test_query_and_fragment_are_ignored():
    assert (
        resolve_import("client/src/App.js", "./component/Editor?raw", ANALYZED)
        == "client/src/component/Editor.jsx"
    )
