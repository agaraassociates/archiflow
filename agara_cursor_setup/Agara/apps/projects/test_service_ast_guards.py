import ast
from collections import defaultdict
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase


AUDITED_QUERY_AND_DAILY_LOG_SYMBOLS = (
    "QueryNotFoundError",
    "InactiveProjectQueryError",
    "InvalidQueryStatusTransitionError",
    "InternalCommentForbiddenError",
    "QueryPermissionDeniedError",
    "CommentNotFoundError",
    "CommentPermissionDeniedError",
    "create_query",
    "update_query_status",
    "create_query_comment",
    "update_query",
    "delete_query",
    "create_daily_log",
    "update_daily_log",
    "soft_delete_daily_log",
)


def collect_top_level_symbol_lines(source_text: str) -> dict[str, list[int]]:
    """
    Parse Python source text via AST and return a mapping of top-level
    function/async-function/class definition names to their 1-based line numbers.
    Nested functions and class methods are intentionally excluded.
    """
    tree = ast.parse(source_text)
    symbol_lines: dict[str, list[int]] = defaultdict(list)
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            symbol_lines[node.name].append(node.lineno)
    return dict(symbol_lines)


def assert_no_duplicate_top_level_definitions(
    source_text: str,
    required_symbols: tuple[str, ...] = AUDITED_QUERY_AND_DAILY_LOG_SYMBOLS,
    *,
    filename: str = "apps/projects/services.py",
) -> dict[str, list[int]]:
    """
    Verify that every required top-level symbol appears exactly once and that no
    top-level symbol is shadowed/redefined anywhere in the module body.
    """
    symbol_lines = collect_top_level_symbol_lines(source_text)

    missing = [name for name in required_symbols if len(symbol_lines.get(name, [])) == 0]
    if missing:
        raise AssertionError(
            f"{filename}: missing required top-level symbol(s): {', '.join(missing)}"
        )

    duplicated_required = {
        name: symbol_lines[name]
        for name in required_symbols
        if len(symbol_lines.get(name, [])) > 1
    }
    if duplicated_required:
        details = ", ".join(
            f"{name} at lines {lines}" for name, lines in sorted(duplicated_required.items())
        )
        raise AssertionError(
            f"{filename}: duplicate top-level audited definition(s) detected: {details}"
        )

    all_duplicates = {
        name: lines for name, lines in symbol_lines.items() if len(lines) > 1
    }
    if all_duplicates:
        details = ", ".join(
            f"{name} at lines {lines}" for name, lines in sorted(all_duplicates.items())
        )
        raise AssertionError(
            f"{filename}: duplicate top-level definition(s) detected: {details}"
        )

    return symbol_lines


class ProjectServicesAstGuardTests(SimpleTestCase):
    """
    Static AST regression guard preventing shadowed duplicate top-level
    definitions in apps/projects/services.py (RISK-07 M2).
    """

    def test_projects_services_has_no_duplicate_top_level_definitions(self):
        services_path = Path(settings.BASE_DIR) / "apps" / "projects" / "services.py"
        source_text = services_path.read_text(encoding="utf-8")

        symbol_lines = assert_no_duplicate_top_level_definitions(
            source_text,
            required_symbols=AUDITED_QUERY_AND_DAILY_LOG_SYMBOLS,
            filename="apps/projects/services.py",
        )

        for symbol in AUDITED_QUERY_AND_DAILY_LOG_SYMBOLS:
            self.assertEqual(
                len(symbol_lines[symbol]),
                1,
                msg=f"Expected exactly 1 top-level definition for {symbol}, found {symbol_lines[symbol]}",
            )

    def test_ast_guard_detects_duplicate_top_level_definition_in_memory(self):
        duplicated_source = """
class QueryNotFoundError(Exception):
    def __init__(self):
        super().__init__("first")

def create_query():
    return 1

def create_query():
    return 2
"""
        with self.assertRaises(AssertionError) as ctx:
            assert_no_duplicate_top_level_definitions(
                duplicated_source,
                required_symbols=("QueryNotFoundError", "create_query"),
                filename="<synthetic>",
            )
        self.assertIn("create_query", str(ctx.exception))
        self.assertIn("[6, 9]", str(ctx.exception))

    def test_ast_guard_detects_missing_required_symbol_in_memory(self):
        missing_source = """
def create_query():
    return 1
"""
        with self.assertRaises(AssertionError) as ctx:
            assert_no_duplicate_top_level_definitions(
                missing_source,
                required_symbols=("create_query", "update_query_status"),
                filename="<synthetic>",
            )
        self.assertIn("update_query_status", str(ctx.exception))

    def test_ast_guard_ignores_nested_functions_and_class_methods(self):
        nested_source = """
class QueryNotFoundError(Exception):
    def __init__(self):
        super().__init__("one")

class InactiveProjectQueryError(Exception):
    def __init__(self):
        super().__init__("two")

def create_query():
    def _helper():
        return "a"
    return _helper()

def update_query_status():
    def _helper():
        return "b"
    return _helper()
"""
        symbol_lines = assert_no_duplicate_top_level_definitions(
            nested_source,
            required_symbols=(
                "QueryNotFoundError",
                "InactiveProjectQueryError",
                "create_query",
                "update_query_status",
            ),
            filename="<synthetic>",
        )
        self.assertNotIn("_helper", symbol_lines)
        self.assertNotIn("__init__", symbol_lines)
