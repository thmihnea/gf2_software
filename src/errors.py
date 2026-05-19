"""
Error reporting utilities for the logic simulator.

Classes
----------
SemanticError - raised when source is syntactically valid but semantically wrong.

Functions
----------
get_message         - look up a localised message string by key, with optional
                      interpolation.
error_pointer       - build a source-line excerpt with a caret under the error.
raise_syntax_error  - raise a SyntaxError with location and pointer context.
raise_semantic_error - raise a SemanticError with location and pointer context.
"""

import json
import os

_MESSAGES_PATH: str = os.path.join(
    os.path.dirname(__file__), "locales", "messages.json"
)

with open(_MESSAGES_PATH, "r", encoding="utf-8") as _f:
    _MESSAGES: dict[str, str] = json.load(_f)


def get_message(key: str, **kwargs: str) -> str:
    """Return the message for key, interpolating any keyword arguments."""
    template: str = _MESSAGES[key]
    return template.format(**kwargs) if kwargs else template


class SemanticError(Exception):
    """Raised when source is syntactically valid but semantically incorrect."""


def error_pointer(source: str, line: int, column: int) -> str:
    """Return the source line with a ^ pointing to the error column."""
    lines: list[str] = source.splitlines()
    source_line: str = lines[line - 1] if 0 < line <= len(lines) else ""
    pointer: str = " " * (column - 1) + "^"
    return f"{source_line}\n{pointer}"


def raise_syntax_error(source: str, message: str, line: int, column: int) -> None:
    """Raise a SyntaxError with the given message and an error pointer."""
    raise SyntaxError(
        f"{message} (line {line}, col {column}):\n{error_pointer(source, line, column)}"
    )


def raise_semantic_error(source: str, message: str, line: int, column: int) -> None:
    """Raise a SemanticError with the given message and an error pointer."""
    raise SemanticError(
        f"{message} (line {line}, col {column}):\n{error_pointer(source, line, column)}"
    )
