"""
Testing harness for the Scanner module (currently, should add Parser also).

Allows easy building and verifying of tests. May check
that the reported symbols match the expected ones, and also that
the errors match.
"""

import tempfile
from dataclasses import dataclass
from enum import Enum

from errors import Error, Errors, ErrorType, HelpType
from lang.names import Names
from lang.parse import Parser
from lang.scanner import Scanner, Symbol, SymbolType
from simulation.devices import Devices
from simulation.monitors import Monitors
from simulation.network import Network


@dataclass
class ExpectedSymbol:
    """Container class for an expected symbol."""

    type: SymbolType
    raw: str
    line: int
    column: int
    value: int | None = None
    id: int | None = None


class DeviceKind(Enum):
    """
    All possible device kinds.

    WARNING: This must start at 0 and be in increasing numerical order.
    """

    CLOCK = 0
    SWITCH = 1
    DTYPE = 2
    XOR = 3
    AND = 4
    OR = 5
    NAND = 6
    NOR = 7
    RC = 8
    SIGGEN = 9
    RAND = 10


class InputPort(Enum):
    """
    All possible input ports.

    WARNING: This must start at 0 and be in increasing numerical order.
    """

    I1 = 0
    I2 = 1
    I3 = 2
    I4 = 3
    I5 = 4
    I6 = 5
    I7 = 6
    I8 = 7
    I9 = 8
    I10 = 9
    I11 = 10
    I12 = 11
    I13 = 12
    I14 = 13
    I15 = 14
    I16 = 15
    CLK = 16
    SET = 17
    CLEAR = 18
    DATA = 19


class OutputPort(Enum):
    """
    All possible output ports.

    WARNING: This must start at 0 and be in increasing numerical order.
    """

    NONE = 0
    Q = 1
    QBAR = 2


@dataclass
class ExpectedDevice:
    """Container class for an expected device created."""

    device_name: str
    device_kind: DeviceKind


@dataclass
class ExpectedConnection:
    """Container class for an expected connection created."""

    output_device_name: str
    output_port: OutputPort
    input_device_name: str
    input_port: InputPort


@dataclass
class ExpectedMonitor:
    """Container class for an expected monitor created."""

    device_name: str
    port: OutputPort


@dataclass
class ExpectedError:
    """Container class for an expected error.

    help_type is only asserted when explicitly supplied (i.e. not None), so
    tests that do not care about the contextual help note can omit it.
    """

    error_type: ErrorType
    start_linecol: tuple[int, int] | None
    end_linecol: tuple[int, int] | None
    help_type: HelpType | None = None


class ScanResult:
    """
    Scanner result for tests.

    This is the class that handles the expected results and the assertion for a scanner
    test. It checks that the expected symbols match and that the expected errors were
    raised.
    """

    def __init__(self, symbols: list[Symbol], errors: list[Error]) -> None:
        """Construct an instance of ScanResult."""
        self.symbols = symbols
        self.errors = errors

    def assert_symbols(self, expected_symbols: list[ExpectedSymbol]) -> None:
        """Assert that the expected symbols match."""
        assert len(self.symbols) == len(expected_symbols), (
            f"The symbol count does not match!\n"
            f"Got {len(self.symbols)} symbols, expected {len(expected_symbols)}.\n"
            f"Symbols: {self.symbols}"
        )

        for index, (actual, expected) in enumerate(
            zip(self.symbols, expected_symbols, strict=True)
        ):

            def fail(
                field: str,
                got: object,
                want: object,
                _i: int = index,
                _actual: Symbol = actual,
            ) -> None:
                """Raise an AssertionError for a mismatched symbol field."""
                raise AssertionError(
                    f"Symbol[{_i}] {field} does not match!\n"
                    f"Got {got!r}, expected {want!r}.\n"
                    f"Received symbol: {_actual!r}"
                )

            if actual.type != expected.type:
                fail("type", actual.type, expected.type)

            if actual.raw != expected.raw:
                fail("raw", actual.raw, expected.raw)

            if actual.line != expected.line:
                fail("line", actual.line, expected.line)

            if actual.column != expected.column:
                fail("column", actual.column, expected.column)

            if actual.value != expected.value:
                fail("value", actual.value, expected.value)

            if actual.id != expected.id:
                fail("id", actual.id, expected.id)

    def assert_errors(self, expected_errors: list[ExpectedError]) -> None:
        """Assert that the raised errors match."""
        assert len(self.errors) == len(expected_errors), (
            f"Error count mismatch: "
            f"got {len(self.errors)}, expected {len(expected_errors)}\n"
            f"Got: {
                [(e.error_type, e.start_linecol, e.end_linecol) for e in self.errors]
            }"
        )

        for index, (actual, expected) in enumerate(
            zip(self.errors, expected_errors, strict=True)
        ):

            def fail(field: str, got: object, want: object, _i: int = index) -> None:
                """Raise an AssertionError for a mismatched error field."""
                raise AssertionError(
                    f"Error[{_i}] {field} does not match!\n"
                    f"Got {got!r}, expected {want!r}."
                )

            if actual.error_type != expected.error_type:
                fail("error_type", actual.error_type, expected.error_type)

            if actual.start_linecol != expected.start_linecol:
                fail("start", actual.start_linecol, expected.start_linecol)

            if actual.end_linecol != expected.end_linecol:
                fail("end", actual.end_linecol, expected.end_linecol)


