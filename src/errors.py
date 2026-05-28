"""Error reporting utilities for the logic simulator."""

from dataclasses import dataclass
import json
import os
from enum import Enum


class ErrorType(Enum):
    """All possible error types."""

    # Syntax errors detected in the scanner.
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
    CONNECTIONS_BEFORE_DEVICES = 13
    MONITORS_BEFORE_CONNECTIONS = 14
    TOKEN_OUTSIDE_SCOPE = 15
    NESTED_OPEN_BRACE = 16
    UNEXPECTED_CLOSE_BRACE = 17
    CONSECUTIVE_COMMAS = 18
    CONSECUTIVE_PERIODS = 19
    CONSECUTIVE_SEMICOLONS = 20

    #  All SCANNER errors MUST be separated from everything below
    #    This is checked by comparing the numerical value against INVALID_SYMBOL
    #    DO NOT ADD MORE SCANNER ERROR TYPES WITHOUT FIXING THIS!!

    # Syntax errors detected in the parser.
    INVALID_SYMBOL = 21
    EXPECTED_NAME = 22
    EXPECTED_NUMBER = 23
    EXPECTED_IS_OR_ARE = 24
    EXPECTED_DEVICE_TYPE = 25
    PREMATURE_SECTION_ENDING = 26

    #  All SYNTAX errors MUST be separated from everything below
    #    This is checked by comparing the numerical value against DEVICES_OK
    #    DO NOT ADD MORE SYNTAX ERROR TYPES WITHOUT FIXING THIS!!

    # Semantic errors detected in the parser.
    DEVICES_OK = 27  # Use DEVICES_OK for "NO_ERROR" compatibility
    INVALID_DEVICE_QUALIFIER = 28
    NO_DEVICE_QUALIFIER = 29
    BAD_DEVICE = 30
    UNNECESSARY_DEVICE_QUALIFIER = 31
    DUPLICATE_DEVICES = 32
    NETWORK_OK = 33  # Use NETWORK_OK for "NO_ERROR" compatibility
    NETWORK_INPUT_TO_INPUT = 34
    NETWORK_OUTPUT_TO_OUTPUT = 35
    NETWORK_INPUT_CONNECTED = 36
    NETWORK_PORT_ABSENT = 37
    NETWORK_DEVICE_ABSENT = 38
    MONITORS_OK = 39  # Use MONITORS_OK for "NO_ERROR" compatibility
    MONITORS_NOT_OUTPUT = 40
    MONITORS_MONITOR_PRESENT = 41


@dataclass
class Error:
    """Used to mark and record and error."""

    error_type: ErrorType
    source_line: str
    line: int
    column: int
    msg_kwargs: dict[str, str]


class Errors:
    """
    Records and reports errors.

    The Errors class allows error reporting and collects errors such that they can be
    reported together in a formatted string after scanning and parsing.
    """

    def __init__(self) -> None:
        """Instantiate an error class."""
        self._scanner_errors: list[Error] = []
        self._parser_errors: list[Error] = []

        error_msgs_path: str = os.path.join(
            os.path.dirname(__file__), "locales", "errors.json"
        )

        with open(error_msgs_path, "r", encoding="utf-8") as f:
            raw_msgs: dict[str, str] = json.load(f)

        self.error_messages: dict[ErrorType, str] = {
            ErrorType[key]: val for key, val in raw_msgs.items()
        }

    def raise_error(
        self,
        error_type: ErrorType,
        source_line: str,
        line: int,
        column: int,
        **msg_kwargs: str,
    ) -> None:
        """Raise an error at a specific point."""
        if (
            error_type.value < ErrorType.INVALID_SYMBOL.value
        ):  # Error reported in scanner
            self._scanner_errors.append(
                Error(error_type, source_line, line, column, msg_kwargs)
            )
        else:
            self._parser_errors.append(
                Error(error_type, source_line, line, column, msg_kwargs)
            )

    def scanner_ok(self) -> bool:
        """Return False if any errors have occurred in the scanner, True otherwise."""
        return len(self._scanner_errors) == 0

    def parser_ok(self) -> bool:
        """Return False if any errors have occurred in the parser, True otherwise."""
        return len(self._parser_errors) == 0

    def report_all_errors(self) -> str:
        """
        Report a reasonable selection of errors.

        Report all scanner errors as a formatted multi-line string if there are any,
        or otherwise, report all parser errors as a formatted multi-line string.
        """
        error_msgs: list[str] = []
        errs = None

        if not self.scanner_ok():
            errs = self._scanner_errors
        else:
            errs = self._parser_errors

        for err in errs:
            # Semantic errors are always reported with cursor at the end of the line
            #   and should have pointers on the entire line.
            pointer: str = (
                " " * (err.column - 1) + "^"
                if err.error_type.value < ErrorType.DEVICES_OK.value
                else "^" * err.column
            )

            error_msg = self.error_messages[err.error_type].format(**err.msg_kwargs)
            error_msgs.append(f"{error_msg} (line {err.line}, col {err.column}):")
            error_msgs.append(err.source_line)
            error_msgs.append(pointer + "\n")

        return "\n".join(error_msgs)

    def is_ok(self) -> bool:
        """Return False if any errors have occurred, and True otherwise."""
        return self.scanner_ok() and self.parser_ok()
