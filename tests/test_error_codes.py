"""Static consistency checks for the message codes used by the kernel.

The kernel renders a :class:`~src.data.errors.ValidationError` through
``src.data.messages.MESSAGES``.  A typo in a code, or a deleted catalog
entry, would otherwise surface only when that particular branch runs.  These
tests read the source tree and report every offending call with its location.
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import NamedTuple

from src.data.messages import MESSAGES

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"

#: Codes built dynamically by ``format_message(f"gear_{item.gear}", ...)``
#: in ``src/core/strength.py``.  ``item.gear`` is validated to be one of these.
_DYNAMICALLY_BUILT_CODES = frozenset({"gear_pinion", "gear_wheel"})


class _Problem(NamedTuple):
    path: str
    line: int
    message: str


def _is_validation_error_type(node: ast.expr | None) -> bool:
    """Return whether an ``except`` type names ValidationError."""
    if isinstance(node, ast.Name):
        return node.id == "ValidationError"
    if isinstance(node, ast.Attribute):
        return node.attr == "ValidationError"
    if isinstance(node, ast.Tuple):
        return any(_is_validation_error_type(item) for item in node.elts)
    return False


def _argument(call: ast.Call, position: int, keyword: str) -> ast.expr | None:
    """Return a positional or keyword argument of a call."""
    if len(call.args) > position:
        return call.args[position]
    for item in call.keywords:
        if item.arg == keyword:
            return item.value
    return None


def _code_argument(call: ast.Call) -> ast.expr | None:
    """Return the code argument of a ValidationError call."""
    return _argument(call, 1, "code")


class _Collector(ast.NodeVisitor):
    """Collect bad ValidationError and format_message calls in one module."""

    def __init__(self, path: str) -> None:
        self.path = path
        self.problems: list[_Problem] = []
        self.used_codes: set[str] = set()
        self._handlers: list[ast.ExceptHandler] = []

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        self._handlers.append(node)
        self.generic_visit(node)
        self._handlers.pop()

    def visit_Call(self, node: ast.Call) -> None:
        function = node.func
        is_validation_error = (
            isinstance(function, ast.Name) and function.id == "ValidationError"
        ) or (isinstance(function, ast.Attribute) and function.attr == "ValidationError")
        if is_validation_error:
            self._check(node)
        elif isinstance(function, ast.Name) and function.id == "format_message":
            self._check_format_message(node)
        self.generic_visit(node)

    def _check(self, call: ast.Call) -> None:
        code = _code_argument(call)
        if code is None:
            self._report(call, "ValidationError call has no code argument")
            return
        if isinstance(code, ast.Constant) and isinstance(code.value, str):
            self.used_codes.add(code.value)
            if code.value not in MESSAGES:
                self._report(
                    call,
                    f"ValidationError code {code.value!r} is missing from MESSAGES",
                )
            return
        if self._forwards_caught_code(code):
            return
        self._report(
            call,
            f"ValidationError code is not a string literal: {ast.unparse(code)}",
        )

    def _check_format_message(self, call: ast.Call) -> None:
        code = _argument(call, 0, "code")
        if isinstance(code, ast.Constant) and isinstance(code.value, str):
            self.used_codes.add(code.value)
            if code.value not in MESSAGES:
                self._report(
                    call,
                    f"format_message code {code.value!r} is missing from MESSAGES",
                )

    def _forwards_caught_code(self, code: ast.expr) -> bool:
        """Allow ``raise ValidationError(..., exc.code, ...)`` inside its handler.

        That call only re-wraps an error already constructed from a checked
        literal; it introduces no new code.  Any other dynamic expression is
        still rejected.
        """
        if not isinstance(code, ast.Attribute) or code.attr != "code":
            return False
        if not isinstance(code.value, ast.Name) or not self._handlers:
            return False
        handler = self._handlers[-1]
        return handler.name == code.value.id and _is_validation_error_type(handler.type)

    def _report(self, node: ast.AST, message: str) -> None:
        self.problems.append(_Problem(self.path, getattr(node, "lineno", 0), message))


def _collect_audit() -> tuple[list[_Problem], set[str]]:
    problems: list[_Problem] = []
    used_codes: set[str] = set()
    for path in sorted(SRC.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        collector = _Collector(path.relative_to(ROOT).as_posix())
        collector.visit(tree)
        problems.extend(collector.problems)
        used_codes.update(collector.used_codes)
    return sorted(problems), used_codes


def test_message_codes_are_in_sync_with_the_catalog() -> None:
    problems, used_codes = _collect_audit()

    assert not problems, "\n".join(
        f"{problem.path}:{problem.line}: {problem.message}" for problem in problems
    )
    used_codes |= _DYNAMICALLY_BUILT_CODES
    known = set(MESSAGES)
    missing = sorted(used_codes - known)
    assert not missing, (
        "message codes used in src are missing from MESSAGES: "
        + ", ".join(missing)
        + '; gear_pinion/gear_wheel are built by `format_message(f"gear_{item.gear}")` '
        "in src/core/strength.py"
    )
    unused = sorted(known - used_codes)
    assert not unused, "MESSAGES codes not referenced in src: " + ", ".join(unused)
