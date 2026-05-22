"""
Read the circuit definition file and translate the characters into symbols.

Used in the Logic Simulator project to read the characters in the definition
file and translate them into symbols that are usable by the parser.

Classes
----------
Scanner - reads definition file and translates characters into symbols.
Symbol - encapsulates a symbol and stores its properties.
"""

# pyright: reportConstantRedefinition = false

from enum import IntEnum
from typing import override
from names import Names
from errors import ErrorType, Errors
from util import is_ascii_alpha, is_ascii_alnum, is_ascii_digit, is_ascii_space


class SymbolType(IntEnum):
    """
    Enum of all scanner symbols.

    We use this to avoid having to keep track of the
    ordering of the symbols in the code. If at any
    point we are required to add another type, or someone
    accidentally changes order, IDs would have been changed.
    """

    UNSET = -1
    KEYWORD = 0
    NAME = 1
    NUMBER = 2
    COMMA = 3
    SEMICOLON = 4
    OPEN_CURLY = 5
    CLOSE_CURLY = 6
    DOT = 7
    EOF = 8


class Symbol:
    """
    Encapsulate a symbol and store its properties.

    Parameters
    ----------
    No parameters.

    Public methods
    ----------
    No public methods.
    """

    def __init__(self) -> None:
        """
        Initialise symbol properties.

        We store the type of the symbol encountered,
        the unique identifier from the names class,
        the line and column where we encountered this
        symbol (used for exact error reporting) and
        an optional value (optional due to the presence of
        DTYPE and XOR).

        We also store a raw representation of the string encountered
        for debugging or error handling.
        """
        self.type: SymbolType = SymbolType.UNSET
        self.id: int | None = None
        self.line: int = 0
        self.column: int = 0
        self.value: int | None = None
        self.raw: str = ""

    @override
    def __repr__(self) -> str:
        """Return a string representation of the symbol for debugging."""
        return (
            f"Symbol(type={self.type.name}, raw={self.raw!r}, "
            f"value={self.value}, id={self.id}, "
            f"line={self.line}, col={self.column})"
        )


