"""Error reporting utilities for the logic simulator."""

import heapq
import json
import os
import sys
from dataclasses import dataclass
from enum import Enum

# For beautifying messages print to console
RED = "\033[31m"
GREY = "\033[90m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
CYAN = "\033[36m"
BLUE = "\033[94m"
BOLD = "\033[1m"
RESET = "\033[0m"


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

    # Do NOT change values of CONSECUTIVE_SEMICOLONS or INVALID_SYMBOL
    #   The two class errors are verified by comparing against these

    # Syntax errors detected in the parser.
    INVALID_SYMBOL = 21
    INVALID_PORT = 22  # Port not allowed under EBNF syntax
    EXPECTED_NAME = 23
    EXPECTED_NUMBER = 24
    EXPECTED_IS_OR_ARE = 25
    EXPECTED_DEVICE_TYPE = 26
    EXPECTED_NAME_GOT_KEYWORD = 27
    PREMATURE_SECTION_ENDING = 28

    # Do NOT change values of PREMATURE_SECTION_ENDING or INVALID_DEVICE_QUALIFIER
    #   The two class errors are verified by comparing against these

    # Semantic errors detected in the parser.
    INVALID_DEVICE_QUALIFIER = 29
    NO_DEVICE_QUALIFIER = 30
    BAD_DEVICE = 31
    UNNECESSARY_DEVICE_QUALIFIER = 32
    DUPLICATE_DEVICES = 33
    NETWORK_INPUT_TO_INPUT = 34
    NETWORK_OUTPUT_TO_OUTPUT = 35
    NETWORK_INPUT_CONNECTED = 36
    NETWORK_PORT_ABSENT = 37
    NETWORK_DEVICE_ABSENT = 38
    NETWORK_RECURSIVE_CONNECTION = 39
    NETWORK_INPUT_NOT_CONNECTED = 40
    NETWORK_SELF_LOOP = 41
    MONITORS_NOT_OUTPUT = 42
    MONITORS_MONITOR_PRESENT = 43


class ErrorClass(Enum):
    """Three possible classes of errors reported."""

    SCANNER_ERROR = 1
    PARSER_SYNTAX_ERROR = 2
    PARSER_SEMANTIC_ERROR = 3


class HelpType(Enum):
    """
    All possible contextual "Help" notes attached to syntax errors.

    A help note is optional and is only attached when the parser knows enough
    about the user's intent to suggest the correct syntax (e.g. the device type
    is already known when the initialiser string fails to parse).
    """

    DEVICE_DECLARATION = 1
    DEVICE_GATE = 2
    DEVICE_XOR = 3
    DEVICE_DTYPE = 4
    DEVICE_CLOCK = 5
    DEVICE_SWITCH = 6
    DEVICE_RC = 7
    DEVICE_SIGGEN = 8
    DEVICE_RAND = 9
    CONNECTION = 10
    MONITOR = 11
    PORT = 12


@dataclass
class Error:
    """Used to mark and record and error."""

    error_type: ErrorType
    source_lines: list[tuple[int, str]]
    start_linecol: tuple[int, int] | None
    end_linecol: tuple[int, int] | None
    msg_kwargs: dict[str, str]
    help_type: "HelpType | None" = None
    help_kwargs: dict[str, str] | None = None


