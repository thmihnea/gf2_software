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
    CONNECTIONS_BEFORE_DEVICES = 13
    MONITORS_BEFORE_CONNECTIONS = 14
    TOKEN_OUTSIDE_SCOPE = 15
    NESTED_OPEN_BRACE = 16
    UNEXPECTED_CLOSE_BRACE = 17
    CONSECUTIVE_COMMAS = 18
    CONSECUTIVE_PERIODS = 19
    CONSECUTIVE_SEMICOLONS = 20
    DEVICES_OK = 21  # Use DEVICES_OK for "NO_ERROR" compatibility
    INVALID_DEVICE_QUALIFIER = 22
    NO_DEVICE_QUALIFIER = 23
    BAD_DEVICE = 24
    UNNECESSARY_DEVICE_QUALIFIER = 25
    DUPLICATE_DEVICES = 26
    NETWORK_OK = 27  # Use NETWORK_OK for "NO_ERROR" compatibility
    NETWORK_INPUT_TO_INPUT = 28
    NETWORK_OUTPUT_TO_OUTPUT = 29
    NETWORK_INPUT_CONNECTED = 30
    NETWORK_PORT_ABSENT = 31
    NETWORK_DEVICE_ABSENT = 32
    MONITORS_OK = 33  # Use MONITORS_OK for "NO_ERROR" compatibility
    MONITORS_NOT_OUTPUT = 34
    MONITORS_MONITOR_PRESENT = 35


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
        self._reported_errors: list[Error] = []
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
        self._reported_errors.append(
            Error(error_type, source_line, line, column, msg_kwargs)
        )

    def report_all_errors(self) -> str:
        """Report all errors as a formatted multi-line string."""
        error_msgs: list[str] = []

        for err in self._reported_errors:
            pointer: str = " " * (err.column - 1) + "^"
            error_msg = self.error_messages[err.error_type].format(**err.msg_kwargs)
            error_msgs.append(f"{error_msg} (line {err.line}, col {err.column}):")
            error_msgs.append(err.source_line)
            error_msgs.append(pointer + "\n")

        return "\n".join(error_msgs)

    def is_ok(self) -> bool:
        """Return False if any errors have occurred, and True otherwise."""
        return len(self._reported_errors) == 0

    def get_devices_errors(
        self,
    ) -> tuple[ErrorType, ErrorType, ErrorType, ErrorType, ErrorType, ErrorType]:
        """Get a unique set of error codes for Devices."""
        return (
            ErrorType.DEVICES_OK,
            ErrorType.INVALID_DEVICE_QUALIFIER,
            ErrorType.NO_DEVICE_QUALIFIER,
            ErrorType.BAD_DEVICE,
            ErrorType.UNNECESSARY_DEVICE_QUALIFIER,
            ErrorType.DUPLICATE_DEVICES,
        )

    def get_network_errors(
        self,
    ) -> tuple[ErrorType, ErrorType, ErrorType, ErrorType, ErrorType, ErrorType]:
        """Get a unique set of error codes for Network."""
        return (
            ErrorType.NETWORK_OK,
            ErrorType.NETWORK_INPUT_TO_INPUT,
            ErrorType.NETWORK_OUTPUT_TO_OUTPUT,
            ErrorType.NETWORK_INPUT_CONNECTED,
            ErrorType.NETWORK_PORT_ABSENT,
            ErrorType.NETWORK_DEVICE_ABSENT,
        )

    def get_monitors_errors(self) -> tuple[ErrorType, ErrorType, ErrorType]:
        """Get a unique set of error codes for Monitors."""
        return (
            ErrorType.MONITORS_OK,
            ErrorType.MONITORS_NOT_OUTPUT,
            ErrorType.MONITORS_MONITOR_PRESENT,
        )
