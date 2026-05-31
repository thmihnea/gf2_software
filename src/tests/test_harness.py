"""Unit tests for the test harness itself."""

import pytest

from errors import Error, ErrorType
from lang.scanner import Symbol, SymbolType
from tests.harness import (
    CircuitBuilder,
    DeviceKind,
    ExpectedConnection,
    ExpectedDevice,
    ExpectedError,
    ExpectedMonitor,
    ExpectedSymbol,
    InputPort,
    OutputPort,
    ParseResult,
    ScanResult,
)

# ScanResult tests


def test_scanresult_assert_symbols_passes_with_match():
    """Check that matching symbols pass without error."""
    sym = Symbol()
    sym.type = SymbolType.KEYWORD
    sym.raw = "DEVICES"
    sym.line = 1
    sym.column = 1
    sym.value = None
    sym.id = 0
    res = ScanResult([sym], [])
    res.assert_symbols([ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", 1, 1, id=0)])


def test_scanresult_assert_symbols_fails_on_mismatch():
    """Check that mismatching symbol fields raise AssertionError."""
    sym = Symbol()
    sym.type = SymbolType.NAME
    sym.raw = "X"
    sym.line = 2
    sym.column = 3
    sym.value = None
    sym.id = 5
    res = ScanResult([sym], [])
    with pytest.raises(AssertionError, match="type"):
        res.assert_symbols([ExpectedSymbol(SymbolType.KEYWORD, "X", 2, 3, id=5)])


def test_scanresult_assert_errors_passes_with_match():
    """Check that matching errors pass without error."""
    err = Error(ErrorType.INVALID_CHARACTER, [], (1, 2), None, {})
    res = ScanResult([], [err])
    res.assert_errors([ExpectedError(ErrorType.INVALID_CHARACTER, (1, 2), None)])


def test_scanresult_assert_errors_fails_on_mismatch():
    """Check that mismatching error fields raise AssertionError."""
    err = Error(ErrorType.CONSECUTIVE_COMMAS, [], (1, 2), None, {})
    res = ScanResult([], [err])
    with pytest.raises(AssertionError, match="error_type"):
        res.assert_errors([ExpectedError(ErrorType.INVALID_CHARACTER, (1, 2), None)])


# ParseResult tests


def test_parseresult_assert_devices_passes():
    """Check that matching devices pass."""
    res = ParseResult([("SW1", DeviceKind.SWITCH)], [], [], [])
    res.assert_devices([ExpectedDevice("SW1", DeviceKind.SWITCH)])


def test_parseresult_assert_devices_fails():
    """Check that mismatching device name raises AssertionError."""
    res = ParseResult([("SW1", DeviceKind.SWITCH)], [], [], [])
    with pytest.raises(AssertionError, match="name"):
        res.assert_devices([ExpectedDevice("CLK1", DeviceKind.CLOCK)])


def test_parseresult_assert_connections_passes():
    """Check that matching connections pass."""
    conn = [("CLK1", OutputPort.Q, "G1", InputPort.CLK)]
    res = ParseResult([], conn, [], [])
    res.assert_connections(
        [ExpectedConnection("CLK1", OutputPort.Q, "G1", InputPort.CLK)]
    )


def test_parseresult_assert_monitors_passes():
    """Check that matching monitors pass."""
    mon = [("G1", OutputPort.Q)]
    res = ParseResult([], [], mon, [])
    res.assert_monitors([ExpectedMonitor("G1", OutputPort.Q)])


def test_parseresult_assert_errors_passes():
    """Check that matching errors pass."""
    err = Error(ErrorType.NETWORK_INPUT_NOT_CONNECTED, [], (1, 1), None, {})
    res = ParseResult([], [], [], [err])
    res.assert_errors(
        [ExpectedError(ErrorType.NETWORK_INPUT_NOT_CONNECTED, (1, 1), None)]
    )


def test_port_case_sensitivity():
    """Test that using lowercase port names raises INVALID_PORT."""
    result = (
        CircuitBuilder()
        .devices("G1 is AND with 2 inputs;\nSW is SWITCH with initial value 0;")
        .connections("SW to G1.i1;")
        .monitors("")
        .parse()
    )

    result.assert_devices(
        [
            ExpectedDevice("G1", DeviceKind.AND),
            ExpectedDevice("SW", DeviceKind.SWITCH),
        ]
    )

    result.assert_connections([])

    result.assert_errors(
        [
            ExpectedError(ErrorType.INVALID_PORT, (6, 10), (6, 11)),
        ]
    )


# CircuitBuilder tests


def test_circuit_builder_scan_empty_sections():
    """Check that scan() on three empty sections returns the expected tokens."""
    result = CircuitBuilder().devices("").connections("").monitors("").scan()
    assert len(result.symbols) == 10
    assert result.symbols[-1].type == SymbolType.EOF
    assert len(result.errors) == 0


def test_circuit_builder_parse_minimal_valid():
    """Check that a minimal, fully-connected circuit parses without errors."""
    result = (
        CircuitBuilder()
        .devices("SW1 is SWITCH with initial value 0;\nG1 is AND with 1 inputs;")
        .connections("SW1 to G1.I1;")
        .monitors("G1;")
        .parse()
    )
    result.assert_devices(
        [
            ExpectedDevice("G1", DeviceKind.AND),
            ExpectedDevice("SW1", DeviceKind.SWITCH),
        ]
    )
    result.assert_connections(
        [
            ExpectedConnection("SW1", OutputPort.NONE, "G1", InputPort.I1),
        ]
    )
    result.assert_monitors(
        [
            ExpectedMonitor("G1", OutputPort.NONE),
        ]
    )
    result.assert_errors([])


def test_circuit_builder_write_mode():
    """Check that write() mode produces expected EOF and missing section error."""
    result = CircuitBuilder().write("# a comment").scan()
    assert len(result.symbols) == 1
    assert result.symbols[0].type == SymbolType.EOF
    assert len(result.errors) == 1
    assert result.errors[0].error_type == ErrorType.MISSING_REQUIRED_SECTION
