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
    INVALID_PORT = 22  # Port not allowed under EBNF syntax
    EXPECTED_NAME = 23
    EXPECTED_NUMBER = 24
    EXPECTED_IS_OR_ARE = 25
    EXPECTED_DEVICE_TYPE = 26
    PREMATURE_SECTION_ENDING = 27

    #  All SYNTAX errors MUST be separated from everything below
    #    This is checked by comparing the numerical value against DEVICES_OK
    #    DO NOT ADD MORE SYNTAX ERROR TYPES WITHOUT FIXING THIS!!

    # Semantic errors detected in the parser.
    DEVICES_OK = 28  # Use DEVICES_OK for "NO_ERROR" compatibility. No associated msg.
    INVALID_DEVICE_QUALIFIER = 29
    NO_DEVICE_QUALIFIER = 30
    BAD_DEVICE = 31
    UNNECESSARY_DEVICE_QUALIFIER = 32
    DUPLICATE_DEVICES = 33
    NETWORK_OK = 34  # Use NETWORK_OK for "NO_ERROR" compatibility. No associated msg.
    NETWORK_INPUT_TO_INPUT = 35
    NETWORK_OUTPUT_TO_OUTPUT = 36
    NETWORK_INPUT_CONNECTED = 37
    NETWORK_PORT_ABSENT = 38
    NETWORK_DEVICE_ABSENT = 39
    NETWORK_RECURSIVE_CONNECTION = 40
    NETWORK_INPUT_NOT_CONNECTED = 41
    NETWORK_SELF_LOOP = 42
    MONITORS_OK = 43  # Use MONITORS_OK for "NO_ERROR" compatibility. No associated msg.
    MONITORS_NOT_OUTPUT = 44
    MONITORS_MONITOR_PRESENT = 45


@dataclass
class Error:
    """Used to mark and record and error."""

    error_type: ErrorType
    source_lines: list[str]
    start_linecol: tuple[int, int] | None
    end_linecol: tuple[int, int] | None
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
        source_lines: list[str],
        start_line: int | None,
        start_column: int | None,
        end_line: int | None,
        end_column: int | None,
        **msg_kwargs: str,
    ) -> None:
        """Raise an error at a specific point."""
        start_linecol = (
            (start_line, start_column)
            if start_line is not None and start_column is not None
            else None
        )
        end_linecol = (
            (end_line, end_column)
            if end_line is not None and end_column is not None
            else None
        )

        if (
            error_type.value < ErrorType.INVALID_SYMBOL.value
        ):  # Error reported in scanner
            self._scanner_errors.append(
                Error(error_type, source_lines, start_linecol, end_linecol, msg_kwargs)
            )
        else:
            self._parser_errors.append(
                Error(error_type, source_lines, start_linecol, end_linecol, msg_kwargs)
            )

    def scanner_ok(self) -> bool:
        """Return False if any errors have occurred in the scanner, True otherwise."""
        return len(self._scanner_errors) == 0

    def parser_ok(self) -> bool:
        """Return False if any errors have occurred in the parser, True otherwise."""
        return len(self._parser_errors) == 0

    def report_all_errors(self, total_line_num: int) -> str:
        """
        Report a reasonable selection of errors.

        Report all scanner errors as a formatted multi-line string if there are any,
        or otherwise, report all parser errors as a formatted multi-line string.
        """
        line_num_align = max(4, len(str(total_line_num)))

        error_msgs: list[str] = []
        errs = None

        if not self.scanner_ok():
            errs = self._scanner_errors
        else:
            errs = self._parser_errors

        for err in errs:
            # Semantic errors are always reported with cursor at the end of the line
            #   and should have pointers on the entire line.
            is_syntax_err = err.error_type.value < ErrorType.DEVICES_OK.value

            error_msg_str = self.error_messages[err.error_type].format(**err.msg_kwargs)
            error_type_str = "Syntax Error: " if is_syntax_err else "Semantic Error: "

            if err.start_linecol is None:
                # Errors where there is no location at all (e.g., input not connected)
                assert len(err.source_lines) == 0
                error_msgs.append(error_type_str + error_msg_str)

            elif err.end_linecol is None:
                # Errors where one character is wrong (e.g., unexpected token)
                (line, col) = err.start_linecol
                assert len(err.source_lines) == 1

                pointer = " " * (col - 1) + "^"
                error_msgs.append(
                    error_type_str + error_msg_str + f" (line {line}, col {col}):"
                )
                error_msgs.append(f"{line:<{line_num_align}}|" + err.source_lines[0])
                error_msgs.append(" " * (line_num_align + 1) + pointer)

            else:
                # Errors with starting and ending lines/cols (e.g., unexpected symbol,
                #   or erroneous line)
                (start_line, start_col) = err.start_linecol
                (end_line, end_col) = err.end_linecol
                assert len(err.source_lines) == end_line - start_line + 1

                error_msgs.append(
                    error_type_str
                    + error_msg_str
                    + f" (line {start_line}, col {start_col}):"
                )

                for line_num in range(start_line, end_line + 1):
                    idx = line_num - start_line

                    pointer_start_pos = start_col if line_num == start_line else 1
                    pointer_end_pos = (
                        end_col
                        if line_num == end_line
                        else len(err.source_lines[idx]) + 1
                    )

                    pointer = " " * (pointer_start_pos - 1) + "^" * (
                        pointer_end_pos - pointer_start_pos + 1
                    )

                    error_msgs.append(
                        f"{line_num:<{line_num_align}}|" + err.source_lines[idx]
                    )
                    error_msgs.append(" " * (line_num_align + 1) + pointer)

            error_msgs.append("")  # Provide an extra "\n"

        return "\n".join(error_msgs)

    def is_ok(self) -> bool:
        """Return False if any errors have occurred, and True otherwise."""
        return self.scanner_ok() and self.parser_ok()
