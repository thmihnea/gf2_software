"""
Testing harness for the Scanner module (currently, should add Parser also).

Allows easy building and verifying of tests. May check
that the reported symbols match the expected ones, and also that
the errors match.
"""

import tempfile
from dataclasses import dataclass

from names import Names
from errors import ErrorType, Errors, Error
from scanner import Scanner, Symbol, SymbolType


@dataclass
class ExpectedSymbol:
    """Container class for an expected symbol."""

    type: SymbolType
    raw: str
    line: int
    column: int
    value: int | None = None
    id: int | None = None


@dataclass
class ExpectedError:
    """Container class for an expected error."""

    error_type: ErrorType
    start_linecol: tuple[int, int] | None
    end_linecol: tuple[int, int] | None


class ScanResult:
    """
    Scanner result for tests.

    This is the class that handles the expected
    results and the assertion for a scanner text.
    It checks that the expected symbols match and that
    the expected errors were raised.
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

        for index, (actual, expected) in enumerate(zip(self.symbols, expected_symbols)):

            def fail(
                field: str,
                got: object,
                want: object,
                _i: int = index,
                _actual: Symbol = actual,
            ) -> None:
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

        for index, (actual, expected) in enumerate(zip(self.errors, expected_errors)):

            def fail(field: str, got: object, want: object, _i: int = index) -> None:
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
            "w", suffix=".txt", delete=True, encoding="utf-8"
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
