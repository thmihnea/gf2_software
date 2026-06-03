"""Parse the definition file and build the logic network.

Used in the Logic Simulator project to analyse the syntactic and semantic
correctness of the symbols received from the scanner and then builds the
logic network.

Classes
-------
Parser - parses the definition file and builds the logic network.
"""

from errors import ErrorClass, Errors, ErrorType
from lang.names import Names
from lang.scanner import Scanner, Symbol, SymbolType
from simulation.devices import Devices
from simulation.monitors import Monitors
from simulation.network import Network


class AbortParsing(Exception):
    """Exception class used to abort parsing when scanner errors are raised."""

    def __init__(self, last_ch: Symbol):
        """Initialise the AbortParsing exception with the last scanned symbol."""
        self.ch = last_ch


class Parser:
    """Parse the definition file and build the logic network.

    The parser deals with error handling. It analyses the syntactic and
    semantic correctness of the symbols it receives from the scanner, and
    then builds the logic network. If there are errors in the definition file,
    the parser detects this and tries to recover from it, giving helpful
    error messages.

    Parameters
    ----------
    names: instance of the names.Names() class.
    devices: instance of the devices.Devices() class.
    network: instance of the network.Network() class.
    monitors: instance of the monitors.Monitors() class.
    scanner: instance of the scanner.Scanner() class.
    errors: instance of the errors.Errors() class.

    Public methods
    --------------
    parse_network(self): Parses the circuit definition file.
    """

    def __init__(
        self,
        names: Names,
        devices: Devices,
        network: Network,
        monitors: Monitors,
        scanner: Scanner,
        errors: Errors,
    ):
        """Initialise constants."""
        self._names: Names = names
        self._devices: Devices = devices
        self._network: Network = network
        self._monitors: Monitors = monitors
        self._scanner: Scanner = scanner
        self._errors: Errors = errors

        self._valid_port_ids = set(
            self._devices.gate_input_ids
            + self._devices.dtype_input_ids
            + self._devices.dtype_output_ids
        )

        # The last source code line (reset whenever we get a ";" or "}")
        self._curr_code_line: list[tuple[int, str]] = []
        self._curr_code_line_start: tuple[int, int] = (0, 0)  # (line, col)

    @staticmethod
    def _validate_symbol(
        ch: Symbol, expected_type: SymbolType, expected_id: int | None
    ) -> bool:
        """Check if symbols are the same as expected."""
        if ch.type != expected_type:
            return False

        if expected_id is not None and ch.id != expected_id:
            return False

        return True

    def _print_symbol(self, symbol_type: SymbolType, symbol_id: int | None) -> str:
        """
        Represent a symbol (expected or actual) in string form for error messages.

        This is only used for INVALID_SYMBOLS, hence we only consider punctuation
        symbols and keywords.
        """
        match symbol_type:
            case SymbolType.COMMA:
                return ","
            case SymbolType.SEMICOLON:
                return ";"
            case SymbolType.OPEN_CURLY:
                return "{"
            case SymbolType.CLOSE_CURLY:
                return "}"
            case SymbolType.DOT:
                return "."
            case SymbolType.EOF:
                return "EOF"
            case SymbolType.KEYWORD:
                assert symbol_id is not None
                symbol_str = self._names.get_name_string(symbol_id)
                assert symbol_str is not None
                return symbol_str
            case _:
                # This should be unreachable, since this method should never be used for
                #   names or numbers
                raise Exception(
                    "The _print_symbol() method does not accept numbers or names."
                )

    def _try_get_scanner_symbol(self) -> Symbol:
        ch, source_line = self._scanner.get_symbol_with_source_line()
        if not self._errors.scanner_ok():
            # If there are any errors in the scanner, immediately abort all parsing
            raise AbortParsing(ch)

        if len(self._curr_code_line) == 0:
            # Start of new code line
            self._curr_code_line_start = (ch.line, ch.column)
            self._curr_code_line.append((ch.line, source_line))

        elif ch.line > self._curr_code_line[-1][0]:
            self._curr_code_line.append((ch.line, source_line))

        return ch

    def _parse_device_initialiser_string(
        self, expected_symbol_data: list[tuple[SymbolType, int | None]]
    ) -> tuple[bool, tuple[list[int], Symbol] | Symbol]:
        """
        Parse and validate a device initialiser string.

        Parse and validate a device initialiser string, such as "with initial value 4;",
        and return the numbers within. This should only be used for punctuation, KEYWORD
        and NUMBERs. Do NOT use this with NAME.

        Each item in expected_symbol must be (expected_type, expected_id). expected_id
        should be None for numbers. Only use this method for keywords, punctuation and
        numbers.

        If there are no syntax errors, return True and a list of all numerical
        parameters specified in order of appearance, as well as the last symbol. If a
        syntax error occurs, that is raised directly, and return False with the first
        erroneous symbol.
        """
        nums = []

        assert len(expected_symbol_data) != 0

        for expected_type, expected_id in expected_symbol_data:
            ch = self._try_get_scanner_symbol()
            if not self._validate_symbol(ch, expected_type, expected_id):
                if expected_type == SymbolType.NUMBER:
                    self._errors.raise_error(
                        ErrorType.EXPECTED_NUMBER,
                        ErrorClass.PARSER_SYNTAX_ERROR,
                        [self._curr_code_line[-1]],
                        ch.line,
                        ch.column,
                        ch.line,
                        ch.column + len(ch.raw) - 1,
                        received_symbol=ch.raw,
                    )
                else:
                    # Errors with keywords and punctuation
                    self._errors.raise_error(
                        ErrorType.INVALID_SYMBOL,
                        ErrorClass.PARSER_SYNTAX_ERROR,
                        [self._curr_code_line[-1]],
                        ch.line,
                        ch.column,
                        ch.line,
                        ch.column + len(ch.raw) - 1,
                        expected_symbol=self._print_symbol(expected_type, expected_id),
                        received_symbol=ch.raw,
                    )

                # Return ch to handle edge cases involving premature termination of
                #   lines or sections
                return (False, ch)

            if ch.type == SymbolType.NUMBER:
                assert ch.value is not None
                nums.append(ch.value)

        assert isinstance(ch, Symbol)
        return (True, (nums, ch))

    def _drain_until_eol(self, last_symbol: Symbol):
        """
        Drain until the end of line ';' or the end of section '}'.

        Starting from the last symbol, drain symbols until end of line ';' or end of
        section '}'. Raise an additional syntax error if we detect '}', as it meant the
        user forgot an ';' at the end of their errorneous line.
        Return whether we encountered '}', end of section.
        """
        if last_symbol.type == SymbolType.SEMICOLON:
            self._curr_code_line.clear()
            return False
        if last_symbol.type == SymbolType.CLOSE_CURLY:
            self._errors.raise_error(
                ErrorType.PREMATURE_SECTION_ENDING,
                ErrorClass.PARSER_SYNTAX_ERROR,
                [self._curr_code_line[-1]],
                last_symbol.line,
                last_symbol.column,
                None,
                None,
            )
            self._curr_code_line.clear()
            return True

        ch = self._try_get_scanner_symbol()

        while ch.type != SymbolType.SEMICOLON and ch.type != SymbolType.CLOSE_CURLY:
            ch = self._try_get_scanner_symbol()

        if ch.type == SymbolType.CLOSE_CURLY:
            self._errors.raise_error(
                ErrorType.PREMATURE_SECTION_ENDING,
                ErrorClass.PARSER_SYNTAX_ERROR,
                [self._curr_code_line[-1]],
                ch.line,
                ch.column,
                None,
                None,
            )
            self._curr_code_line.clear()
            return True

        self._curr_code_line.clear()
        return False

    def _parse_devices_line(self) -> bool:
        """
        Parse one line of the DEVICES section.

        Return True if encountered CLOSE_CURLY (end of section reached).
        """
        ch = self._try_get_scanner_symbol()

        if ch.type == SymbolType.CLOSE_CURLY:
            # End of section reached. Return True
            return True

        if ch.type != SymbolType.NAME:
            if ch.type == SymbolType.KEYWORD:
                self._errors.raise_error(
                    ErrorType.EXPECTED_NAME_GOT_KEYWORD,
                    ErrorClass.PARSER_SYNTAX_ERROR,
                    [self._curr_code_line[-1]],
                    ch.line,
                    ch.column,
                    ch.line,
                    ch.column + len(ch.raw) - 1,
                    received_symbol=ch.raw,
                )
            else:
                self._errors.raise_error(
                    ErrorType.EXPECTED_NAME,
                    ErrorClass.PARSER_SYNTAX_ERROR,
                    [self._curr_code_line[-1]],
                    ch.line,
                    ch.column,
                    ch.line,
                    ch.column + len(ch.raw) - 1,
                    received_symbol=ch.raw,
                )
            return self._drain_until_eol(ch)

        assert ch.id is not None
        new_device_ids = [ch.id]

        ch = self._try_get_scanner_symbol()
        while ch.type == SymbolType.COMMA:
            ch = self._try_get_scanner_symbol()

            if ch.type != SymbolType.NAME:
                if ch.type == SymbolType.KEYWORD:
                    self._errors.raise_error(
                        ErrorType.EXPECTED_NAME_GOT_KEYWORD,
                        ErrorClass.PARSER_SYNTAX_ERROR,
                        [self._curr_code_line[-1]],
                        ch.line,
                        ch.column,
                        ch.line,
                        ch.column + len(ch.raw) - 1,
                        received_symbol=ch.raw,
                    )
                else:
                    self._errors.raise_error(
                        ErrorType.EXPECTED_NAME,
                        ErrorClass.PARSER_SYNTAX_ERROR,
                        [self._curr_code_line[-1]],
                        ch.line,
                        ch.column,
                        ch.line,
                        ch.column + len(ch.raw) - 1,
                        received_symbol=ch.raw,
                    )
                return self._drain_until_eol(ch)

            assert ch.id is not None
            new_device_ids.append(ch.id)

            ch = self._try_get_scanner_symbol()

        if ch.type != SymbolType.KEYWORD or (
            ch.id != self._scanner.IS_ID and ch.id != self._scanner.ARE_ID
        ):
            self._errors.raise_error(
                ErrorType.EXPECTED_IS_OR_ARE,
                ErrorClass.PARSER_SYNTAX_ERROR,
                [self._curr_code_line[-1]],
                ch.line,
                ch.column,
                ch.line,
                ch.column + len(ch.raw) - 1,
                received_symbol=ch.raw,
            )
            return self._drain_until_eol(ch)

        ch = self._try_get_scanner_symbol()

        if (
            ch.type != SymbolType.KEYWORD
            or ch.id not in self._devices.gate_types + self._devices.device_types
        ):
            self._errors.raise_error(
                ErrorType.EXPECTED_DEVICE_TYPE,
                ErrorClass.PARSER_SYNTAX_ERROR,
                [self._curr_code_line[-1]],
                ch.line,
                ch.column,
                ch.line,
                ch.column + len(ch.raw) - 1,
                received_symbol=ch.raw,
            )
            return self._drain_until_eol(ch)

        expected_symbol_data: list[tuple[SymbolType, int | None]] = []

        if ch.id in (self._scanner.XOR_ID, self._scanner.DTYPE_ID):
            # XOR/DTYPE: Expect ";"
            expected_symbol_data = [(SymbolType.SEMICOLON, None)]
        elif ch.id == self._scanner.CLOCK_ID:
            # CLOCK: Expect "with", "period", number, ";"
            expected_symbol_data = [
                (SymbolType.KEYWORD, self._scanner.WITH_ID),
                (SymbolType.KEYWORD, self._scanner.PERIOD_ID),
                (SymbolType.NUMBER, None),
                (SymbolType.SEMICOLON, None),
            ]
        elif ch.id == self._scanner.SWITCH_ID:
            # SWITCH: Expect "with", "initial", "value", number, ";"
            expected_symbol_data = [
                (SymbolType.KEYWORD, self._scanner.WITH_ID),
                (SymbolType.KEYWORD, self._scanner.INITIAL_ID),
                (SymbolType.KEYWORD, self._scanner.VALUE_ID),
                (SymbolType.NUMBER, None),
                (SymbolType.SEMICOLON, None),
            ]
        else:
            # AND/OR/NAND/NOR: Expect "with", number, "inputs", ";"
            expected_symbol_data = [
                (SymbolType.KEYWORD, self._scanner.WITH_ID),
                (SymbolType.NUMBER, None),
                (SymbolType.KEYWORD, self._scanner.INPUTS_ID),
                (SymbolType.SEMICOLON, None),
            ]

        (parse_ok, parse_result) = self._parse_device_initialiser_string(
            expected_symbol_data
        )

        if not parse_ok:
            assert isinstance(parse_result, Symbol)
            return self._drain_until_eol(parse_result)

        assert isinstance(parse_result, tuple)
        assert isinstance(parse_result[0], list)
        assert isinstance(parse_result[1], Symbol)

        # Do not attempt to try to create devices if parser syntax fails
        if not self._errors.parser_syntax_ok():
            self._curr_code_line.clear()
            return False

        parameter: int | None = (
            None
            if ch.id in (self._scanner.XOR_ID, self._scanner.DTYPE_ID)
            else parse_result[0][0]
        )
        eol_ch = parse_result[1]

        # Note: self._scanner.XXX_ID and self._devices.XXX always give the exact
        #   same IDs, hence can be used interchangeably

        for device_id in new_device_ids:
            err_type, msgs = self._devices.make_device(device_id, ch.id, parameter)
            if err_type is not None:
                self._errors.raise_error(
                    err_type,
                    ErrorClass.PARSER_SEMANTIC_ERROR,
                    self._curr_code_line.copy(),
                    self._curr_code_line_start[0],
                    self._curr_code_line_start[1],
                    eol_ch.line,
                    eol_ch.column,
                    **msgs,
                )
                # On semantic error, continue processing other devices

        # Under normal circumstances, the last line will end with ";",
        #   and the following symbol is "}", which returns True in the next
        #   iteration.
        self._curr_code_line.clear()
        return False

    def _parse_connections_line(self) -> bool:
        """
        Parse one line of the CONNECTIONS section.

        Return True if encountered CLOSE_CURLY (end of section reached).
        """
        ch = self._try_get_scanner_symbol()
        # Expect name(.name), "to", name(.name)

        if ch.type == SymbolType.CLOSE_CURLY:
            # End of section reached. Return True
            return True

        if ch.type != SymbolType.NAME:
            if ch.type == SymbolType.KEYWORD:
                self._errors.raise_error(
                    ErrorType.EXPECTED_NAME_GOT_KEYWORD,
                    ErrorClass.PARSER_SYNTAX_ERROR,
                    [self._curr_code_line[-1]],
                    ch.line,
                    ch.column,
                    ch.line,
                    ch.column + len(ch.raw) - 1,
                    received_symbol=ch.raw,
                )
            else:
                self._errors.raise_error(
                    ErrorType.EXPECTED_NAME,
                    ErrorClass.PARSER_SYNTAX_ERROR,
                    [self._curr_code_line[-1]],
                    ch.line,
                    ch.column,
                    ch.line,
                    ch.column + len(ch.raw) - 1,
                    received_symbol=ch.raw,
                )
            return self._drain_until_eol(ch)

        assert ch.id is not None
        first_device_id: int = ch.id
        first_port_id: int | None = None

        ch = self._try_get_scanner_symbol()

        if ch.type == SymbolType.DOT:
            # If it's dot, get next symbol (port name)
            ch = self._try_get_scanner_symbol()

            if ch.type != SymbolType.NAME:
                if ch.type == SymbolType.KEYWORD:
                    self._errors.raise_error(
                        ErrorType.EXPECTED_NAME_GOT_KEYWORD,
                        ErrorClass.PARSER_SYNTAX_ERROR,
                        [self._curr_code_line[-1]],
                        ch.line,
                        ch.column,
                        ch.line,
                        ch.column + len(ch.raw) - 1,
                        received_symbol=ch.raw,
                    )
                else:
                    self._errors.raise_error(
                        ErrorType.EXPECTED_NAME,
                        ErrorClass.PARSER_SYNTAX_ERROR,
                        [self._curr_code_line[-1]],
                        ch.line,
                        ch.column,
                        ch.line,
                        ch.column + len(ch.raw) - 1,
                        received_symbol=ch.raw,
                    )
                return self._drain_until_eol(ch)

            assert ch.id is not None
            first_port_id = ch.id

            if first_port_id not in self._valid_port_ids:
                self._errors.raise_error(
                    ErrorType.INVALID_PORT,
                    ErrorClass.PARSER_SYNTAX_ERROR,
                    [self._curr_code_line[-1]],
                    ch.line,
                    ch.column,
                    ch.line,
                    ch.column + len(ch.raw) - 1,
                    received_symbol=ch.raw,
                )
                return self._drain_until_eol(ch)

            # Get another symbol (expecting "to")
            ch = self._try_get_scanner_symbol()

        if not self._validate_symbol(ch, SymbolType.KEYWORD, self._scanner.TO_ID):
            self._errors.raise_error(
                ErrorType.INVALID_SYMBOL,
                ErrorClass.PARSER_SYNTAX_ERROR,
                [self._curr_code_line[-1]],
                ch.line,
                ch.column,
                ch.line,
                ch.column + len(ch.raw) - 1,
                expected_symbol="to",
                received_symbol=ch.raw,
            )
            return self._drain_until_eol(ch)

        ch = self._try_get_scanner_symbol()

        if ch.type != SymbolType.NAME:
            if ch.type == SymbolType.KEYWORD:
                self._errors.raise_error(
                    ErrorType.EXPECTED_NAME_GOT_KEYWORD,
                    ErrorClass.PARSER_SYNTAX_ERROR,
                    [self._curr_code_line[-1]],
                    ch.line,
                    ch.column,
                    ch.line,
                    ch.column + len(ch.raw) - 1,
                    received_symbol=ch.raw,
                )
            else:
                self._errors.raise_error(
                    ErrorType.EXPECTED_NAME,
                    ErrorClass.PARSER_SYNTAX_ERROR,
                    [self._curr_code_line[-1]],
                    ch.line,
                    ch.column,
                    ch.line,
                    ch.column + len(ch.raw) - 1,
                    received_symbol=ch.raw,
                )
            return self._drain_until_eol(ch)

        assert ch.id is not None
        second_device_id: int = ch.id
        second_port_id: int | None = None

        ch = self._try_get_scanner_symbol()

        if ch.type == SymbolType.DOT:
            # If it's dot, get next symbol (port name)
            ch = self._try_get_scanner_symbol()

            if ch.type != SymbolType.NAME:
                if ch.type == SymbolType.KEYWORD:
                    self._errors.raise_error(
                        ErrorType.EXPECTED_NAME_GOT_KEYWORD,
                        ErrorClass.PARSER_SYNTAX_ERROR,
                        [self._curr_code_line[-1]],
                        ch.line,
                        ch.column,
                        ch.line,
                        ch.column + len(ch.raw) - 1,
                        received_symbol=ch.raw,
                    )
                else:
                    self._errors.raise_error(
                        ErrorType.EXPECTED_NAME,
                        ErrorClass.PARSER_SYNTAX_ERROR,
                        [self._curr_code_line[-1]],
                        ch.line,
                        ch.column,
                        ch.line,
                        ch.column + len(ch.raw) - 1,
                        received_symbol=ch.raw,
                    )
                return self._drain_until_eol(ch)

            assert ch.id is not None
            second_port_id = ch.id

            if second_port_id not in self._valid_port_ids:
                self._errors.raise_error(
                    ErrorType.INVALID_PORT,
                    ErrorClass.PARSER_SYNTAX_ERROR,
                    [self._curr_code_line[-1]],
                    ch.line,
                    ch.column,
                    ch.line,
                    ch.column + len(ch.raw) - 1,
                    received_symbol=ch.raw,
                )
                return self._drain_until_eol(ch)

            # Get another symbol (expecting ";")
            ch = self._try_get_scanner_symbol()

        if not self._validate_symbol(ch, SymbolType.SEMICOLON, None):
            self._errors.raise_error(
                ErrorType.INVALID_SYMBOL,
                ErrorClass.PARSER_SYNTAX_ERROR,
                [self._curr_code_line[-1]],
                ch.line,
                ch.column,
                ch.line,
                ch.column + len(ch.raw) - 1,
                expected_symbol=";",
                received_symbol=ch.raw,
            )
            return self._drain_until_eol(ch)

        # Do not attempt to try to create connections if parser syntax fails
        if not self._errors.parser_syntax_ok():
            self._curr_code_line.clear()
            return False

        result = self._network.make_connection(
            first_device_id, first_port_id, second_device_id, second_port_id
        )

        if result is not None:
            self._errors.raise_error(
                result,
                ErrorClass.PARSER_SEMANTIC_ERROR,
                self._curr_code_line.copy(),
                self._curr_code_line_start[0],
                self._curr_code_line_start[1],
                ch.line,
                ch.column,
            )

        # Under normal circumstances, the last line will end with ";",
        #   and the following symbol is "}", which returns True in the next
        #   iteration.
        self._curr_code_line.clear()
        return False

    def _parse_monitors_line(self) -> bool:
        """
        Parse one line of the MONITORS section.

        Return True if encountered CLOSE_CURLY (end of section reached).
        """
        ch = self._try_get_scanner_symbol()
        # Expect name(.name)

        if ch.type == SymbolType.CLOSE_CURLY:
            # End of section reached. Return True
            return True

        if ch.type != SymbolType.NAME:
            if ch.type == SymbolType.KEYWORD:
                self._errors.raise_error(
                    ErrorType.EXPECTED_NAME_GOT_KEYWORD,
                    ErrorClass.PARSER_SYNTAX_ERROR,
                    [self._curr_code_line[-1]],
                    ch.line,
                    ch.column,
                    ch.line,
                    ch.column + len(ch.raw) - 1,
                    received_symbol=ch.raw,
                )
            else:
                self._errors.raise_error(
                    ErrorType.EXPECTED_NAME,
                    ErrorClass.PARSER_SYNTAX_ERROR,
                    [self._curr_code_line[-1]],
                    ch.line,
                    ch.column,
                    ch.line,
                    ch.column + len(ch.raw) - 1,
                    received_symbol=ch.raw,
                )
            return self._drain_until_eol(ch)

        assert ch.id is not None
        device_id: int = ch.id
        output_id: int | None = None

        ch = self._try_get_scanner_symbol()

        if ch.type == SymbolType.DOT:
            # If it's dot, get next symbol (port name)
            ch = self._try_get_scanner_symbol()

            if ch.type != SymbolType.NAME:
                if ch.type == SymbolType.KEYWORD:
                    self._errors.raise_error(
                        ErrorType.EXPECTED_NAME_GOT_KEYWORD,
                        ErrorClass.PARSER_SYNTAX_ERROR,
                        [self._curr_code_line[-1]],
                        ch.line,
                        ch.column,
                        ch.line,
                        ch.column + len(ch.raw) - 1,
                        received_symbol=ch.raw,
                    )
                else:
                    self._errors.raise_error(
                        ErrorType.EXPECTED_NAME,
                        ErrorClass.PARSER_SYNTAX_ERROR,
                        [self._curr_code_line[-1]],
                        ch.line,
                        ch.column,
                        ch.line,
                        ch.column + len(ch.raw) - 1,
                        received_symbol=ch.raw,
                    )
                return self._drain_until_eol(ch)

            assert ch.id is not None
            output_id = ch.id

            if output_id not in self._valid_port_ids:
                self._errors.raise_error(
                    ErrorType.INVALID_PORT,
                    ErrorClass.PARSER_SYNTAX_ERROR,
                    [self._curr_code_line[-1]],
                    ch.line,
                    ch.column,
                    ch.line,
                    ch.column + len(ch.raw) - 1,
                    received_symbol=ch.raw,
                )
                return self._drain_until_eol(ch)

            # Get another symbol (expecting ";")
            ch = self._try_get_scanner_symbol()

        if not self._validate_symbol(ch, SymbolType.SEMICOLON, None):
            self._errors.raise_error(
                ErrorType.INVALID_SYMBOL,
                ErrorClass.PARSER_SYNTAX_ERROR,
                [self._curr_code_line[-1]],
                ch.line,
                ch.column,
                ch.line,
                ch.column + len(ch.raw) - 1,
                expected_symbol=";",
                received_symbol=ch.raw,
            )
            return self._drain_until_eol(ch)

        # Do not attempt to try to create monitors if parser syntax fails
        if not self._errors.parser_syntax_ok():
            self._curr_code_line.clear()
            return False

        result = self._monitors.make_monitor(device_id, output_id)

        if result is not None:
            self._errors.raise_error(
                result,
                ErrorClass.PARSER_SEMANTIC_ERROR,
                self._curr_code_line.copy(),
                self._curr_code_line_start[0],
                self._curr_code_line_start[1],
                ch.line,
                ch.column,
            )

        # Under normal circumstances, the last line will end with ";",
        #   and the following symbol is "}", which returns True in the next
        #   iteration.
        self._curr_code_line.clear()
        return False

    def parse_network(self) -> tuple[bool, int]:
        """
        Parse the circuit definition file.

        Parse the circuit definition file. Returns a bool indicating if parsing is
        successful, and return a total line number only for line-number-alignment
        purposes.
        """
        # Scanner guarantees DEVICES { ... } CONNECTIONS { ... } MONITORS { ... }

        try:
            # Parses three sections one by one
            for section_id, line_parser in zip(
                [
                    self._scanner.DEVICES_ID,
                    self._scanner.CONNECTIONS_ID,
                    self._scanner.MONITORS_ID,
                ],
                [
                    self._parse_devices_line,
                    self._parse_connections_line,
                    self._parse_monitors_line,
                ],
                strict=True,
            ):
                # If any of these symbols are in the wrong order, they should have
                #   already raised errors in the scanner, hence we use assert here.
                ch = self._try_get_scanner_symbol()

                assert self._validate_symbol(ch, SymbolType.KEYWORD, section_id)

                ch = self._try_get_scanner_symbol()

                assert self._validate_symbol(ch, SymbolType.OPEN_CURLY, None)

                # Clear current line before starting parsing section
                self._curr_code_line.clear()

                reached_end_of_section = line_parser()

                while not reached_end_of_section:
                    reached_end_of_section = line_parser()

                # If it's the CONNECTIONS section, and no syntax errors so far,
                #   we need to check that all inputs are connected.
                if (
                    self._errors.parser_syntax_ok()
                    and section_id == self._scanner.CONNECTIONS_ID
                ):
                    unconnected = self._network.find_unconnected_inputs()
                    if unconnected:
                        unconnected_str = ", ".join(
                            f"{self._names.get_name_string(device_id)}"
                            f".{self._names.get_name_string(input_id)}"
                            for device_id, input_id in unconnected
                        )
                        self._errors.raise_error(
                            ErrorType.NETWORK_INPUT_NOT_CONNECTED,
                            ErrorClass.PARSER_SEMANTIC_ERROR,
                            [],
                            None,
                            None,
                            None,
                            None,
                            unconnected_inputs=unconnected_str,
                        )

            # The above parses the last '}', so this should be EOF
            ch = self._try_get_scanner_symbol()

            assert self._validate_symbol(ch, SymbolType.EOF, None)

            return (self._errors.is_ok(), ch.line)

        except AbortParsing as e:
            # Scanner error has occurred, just consume through the remaining symbols
            #   without raising anything
            ch = e.ch
            while ch.type != SymbolType.EOF:
                ch = self._scanner.get_symbol()

            return (False, ch.line)
