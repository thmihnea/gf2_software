"""Parse the definition file and build the logic network.

Used in the Logic Simulator project to analyse the syntactic and semantic
correctness of the symbols received from the scanner and then builds the
logic network.

Classes
-------
Parser - parses the definition file and builds the logic network.
"""

from devices import Devices
from errors import ErrorType, Errors
from monitors import Monitors
from names import Names
from network import Network
from scanner import Scanner, Symbol, SymbolType


class AbortParsing(Exception):
    pass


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

        # removed: no longer needed
        # self._initialised_device_ids: set[int] = set()

    @staticmethod
    def _validate_symbol(
        ch: Symbol, expected_type: SymbolType | None, expected_id: int | None
    ) -> bool:
        """Check if symbols are the same as expected."""
        if expected_type is not None and ch.type != expected_type:
            return False

        if expected_id is not None and ch.type != expected_id:
            return False

        return True

    def _try_get_scanner_symbol(self) -> Symbol:
        ch = self._scanner.get_symbol()
        if not self._errors.scanner_ok():
            # If there are any errors in the scanner, immediately abort all parsing
            raise AbortParsing()

        return ch

    def _parse_device_initialiser_string(
        self, expected_symbol_data: list[tuple[SymbolType | None, int | None]]
    ) -> tuple[bool, list[int] | Symbol]:
        """
        Parse and validate a device initialiser string.

        Parse and validate a device initialiser string, such as "with initial value 4;",
        and return the numbers within.

        Each item in expected_symbol must be (expected_type, expected_id). expected_id
        should be None for numbers. Only use this method for keywords, punctuation and
        numbers.

        If there are no syntax errors, return True and a list of all numerical
        parameters specified in order of appearance. If a syntax error occurs, that is
        raised directly, and return False with the first erroneous symbol.
        """
        nums = []

        for expected_type, expected_id in expected_symbol_data:
            ch = self._try_get_scanner_symbol()
            if not self._validate_symbol(ch, expected_type, expected_id):
                # To-Do: raise syntax error here: expected ..., actual ...

                # return ch to handle edge cases involving premature termination of
                #   lines or sections
                return (False, ch)

            if ch.type == SymbolType.NUMBER:
                assert ch.value is not None
                nums.append(ch.value)

        return (True, nums)

    def _drain_until_eol(self, last_symbol: Symbol):
        """
        Drain until the end of line ';' or the end of section '}'.

        Starting from the last symbol, drain symbols until end of line ';' or end of
        section '}'. Raise an additional syntax error if we detect '}', as it meant the
        user forgot an ';' at the end of their errorneous line.
        Return whether we encountered '}', end of section.
        """
        if last_symbol.type == SymbolType.SEMICOLON:
            return False
        if last_symbol.type == SymbolType.CLOSE_CURLY:
            # To-Do: Raise error: Premature ending of section
            return True

        ch = self._try_get_scanner_symbol()

        while ch.type != SymbolType.SEMICOLON and ch.type != SymbolType.CLOSE_CURLY:
            ch = self._try_get_scanner_symbol()

        if ch.type == SymbolType.CLOSE_CURLY:
            # To-Do: Raise error: Premature ending of section
            return True

        return False

    def _parse_devices_line(self) -> bool:
        """
        Parse one line of the DEVICES section.

        Return True if encountered CLOSE_CURLY (end of section reached).
        """
        ch = self._try_get_scanner_symbol()

        if ch.type == SymbolType.CLOSE_CURLY:
            # end of section reached. Return True
            return True

        if ch.type != SymbolType.NAME:
            # TO-DO: raise syntax error: expected name
            return self._drain_until_eol(ch)

        # removed: handled in devices
        # if ch.id in self._initialised_device_ids:
        #    # TO-DO: Semantic error: duplicate device initialisation
        #    pass # return ...

        assert ch.id is not None
        new_device_ids = [ch.id]

        ch = self._try_get_scanner_symbol()
        while ch.type == SymbolType.COMMA:
            ch = self._try_get_scanner_symbol()

            if ch.type != SymbolType.NAME:
                # TO-DO: raise syntax error: expected name
                return self._drain_until_eol(ch)

            assert ch.id is not None
            new_device_ids.append(ch.id)

            ch = self._try_get_scanner_symbol()

        if ch.type != SymbolType.KEYWORD or (
            ch.id != self._scanner.IS_ID and ch.id != self._scanner.ARE_ID
        ):
            # TO-DO: raise syntax error: expected is/are
            return self._drain_until_eol(ch)

        ch = self._try_get_scanner_symbol()

        match (ch.type, ch.id):
            case (SymbolType.KEYWORD, self._scanner.XOR_ID | self._scanner.DTYPE_ID):
                # expect: ";"
                (parse_ok, parse_result) = self._parse_device_initialiser_string(
                    [(SymbolType.SEMICOLON, None)]
                )

                if not parse_ok:
                    assert isinstance(parse_result, Symbol)
                    return self._drain_until_eol(parse_result)

                device_kind_map = {
                    self._scanner.XOR_ID: self._devices.XOR,
                    self._scanner.DTYPE_ID: self._devices.D_TYPE,
                }
                # TO-DO: Check this: These two should give the same IDs, so we shouldn't actually need mapping

                for device_id in new_device_ids:
                    if (
                        self._devices.make_device(
                            device_id, device_kind_map[ch.id], None
                        )
                        != ErrorType.DEVICES_OK
                    ):
                        # TO-DO: raise semantic error
                        pass  # return ..

            case (
                SymbolType.KEYWORD,
                self._scanner.AND_ID
                | self._scanner.OR_ID
                | self._scanner.NAND_ID
                | self._scanner.NOR_ID,
            ):
                # expect: "with", number, "inputs", ";"
                (parse_ok, parse_result) = self._parse_device_initialiser_string(
                    [
                        (SymbolType.KEYWORD, self._scanner.WITH_ID),
                        (SymbolType.NUMBER, None),
                        (SymbolType.KEYWORD, self._scanner.INPUTS_ID),
                        (SymbolType.SEMICOLON, None),
                    ]
                )

                if not parse_ok:
                    assert isinstance(parse_result, Symbol)
                    return self._drain_until_eol(parse_result)

                assert isinstance(parse_result, list)
                [num_inputs] = parse_result

                device_kind_map = {
                    self._scanner.AND_ID: self._devices.AND,
                    self._scanner.OR_ID: self._devices.OR,
                    self._scanner.NAND_ID: self._devices.NAND,
                    self._scanner.NOR_ID: self._devices.NOR,
                }
                # TO-DO: Check this: These two should give the same IDs, so we shouldn't actually need mapping

                for device_id in new_device_ids:
                    if (
                        self._devices.make_device(
                            device_id, device_kind_map[ch.id], num_inputs
                        )
                        != ErrorType.DEVICES_OK
                    ):
                        # TO-DO: raise semantic error
                        pass  # return ...

            case (SymbolType.KEYWORD, self._scanner.CLOCK_ID):
                # expect: "with", "period", number, ";"
                (parse_ok, parse_result) = self._parse_device_initialiser_string(
                    [
                        (SymbolType.KEYWORD, self._scanner.WITH_ID),
                        (SymbolType.KEYWORD, self._scanner.PERIOD_ID),
                        (SymbolType.NUMBER, None),
                        (SymbolType.SEMICOLON, None),
                    ]
                )

                if not parse_ok:
                    assert isinstance(parse_result, Symbol)
                    return self._drain_until_eol(parse_result)

                assert isinstance(parse_result, list)
                [num_period] = parse_result

                for device_id in new_device_ids:
                    if (
                        self._devices.make_device(
                            device_id, self._devices.CLOCK, num_period
                        )
                        != ErrorType.DEVICES_OK
                    ):
                        # TO-DO: raise semantic error
                        pass  # return ...

            case (SymbolType.KEYWORD, self._scanner.SWITCH_ID):
                # expect: "with", "initial", "value", number, ";"
                (parse_ok, parse_result) = self._parse_device_initialiser_string(
                    [
                        (SymbolType.KEYWORD, self._scanner.WITH_ID),
                        (SymbolType.KEYWORD, self._scanner.INITIAL_ID),
                        (SymbolType.KEYWORD, self._scanner.VALUE_ID),
                        (SymbolType.NUMBER, None),
                        (SymbolType.SEMICOLON, None),
                    ]
                )

                if not parse_ok:
                    assert isinstance(parse_result, Symbol)
                    return self._drain_until_eol(parse_result)

                assert isinstance(parse_result, list)
                [initial_value] = parse_result

                for device_id in new_device_ids:
                    if (
                        self._devices.make_device(
                            device_id, self._devices.SWITCH, initial_value
                        )
                        != ErrorType.DEVICES_OK
                    ):
                        # TO-DO: raise semantic error
                        pass  # return ...

            case _:
                # TO-DO: raise syntax error: Expected device type
                return self._drain_until_eol(ch)

        # Under normal circumstances, the last line will end with ";",
        # and the following symbol is "}", which returns True in the next
        # iteration.
        return False

    def _parse_connections_line(self) -> bool:
        """
        Parse one line of the CONNECTIONS section.

        Return True if encountered CLOSE_CURLY (end of section reached).
        """
        ch = self._try_get_scanner_symbol()
        # expect: name(.name), "to", name(.name)

        if ch.type == SymbolType.CLOSE_CURLY:
            # end of section reached. Return True
            return True

        if ch.type != SymbolType.NAME:
            # TO-DO: raise syntax error: expected name
            return self._drain_until_eol(ch)

        assert ch.id is not None
        first_device_id: int = ch.id
        first_port_id: int | None = None

        ch = self._try_get_scanner_symbol()

        if ch.type == SymbolType.DOT:
            # If it's dot, get next symbol (port name)
            ch = self._try_get_scanner_symbol()

            if ch.type != SymbolType.NAME:
                # TO-DO: raise syntax error: expected name
                return self._drain_until_eol(ch)

            first_port_id = ch.id

            # get another symbol (expecting "to")
            ch = self._try_get_scanner_symbol()

        if not self._validate_symbol(ch, SymbolType.KEYWORD, self._scanner.TO_ID):
            # TO-DO: raise syntax error: expected "to"
            return self._drain_until_eol(ch)

        ch = self._try_get_scanner_symbol()

        if ch.type != SymbolType.NAME:
            # TO-DO: raise syntax error: expected name
            return self._drain_until_eol(ch)

        assert ch.id is not None
        second_device_id: int = ch.id
        second_port_id: int | None = None

        ch = self._try_get_scanner_symbol()

        if ch.type == SymbolType.DOT:
            # If it's dot, get next symbol (port name)
            ch = self._try_get_scanner_symbol()

            if ch.type != SymbolType.NAME:
                # TO-DO: raise syntax error: expected name
                return self._drain_until_eol(ch)

            second_port_id = ch.id

            # get another symbol (expecting ";")
            ch = self._try_get_scanner_symbol()

        if not self._validate_symbol(ch, SymbolType.SEMICOLON, None):
            # TO-DO: raise syntax error: expected ";"
            return self._drain_until_eol(ch)

        if (
            self._network.make_connection(
                first_device_id, first_port_id, second_device_id, second_port_id
            )
            != ErrorType.NETWORK_OK
        ):
            # TO-DO: raise semantic error
            pass  # return ...

        return False

    def _parse_monitors_line(self) -> bool:
        """
        Parse one line of the MONITORS section.

        Return True if encountered CLOSE_CURLY (end of section reached).
        """
        ch = self._try_get_scanner_symbol()
        # expect: name(.name)

        if ch.type == SymbolType.CLOSE_CURLY:
            # end of section reached. Return True
            return True

        if ch.type != SymbolType.NAME:
            # TO-DO: raise syntax error: expected name
            return self._drain_until_eol(ch)

        assert ch.id is not None
        device_id: int = ch.id
        output_id: int | None = None

        ch = self._try_get_scanner_symbol()

        if ch.type == SymbolType.DOT:
            # If it's dot, get next symbol (port name)
            ch = self._try_get_scanner_symbol()

            if ch.type != SymbolType.NAME:
                # TO-DO: raise syntax error: expected name
                return self._drain_until_eol(ch)

            output_id = ch.id

            # get another symbol (expecting "to")
            ch = self._try_get_scanner_symbol()

        if not self._validate_symbol(ch, SymbolType.SEMICOLON, None):
            # TO-DO: raise syntax error: expected ";"
            return self._drain_until_eol(ch)

        if self._monitors.make_monitor(device_id, output_id) != ErrorType.MONITORS_OK:
            # TO-DO: raise semantic error
            pass  # return ...

        return False

    def parse_network(self) -> bool:
        """Parse the circuit definition file."""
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
            ):
                # Section ordering errors are fatal, hence issues here immediately lead to termination
                ch = self._try_get_scanner_symbol()

                if not self._validate_symbol(ch, SymbolType.KEYWORD, section_id):
                    raise AbortParsing()

                ch = self._try_get_scanner_symbol()
                if not self._validate_symbol(ch, SymbolType.OPEN_CURLY, None):
                    raise AbortParsing()

                reached_end_of_section = line_parser()

                while not reached_end_of_section:
                    reached_end_of_section = line_parser()

            # The above parses the last '}', so this should be EOF
            ch = self._try_get_scanner_symbol()
            if not self._validate_symbol(ch, SymbolType.EOF, None):
                raise AbortParsing()

            return self._errors.is_ok()

        except AbortParsing:
            # Scanner error has occurred, just consume through the remaining symbols
            #   without raising anything
            ch = self._scanner.get_symbol()
            while ch.type != SymbolType.EOF:
                ch = self._scanner.get_symbol()

            return False