type DevicesData = list[tuple[str, DeviceKind]]
type ConnectionsData = list[tuple[str, OutputPort, str, InputPort]]
type MonitorsData = list[tuple[str, OutputPort]]


class ParseResult:
    """
    Parser result for tests.

    This is the class that handles the expected results and the assertion for a parser
    test. It checks that the expected symbols match and that the expected errors were
    raised.
    """

    def __init__(
        self,
        devices_data: DevicesData,
        connections_data: ConnectionsData,
        monitors_data: MonitorsData,
        errors: list[Error],
    ) -> None:
        """Construct an instance of ParseResult."""
        self.devices_data = devices_data
        self.connections_data = connections_data
        self.monitors_data = monitors_data
        self.errors = errors

    def assert_devices(self, expected_devices: list[ExpectedDevice]) -> None:
        """
        Assert that the expected devices match.

        Expected devices can be supplied in any order.
        """
        assert len(self.devices_data) == len(expected_devices), (
            f"The device count does not match!\n"
            f"Got {len(self.devices_data)} devices, expected {len(expected_devices)}.\n"
            f"Devices: {self.devices_data}"
        )

        expected_devices.sort(key=lambda x: (x.device_name, x.device_kind.value))

        for index, (actual, expected) in enumerate(
            zip(self.devices_data, expected_devices, strict=True)
        ):

            def fail(
                field: str,
                got: object,
                want: object,
                _i: int = index,
            ) -> None:
                """Raise an AssertionError for a mismatched device field."""
                raise AssertionError(
                    f"Device[{_i}] {field} does not match!\n"
                    f"Got {got!r}, expected {want!r}."
                )

            if actual[0] != expected.device_name:
                fail("name", actual[0], expected.device_name)

            if actual[1] != expected.device_kind:
                fail("kind", actual[1], expected.device_kind)

    def assert_connections(
        self, expected_connections: list[ExpectedConnection]
    ) -> None:
        """
        Assert that the expected connections match.

        Expected monitors can be supplied in any order.
        """
        assert len(self.connections_data) == len(expected_connections), (
            f"The connection count does not match!\n"
            f"Got {len(self.connections_data)} connections, "
            f"expected {len(expected_connections)}.\n"
            f"Connections: {self.connections_data}"
        )

        expected_connections.sort(
            key=lambda x: (
                x.output_device_name,
                x.input_device_name,
                x.output_port.value,
                x.input_port.value,
            )
        )

        for index, (actual, expected) in enumerate(
            zip(self.connections_data, expected_connections, strict=True)
        ):

            def fail(
                field: str,
                got: object,
                want: object,
                _i: int = index,
            ) -> None:
                """Raise an AssertionError for a mismatched connection field."""
                raise AssertionError(
                    f"Connection[{_i}] {field} does not match!\n"
                    f"Got {got!r}, expected {want!r}."
                )

            if actual[0] != expected.output_device_name:
                fail("output_device_name", actual[0], expected.output_device_name)

            if actual[1] != expected.output_port:
                fail("output_port", actual[1], expected.output_port)

            if actual[2] != expected.input_device_name:
                fail("input_device_name", actual[2], expected.input_device_name)

            if actual[3] != expected.input_port:
                fail("input_port", actual[3], expected.input_port)

    def assert_monitors(self, expected_monitors: list[ExpectedMonitor]) -> None:
        """
        Assert that the expected monitors match.

        Expected monitors can be supplied in any order.
        """
        assert len(self.monitors_data) == len(expected_monitors), (
            f"The monitor count does not match!\n"
            f"Got {len(self.monitors_data)} monitors, "
            f"expected {len(expected_monitors)}.\n"
            f"Monitors: {self.monitors_data}"
        )

        expected_monitors.sort(key=lambda x: (x.device_name, x.port.value))

        for index, (actual, expected) in enumerate(
            zip(self.monitors_data, expected_monitors, strict=True)
        ):

            def fail(
                field: str,
                got: object,
                want: object,
                _i: int = index,
            ) -> None:
                """Raise an AssertionError for a mismatched monitor field."""
                raise AssertionError(
                    f"Monitor[{_i}] {field} does not match!\n"
                    f"Got {got!r}, expected {want!r}."
                )

            if actual[0] != expected.device_name:
                fail("device_name", actual[0], expected.device_name)

            if actual[1] != expected.port:
                fail("port", actual[1], expected.port)

    def assert_errors(self, expected_errors: list[ExpectedError]) -> None:
        """Assert that the raised errors match."""
        assert len(self.errors) == len(expected_errors), (
            f"Error count mismatch: "
            f"got {len(self.errors)}, expected {len(expected_errors)}\n"
            f"Got: {
                [(e.error_type, e.start_linecol, e.end_linecol) for e in self.errors]
            }"
        )

        for index, (actual, expected) in enumerate(
            zip(self.errors, expected_errors, strict=True)
        ):

            def fail(field: str, got: object, want: object, _i: int = index) -> None:
                """Raise an AssertionError for a mismatched error field."""
                raise AssertionError(
                    f"Error[{_i}] {field} does not match!\n"
                    f"Got {got!r}, expected {want!r}."
                )

            if actual.error_type != expected.error_type:
                fail("error_type", actual.error_type, expected.error_type)

            if actual.start_linecol != expected.start_linecol:
                fail("start", actual.start_linecol, expected.start_linecol)

            if actual.end_linecol != expected.end_linecol:
                fail("end", actual.end_linecol, expected.end_linecol)

            if (
                expected.help_type is not None
                and actual.help_type != expected.help_type
            ):
                fail("help_type", actual.help_type, expected.help_type)


