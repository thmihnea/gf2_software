"""Error reporting utilities for the logic simulator."""

from dataclasses import dataclass
import json
import os
from enum import Enum


class ErrorType(Enum):
    """All possible error types."""

    INVALID_CHARACTER = 1
    UNEXPECTED_EOF_NAME = 2
    UNEXPECTED_EOF_NUMBER = 3
    NAME_MUST_START_WITH_LETTER = 4
    NUMBER_MUST_START_WITH_DIGIT = 5
    NUMBER_FOLLOWED_BY_UNEXPECTED_TOKEN = 6
    UNCLOSED_OPEN_BRACE = 7
    EXPECTED_OPEN_BRACE_AFTER_HEADER = 8
    MISSING_REQUIRED_SECTION = 9
    DUPLICATE_DEVICES_SECTION = 10
    DUPLICATE_CONNECTIONS_SECTION = 11
    DUPLICATE_MONITORS_SECTION = 12
    CONNETIONS_BEFORE_DEVICES = 13
    MONITORS_BEFORE_CONNECTIONS = 14
    TOKEN_OUTSIDE_SCOPE = 15
    NESTED_OPEN_BRACE = 16
    UNEXPECTED_CLOSE_BRACE = 17


@dataclass
class Error:
    """Used to mark and record and error."""

    error_type: ErrorType
    line: int
    column: int
    msg_kwargs: dict[str, str]


class Errors:
    """
    Records and reports errors.

    The Errors class allows error reporting and collects errors such that they can be
    reported together in a formatted string after scanning and parsing.
    """

    def __init__(self, source: str) -> None:
        """Instantiate an error class with the full source string."""
        self._reported_errors: list[Error] = []
        self._source: str = source
        error_msgs_path: str = os.path.join(
            os.path.dirname(__file__), "locales", "errors.json"
        )

        with open(error_msgs_path, "r", encoding="utf-8") as f:
            raw_msgs: dict[str, str] = json.load(f)

        self.error_messages: dict[ErrorType, str] = {
            ErrorType[key]: val for key, val in raw_msgs.items()
        }

    def raise_error(
        self, error_type: ErrorType, line: int, column: int, **msg_kwargs: str
    ) -> None:
        """Raise an error at a specific point."""
        self._reported_errors.append(Error(error_type, line, column, msg_kwargs))

    def report_all_errors(self) -> str:
        """Report all errors as a formatted multi-line string."""
        lines: list[str] = self._source.splitlines()
        error_msgs: list[str] = []

        for err in self._reported_errors:
            source_line: str = lines[err.line - 1] if 0 < err.line <= len(lines) else ""
            pointer: str = " " * (err.column - 1) + "^"
            error_msg = self.error_messages[err.error_type].format(err.msg_kwargs)
            error_msgs.append(f"{error_msg} (line {err.line}, col {err.column}):")
            error_msgs.append(source_line)
            error_msgs.append(pointer + "\n")

        return "\n".join(error_msgs)