class Errors:
    """
    Records and reports errors.

    The Errors class allows error reporting and collects errors such that they can be
    reported together in a formatted string after scanning and parsing.
    """

    def __init__(self) -> None:
        """Instantiate an error class."""
        # All scanner errors are syntax errors.
        self._scanner_errors: list[Error] = []
        self._parser_syntax_errors: list[Error] = []
        self._parser_semantic_errors: list[Error] = []

        error_msgs_path: str = os.path.join(
            os.path.dirname(__file__), "locales", "errors.json"
        )

        with open(error_msgs_path, encoding="utf-8") as f:
            raw_error_data: dict[str, dict[str, str]] = json.load(f)

        self._error_msgs_by_lang = raw_error_data

        help_msgs_path: str = os.path.join(
            os.path.dirname(__file__), "locales", "help.json"
        )

        with open(help_msgs_path, encoding="utf-8") as f:
            raw_help_data: dict[str, dict[str, dict[str, str]]] = json.load(f)

        self._help_msgs_by_lang = raw_help_data

        # Default to English
        self.error_messages: dict[ErrorType, str] = {}
        self.help_messages: dict[HelpType, dict[str, str]] = {}
        self.set_language("en")

    def raise_error(
        self,
        error_type: ErrorType,
        error_class: ErrorClass,
        source_lines: list[tuple[int, str]],
        start_line: int | None,
        start_column: int | None,
        end_line: int | None,
        end_column: int | None,
        help_type: "HelpType | None" = None,
        help_kwargs: dict[str, str] | None = None,
        **msg_kwargs: str,
    ) -> None:
        """Raise an error at (optionally) a section of the code.

        Optionally attach a contextual "Help" note via help_type (with help_kwargs
        substituted into its templates) to suggest the correct syntax.
        """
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

        error = Error(
            error_type,
            source_lines,
            start_linecol,
            end_linecol,
            msg_kwargs,
            help_type,
            help_kwargs,
        )

        match error_class:
            case ErrorClass.SCANNER_ERROR:
                assert error_type.value <= ErrorType.CONSECUTIVE_SEMICOLONS.value
                self._scanner_errors.append(error)
            case ErrorClass.PARSER_SYNTAX_ERROR:
                assert (
                    ErrorType.INVALID_SYMBOL.value
                    <= error_type.value
                    <= ErrorType.PREMATURE_SECTION_ENDING.value
                )
                self._parser_syntax_errors.append(error)
            case ErrorClass.PARSER_SEMANTIC_ERROR:
                assert error_type.value >= ErrorType.INVALID_DEVICE_QUALIFIER.value
                self._parser_semantic_errors.append(error)

    def scanner_ok(self) -> bool:
        """Return False if any errors have occurred in the scanner, True otherwise."""
        return len(self._scanner_errors) == 0

    def parser_syntax_ok(self) -> bool:
        """Return False if any parser-syntax errors have occurred, True otherwise."""
        return len(self._parser_syntax_errors) == 0

    def parser_semantic_ok(self) -> bool:
        """Return False if any semantic errors have occurred, True otherwise."""
        return len(self._parser_semantic_errors) == 0

    def report_all_errors(
        self, total_line_num: int, file_path: str, use_colour: bool | None = None
    ) -> str:
        """
        Report a reasonable selection of errors.

        Report all scanner errors as a formatted multi-line string if there are any,
        or otherwise, report all parser syntax errors as a formatted multi-line string
        if there are any, or otherwise, report all parser semantic errors as a formatted
        multi-line string. Specify use_colour to force whether we use colorful output or
        not - the default is to use it in all supported terminals.
        """
        # Default: Use in supported terminals
        if use_colour is None:
            use_colour = sys.stderr.isatty()

        line_num_align = max(4, len(str(total_line_num)) + 1)
        blank_line_pad = " " * line_num_align + "| "
        blank_line_pad_colorful = (
            BLUE + blank_line_pad + RESET if use_colour else blank_line_pad
        )

        error_msgs: list[str] = []
        errs = []
        summary_line = ""

        COLOR = BOLD + RED

        if not self.scanner_ok():
            # Even if scanner errors occur, we should still report syntax
            #   errors that we have already encountered up to that point.
            # This needs to be additionally sorted. Since they are individually
            #   already sorted, we can do it in O(n).
            errs = list(
                heapq.merge(
                    self._scanner_errors,
                    self._parser_syntax_errors,
                    key=lambda x: (x.start_linecol, x.error_type.value),
                )
            )
            summary_line = self._meta_msgs["META_ERROR_SCANNING_FAILED"].format(
                count=len(errs)
            )
        elif not self.parser_syntax_ok():
            errs = self._parser_syntax_errors
            summary_line = self._meta_msgs["META_ERROR_PARSING_FAILED"].format(
                count=len(errs)
            )
        elif not self.parser_semantic_ok():
            errs = self._parser_semantic_errors
            summary_line = self._meta_msgs["META_ERROR_SEMANTIC_FAILED"].format(
                count=len(errs)
            )
        else:  # No errors
            # This is normally not used (since report_all_errors() is
            #   only called if there are errors), but we keep it here
            #   for now in case it's needed in the GUI
            summary_line = self._meta_msgs["META_ERROR_COMPLETED"]
            COLOR = BOLD + GREEN

        summary_line_colorful = (
            COLOR + summary_line + RESET if use_colour else summary_line
        )

        error_msgs.append(summary_line_colorful)

        # Special warning in case semantic analysis was skipped and errors not reported
        if not self.scanner_ok() or not self.parser_syntax_ok():
            warning_line = self._meta_msgs["META_WARNING_SEMANTIC_SKIPPED"]

            warning_line_colorful = (
                BOLD + YELLOW + warning_line + RESET if use_colour else warning_line
            )

            error_msgs.append(warning_line_colorful)

        error_msgs.append("")  # Add a "\n"

        for err in errs:
            # Semantic errors are always reported with cursor at the end of the line
            #   and should have pointers on the entire line.
            is_syntax_err = (
                err.error_type.value < ErrorType.INVALID_DEVICE_QUALIFIER.value
            )

            error_msg_str = self.error_messages[err.error_type].format(**err.msg_kwargs)
            if is_syntax_err:
                error_type_str = self._meta_msgs["META_SYNTAX_PREFIX"]
            else:
                error_type_str = self._meta_msgs["META_SEMANTIC_PREFIX"]

            core_error_msg_colorful = (
                RED + error_type_str + RESET + BOLD + error_msg_str + RESET
                if use_colour
                else error_type_str + error_msg_str
            )

            if err.start_linecol is None:
                # Errors where there is no location at all (e.g., input not connected)
                assert len(err.source_lines) == 0

                error_msgs.append(core_error_msg_colorful)
                # error_msgs.append(
                #     "-" * (line_num_align + 1) + f"> {file_path}"
                # )
                error_msgs.append("\n")  # Two extra "\n"s
                continue

            (start_line, start_col) = err.start_linecol

            if err.end_linecol is None:
                # Errors where one character is wrong (e.g., unexpected token)
                (end_line, end_col) = (start_line, start_col)

            else:
                # Errors with starting and ending lines/cols (e.g., unexpected symbol,
                #   or erroneous line)
                (end_line, end_col) = err.end_linecol

            location_str = self._meta_msgs["META_FILE_LOCATION"].format(
                file_path=file_path, line=start_line, col=start_col
            )
            header_line_colorful = (
                " " * (line_num_align - 1)
                + BLUE
                + "-->"
                + RESET
                + GREY
                + location_str
                + RESET
                if use_colour
                else " " * (line_num_align - 1) + "-->" + location_str
            )

            error_msgs.append(core_error_msg_colorful)
            error_msgs.append(header_line_colorful)
            error_msgs.append(blank_line_pad_colorful)

            source_lines_idx = 0

            for line_num in range(start_line, end_line + 1):
                # If source_line doesn't exist in our list (i.e., no symbols), pretend
                #   it's just a space so we have one cursor there
                source_line = " "
                if (
                    source_lines_idx < len(err.source_lines)
                    and err.source_lines[source_lines_idx][0] == line_num
                ):
                    source_line = err.source_lines[source_lines_idx][1]
                    source_lines_idx += 1

                pointer_start_pos = start_col if line_num == start_line else 1
                pointer_end_pos = end_col if line_num == end_line else len(source_line)

                pointer = " " * (pointer_start_pos - 1) + "^" * (
                    pointer_end_pos - pointer_start_pos + 1
                )

                pointer_colorful = RED + pointer + RESET if use_colour else pointer

                if use_colour:
                    error_msgs.append(
                        BLUE + f"{line_num:<{line_num_align}}| " + RESET + source_line
                    )
                else:
                    error_msgs.append(f"{line_num:<{line_num_align}}| " + source_line)

                error_msgs.append(blank_line_pad_colorful + pointer_colorful)

            error_msgs.append(blank_line_pad_colorful)

            # Attach a contextual "Help" note suggesting the correct syntax, if any.
            if err.help_type is not None:
                help_entry = self.help_messages[err.help_type]
                help_kwargs = err.help_kwargs or {}
                desc = help_entry["desc"].format(**help_kwargs)
                example = help_entry["example"].format(**help_kwargs)

                marker_pad = " " * line_num_align
                help_prefix = self._meta_msgs["META_HELP_PREFIX"]
                example_indent = " " * len(help_prefix)

                if use_colour:
                    error_msgs.append(
                        BLUE
                        + marker_pad
                        + "= "
                        + RESET
                        + GREEN
                        + help_prefix
                        + RESET
                        + desc
                    )
                    if example:
                        error_msgs.append(
                            blank_line_pad_colorful
                            + example_indent
                            + CYAN
                            + example
                            + RESET
                        )
                else:
                    error_msgs.append(marker_pad + "= " + help_prefix + desc)
                    if example:
                        error_msgs.append(blank_line_pad + example_indent + example)

                error_msgs.append(blank_line_pad_colorful)

            error_msgs.append("")  # Provide an extra "\n"

        return "\n".join(error_msgs)

    def is_ok(self) -> bool:
        """Return False if any errors have occurred, and True otherwise."""
        return (
            self.scanner_ok() and self.parser_syntax_ok() and self.parser_semantic_ok()
        )

    def set_language(self, lang: str) -> None:
        """Switch error and help message templates to the given language.

        Falls back to English if the requested language is unavailable.
        """
        lang_error = self._error_msgs_by_lang.get(lang, self._error_msgs_by_lang["en"])
        # Separate meta labels from error messages
        self._meta_msgs = {}
        error_dict = {}
        for key, val in lang_error.items():
            if key.startswith("META_"):
                self._meta_msgs[key] = val
            else:
                error_dict[key] = val
        self.error_messages = {ErrorType[key]: val for key, val in error_dict.items()}

        lang_help = self._help_msgs_by_lang.get(lang, self._help_msgs_by_lang["en"])
        self.help_messages = {HelpType[key]: val for key, val in lang_help.items()}
        self._meta_help = lang_help

    def get_meta(self, meta_key: str, default: str = "") -> str:
        """Fetch a translated meta string."""
        return self._meta_msgs.get(meta_key, default)