class CircuitBuilder:
    """
    Circuit builder for tests.

    Constructs a full circuit definition, builds it, and then
    runs scanner. This returns a ScanResult.
    """

    def __init__(self) -> None:
        """Initialise with empty section bodies and no free-write lines."""
        self._devices: str = ""
        self._connections: str = ""
        self._monitors: str = ""
        self._free_lines: list[str] = []

    def devices(self, body: str) -> "CircuitBuilder":
        """Set the DEVICES section body and return self."""
        self._devices = body
        return self

    def connections(self, body: str) -> "CircuitBuilder":
        """Set the CONNECTIONS section body and return self."""
        self._connections = body
        return self

    def monitors(self, body: str) -> "CircuitBuilder":
        """Set the MONITORS section body and return self."""
        self._monitors = body
        return self

    def write(self, line: str) -> "CircuitBuilder":
        """Append raw lines to the circuit. Note that once appended, only they run."""
        self._free_lines.append(line)
        return self

    def scan(self) -> ScanResult:
        """Build the source, run the scanner to EOF, and return the result."""
        if self._free_lines:
            source = "\n".join(self._free_lines)
        else:
            source = (
                f"DEVICES {{\n{self._devices}\n}}\n"
                f"CONNECTIONS {{\n{self._connections}\n}}\n"
                f"MONITORS {{\n{self._monitors}\n}}"
            )

        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".txt",
            delete=True,
            delete_on_close=False,
            encoding="utf-8",
        ) as f:
            f.write(source)
            f.flush()
            names: Names = Names()
            errors: Errors = Errors()
            scanner: Scanner = Scanner(f.name, names, errors)
            symbols: list[Symbol] = []

            while True:
                symbol = scanner.get_symbol()
                symbols.append(symbol)
                if symbol.type == SymbolType.EOF:
                    break

            return ScanResult(symbols, errors._scanner_errors)

    def parse(self) -> ParseResult:
        """Build the source, run the parser, and return the result."""
        if self._free_lines:
            source = "\n".join(self._free_lines)
        else:
            source = (
                f"DEVICES {{\n{self._devices}\n}}\n"
                f"CONNECTIONS {{\n{self._connections}\n}}\n"
                f"MONITORS {{\n{self._monitors}\n}}"
            )

        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".txt",
            delete=True,
            delete_on_close=False,
            encoding="utf-8",
        ) as f:
            f.write(source)
            f.flush()
            names: Names = Names()
            errors: Errors = Errors()
            scanner: Scanner = Scanner(f.name, names, errors)
            devices: Devices = Devices(names, errors)
            network: Network = Network(names, devices, errors)
            monitors: Monitors = Monitors(names, devices, network, errors)
            parser: Parser = Parser(names, devices, network, monitors, scanner, errors)

            _ = parser.parse_network()

            ID_TO_DEVICE_KIND_MAPPING: dict[int, DeviceKind] = {
                names.lookup([member.name])[0]: member for member in DeviceKind
            }

            ID_TO_INPUT_PORT_MAPPING: dict[int, InputPort] = {
                names.lookup([member.name])[0]: member for member in InputPort
            }

            ID_TO_OUTPUT_PORT_MAPPING: dict[int | None, OutputPort] = {
                names.lookup([member.name])[0]
                if member != OutputPort.NONE
                else None: member
                for member in OutputPort
            }

            # [(device_name, device_kind), ...]
            devices_list: DevicesData = []

            for device in devices.devices_list:
                name = names.get_name_string(device.device_id)
                assert name is not None

                assert device.device_kind is not None
                kind = ID_TO_DEVICE_KIND_MAPPING[device.device_kind]

                devices_list.append((name, kind))

            # Sort using: (device_name, device_kind). Device kinds are specified
            #   using their values in their corresponding enum (DeviceKind).
            devices_list.sort(key=lambda x: (x[0], x[1].value))

            # [(output_device_name, output_port, input_device_name, input_port), ...]
            connections_list: ConnectionsData = []

            for input_device in devices.devices_list:
                for input_port_id, output_details in input_device.inputs.items():
                    if output_details is not None:
                        (output_device, output_port_id) = output_details
                        input_device_name = names.get_name_string(
                            input_device.device_id
                        )
                        assert input_device_name is not None
                        output_device_name = names.get_name_string(
                            output_device.device_id
                        )
                        assert output_device_name is not None

                        connections_list.append(
                            (
                                output_device_name,
                                ID_TO_OUTPUT_PORT_MAPPING[output_port_id],
                                input_device_name,
                                ID_TO_INPUT_PORT_MAPPING[input_port_id],
                            )
                        )

            # Sort using: (output_device_name, input_device_name, output_port,
            #   input_port). Ports are specified using their values in their
            #   corresponding enums (OutputPort and InputPort).
            connections_list.sort(key=lambda x: (x[0], x[2], x[1].value, x[3].value))

            # [(device_name, output_port), ...]
            monitors_list: MonitorsData = []

            for device_id, output_port_id in monitors.monitors_dictionary.keys():
                device_name = names.get_name_string(device_id)
                assert device_name is not None

                monitors_list.append(
                    (device_name, ID_TO_OUTPUT_PORT_MAPPING[output_port_id])
                )

            # Sort using: (device_name, output_port). Output ports are specified
            #   using their values in their corresponding enum (OutputPort).
            monitors_list.sort(key=lambda x: (x[0], x[1].value))

            errors_list = (
                errors._parser_semantic_errors
                if errors.parser_syntax_ok()
                else errors._parser_syntax_errors
            )

            return ParseResult(
                devices_list, connections_list, monitors_list, errors_list
            )
