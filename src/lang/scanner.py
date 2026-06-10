"""
Read the circuit definition file and translate the characters into symbols.

Used in the Logic Simulator project to read the characters in the definition
file and translate them into symbols that are usable by the parser.

Classes
----------
Scanner - reads definition file and translates characters into symbols.
Symbol - encapsulates a symbol and stores its properties.
"""

import sys
from enum import IntEnum
from typing import override

from errors import ErrorClass, Errors, ErrorType
from lang.names import Names
from util import is_ascii_alnum, is_ascii_alpha, is_ascii_digit, is_ascii_space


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

    get_symbol_with_source_line(self): Returns the next symbol together with
                      the current source line, for error reporting.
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
        "RC",
        "SIGGEN",
        "RAND",
        # Used to follow EBNF rules when instantiating.
        "is",
        "are",
        "with",
        "initial",
        "value",
        "inputs",
        "period",
        "delay",
        "sequence",
        "to",
    ]

    def __init__(self, path: str, names: Names, errors: Errors) -> None:
        """Open specified file and initialise reserved words and IDs."""
        self._names: Names = names
        self._errors: Errors = errors
        self._file = open(path, encoding="utf-8")

        self._current_line: str = ""
        self._column_index: int = 0
        self._eof: bool = False
        self._advance_line()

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
        self.RC_ID: int
        self.SIGGEN_ID: int
        self.RAND_ID: int
        self.IS_ID: int
        self.ARE_ID: int
        self.WITH_ID: int
        self.INITIAL_ID: int
        self.VALUE_ID: int
        self.INPUTS_ID: int
        self.PERIOD_ID: int
        self.DELAY_ID: int
        self.SEQUENCE_ID: int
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
            self.RC_ID,
            self.SIGGEN_ID,
            self.RAND_ID,
            self.IS_ID,
            self.ARE_ID,
            self.WITH_ID,
            self.INITIAL_ID,
            self.VALUE_ID,
            self.INPUTS_ID,
            self.PERIOD_ID,
            self.DELAY_ID,
            self.SEQUENCE_ID,
            self.TO_ID,
        ) = keyword_ids

        self._line: int = 1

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

        # Allow arbitrary string-to-integer conversion
        #   to follow the spec.
        sys.set_int_max_str_digits(0)

    def _advance_line(self) -> None:
        """Read the next line from the file into _current_line."""
        raw: str = self._file.readline().expandtabs(4)
        if raw == "":
            self._eof = True
        else:
            # Only reset column index and current source line in case it's not EOF, so
            #   that EOF-related issues can be reported at the end of the last source
            #   line.
            self._current_line = raw.rstrip("\n")  # Remove any new line symbols.
            self._column_index = 0

    def _current_char(self) -> str:
        """Return the character at the current position, or '' at EOF."""
        if self._eof:
            return ""
        if self._column_index < len(self._current_line):
            return self._current_line[self._column_index]
        # Past end of line — represent the newline character.
        return "\n"

    def _advance(self) -> str:
        """
        Return the character at the current cursor position and advance.

        Returns an empty string when the end of the source is reached.
        Updates line and column tracking as the cursor moves forward.
        """
        character: str = self._current_char()
        if character == "":
            return ""

        if not (
            is_ascii_alnum(character)
            or is_ascii_space(character)
            or character in {",", ";", "{", "}", ".", "_"}
        ):
            self._errors.raise_error(
                ErrorType.INVALID_CHARACTER,
                ErrorClass.SCANNER_ERROR,
                [(self._line, self._current_line)],
                self._line,
                self._column_index + 1,
                None,
                None,
                character=character,
            )
            self._skip_to_next_token()
            return ""

        if character == "\n":
            self._advance_line()
            if not self._eof:
                self._line += 1
        else:
            self._column_index += 1

        return character

    def _read_name(self) -> str:
        """Consumes and reads the name of a variable."""
        if self._eof:
            self._errors.raise_error(
                ErrorType.UNEXPECTED_EOF_NAME,
                ErrorClass.SCANNER_ERROR,
                [(self._current_symbol_start_line, self._current_line)],
                self._current_symbol_start_line,
                self._current_symbol_start_column,
                None,
                None,
            )
            return ""

        character = self._current_char()

        if not is_ascii_alpha(character):
            self._errors.raise_error(
                ErrorType.NAME_MUST_START_WITH_LETTER,
                ErrorClass.SCANNER_ERROR,
                [(self._current_symbol_start_line, self._current_line)],
                self._current_symbol_start_line,
                self._current_symbol_start_column,
                None,
                None,
            )
            self._skip_to_next_token()
            return ""

        chars: list[str] = []
        while not self._eof and (
            is_ascii_alnum(self._current_char()) or self._current_char() == "_"
        ):
            chars.append(self._advance())
        return "".join(chars)

    def _read_number(self) -> tuple[int, str]:
        """Consume and return an integer number from the current position."""
        if self._eof:
            self._errors.raise_error(
                ErrorType.UNEXPECTED_EOF_NUMBER,
                ErrorClass.SCANNER_ERROR,
                [(self._current_symbol_start_line, self._current_line)],
                self._current_symbol_start_line,
                self._current_symbol_start_column,
                None,
                None,
            )
            return (-1, "")

        if not is_ascii_digit(self._current_char()):
            self._errors.raise_error(
                ErrorType.NUMBER_MUST_START_WITH_DIGIT,
                ErrorClass.SCANNER_ERROR,
                [(self._current_symbol_start_line, self._current_line)],
                self._current_symbol_start_line,
                self._current_symbol_start_column,
                None,
                None,
            )
            self._skip_to_next_token()
            return (-1, "")

        digit_chars: list[str] = []
        while not self._eof and is_ascii_digit(self._current_char()):
            digit_chars.append(self._advance())

        num_str = "".join(digit_chars)
        return (int(num_str), num_str)

    def _skip_comment(self) -> None:
        """Advance the cursor past a # comment to the end of the line."""
        self._advance_line()
        if not self._eof:
            self._line += 1

    def _skip_to_next_token(self) -> None:
        """Advance past the current bad token to the next whitespace or punctuation."""
        while not self._eof and self._column_index < len(self._current_line):
            character: str = self._current_char()
            if (
                character == ""
                or is_ascii_space(character)
                or character in {",", ";", "{", "}", "."}
            ):
                break
            self._column_index += 1

    def _skip_whitespace(self) -> None:
        """Advance the cursor past any whitespace characters and # comments."""
        while not self._eof:
            character: str = self._current_char()
            if character == "":
                break
            if is_ascii_space(character):
                self._advance()
            elif character == "#":
                self._skip_comment()
            else:
                break

    def _validate_end_of_file(self, symbol: Symbol) -> None:
        """Validate end-of-file state and populate sym as an EOF symbol."""
        if self._brace_depth > 0:
            self._errors.raise_error(
                ErrorType.UNCLOSED_OPEN_BRACE,
                ErrorClass.SCANNER_ERROR,
                [(self._current_symbol_start_line, self._current_line)],
                self._current_symbol_start_line,
                self._current_symbol_start_column,
                None,
                None,
            )

        if self._expecting_open_brace:
            self._errors.raise_error(
                ErrorType.EXPECTED_OPEN_BRACE_AFTER_HEADER,
                ErrorClass.SCANNER_ERROR,
                [(self._current_symbol_start_line, self._current_line)],
                self._current_symbol_start_line,
                self._current_symbol_start_column,
                None,
                None,
            )

        missing: list[str] = [
            name
            for name, seen in (
                ("DEVICES", self._seen_devices),
                ("CONNECTIONS", self._seen_connections),
                ("MONITORS", self._seen_monitors),
            )
            if not seen
        ]

        if missing:
            self._errors.raise_error(
                ErrorType.MISSING_REQUIRED_SECTION,
                ErrorClass.SCANNER_ERROR,
                [(self._current_symbol_start_line, self._current_line)],
                self._current_symbol_start_line,
                self._current_symbol_start_column,
                None,
                None,
                sections=", ".join(missing),
            )

        symbol.type = SymbolType.EOF
        symbol.raw = ""
        self._file.close()

    def _read_name_symbol(self, symbol: Symbol) -> None:
        """Read a name and validate section ordering as a side effect."""
        name: str = self._read_name()
        symbol.raw = name

        # We can only reach this point if an error was produced.
        if not name:
            return

        [symbol.id] = self._names.lookup([name])
        is_keyword: bool = symbol.id in self._keyword_ids
        symbol.type = SymbolType.KEYWORD if is_keyword else SymbolType.NAME

        if symbol.id == self.DEVICES_ID:
            if self._seen_devices:
                self._errors.raise_error(
                    ErrorType.DUPLICATE_DEVICES_SECTION,
                    ErrorClass.SCANNER_ERROR,
                    [(self._current_symbol_start_line, self._current_line)],
                    self._current_symbol_start_line,
                    self._current_symbol_start_column,
                    None,
                    None,
                )
            self._seen_devices = True

        elif symbol.id == self.CONNECTIONS_ID:
            if self._seen_connections:
                self._errors.raise_error(
                    ErrorType.DUPLICATE_CONNECTIONS_SECTION,
                    ErrorClass.SCANNER_ERROR,
                    [(self._current_symbol_start_line, self._current_line)],
                    self._current_symbol_start_line,
                    self._current_symbol_start_column,
                    None,
                    None,
                )
            if not self._seen_devices:
                self._errors.raise_error(
                    ErrorType.CONNECTIONS_BEFORE_DEVICES,
                    ErrorClass.SCANNER_ERROR,
                    [(self._current_symbol_start_line, self._current_line)],
                    self._current_symbol_start_line,
                    self._current_symbol_start_column,
                    None,
                    None,
                )
            self._seen_connections = True

        elif symbol.id == self.MONITORS_ID:
            if self._seen_monitors:
                self._errors.raise_error(
                    ErrorType.DUPLICATE_MONITORS_SECTION,
                    ErrorClass.SCANNER_ERROR,
                    [(self._current_symbol_start_line, self._current_line)],
                    self._current_symbol_start_line,
                    self._current_symbol_start_column,
                    None,
                    None,
                )
            if not self._seen_connections:
                self._errors.raise_error(
                    ErrorType.MONITORS_BEFORE_CONNECTIONS,
                    ErrorClass.SCANNER_ERROR,
                    [(self._current_symbol_start_line, self._current_line)],
                    self._current_symbol_start_line,
                    self._current_symbol_start_column,
                    None,
                    None,
                )
            self._seen_monitors = True

    def _read_number_symbol(self, symbol: Symbol) -> None:
        """Read a number token from the current position."""
        symbol.value, symbol.raw = self._read_number()

        if symbol.value == -1:
            return

        symbol.type = SymbolType.NUMBER

        character: str = self._current_char()
        if character and (is_ascii_alpha(character) or character == "_"):
            self._errors.raise_error(
                ErrorType.NUMBER_FOLLOWED_BY_UNEXPECTED_TOKEN,
                ErrorClass.SCANNER_ERROR,
                [(self._line, self._current_line)],
                self._line,
                self._column_index + 1,
                None,
                None,
            )
            self._skip_to_next_token()

    def _read_punctuation_symbol(self, symbol: Symbol) -> None:
        """Read a single punctuation character and assign its symbol type."""
        symbol.raw = self._advance()

        # This may only happen if an error ocurred before.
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
            case "_":
                self._errors.raise_error(
                    ErrorType.NAME_MUST_START_WITH_LETTER,
                    ErrorClass.SCANNER_ERROR,
                    [(self._current_symbol_start_line, self._current_line)],
                    self._current_symbol_start_line,
                    self._current_symbol_start_column,
                    None,
                    None,
                    character=symbol.raw,
                )
            case _:
                self._errors.raise_error(
                    ErrorType.INVALID_CHARACTER,
                    ErrorClass.SCANNER_ERROR,
                    [(self._current_symbol_start_line, self._current_line)],
                    self._current_symbol_start_line,
                    self._current_symbol_start_column,
                    None,
                    None,
                )

    def _validate_scope(self, symbol: Symbol, is_section_header: bool) -> None:
        """Validate brace context and consecutive-token rules, update scanner state."""
        if is_section_header and self._brace_depth > 0:
            self._errors.raise_error(
                ErrorType.UNCLOSED_OPEN_BRACE,
                ErrorClass.SCANNER_ERROR,
                [(self._current_symbol_start_line, self._current_line)],
                self._current_symbol_start_line,
                self._current_symbol_start_column,
                None,
                None,
            )
            self._brace_depth = 0

        if (
            self._brace_depth == 0
            and not is_section_header
            and not self._expecting_open_brace
        ):
            self._errors.raise_error(
                ErrorType.TOKEN_OUTSIDE_SCOPE,
                ErrorClass.SCANNER_ERROR,
                [(self._current_symbol_start_line, self._current_line)],
                self._current_symbol_start_line,
                self._current_symbol_start_column,
                None,
                None,
                character=symbol.raw,
            )
            return

        if (
            self._expecting_open_brace
            and symbol.type != SymbolType.OPEN_CURLY
            and symbol.type != SymbolType.CLOSE_CURLY
        ):
            self._errors.raise_error(
                ErrorType.EXPECTED_OPEN_BRACE_AFTER_HEADER,
                ErrorClass.SCANNER_ERROR,
                [(self._current_symbol_start_line, self._current_line)],
                self._current_symbol_start_line,
                self._current_symbol_start_column,
                None,
                None,
                character=symbol.raw,
            )
            self._expecting_open_brace = False

        if symbol.type == SymbolType.OPEN_CURLY:
            if self._brace_depth >= 1:
                self._errors.raise_error(
                    ErrorType.NESTED_OPEN_BRACE,
                    ErrorClass.SCANNER_ERROR,
                    [(self._current_symbol_start_line, self._current_line)],
                    self._current_symbol_start_line,
                    self._current_symbol_start_column,
                    None,
                    None,
                )
            else:
                self._brace_depth += 1
            self._expecting_open_brace = False

        elif symbol.type == SymbolType.CLOSE_CURLY:
            if self._brace_depth == 0:
                self._errors.raise_error(
                    ErrorType.UNEXPECTED_CLOSE_BRACE,
                    ErrorClass.SCANNER_ERROR,
                    [(self._current_symbol_start_line, self._current_line)],
                    self._current_symbol_start_line,
                    self._current_symbol_start_column,
                    None,
                    None,
                )
            else:
                self._brace_depth -= 1

        if is_section_header:
            self._expecting_open_brace = True

    def _check_consecutive_tokens(self, symbol: Symbol) -> None:
        """Disallow consecutive commas, dots, or semicolons and update prev token."""
        if (
            symbol.type == SymbolType.COMMA
            and self._previous_symbol_type == SymbolType.COMMA
        ):
            self._errors.raise_error(
                ErrorType.CONSECUTIVE_COMMAS,
                ErrorClass.SCANNER_ERROR,
                [(self._current_symbol_start_line, self._current_line)],
                self._current_symbol_start_line,
                self._current_symbol_start_column,
                None,
                None,
            )

        if (
            symbol.type == SymbolType.DOT
            and self._previous_symbol_type == SymbolType.DOT
        ):
            self._errors.raise_error(
                ErrorType.CONSECUTIVE_PERIODS,
                ErrorClass.SCANNER_ERROR,
                [(self._current_symbol_start_line, self._current_line)],
                self._current_symbol_start_line,
                self._current_symbol_start_column,
                None,
                None,
            )

        if (
            symbol.type == SymbolType.SEMICOLON
            and self._previous_symbol_type == SymbolType.SEMICOLON
        ):
            self._errors.raise_error(
                ErrorType.CONSECUTIVE_SEMICOLONS,
                ErrorClass.SCANNER_ERROR,
                [(self._current_symbol_start_line, self._current_line)],
                self._current_symbol_start_line,
                self._current_symbol_start_column,
                None,
                None,
            )

        self._previous_symbol_type = symbol.type

    def get_symbol(self) -> Symbol:
        """Translate the next sequence of characters into a symbol."""
        self._skip_whitespace()
        self._current_symbol_start_line = self._line
        self._current_symbol_start_column = self._column_index + 1

        symbol = Symbol()
        symbol.line = self._current_symbol_start_line
        symbol.column = self._current_symbol_start_column

        if self._eof:
            self._validate_end_of_file(symbol)
            return symbol

        character: str = self._current_char()
        is_section_header: bool = False

        if is_ascii_alpha(character):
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

        if symbol.type != SymbolType.UNSET:
            self._validate_scope(symbol, is_section_header)
            self._check_consecutive_tokens(symbol)

        return symbol

    def get_symbol_with_source_line(self) -> tuple[Symbol, str]:
        """
        Return the symbol and the current source line in a tuple.

        Translate the next sequence of characters into a symbol, while also returning
        the current source line to allow raising errors in the parser.
        """
        symbol = self.get_symbol()
        return (symbol, self._current_line)
