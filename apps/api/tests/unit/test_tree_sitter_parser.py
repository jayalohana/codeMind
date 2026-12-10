"""Tree-sitter parser: JS/TS/JSX/TSX extraction, nesting, errors, stats."""

from app.analyzers.tree_sitter_parser import parse_source


def _parse(source: str, grammar: str = "javascript", path: str = "src/file.js"):
    return parse_source(
        relative_path=path,
        language="JavaScript" if grammar == "javascript" else "TypeScript",
        grammar=grammar,
        source=source.encode(),
    )


JS_SAMPLE = """\
import { helper } from './helper';
import './side-effect';
const local = require('./local');

export function greet(name) {
  const shout = (text) => text.toUpperCase();
  function inner() { return shout(name); }
  return inner();
}

export const arrow = (n) => n + 1;
const fnExpr = function named() { return 2; };
setTimeout(function () { /* anon */ }, 0);
const anonArrow = () => 42;

export class Service extends Base {
  constructor() { this.ready = true; }
  start() { return this.ready; }
  static create() { return new Service(); }
  get label() { return 'svc'; }
}

export default greet;
export { arrow as renamedArrow };
module.exports = { greet };
exports.extra = 1;
"""


def test_extracts_functions_classes_and_methods():
    parsed = _parse(JS_SAMPLE)
    by_name = {s.name: s for s in parsed.symbols}

    assert by_name["greet"].kind == "function"
    assert by_name["greet"].exported is True
    assert by_name["shout"].kind == "arrow_function"
    assert by_name["shout"].parent == "greet"
    assert by_name["inner"].kind == "function"
    assert by_name["inner"].parent == "greet"
    assert by_name["arrow"].kind == "arrow_function"
    assert by_name["arrow"].exported is True
    assert by_name["fnExpr"].kind == "function_expression"
    assert by_name["Service"].kind == "class"
    assert by_name["Service"].exported is True
    assert by_name["start"].kind == "method"
    assert by_name["start"].parent == "Service"
    assert by_name["create"].kind == "method"
    assert by_name["label"].kind == "method"
    # Anonymous functions are present and named, not dropped.
    assert "<anonymous>" in by_name
    # Line numbers are 1-based and ordered.
    assert by_name["greet"].start_line == 5
    assert by_name["greet"].end_line > by_name["greet"].start_line


def test_symbol_ids_are_stable_and_unique():
    parsed = _parse(JS_SAMPLE)
    ids = [s.id for s in parsed.symbols]
    assert len(ids) == len(set(ids))
    again = _parse(JS_SAMPLE)
    assert [s.id for s in again.symbols] == ids


def test_extracts_imports_including_require():
    parsed = _parse(JS_SAMPLE)
    got = {(i.source, i.kind) for i in parsed.imports}
    assert ("./helper", "import") in got
    assert ("./side-effect", "import") in got
    assert ("./local", "require") in got


def test_extracts_exports():
    parsed = _parse(JS_SAMPLE)
    got = {(e.name, e.kind) for e in parsed.exports}
    assert ("greet", "declaration") in got
    assert ("Service", "declaration") in got
    assert ("default", "default") in got
    assert ("arrow", "named") in got  # export { arrow as renamedArrow }
    assert ("default", "commonjs") in got
    assert ("extra", "commonjs") in got


def test_duplicate_names_in_different_files_do_not_collide():
    a = _parse("export function helper() {}\n", path="a.js")
    b = _parse("export function helper() {}\n", path="b.js")
    assert a.symbols[0].id != b.symbols[0].id
    assert a.symbols[0].name == b.symbols[0].name == "helper"


TS_SAMPLE = """\
import type { Config } from './config';

export interface Options { verbose: boolean }

export async function load(opts: Options): Promise<string> {
  const fallback = (): string => 'none';
  return opts.verbose ? fallback() : 'quiet';
}

export abstract class Store<T> {
  abstract get(key: string): T | undefined;
  has(key: string): boolean { return this.get(key) !== undefined; }
}
"""


def test_typescript_extraction():
    parsed = _parse(TS_SAMPLE, grammar="typescript", path="src/store.ts")
    by_name = {s.name: s for s in parsed.symbols}
    assert by_name["load"].kind == "function"
    assert by_name["load"].exported is True
    assert by_name["fallback"].kind == "arrow_function"
    assert by_name["Store"].kind == "class"
    assert by_name["has"].kind == "method"
    assert by_name["has"].parent == "Store"
    assert not parsed.has_parse_error


TSX_SAMPLE = """\
import React from 'react';

export const Badge = ({ label }: { label: string }) => <span>{label}</span>;

export default class Page extends React.Component {
  render() { return <p>Hello</p>; }
}
"""


def test_tsx_with_jsx_extraction():
    parsed = _parse(TSX_SAMPLE, grammar="tsx", path="src/Page.tsx")
    by_name = {s.name: s for s in parsed.symbols}
    assert by_name["Badge"].kind == "arrow_function"
    assert by_name["Page"].kind == "class"
    assert by_name["render"].kind == "method"
    assert not parsed.has_parse_error


def test_jsx_in_javascript_file():
    parsed = _parse(
        "export const El = () => <div className='x'>hi</div>;\n", path="src/el.jsx"
    )
    assert parsed.symbols[0].name == "El"
    assert parsed.symbols[0].kind == "arrow_function"
    assert not parsed.has_parse_error


def test_syntax_error_is_reported_not_raised():
    parsed = _parse("export function broken( {\n const x = ;\n")
    assert parsed.has_parse_error is True
    # Partial extraction still returns whatever was recognisable.
    assert isinstance(parsed.symbols, list)


def test_line_statistics_blank_and_comment():
    source = (
        "// header comment\n"
        "\n"
        "export const a = 1; // trailing\n"
        "/* block\n"
        "   middle\n"
        "*/\n"
        "export const b = 2;\n"
    )
    parsed = _parse(source)
    assert parsed.lines_total == 7
    assert parsed.lines_blank == 1
    assert parsed.lines_comment == 4  # header + 3 block lines; trailing not counted


def test_empty_source():
    parsed = _parse("")
    assert parsed.symbols == []
    assert parsed.lines_total == 0
    assert not parsed.has_parse_error
