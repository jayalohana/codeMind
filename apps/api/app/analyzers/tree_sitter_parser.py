"""Tree-sitter structural analysis for JavaScript/TypeScript sources.

Pure and deterministic: source bytes in, extracted declarations/imports/
exports and line statistics out. No regex-based structural parsing — every
symbol comes from the concrete syntax tree. Syntax errors never abort the
file: partial results are returned with ``has_parse_error=True`` so the
pipeline can surface a warning.

Symbol kinds: ``function``, ``arrow_function``, ``function_expression``,
``class``, ``method``. Anonymous functions are named ``<anonymous>``.
Stable ids are derived from path + start byte + kind + name, so the same
file always yields the same ids.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from tree_sitter import Language, Node, Parser
import tree_sitter_javascript
import tree_sitter_typescript

logger = logging.getLogger(__name__)

ANONYMOUS = "<anonymous>"

_GRAMMAR_LANGUAGES: dict[str, Language] = {
    "javascript": Language(tree_sitter_javascript.language()),
    "typescript": Language(tree_sitter_typescript.language_typescript()),
    "tsx": Language(tree_sitter_typescript.language_tsx()),
}

_FUNCTION_TYPES = {"function_declaration", "generator_function_declaration"}
_CLASS_TYPES = {"class_declaration", "abstract_class_declaration"}
_FUNCTION_VALUE_TYPES = {"arrow_function", "function_expression"}


@dataclass(frozen=True)
class ExtractedSymbol:
    id: str
    file_path: str
    name: str
    kind: str
    start_line: int
    end_line: int
    exported: bool
    parent: str | None = None


@dataclass(frozen=True)
class ExtractedImport:
    file_path: str
    source: str
    kind: str  # import | require | dynamic_import
    start_line: int
    end_line: int


@dataclass(frozen=True)
class ExtractedExport:
    file_path: str
    name: str
    kind: str  # declaration | named | default | commonjs
    start_line: int
    end_line: int


@dataclass
class ParsedFile:
    relative_path: str
    language: str
    size_bytes: int
    lines_total: int
    lines_blank: int
    lines_comment: int
    symbols: list[ExtractedSymbol] = field(default_factory=list)
    imports: list[ExtractedImport] = field(default_factory=list)
    exports: list[ExtractedExport] = field(default_factory=list)
    has_parse_error: bool = False


def parse_source(
    *,
    relative_path: str,
    language: str,
    grammar: str,
    source: bytes,
) -> ParsedFile:
    """Parse one source file and extract its structure."""
    parser = Parser(_GRAMMAR_LANGUAGES[grammar])
    tree = parser.parse(source)
    root = tree.root_node

    exported_names = _collect_exported_names(root, source, relative_path)
    lexer = _FileLexer(source, relative_path)
    lexer.set_exported_names(exported_names)
    lexer.visit(root, parent_chain=[], exported=False)

    comment_lines = _count_comment_lines(root, source)
    lines = source.decode("utf-8", errors="replace").splitlines()
    blank = sum(1 for line in lines if not line.strip())

    return ParsedFile(
        relative_path=relative_path,
        language=language,
        size_bytes=len(source),
        lines_total=len(lines),
        lines_blank=blank,
        lines_comment=comment_lines,
        symbols=lexer.symbols,
        imports=_collect_imports(root, source, relative_path),
        exports=_collect_exports(root, source, relative_path),
        has_parse_error=bool(root.has_error),
    )


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #


def _text(node: Node, source: bytes) -> str:
    return source[node.start_byte : node.end_byte].decode("utf-8", errors="replace")


def _string_value(node: Node, source: bytes) -> str:
    """Text of a string literal without quotes (fragment preferred)."""
    for child in node.children:
        if child.type == "string_fragment":
            return _text(child, source)
    raw = _text(node, source).strip()
    if len(raw) >= 2 and raw[0] in "\"'`" and raw[-1] == raw[0]:
        return raw[1:-1]
    return raw


def _child_by_field(node: Node, field_name: str) -> Node | None:
    return node.child_by_field_name(field_name)


def _start_line(node: Node) -> int:
    return node.start_point[0] + 1  # tree-sitter rows are 0-based


def _end_line(node: Node) -> int:
    return node.end_point[0] + 1


def _walk(node: Node):
    """Yield node and all descendants, depth-first, in source order."""
    stack = [node]
    while stack:
        current = stack.pop()
        yield current
        stack.extend(reversed(current.children))


def _count_comment_lines(root: Node, source: bytes) -> int:
    """Count lines whose content is entirely inside a comment.

    Uses comment node spans from the tree. A line counts when it lies
    strictly inside a block-comment span, or when its stripped text starts
    a comment (``//``, ``/*``) or continues one (``*``) / ends one (``*/``).
    Code-plus-trailing-comment lines are counted as code, not comments.
    """
    lines = source.decode("utf-8", errors="replace").splitlines()
    spans: list[tuple[int, int]] = [
        (_start_line(n), _end_line(n)) for n in _walk(root) if n.type == "comment"
    ]
    if not spans:
        return 0
    count = 0
    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith(("//", "/*", "*", "*/")):
            count += 1
        elif any(start < idx < end for start, end in spans):
            count += 1
    return count


# --------------------------------------------------------------------------- #
# Symbol extraction
# --------------------------------------------------------------------------- #


class _FileLexer:
    """Recursive walker collecting symbols for one file."""

    def __init__(self, source: bytes, relative_path: str) -> None:
        self._source = source
        self._path = relative_path
        self.symbols: list[ExtractedSymbol] = []
        self._exported_names: set[str] = set()

    def visit(self, node: Node, parent_chain: list[str], exported: bool) -> None:
        node_type = node.type

        if node_type == "export_statement":
            declaration = _child_by_field(node, "declaration")
            for child in node.children:
                self.visit(child, parent_chain, exported=declaration is child)
            return

        if node_type in _FUNCTION_TYPES:
            name_node = _child_by_field(node, "name")
            name = _text(name_node, self._source) if name_node else ANONYMOUS
            self._add_symbol(node, name, "function", exported, parent_chain)
            self._visit_body(node, parent_chain + [name])
            return

        if node_type in _CLASS_TYPES:
            name_node = _child_by_field(node, "name")
            name = _text(name_node, self._source) if name_node else ANONYMOUS
            self._add_symbol(node, name, "class", exported, parent_chain)
            self._visit_body(node, parent_chain + [name])
            return

        if node_type == "method_definition":
            name_node = _child_by_field(node, "name")
            name = _text(name_node, self._source) if name_node else ANONYMOUS
            self._add_symbol(node, name, "method", False, parent_chain)
            self._visit_body(node, parent_chain + [name])
            return

        if node_type == "variable_declarator":
            self._visit_variable_declarator(node, parent_chain, exported)
            return

        if node_type == "assignment_expression":
            if self._visit_assignment_function(node, parent_chain, exported):
                return

        if node_type in _FUNCTION_VALUE_TYPES:
            name_node = _child_by_field(node, "name")
            name = _text(name_node, self._source) if name_node else ANONYMOUS
            kind = "arrow_function" if node_type == "arrow_function" else "function_expression"
            self._add_symbol(node, name, kind, exported, parent_chain)
            self._visit_body(node, parent_chain + [name])
            return

        for child in node.children:
            self.visit(child, parent_chain, exported)

    def _visit_body(self, node: Node, parent_chain: list[str]) -> None:
        """Recurse into a symbol's interior; nested symbols are never 'exported'."""
        for child in node.children:
            self.visit(child, parent_chain, exported=False)

    def _visit_variable_declarator(
        self, node: Node, parent_chain: list[str], exported: bool
    ) -> None:
        value = _child_by_field(node, "value")
        name_node = _child_by_field(node, "name")
        if (
            value is not None
            and value.type in _FUNCTION_VALUE_TYPES
            and name_node is not None
            and name_node.type == "identifier"
        ):
            name = _text(name_node, self._source)
            kind = "arrow_function" if value.type == "arrow_function" else "function_expression"
            self._add_symbol(value, name, kind, exported or name in self._exported_names, parent_chain)
            self._visit_body(value, parent_chain + [name])
            return
        for child in node.children:
            self.visit(child, parent_chain, exported)

    def _visit_assignment_function(
        self, node: Node, parent_chain: list[str], exported: bool
    ) -> bool:
        """Handle ``name = () => {}`` / ``name = function () {}``; True if handled."""
        left = _child_by_field(node, "left")
        right = _child_by_field(node, "right")
        if (
            left is not None
            and right is not None
            and left.type == "identifier"
            and right.type in _FUNCTION_VALUE_TYPES
        ):
            name = _text(left, self._source)
            kind = "arrow_function" if right.type == "arrow_function" else "function_expression"
            self._add_symbol(right, name, kind, exported or name in self._exported_names, parent_chain)
            self._visit_body(right, parent_chain + [name])
            return True
        return False

    def _add_symbol(
        self,
        node: Node,
        name: str,
        kind: str,
        exported: bool,
        parent_chain: list[str],
    ) -> None:
        symbol_id = f"{self._path}:{node.start_byte}:{kind}:{name}"
        self.symbols.append(
            ExtractedSymbol(
                id=symbol_id,
                file_path=self._path,
                name=name,
                kind=kind,
                start_line=_start_line(node),
                end_line=_end_line(node),
                exported=exported or name in self._exported_names,
                parent=".".join(parent_chain) if parent_chain else None,
            )
        )

    def set_exported_names(self, names: set[str]) -> None:
        self._exported_names = names


# --------------------------------------------------------------------------- #
# Import / export extraction
# --------------------------------------------------------------------------- #


def _collect_imports(root: Node, source: bytes, path: str) -> list[ExtractedImport]:
    imports: list[ExtractedImport] = []
    for node in _walk(root):
        if node.type == "import_statement":
            source_node = _child_by_field(node, "source")
            if source_node is not None:
                imports.append(
                    ExtractedImport(
                        file_path=path,
                        source=_string_value(source_node, source),
                        kind="import",
                        start_line=_start_line(node),
                        end_line=_end_line(node),
                    )
                )
        elif node.type == "call_expression":
            fn = _child_by_field(node, "function")
            args = _child_by_field(node, "arguments")
            if fn is None or args is None:
                continue
            string_arg = next((c for c in args.children if c.type == "string"), None)
            if string_arg is None:
                continue
            if fn.type == "identifier" and _text(fn, source) == "require":
                kind = "require"
            elif fn.type == "import":
                kind = "dynamic_import"
            else:
                continue
            imports.append(
                ExtractedImport(
                    file_path=path,
                    source=_string_value(string_arg, source),
                    kind=kind,
                    start_line=_start_line(node),
                    end_line=_end_line(node),
                )
            )
    return imports


def _declaration_names(node: Node, source: bytes) -> list[str]:
    """Names declared by an export_statement's declaration child."""
    if node.type in _FUNCTION_TYPES or node.type in _CLASS_TYPES:
        name_node = _child_by_field(node, "name")
        return [_text(name_node, source)] if name_node else []
    if node.type in {"lexical_declaration", "variable_declaration"}:
        names: list[str] = []
        for child in node.children:
            if child.type == "variable_declarator":
                name_node = _child_by_field(child, "name")
                if name_node is not None and name_node.type == "identifier":
                    names.append(_text(name_node, source))
        return names
    return []


def _collect_exports(root: Node, source: bytes, path: str) -> list[ExtractedExport]:
    exports: list[ExtractedExport] = []
    for node in _walk(root):
        if node.type == "export_statement":
            exports.extend(_exports_from_statement(node, source, path))
        elif node.type == "assignment_expression":
            commonjs = _commonjs_export_name(node, source)
            if commonjs is not None:
                exports.append(
                    ExtractedExport(
                        file_path=path,
                        name=commonjs,
                        kind="commonjs",
                        start_line=_start_line(node),
                        end_line=_end_line(node),
                    )
                )
    return exports


def _exports_from_statement(node: Node, source: bytes, path: str) -> list[ExtractedExport]:
    declaration = _child_by_field(node, "declaration")
    if declaration is not None:
        return [
            ExtractedExport(
                file_path=path, name=name, kind="declaration",
                start_line=_start_line(node), end_line=_end_line(node),
            )
            for name in _declaration_names(declaration, source)
        ]
    if any(child.type == "default" for child in node.children):
        return [
            ExtractedExport(
                file_path=path, name="default", kind="default",
                start_line=_start_line(node), end_line=_end_line(node),
            )
        ]
    # export { a, b as c };
    clause = next((c for c in node.children if c.type == "export_clause"), None)
    if clause is not None:
        result: list[ExtractedExport] = []
        for spec in clause.children:
            if spec.type != "export_specifier":
                continue
            name_node = _child_by_field(spec, "name")
            if name_node is not None:
                result.append(
                    ExtractedExport(
                        file_path=path, name=_text(name_node, source), kind="named",
                        start_line=_start_line(spec), end_line=_end_line(spec),
                    )
                )
        return result
    return []


def _commonjs_export_name(node: Node, source: bytes) -> str | None:
    """``module.exports = ...`` -> 'default'; ``exports.x = ...`` -> 'x'."""
    left = _child_by_field(node, "left")
    if left is None or left.type != "member_expression":
        return None
    obj = _child_by_field(left, "object")
    prop = _child_by_field(left, "property")
    if obj is None or prop is None:
        return None
    obj_text = _text(obj, source)
    prop_text = _text(prop, source)
    if obj_text == "module" and prop_text == "exports":
        return "default"
    if obj_text == "exports":
        return prop_text
    return None


def _collect_exported_names(root: Node, source: bytes, path: str) -> set[str]:
    """Names exported via named lists / default identifiers (for symbol flags)."""
    names: set[str] = set()
    for exp in _collect_exports(root, source, path):
        if exp.kind in {"named", "declaration"}:
            names.add(exp.name)
    # export default <identifier> also exports that identifier's symbol.
    for node in _walk(root):
        if node.type == "export_statement" and any(c.type == "default" for c in node.children):
            value = _child_by_field(node, "value")
            if value is not None and value.type == "identifier":
                names.add(_text(value, source))
    return names
