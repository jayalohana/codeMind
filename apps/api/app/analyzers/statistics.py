"""Aggregation of per-file parse results into repository statistics.

All values are measured directly from parsed syntax trees and source text
(no sampling, no estimates). ``lines_of_code`` is defined as total minus
blank minus comment-only lines.
"""

from __future__ import annotations

from app.analyzers.tree_sitter_parser import ParsedFile

_FUNCTION_KINDS = {"function", "arrow_function", "function_expression"}


def count_functions(parsed: ParsedFile) -> int:
    return sum(1 for s in parsed.symbols if s.kind in _FUNCTION_KINDS)


def count_classes(parsed: ParsedFile) -> int:
    return sum(1 for s in parsed.symbols if s.kind == "class")


def count_methods(parsed: ParsedFile) -> int:
    return sum(1 for s in parsed.symbols if s.kind == "method")