class Scanner:
    """
    Read circuit definition file and translate the characters into symbols.

    Once supplied with the path to a valid definition file, the scanner
    translates the sequence of characters in the definition file into symbols
    that the parser can use. It also skips over comments and irrelevant
    formatting characters, such as spaces and line breaks.

    Parameters
    ----------
    path: path to the circuit definition file.
    names: instance of the names.Names() class.
    errors: instance of the errors.Errors() class.

    Public methods
    ----------
    get_symbol(self): Translates the next sequence of characters into a symbol
                      and returns the symbol.
    """

    KEYWORDS: list[str] = [
        # Used for section declarations.
        "DEVICES",
        "CONNECTIONS",
        "MONITORS",
        # Used for device declarations (types).
        "AND",
        "NAND",
        "OR",
        "NOR",
        "XOR",
        "DTYPE",
        "SWITCH",
        "CLOCK",
        # Used for ports.
        "I",
        "Q",
        "QBAR",
        "DATA",
        "CLK",
        "SET",
        "CLEAR",
        # Used to follow EBNF rules when instantiating.
        "is",
        "are",
        "with",
        "initial",
        "value",
        "inputs",
        "period",
        "to",
    ]

    def __init__(self, path: str, names: Names, errors: Errors) -> None:
        """Open specified file and initialise reserved words and IDs."""
        self._names: Names = names
        self._errors: Errors = errors

        with open(path, "r", encoding="utf-8") as f:
            self._source: str = f.read()

        self._source_lines: list[str] = self._source.split("\n")

        keyword_ids: list[int] = names.lookup(self.KEYWORDS)
        self._keyword_ids: set[int] = set(keyword_ids)

        # Individual IDs for the parser to compare against.
        # Parser may use, e.g. Scanner#Q_ID if it needs to check
        # for the ID of a Q symbol when parsing a DTYPE
        # instantiation.
        self.DEVICES_ID: int
        self.CONNECTIONS_ID: int
        self.MONITORS_ID: int
        self.AND_ID: int
        self.NAND_ID: int
        self.OR_ID: int
        self.NOR_ID: int
        self.XOR_ID: int
        self.DTYPE_ID: int
        self.SWITCH_ID: int
        self.CLOCK_ID: int
        self.I_ID: int
        self.Q_ID: int
        self.QBAR_ID: int
        self.DATA_ID: int
        self.CLK_ID: int
        self.SET_ID: int
        self.CLEAR_ID: int
        self.IS_ID: int
        self.ARE_ID: int
        self.WITH_ID: int
        self.INITIAL_ID: int
        self.VALUE_ID: int
        self.INPUTS_ID: int
        self.PERIOD_ID: int
        self.TO_ID: int
        (
            self.DEVICES_ID,
            self.CONNECTIONS_ID,
            self.MONITORS_ID,
            self.AND_ID,
            self.NAND_ID,
            self.OR_ID,
            self.NOR_ID,
            self.XOR_ID,
            self.DTYPE_ID,
            self.SWITCH_ID,
            self.CLOCK_ID,
            self.I_ID,
            self.Q_ID,
            self.QBAR_ID,
            self.DATA_ID,
            self.CLK_ID,
            self.SET_ID,
            self.CLEAR_ID,
            self.IS_ID,
            self.ARE_ID,
            self.WITH_ID,
            self.INITIAL_ID,
            self.VALUE_ID,
            self.INPUTS_ID,
            self.PERIOD_ID,
            self.TO_ID,
        ) = keyword_ids

        # Initialise variables for string parsing.
        # The cursor holds the current index in the
        # string. Line and column are 1-indexed and
        # represent the lines and the columns in the file
        # where the symbol is found.
        self._cursor: int = 0
        self._line: int = 1
        self._column: int = 1

        # Start position (line, column) of the symbol currently being read.
        # Set once at the beginning of get_symbol() so helpers can reference
        # it without needing line/column passed as arguments.
        self._current_symbol_start_line: int = 1
        self._current_symbol_start_column: int = 1

        # This is used to check for double commas
        # and double periods (clearly not allowed).
        self._previous_symbol_type: SymbolType | None = None

        # Instantiate state variables to check that
        # all required sections of the code are present.
        # We check for this in the scanner since it is not
        # an expensive check to perform.
        self._seen_devices: bool = False
        self._seen_connections: bool = False
        self._seen_monitors: bool = False

        # This is used to check that curly braces
        # are valid. Brace depth is incremented
        # whenever we get '{' and decremented
        # whenever we get '}'. We expect an open brace
        # Whenever we declare a section keyword.
        self._brace_depth: int = 0
        self._expecting_open_brace: bool = False

    def _advance(self) -> str:
        """
        Return the character at the current cursor position and advance.

        Returns an empty string when the end of the source is reached.
        Updates line and column tracking as the cursor moves forward.
        """
        # If out of bounds, return EOF.
        if self._cursor >= len(self._source):
            return ""

        # Retrieve the current character and check that it is valid.
        character: str = self._source[self._cursor]
        if not (
            is_ascii_alnum(character)
            or is_ascii_space(character)
            or character in {",", ";", "{", "}", ".", "_"}
        ):
            self._errors.raise_error(
                ErrorType.INVALID_CHARACTER,
                self._source_lines[self._line - 1],
                self._line,
                self._column,
                character=character,
            )
            self._skip_to_next_token()
            return ""

        # Move the cursor by one.
        self._cursor += 1

        # If we get whitespace, jump one line and reset column.
        if character == "\n":
            self._line += 1
            self._column = 1
        else:
            self._column += 1

        return character

    def _read_name(self) -> str:
        """Consumes and reads the name of a variable."""
        # If we are out of bounds, calling read name is undefined.
        if self._cursor >= len(self._source):
            self._errors.raise_error(
                ErrorType.UNEXPECTED_EOF_NAME,
                self._source_lines[self._current_symbol_start_line - 1],
                self._current_symbol_start_line,
                self._current_symbol_start_column,
            )
            return ""

        # We now perform checks over the current character.
        character: str = self._source[self._cursor]

        # Only a letter may be used to start a name. (EBNF)
        if not is_ascii_alpha(character):
            self._errors.raise_error(
                ErrorType.NAME_MUST_START_WITH_LETTER,
                self._source_lines[self._current_symbol_start_line - 1],
                self._current_symbol_start_line,
                self._current_symbol_start_column,
            )
            self._skip_to_next_token()
            return ""

        # As long as all characters are alphanumberic or _, advance.
        chars: list[str] = []
        while self._cursor < len(self._source) and (
            is_ascii_alnum(self._source[self._cursor])
            or self._source[self._cursor] == "_"
        ):
            chars.append(self._advance())
        return "".join(chars)

    def _read_number(self) -> int:
        """Consume and return an integer number from the current position."""
        # Out of bounds reading is illegal.
        if self._cursor >= len(self._source):
            self._errors.raise_error(
                ErrorType.UNEXPECTED_EOF_NUMBER,
                self._source_lines[self._current_symbol_start_line - 1],
                self._current_symbol_start_line,
                self._current_symbol_start_column,
            )

            # This is an intentionally bad output.
            # If the parser ever gets this value, something
            # went wrong.
            return -1

        # Can only read a number if it starts with a digit.
        if not is_ascii_digit(self._source[self._cursor]):
            self._errors.raise_error(
                ErrorType.NUMBER_MUST_START_WITH_DIGIT,
                self._source_lines[self._current_symbol_start_line - 1],
                self._current_symbol_start_line,
                self._current_symbol_start_column,
            )
            self._skip_to_next_token()

            # This is an intentionally bad output.
            # If the parser ever gets this value, something
            # went wrong.
            return -1

        # Start reading digits.
        digit_chars: list[str] = []
        while self._cursor < len(self._source) and is_ascii_digit(
            self._source[self._cursor]
        ):
            digit_chars.append(self._advance())
        digits: str = "".join(digit_chars)

        return int(digits)

    def _skip_comment(self) -> None:
        """Advance the cursor past a # comment to the end of the line."""
        while self._cursor < len(self._source) and self._source[self._cursor] != "\n":
            self._cursor += 1
            self._column += 1

    def _skip_to_next_token(self) -> None:
        """Advance past the current bad token to the next whitespace or punctuation."""
        while self._cursor < len(self._source):
            character: str = self._source[self._cursor]
            if is_ascii_space(character) or character in {",", ";", "{", "}", "."}:
                break
            self._cursor += 1
            self._column += 1

    def _skip_whitespace(self) -> None:
        """Advance the cursor past any whitespace characters and # comments."""
        while self._cursor < len(self._source):
            if is_ascii_space(self._source[self._cursor]):
                _ = self._advance()
            elif self._source[self._cursor] == "#":
                self._skip_comment()
            else:
                break

    def _validate_end_of_file(self, symbol: Symbol) -> None:
        """Validate end-of-file state and populate sym as an EOF symbol."""
        # Unclosed braces result in an error at EOF.
        if self._brace_depth > 0:
            self._errors.raise_error(
                ErrorType.UNCLOSED_OPEN_BRACE,
                self._source_lines[self._current_symbol_start_line - 1],
                self._current_symbol_start_line,
                self._current_symbol_start_column,
            )

        # Malformed section header with unopened brace at EOF.
        if self._expecting_open_brace:
            self._errors.raise_error(
                ErrorType.EXPECTED_OPEN_BRACE_AFTER_HEADER,
                self._source_lines[self._current_symbol_start_line - 1],
                self._current_symbol_start_line,
                self._current_symbol_start_column,
            )

        # Retrieve all missing section headers.
        missing: list[str] = [
            name
            for name, seen in (
                ("DEVICES", self._seen_devices),
                ("CONNECTIONS", self._seen_connections),
                ("MONITORS", self._seen_monitors),
            )
            if not seen
        ]

        # If any are missing at EOF, we have a syntax error.
        if missing:
            self._errors.raise_error(
                ErrorType.MISSING_REQUIRED_SECTION,
                self._source_lines[self._current_symbol_start_line - 1],
                self._current_symbol_start_line,
                self._current_symbol_start_column,
                sections=", ".join(missing),
            )

        # If all checks passed, we are good to go. Dispatch an EOF symbol.
        symbol.type = SymbolType.EOF
        symbol.raw = ""

    def _read_name_symbol(self, symbol: Symbol) -> None:
        """Read a name and validate section ordering as a side effect."""
        # Read it and assign it to the symbol.
        name: str = self._read_name()
        symbol.raw = name

        # This guard is when we had an error recorded.
        # No other way to get here unless the program is
        # wrong.
        if not name:
            return

        # Check to see if it is a valid keyword.
        # If not, assign it to be SymbolType.NAME.
        [symbol.id] = self._names.lookup([name])
        is_keyword: bool = symbol.id in self._keyword_ids
        symbol.type = SymbolType.KEYWORD if is_keyword else SymbolType.NAME

        if symbol.id == self.DEVICES_ID:
            # We already saw devices, dispatch syntax error.
            if self._seen_devices:
                self._errors.raise_error(
                    ErrorType.DUPLICATE_DEVICES_SECTION,
                    self._source_lines[self._current_symbol_start_line - 1],
                    self._current_symbol_start_line,
                    self._current_symbol_start_column,
                )

            self._seen_devices = True

        elif symbol.id == self.CONNECTIONS_ID:
            # We already saw connections, dispatch syntax error.
            if self._seen_connections:
                self._errors.raise_error(
                    ErrorType.DUPLICATE_CONNECTIONS_SECTION,
                    self._source_lines[self._current_symbol_start_line - 1],
                    self._current_symbol_start_line,
                    self._current_symbol_start_column,
                )

            # Our EBNF specifies DEVICES -> CONNECTIONS.
            if not self._seen_devices:
                self._errors.raise_error(
                    ErrorType.CONNETIONS_BEFORE_DEVICES,
                    self._source_lines[self._current_symbol_start_line - 1],
                    self._current_symbol_start_line,
                    self._current_symbol_start_column,
                )
            self._seen_connections = True

        elif symbol.id == self.MONITORS_ID:
            # We already saw monitors, dispatch syntax error.
            if self._seen_monitors:
                self._errors.raise_error(
                    ErrorType.MONITORS_BEFORE_CONNECTIONS,
                    self._source_lines[self._current_symbol_start_line - 1],
                    self._current_symbol_start_line,
                    self._current_symbol_start_column,
                )
            # Seeing connections implies seeing devices, so all are checked.
            if not self._seen_connections:
                self._errors.raise_error(
                    ErrorType.MONITORS_BEFORE_CONNECTIONS,
                    self._source_lines[self._current_symbol_start_line - 1],
                    self._current_symbol_start_line,
                    self._current_symbol_start_column,
                )
            self._seen_monitors = True

    def _read_number_symbol(self, symbol: Symbol) -> None:
        """Read a number token from the current position."""
        symbol.value = self._read_number()
        symbol.raw = str(symbol.value)
        symbol.type = SymbolType.NUMBER

        if self._cursor < len(self._source) and (
            is_ascii_alpha(self._source[self._cursor])
            or self._source[self._cursor] == "_"
        ):
            self._errors.raise_error(
                ErrorType.NUMBER_FOLLOWED_BY_UNEXPECTED_TOKEN,
                self._source_lines[self._line - 1],
                self._line,
                self._column,
            )
            self._skip_to_next_token()

    def _read_punctuation_symbol(self, symbol: Symbol) -> None:
        """Read a single punctuation character and assign its symbol type."""
        symbol.raw = self._advance()

        # This is when we get an error happening in the scanner
        # and we return an empty string. Read past it. Cannot
        # get here unless we previously had an error.
        if not symbol.raw:
            return

        match symbol.raw:
            case ",":
                symbol.type = SymbolType.COMMA
            case ";":
                symbol.type = SymbolType.SEMICOLON
            case "{":
                symbol.type = SymbolType.OPEN_CURLY
            case "}":
                symbol.type = SymbolType.CLOSE_CURLY
            case ".":
                symbol.type = SymbolType.DOT
            case _:
                self._errors.raise_error(
                    ErrorType.INVALID_CHARACTER,
                    self._source_lines[self._current_symbol_start_line - 1],
                    self._current_symbol_start_line,
                    self._current_symbol_start_column,
                    character=symbol.raw,
                )

    def _validate_scope(self, symbol: Symbol, is_section_header: bool) -> None:
        """Validate brace context and consecutive-token rules, update scanner state."""
        # If there is no current curly brace context, we are not at a header,
        # and we are not expecting an open curly brace, the token is out of scope.
        # Two flags are used (is_section_header and _expecting_open_brace) because
        # they are offset by one token.
        if (
            self._brace_depth == 0
            and not is_section_header
            and not self._expecting_open_brace
        ):
            self._errors.raise_error(
                ErrorType.TOKEN_OUTSIDE_SCOPE,
                self._source_lines[self._current_symbol_start_line - 1],
                self._current_symbol_start_line,
                self._current_symbol_start_column,
                character=symbol.raw,
            )

        # If we expect an open curly brace and the symbol is different, error.
        if self._expecting_open_brace and symbol.type != SymbolType.OPEN_CURLY:
            self._errors.raise_error(
                ErrorType.EXPECTED_OPEN_BRACE_AFTER_HEADER,
                self._source_lines[self._current_symbol_start_line - 1],
                self._current_symbol_start_line,
                self._current_symbol_start_column,
                character=symbol.raw,
            )

        # Upon opening a curly brace, increment the brace depth.
        # Nested braces are not allowed since they are only used in header definitions.
        if symbol.type == SymbolType.OPEN_CURLY:
            self._brace_depth += 1
            if self._brace_depth > 1:
                self._errors.raise_error(
                    ErrorType.NESTED_OPEN_BRACE,
                    self._source_lines[self._current_symbol_start_line - 1],
                    self._current_symbol_start_line,
                    self._current_symbol_start_column,
                )

            self._expecting_open_brace = False

        # Closing a curly brace decreases the brace depth.
        # Closing a curly brace with no current depth throws an error.
        elif symbol.type == SymbolType.CLOSE_CURLY:
            self._brace_depth -= 1
            if self._brace_depth < 0:
                self._errors.raise_error(
                    ErrorType.UNEXPECTED_CLOSE_BRACE,
                    self._source_lines[self._current_symbol_start_line - 1],
                    self._current_symbol_start_line,
                    self._current_symbol_start_column,
                )

        # If we are at a section header, we expect a curly brace next.
        if is_section_header:
            self._expecting_open_brace = True

    def _check_consecutive_tokens(self, symbol: Symbol) -> None:
        """Disallow consecutive commas, dots, or semicolons and update prev token."""
        # Disallow multiple commas in a row.
        if (
            symbol.type == SymbolType.COMMA
            and self._previous_symbol_type == SymbolType.COMMA
        ):
            self._errors.raise_error(
                ErrorType.CONSECUTIVE_COMMAS,
                self._source_lines[self._current_symbol_start_line - 1],
                self._current_symbol_start_line,
                self._current_symbol_start_column,
            )

        # Disallow multiple dots in a row.
        if (
            symbol.type == SymbolType.DOT
            and self._previous_symbol_type == SymbolType.DOT
        ):
            self._errors.raise_error(
                ErrorType.CONSECUTIVE_PERIODS,
                self._source_lines[self._current_symbol_start_line - 1],
                self._current_symbol_start_line,
                self._current_symbol_start_column,
            )

        # Disallow multiple semicolons in a row.
        if (
            symbol.type == SymbolType.SEMICOLON
            and self._previous_symbol_type == SymbolType.SEMICOLON
        ):
            self._errors.raise_error(
                ErrorType.CONSECUTIVE_SEMICOLONS,
                self._source_lines[self._current_symbol_start_line - 1],
                self._current_symbol_start_line,
                self._current_symbol_start_column,
            )

        self._previous_symbol_type = symbol.type

    def get_symbol(self) -> Symbol:
        """Translate the next sequence of characters into a symbol."""
        # Skip all leading whitespace and snapshot the start position of this symbol.
        self._skip_whitespace()
        self._current_symbol_start_line = self._line
        self._current_symbol_start_column = self._column

        symbol = Symbol()
        symbol.line = self._current_symbol_start_line
        symbol.column = self._current_symbol_start_column

        # Treat issues that may arise if EOF is reached.
        if self._cursor >= len(self._source):
            self._validate_end_of_file(symbol)
            return symbol

        # Read the current character and dispatch to the correct reader.
        character: str = self._source[self._cursor]
        is_section_header: bool = False

        if is_ascii_alpha(character) or character == "_":
            self._read_name_symbol(symbol)
            is_section_header = symbol.id in {
                self.DEVICES_ID,
                self.CONNECTIONS_ID,
                self.MONITORS_ID,
            }
        elif is_ascii_digit(character):
            self._read_number_symbol(symbol)
        else:
            self._read_punctuation_symbol(symbol)

        # Validate that we are inside a section.
        self._validate_scope(symbol, is_section_header)

        # Check for disallowed consecutive symbols.
        self._check_consecutive_tokens(symbol)

        return symbol


if __name__ == "__main__":
    e = Errors()
    n = Names()
    s = Scanner("circuit.txt", n, e)

    while True:
        sym = s.get_symbol()
        print(sym)
        if sym.type == SymbolType.EOF:
            break

    if not e.is_ok():
        print(e.report_all_errors())
