"""Test the scanner module using the circuit.txt harness."""

from errors import ErrorType
from lang.scanner import SymbolType
from tests import CircuitBuilder, ExpectedError, ExpectedSymbol


def test_circuit_txt():
    """Symbols and errors produced by the circuit.txt input match exactly."""
    result = (
        CircuitBuilder()
        .devices(
            "    G1 is NAND with -2 inputs;\n"
            "    A is SWITCH with initial value 1;\n"
            "    CLK is CLOCK with period 2;"
        )
        .connections("    CLK to G1.I1;\n    A,, to G1.I2;")
        .monitors("    G1;{")
        .scan()
    )

    result.assert_symbols(
        [
            # DEVICES section
            ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", line=1, column=1, id=0),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=1, column=9),
            ExpectedSymbol(SymbolType.NAME, "G1", line=2, column=5, id=19),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=2, column=8, id=11),
            ExpectedSymbol(SymbolType.KEYWORD, "NAND", line=2, column=11, id=4),
            ExpectedSymbol(SymbolType.KEYWORD, "with", line=2, column=16, id=13),
            ExpectedSymbol(SymbolType.UNSET, "", line=2, column=21),
            ExpectedSymbol(SymbolType.KEYWORD, "inputs", line=2, column=24, id=16),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=2, column=30),
            # A is SWITCH with initial value 1;
            ExpectedSymbol(SymbolType.NAME, "A", line=3, column=5, id=20),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=3, column=7, id=11),
            ExpectedSymbol(SymbolType.KEYWORD, "SWITCH", line=3, column=10, id=9),
            ExpectedSymbol(SymbolType.KEYWORD, "with", line=3, column=17, id=13),
            ExpectedSymbol(SymbolType.KEYWORD, "initial", line=3, column=22, id=14),
            ExpectedSymbol(SymbolType.KEYWORD, "value", line=3, column=30, id=15),
            ExpectedSymbol(SymbolType.NUMBER, "1", line=3, column=36, value=1),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=3, column=37),
            # CLK is CLOCK with period 2;
            ExpectedSymbol(SymbolType.NAME, "CLK", line=4, column=5, id=21),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=4, column=9, id=11),
            ExpectedSymbol(SymbolType.KEYWORD, "CLOCK", line=4, column=12, id=10),
            ExpectedSymbol(SymbolType.KEYWORD, "with", line=4, column=18, id=13),
            ExpectedSymbol(SymbolType.KEYWORD, "period", line=4, column=23, id=17),
            ExpectedSymbol(SymbolType.NUMBER, "2", line=4, column=30, value=2),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=4, column=31),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=5, column=1),
            # CONNECTIONS section
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=6, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=6, column=13),
            ExpectedSymbol(SymbolType.NAME, "CLK", line=7, column=5, id=21),
            ExpectedSymbol(SymbolType.KEYWORD, "to", line=7, column=9, id=18),
            ExpectedSymbol(SymbolType.NAME, "G1", line=7, column=12, id=19),
            ExpectedSymbol(SymbolType.DOT, ".", line=7, column=14),
            ExpectedSymbol(SymbolType.NAME, "I1", line=7, column=15, id=22),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=7, column=17),
            # A,, to G1.I2;
            ExpectedSymbol(SymbolType.NAME, "A", line=8, column=5, id=20),
            ExpectedSymbol(SymbolType.COMMA, ",", line=8, column=6),
            ExpectedSymbol(SymbolType.COMMA, ",", line=8, column=7),
            ExpectedSymbol(SymbolType.KEYWORD, "to", line=8, column=9, id=18),
            ExpectedSymbol(SymbolType.NAME, "G1", line=8, column=12, id=19),
            ExpectedSymbol(SymbolType.DOT, ".", line=8, column=14),
            ExpectedSymbol(SymbolType.NAME, "I2", line=8, column=15, id=23),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=8, column=17),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=9, column=1),
            # MONITORS section
            ExpectedSymbol(SymbolType.KEYWORD, "MONITORS", line=10, column=1, id=2),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=10, column=10),
            ExpectedSymbol(SymbolType.NAME, "G1", line=11, column=5, id=19),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=11, column=7),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=11, column=8),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=12, column=1),
            ExpectedSymbol(SymbolType.EOF, "", line=12, column=2),
        ]
    )

    result.assert_errors(
        [
            ExpectedError(ErrorType.INVALID_CHARACTER, (2, 21), None),
            ExpectedError(ErrorType.CONSECUTIVE_COMMAS, (8, 7), None),
            ExpectedError(ErrorType.NESTED_OPEN_BRACE, (11, 8), None),
        ]
    )


def test_out_of_scope_and_bad_tokens():
    """Tokens outside sections and malformed names/numbers are caught."""
    result = (
        CircuitBuilder()
        .write("DEVICES {")
        .write("    __corrupted 123symbol;")
        .write("}")
        .write("G1 is NAND with ---- inputs;")
        .write("CONNECTIONS {")
        .write("")
        .write("}")
        .write(";")
        .write("MONITORS {")
        .write("")
        .write("}")
        .scan()
    )

    result.assert_symbols(
        [
            ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", line=1, column=1, id=0),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=1, column=9),
            ExpectedSymbol(SymbolType.UNSET, "_", line=2, column=5),
            ExpectedSymbol(SymbolType.UNSET, "_", line=2, column=6),
            ExpectedSymbol(SymbolType.NAME, "corrupted", line=2, column=7, id=19),
            ExpectedSymbol(SymbolType.NUMBER, "123", line=2, column=17, value=123),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=2, column=26),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=3, column=1),
            ExpectedSymbol(SymbolType.NAME, "G1", line=4, column=1, id=20),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=4, column=4, id=11),
            ExpectedSymbol(SymbolType.KEYWORD, "NAND", line=4, column=7, id=4),
            ExpectedSymbol(SymbolType.KEYWORD, "with", line=4, column=12, id=13),
            ExpectedSymbol(SymbolType.UNSET, "", line=4, column=17),
            ExpectedSymbol(SymbolType.KEYWORD, "inputs", line=4, column=22, id=16),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=4, column=28),
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=5, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=5, column=13),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=7, column=1),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=8, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "MONITORS", line=9, column=1, id=2),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=9, column=10),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=11, column=1),
            ExpectedSymbol(SymbolType.EOF, "", line=11, column=2),
        ]
    )

    result.assert_errors(
        [
            ExpectedError(ErrorType.NAME_MUST_START_WITH_LETTER, (2, 5), None),
            ExpectedError(ErrorType.NAME_MUST_START_WITH_LETTER, (2, 6), None),
            ExpectedError(ErrorType.NUMBER_FOLLOWED_BY_UNEXPECTED_TOKEN, (2, 20), None),
            ExpectedError(ErrorType.TOKEN_OUTSIDE_SCOPE, (4, 1), None),
            ExpectedError(ErrorType.TOKEN_OUTSIDE_SCOPE, (4, 4), None),
            ExpectedError(ErrorType.TOKEN_OUTSIDE_SCOPE, (4, 7), None),
            ExpectedError(ErrorType.TOKEN_OUTSIDE_SCOPE, (4, 12), None),
            ExpectedError(ErrorType.INVALID_CHARACTER, (4, 17), None),
            ExpectedError(ErrorType.TOKEN_OUTSIDE_SCOPE, (4, 22), None),
            ExpectedError(ErrorType.TOKEN_OUTSIDE_SCOPE, (4, 28), None),
            ExpectedError(ErrorType.TOKEN_OUTSIDE_SCOPE, (8, 1), None),
        ]
    )


def test_duplicate_devices_section():
    """DEVICES section appears twice -> DUPLICATE_DEVICES_SECTION error."""
    result = CircuitBuilder().write("DEVICES { }").write("DEVICES { }").scan()
    result.assert_symbols(
        [
            ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", line=1, column=1, id=0),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=1, column=9),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=1, column=11),
            ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", line=2, column=1, id=0),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=2, column=9),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=2, column=11),
            ExpectedSymbol(SymbolType.EOF, "", line=2, column=12),
        ]
    )
    result.assert_errors(
        [
            ExpectedError(ErrorType.DUPLICATE_DEVICES_SECTION, (2, 1), None),
            ExpectedError(ErrorType.MISSING_REQUIRED_SECTION, (2, 12), None),
        ]
    )


def test_connections_before_devices():
    """CONNECTIONS before DEVICES -> CONNECTIONS_BEFORE_DEVICES error."""
    result = CircuitBuilder().write("CONNECTIONS { }").scan()
    result.assert_symbols(
        [
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=1, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=1, column=13),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=1, column=15),
            ExpectedSymbol(SymbolType.EOF, "", line=1, column=16),
        ]
    )
    result.assert_errors(
        [
            ExpectedError(ErrorType.CONNECTIONS_BEFORE_DEVICES, (1, 1), None),
            ExpectedError(ErrorType.MISSING_REQUIRED_SECTION, (1, 16), None),
        ]
    )


def test_monitors_before_connections():
    """MONITORS before CONNECTIONS -> MONITORS_BEFORE_CONNECTIONS error."""
    result = CircuitBuilder().write("MONITORS { }").scan()
    result.assert_symbols(
        [
            ExpectedSymbol(SymbolType.KEYWORD, "MONITORS", line=1, column=1, id=2),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=1, column=10),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=1, column=12),
            ExpectedSymbol(SymbolType.EOF, "", line=1, column=13),
        ]
    )
    result.assert_errors(
        [
            ExpectedError(ErrorType.MONITORS_BEFORE_CONNECTIONS, (1, 1), None),
            ExpectedError(ErrorType.MISSING_REQUIRED_SECTION, (1, 13), None),
        ]
    )


def test_missing_monitors_section():
    """MONITORS section missing -> MISSING_REQUIRED_SECTION error."""
    result = CircuitBuilder().write("DEVICES { }").write("CONNECTIONS { }").scan()
    result.assert_symbols(
        [
            ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", line=1, column=1, id=0),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=1, column=9),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=1, column=11),
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=2, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=2, column=13),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=2, column=15),
            ExpectedSymbol(SymbolType.EOF, "", line=2, column=16),
        ]
    )
    result.assert_errors(
        [
            ExpectedError(ErrorType.MISSING_REQUIRED_SECTION, (2, 16), None),
        ]
    )


def test_unclosed_brace_eof():
    """Open brace never closed -> UNCLOSED_OPEN_BRACE error."""
    result = CircuitBuilder().write("DEVICES {").write("    G1 is SWITCH;").scan()
    result.assert_symbols(
        [
            ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", line=1, column=1, id=0),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=1, column=9),
            ExpectedSymbol(SymbolType.NAME, "G1", line=2, column=5, id=19),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=2, column=8, id=11),
            ExpectedSymbol(SymbolType.KEYWORD, "SWITCH", line=2, column=11, id=9),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=2, column=17),
            ExpectedSymbol(SymbolType.EOF, "", line=2, column=18),
        ]
    )
    result.assert_errors(
        [
            ExpectedError(ErrorType.UNCLOSED_OPEN_BRACE, (2, 18), None),
            ExpectedError(ErrorType.MISSING_REQUIRED_SECTION, (2, 18), None),
        ]
    )


def test_unexpected_close_brace():
    """Closing brace with nothing open -> UNEXPECTED_CLOSE_BRACE."""
    result = CircuitBuilder().write("}").scan()
    result.assert_symbols(
        [
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=1, column=1),
            ExpectedSymbol(SymbolType.EOF, "", line=1, column=2),
        ]
    )
    result.assert_errors(
        [
            ExpectedError(ErrorType.TOKEN_OUTSIDE_SCOPE, (1, 1), None),
            ExpectedError(ErrorType.MISSING_REQUIRED_SECTION, (1, 2), None),
        ]
    )


def test_expected_open_brace_after_header():
    """Section keyword not followed by '{' -> EXPECTED_OPEN_BRACE_AFTER_HEADER."""
    result = CircuitBuilder().write("DEVICES ;").scan()
    result.assert_symbols(
        [
            ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", line=1, column=1, id=0),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=1, column=9),
            ExpectedSymbol(SymbolType.EOF, "", line=1, column=10),
        ]
    )
    result.assert_errors(
        [
            ExpectedError(ErrorType.EXPECTED_OPEN_BRACE_AFTER_HEADER, (1, 9), None),
            ExpectedError(ErrorType.MISSING_REQUIRED_SECTION, (1, 10), None),
        ]
    )


def test_nested_open_brace():
    """Open brace inside an already open block -> NESTED_OPEN_BRACE."""
    result = (
        CircuitBuilder()
        .write("DEVICES { { } }")
        .write("CONNECTIONS { }")
        .write("MONITORS { }")
        .scan()
    )
    result.assert_symbols(
        [
            ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", line=1, column=1, id=0),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=1, column=9),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=1, column=11),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=1, column=13),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=1, column=15),
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=2, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=2, column=13),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=2, column=15),
            ExpectedSymbol(SymbolType.KEYWORD, "MONITORS", line=3, column=1, id=2),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=3, column=10),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=3, column=12),
            ExpectedSymbol(SymbolType.EOF, "", line=3, column=13),
        ]
    )
    result.assert_errors(
        [
            ExpectedError(ErrorType.NESTED_OPEN_BRACE, (1, 11), None),
            ExpectedError(ErrorType.TOKEN_OUTSIDE_SCOPE, (1, 15), None),
        ]
    )


def test_consecutive_semicolons():
    """Two semicolons in a row -> CONSECUTIVE_SEMICOLONS."""
    result = CircuitBuilder().devices("    G1 is SWITCH;;").scan()
    result.assert_symbols(
        [
            ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", line=1, column=1, id=0),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=1, column=9),
            ExpectedSymbol(SymbolType.NAME, "G1", line=2, column=5, id=19),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=2, column=8, id=11),
            ExpectedSymbol(SymbolType.KEYWORD, "SWITCH", line=2, column=11, id=9),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=2, column=17),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=2, column=18),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=3, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=4, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=4, column=13),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=6, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "MONITORS", line=7, column=1, id=2),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=7, column=10),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=9, column=1),
            ExpectedSymbol(SymbolType.EOF, "", line=9, column=2),
        ]
    )
    result.assert_errors(
        [
            ExpectedError(ErrorType.CONSECUTIVE_SEMICOLONS, (2, 18), None),
        ]
    )


def test_consecutive_periods():
    """Two dots in a row -> CONSECUTIVE_PERIODS."""
    result = CircuitBuilder().devices("    G1.I1..").scan()
    result.assert_symbols(
        [
            ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", line=1, column=1, id=0),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=1, column=9),
            ExpectedSymbol(SymbolType.NAME, "G1", line=2, column=5, id=19),
            ExpectedSymbol(SymbolType.DOT, ".", line=2, column=7),
            ExpectedSymbol(SymbolType.NAME, "I1", line=2, column=8, id=20),
            ExpectedSymbol(SymbolType.DOT, ".", line=2, column=10),
            ExpectedSymbol(SymbolType.DOT, ".", line=2, column=11),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=3, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=4, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=4, column=13),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=6, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "MONITORS", line=7, column=1, id=2),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=7, column=10),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=9, column=1),
            ExpectedSymbol(SymbolType.EOF, "", line=9, column=2),
        ]
    )
    result.assert_errors(
        [
            ExpectedError(ErrorType.CONSECUTIVE_PERIODS, (2, 11), None),
        ]
    )


def test_consecutive_commas_inside_section():
    """Double commas inside a section -> CONSECUTIVE_COMMAS."""
    result = CircuitBuilder().devices("    G1, G2,, G3;").scan()
    result.assert_symbols(
        [
            ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", line=1, column=1, id=0),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=1, column=9),
            ExpectedSymbol(SymbolType.NAME, "G1", line=2, column=5, id=19),
            ExpectedSymbol(SymbolType.COMMA, ",", line=2, column=7),
            ExpectedSymbol(SymbolType.NAME, "G2", line=2, column=9, id=20),
            ExpectedSymbol(SymbolType.COMMA, ",", line=2, column=11),
            ExpectedSymbol(SymbolType.COMMA, ",", line=2, column=12),
            ExpectedSymbol(SymbolType.NAME, "G3", line=2, column=14, id=21),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=2, column=16),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=3, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=4, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=4, column=13),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=6, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "MONITORS", line=7, column=1, id=2),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=7, column=10),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=9, column=1),
            ExpectedSymbol(SymbolType.EOF, "", line=9, column=2),
        ]
    )
    result.assert_errors(
        [
            ExpectedError(ErrorType.CONSECUTIVE_COMMAS, (2, 12), None),
        ]
    )


def test_invalid_character_and_skip():
    """Invalid character '-' causes error, scanner skips to next token."""
    result = CircuitBuilder().devices("    G1 - is SWITCH;").scan()
    result.assert_symbols(
        [
            ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", line=1, column=1, id=0),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=1, column=9),
            ExpectedSymbol(SymbolType.NAME, "G1", line=2, column=5, id=19),
            ExpectedSymbol(SymbolType.UNSET, "", line=2, column=8),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=2, column=10, id=11),
            ExpectedSymbol(SymbolType.KEYWORD, "SWITCH", line=2, column=13, id=9),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=2, column=19),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=3, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=4, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=4, column=13),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=6, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "MONITORS", line=7, column=1, id=2),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=7, column=10),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=9, column=1),
            ExpectedSymbol(SymbolType.EOF, "", line=9, column=2),
        ]
    )
    result.assert_errors(
        [
            ExpectedError(ErrorType.INVALID_CHARACTER, (2, 8), None),
        ]
    )


def test_comment_skipping():
    """Comments are ignored completely, line numbers increase correctly."""
    result = (
        CircuitBuilder()
        .write("# This is a comment")
        .write("DEVICES {  # inline comment")
        .write("}")
        .write("# Another comment")
        .write("CONNECTIONS { }")
        .write("MONITORS { }")
        .scan()
    )
    result.assert_symbols(
        [
            ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", line=2, column=1, id=0),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=2, column=9),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=3, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=5, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=5, column=13),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=5, column=15),
            ExpectedSymbol(SymbolType.KEYWORD, "MONITORS", line=6, column=1, id=2),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=6, column=10),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=6, column=12),
            ExpectedSymbol(SymbolType.EOF, "", line=6, column=13),
        ]
    )
    result.assert_errors([])


def test_token_outside_scope_after_all_sections():
    """Token after the last section closed -> TOKEN_OUTSIDE_SCOPE."""
    result = (
        CircuitBuilder()
        .write("DEVICES { }")
        .write("CONNECTIONS { }")
        .write("MONITORS { }")
        .write("orphan")
        .scan()
    )
    result.assert_symbols(
        [
            ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", line=1, column=1, id=0),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=1, column=9),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=1, column=11),
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=2, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=2, column=13),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=2, column=15),
            ExpectedSymbol(SymbolType.KEYWORD, "MONITORS", line=3, column=1, id=2),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=3, column=10),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=3, column=12),
            ExpectedSymbol(SymbolType.NAME, "orphan", line=4, column=1, id=19),
            ExpectedSymbol(SymbolType.EOF, "", line=4, column=7),
        ]
    )
    result.assert_errors(
        [
            ExpectedError(ErrorType.TOKEN_OUTSIDE_SCOPE, (4, 1), None),
        ]
    )


def test_multiple_errors_in_same_file():
    """Test several errors collected from different sections."""
    result = (
        CircuitBuilder()
        .write("DEVICES {")
        .write("    G1 is DTYPE with --- inputs;")
        .write("}")
        .write("CONNECTIONS { }")
        .write("MONITORS { }")
        .scan()
    )
    result.assert_symbols(
        [
            ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", line=1, column=1, id=0),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=1, column=9),
            ExpectedSymbol(SymbolType.NAME, "G1", line=2, column=5, id=19),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=2, column=8, id=11),
            ExpectedSymbol(SymbolType.KEYWORD, "DTYPE", line=2, column=11, id=8),
            ExpectedSymbol(SymbolType.KEYWORD, "with", line=2, column=17, id=13),
            ExpectedSymbol(SymbolType.UNSET, "", line=2, column=22),
            ExpectedSymbol(SymbolType.KEYWORD, "inputs", line=2, column=26, id=16),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=2, column=32),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=3, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=4, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=4, column=13),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=4, column=15),
            ExpectedSymbol(SymbolType.KEYWORD, "MONITORS", line=5, column=1, id=2),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=5, column=10),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=5, column=12),
            ExpectedSymbol(SymbolType.EOF, "", line=5, column=13),
        ]
    )
    result.assert_errors(
        [
            ExpectedError(ErrorType.INVALID_CHARACTER, (2, 22), None),
        ]
    )


# Valid circuits for regression testing


def test_simple_gate():
    """Test a simple single AND gate with 2 inputs."""
    result = CircuitBuilder().devices("    G1 is AND with 2 inputs;").scan()
    result.assert_symbols(
        [
            ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", line=1, column=1, id=0),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=1, column=9),
            ExpectedSymbol(SymbolType.NAME, "G1", line=2, column=5, id=19),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=2, column=8, id=11),
            ExpectedSymbol(SymbolType.KEYWORD, "AND", line=2, column=11, id=3),
            ExpectedSymbol(SymbolType.KEYWORD, "with", line=2, column=15, id=13),
            ExpectedSymbol(SymbolType.NUMBER, "2", line=2, column=20, value=2),
            ExpectedSymbol(SymbolType.KEYWORD, "inputs", line=2, column=22, id=16),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=2, column=28),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=3, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=4, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=4, column=13),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=6, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "MONITORS", line=7, column=1, id=2),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=7, column=10),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=9, column=1),
            ExpectedSymbol(SymbolType.EOF, "", line=9, column=2),
        ]
    )
    result.assert_errors([])


def test_switch_and_clock():
    """Test a simple switch and a clock device."""
    result = (
        CircuitBuilder()
        .devices("    S1 is SWITCH initial value 0;\n    C1 is CLOCK period 5;")
        .scan()
    )
    result.assert_symbols(
        [
            ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", line=1, column=1, id=0),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=1, column=9),
            ExpectedSymbol(SymbolType.NAME, "S1", line=2, column=5, id=19),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=2, column=8, id=11),
            ExpectedSymbol(SymbolType.KEYWORD, "SWITCH", line=2, column=11, id=9),
            ExpectedSymbol(SymbolType.KEYWORD, "initial", line=2, column=18, id=14),
            ExpectedSymbol(SymbolType.KEYWORD, "value", line=2, column=26, id=15),
            ExpectedSymbol(SymbolType.NUMBER, "0", line=2, column=32, value=0),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=2, column=33),
            ExpectedSymbol(SymbolType.NAME, "C1", line=3, column=5, id=20),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=3, column=8, id=11),
            ExpectedSymbol(SymbolType.KEYWORD, "CLOCK", line=3, column=11, id=10),
            ExpectedSymbol(SymbolType.KEYWORD, "period", line=3, column=17, id=17),
            ExpectedSymbol(SymbolType.NUMBER, "5", line=3, column=24, value=5),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=3, column=25),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=4, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=5, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=5, column=13),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=7, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "MONITORS", line=8, column=1, id=2),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=8, column=10),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=10, column=1),
            ExpectedSymbol(SymbolType.EOF, "", line=10, column=2),
        ]
    )
    result.assert_errors([])


def test_connection_with_port():
    """Test a connection using a dotted port name."""
    result = (
        CircuitBuilder()
        .devices("    A is SWITCH initial value 1;")
        .connections("    A to G1.I1;")
        .scan()
    )
    result.assert_symbols(
        [
            ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", line=1, column=1, id=0),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=1, column=9),
            ExpectedSymbol(SymbolType.NAME, "A", line=2, column=5, id=19),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=2, column=7, id=11),
            ExpectedSymbol(SymbolType.KEYWORD, "SWITCH", line=2, column=10, id=9),
            ExpectedSymbol(SymbolType.KEYWORD, "initial", line=2, column=17, id=14),
            ExpectedSymbol(SymbolType.KEYWORD, "value", line=2, column=25, id=15),
            ExpectedSymbol(SymbolType.NUMBER, "1", line=2, column=31, value=1),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=2, column=32),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=3, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=4, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=4, column=13),
            ExpectedSymbol(SymbolType.NAME, "A", line=5, column=5, id=19),
            ExpectedSymbol(SymbolType.KEYWORD, "to", line=5, column=7, id=18),
            ExpectedSymbol(SymbolType.NAME, "G1", line=5, column=10, id=20),
            ExpectedSymbol(SymbolType.DOT, ".", line=5, column=12),
            ExpectedSymbol(SymbolType.NAME, "I1", line=5, column=13, id=21),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=5, column=15),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=6, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "MONITORS", line=7, column=1, id=2),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=7, column=10),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=9, column=1),
            ExpectedSymbol(SymbolType.EOF, "", line=9, column=2),
        ]
    )
    result.assert_errors([])


def test_regression_monitor_with_port():
    """Test a monitor with an output port (like Q)."""
    result = (
        CircuitBuilder()
        .devices("    D1 is DTYPE with inputs 1;")
        .monitors("    D1.Q;")
        .scan()
    )
    result.assert_symbols(
        [
            ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", line=1, column=1, id=0),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=1, column=9),
            ExpectedSymbol(SymbolType.NAME, "D1", line=2, column=5, id=19),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=2, column=8, id=11),
            ExpectedSymbol(SymbolType.KEYWORD, "DTYPE", line=2, column=11, id=8),
            ExpectedSymbol(SymbolType.KEYWORD, "with", line=2, column=17, id=13),
            ExpectedSymbol(SymbolType.KEYWORD, "inputs", line=2, column=22, id=16),
            ExpectedSymbol(SymbolType.NUMBER, "1", line=2, column=29, value=1),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=2, column=30),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=3, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=4, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=4, column=13),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=6, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "MONITORS", line=7, column=1, id=2),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=7, column=10),
            ExpectedSymbol(SymbolType.NAME, "D1", line=8, column=5, id=19),
            ExpectedSymbol(SymbolType.DOT, ".", line=8, column=7),
            ExpectedSymbol(SymbolType.NAME, "Q", line=8, column=8, id=20),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=8, column=9),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=9, column=1),
            ExpectedSymbol(SymbolType.EOF, "", line=9, column=2),
        ]
    )
    result.assert_errors([])


def test_full_circuit():
    """Test a complete small circuit with all sections filled."""
    result = (
        CircuitBuilder()
        .devices(
            "    G1 is XOR with 2 inputs;\n"
            "    S1 is SWITCH initial value 1;\n"
            "    S2 is SWITCH initial value 0;"
        )
        .connections("    S1 to G1.I1;\n    S2 to G1.I2;")
        .monitors("    G1;")
        .scan()
    )
    result.assert_symbols(
        [
            ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", line=1, column=1, id=0),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=1, column=9),
            ExpectedSymbol(SymbolType.NAME, "G1", line=2, column=5, id=19),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=2, column=8, id=11),
            ExpectedSymbol(SymbolType.KEYWORD, "XOR", line=2, column=11, id=7),
            ExpectedSymbol(SymbolType.KEYWORD, "with", line=2, column=15, id=13),
            ExpectedSymbol(SymbolType.NUMBER, "2", line=2, column=20, value=2),
            ExpectedSymbol(SymbolType.KEYWORD, "inputs", line=2, column=22, id=16),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=2, column=28),
            ExpectedSymbol(SymbolType.NAME, "S1", line=3, column=5, id=20),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=3, column=8, id=11),
            ExpectedSymbol(SymbolType.KEYWORD, "SWITCH", line=3, column=11, id=9),
            ExpectedSymbol(SymbolType.KEYWORD, "initial", line=3, column=18, id=14),
            ExpectedSymbol(SymbolType.KEYWORD, "value", line=3, column=26, id=15),
            ExpectedSymbol(SymbolType.NUMBER, "1", line=3, column=32, value=1),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=3, column=33),
            ExpectedSymbol(SymbolType.NAME, "S2", line=4, column=5, id=21),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=4, column=8, id=11),
            ExpectedSymbol(SymbolType.KEYWORD, "SWITCH", line=4, column=11, id=9),
            ExpectedSymbol(SymbolType.KEYWORD, "initial", line=4, column=18, id=14),
            ExpectedSymbol(SymbolType.KEYWORD, "value", line=4, column=26, id=15),
            ExpectedSymbol(SymbolType.NUMBER, "0", line=4, column=32, value=0),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=4, column=33),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=5, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=6, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=6, column=13),
            ExpectedSymbol(SymbolType.NAME, "S1", line=7, column=5, id=20),
            ExpectedSymbol(SymbolType.KEYWORD, "to", line=7, column=8, id=18),
            ExpectedSymbol(SymbolType.NAME, "G1", line=7, column=11, id=19),
            ExpectedSymbol(SymbolType.DOT, ".", line=7, column=13),
            ExpectedSymbol(SymbolType.NAME, "I1", line=7, column=14, id=22),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=7, column=16),
            ExpectedSymbol(SymbolType.NAME, "S2", line=8, column=5, id=21),
            ExpectedSymbol(SymbolType.KEYWORD, "to", line=8, column=8, id=18),
            ExpectedSymbol(SymbolType.NAME, "G1", line=8, column=11, id=19),
            ExpectedSymbol(SymbolType.DOT, ".", line=8, column=13),
            ExpectedSymbol(SymbolType.NAME, "I2", line=8, column=14, id=23),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=8, column=16),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=9, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "MONITORS", line=10, column=1, id=2),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=10, column=10),
            ExpectedSymbol(SymbolType.NAME, "G1", line=11, column=5, id=19),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=11, column=7),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=12, column=1),
            ExpectedSymbol(SymbolType.EOF, "", line=12, column=2),
        ]
    )
    result.assert_errors([])


# Malicious/ edge cases


def test_extreme_whitespace_devices_tokens_spread_across_lines():
    """Tokens on separate lines with big gaps are all scanned with correct positions."""
    result = (
        CircuitBuilder()
        .write("DEVICES           {")
        .write("")
        .write("")
        .write("G      is NAND")
        .write("")
        .write("")
        .write("with")
        .write("")
        .write("4")
        .write("")
        .write("inputs")
        .write(";")
        .write("")
        .write("}")
        .write("")
        .write("CONNECTIONS {")
        .write("")
        .write("A")
        .write("")
        .write("")
        .write("")
        .write("")
        .write("to")
        .write("")
        .write("B;")
        .write("")
        .write("}")
        .write("")
        .write("MONITORS { }")
        .scan()
    )

    result.assert_symbols(
        [
            ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", line=1, column=1, id=0),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=1, column=19),
            ExpectedSymbol(SymbolType.NAME, "G", line=4, column=1, id=19),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=4, column=8, id=11),
            ExpectedSymbol(SymbolType.KEYWORD, "NAND", line=4, column=11, id=4),
            ExpectedSymbol(SymbolType.KEYWORD, "with", line=7, column=1, id=13),
            ExpectedSymbol(SymbolType.NUMBER, "4", line=9, column=1, value=4),
            ExpectedSymbol(SymbolType.KEYWORD, "inputs", line=11, column=1, id=16),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=12, column=1),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=14, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=16, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=16, column=13),
            ExpectedSymbol(SymbolType.NAME, "A", line=18, column=1, id=20),
            ExpectedSymbol(SymbolType.KEYWORD, "to", line=23, column=1, id=18),
            ExpectedSymbol(SymbolType.NAME, "B", line=25, column=1, id=21),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=25, column=2),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=27, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "MONITORS", line=29, column=1, id=2),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=29, column=10),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=29, column=12),
            ExpectedSymbol(SymbolType.EOF, "", line=29, column=13),
        ]
    )
    result.assert_errors([])


def test_extreme_whitespace_massively_indented_tokens():
    """Tokens with huge leading spaces are scanned correctly."""
    result = (
        CircuitBuilder()
        .write("DEVICES                    {")
        .write("        S1      is      SWITCH")
        .write("        with    initial   value    1    ;")
        .write("}")
        .write("CONNECTIONS   {  }")
        .write("MONITORS   {   }")
        .scan()
    )

    result.assert_symbols(
        [
            ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", line=1, column=1, id=0),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=1, column=28),
            ExpectedSymbol(SymbolType.NAME, "S1", line=2, column=9, id=19),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=2, column=17, id=11),
            ExpectedSymbol(SymbolType.KEYWORD, "SWITCH", line=2, column=25, id=9),
            ExpectedSymbol(SymbolType.KEYWORD, "with", line=3, column=9, id=13),
            ExpectedSymbol(SymbolType.KEYWORD, "initial", line=3, column=17, id=14),
            ExpectedSymbol(SymbolType.KEYWORD, "value", line=3, column=27, id=15),
            ExpectedSymbol(SymbolType.NUMBER, "1", line=3, column=36, value=1),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=3, column=41),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=4, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=5, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=5, column=15),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=5, column=18),
            ExpectedSymbol(SymbolType.KEYWORD, "MONITORS", line=6, column=1, id=2),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=6, column=12),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=6, column=16),
            ExpectedSymbol(SymbolType.EOF, "", line=6, column=17),
        ]
    )
    result.assert_errors([])


def test_extreme_whitespace_connection_open_brace_on_own_line():
    """Opening brace for CONNECTIONS on its own line; each token on a separate line."""
    result = (
        CircuitBuilder()
        .write("DEVICES {")
        .write("    A is SWITCH;")
        .write("}")
        .write("CONNECTIONS")
        .write("{")
        .write("")
        .write("")
        .write("   A")
        .write("")
        .write("   to")
        .write("")
        .write("   B.I1")
        .write("")
        .write("   ;")
        .write("")
        .write("}")
        .write("MONITORS { }")
        .scan()
    )

    result.assert_symbols(
        [
            ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", line=1, column=1, id=0),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=1, column=9),
            ExpectedSymbol(SymbolType.NAME, "A", line=2, column=5, id=19),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=2, column=7, id=11),
            ExpectedSymbol(SymbolType.KEYWORD, "SWITCH", line=2, column=10, id=9),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=2, column=16),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=3, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=4, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=5, column=1),
            ExpectedSymbol(SymbolType.NAME, "A", line=8, column=4, id=19),
            ExpectedSymbol(SymbolType.KEYWORD, "to", line=10, column=4, id=18),
            ExpectedSymbol(SymbolType.NAME, "B", line=12, column=4, id=20),
            ExpectedSymbol(SymbolType.DOT, ".", line=12, column=5),
            ExpectedSymbol(SymbolType.NAME, "I1", line=12, column=6, id=21),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=14, column=4),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=16, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "MONITORS", line=17, column=1, id=2),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=17, column=10),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=17, column=12),
            ExpectedSymbol(SymbolType.EOF, "", line=17, column=13),
        ]
    )
    result.assert_errors([])


def test_scanner_extremely_long_name():
    """A name of 1000 characters is tokenised correctly as a single NAME."""
    long_name = "A" * 1000
    result = CircuitBuilder().devices(f"    {long_name} is SWITCH;").scan()
    names = [s for s in result.symbols if s.type == SymbolType.NAME]
    assert len(names) == 1
    assert names[0].raw == long_name


def test_scanner_large_number():
    """Check that a number with many digits is tokenised as a single NUMBER."""
    big_num_str = "1234567890" * 10
    result = (
        CircuitBuilder()
        .devices(f"    G1 is SWITCH initial value {big_num_str};")
        .scan()
    )
    numbers = [s for s in result.symbols if s.type == SymbolType.NUMBER]
    assert len(numbers) == 1
    assert numbers[0].value == int(big_num_str)


def test_scanner_comment_only_file():
    """Check that a file containing only comments yields just the EOF symbol."""
    result = CircuitBuilder().write("# comment").write("# another comment").scan()
    assert len(result.symbols) == 1
    assert result.symbols[0].type == SymbolType.EOF
    assert len(result.errors) == 1
    assert result.errors[0].error_type == ErrorType.MISSING_REQUIRED_SECTION


def test_scanner_unexpected_eof_in_number():
    """File ending abruptly in a number raises unclosed brace and missing section."""
    result = CircuitBuilder().write("DEVICES { G1 is SWITCH initial value 12").scan()
    err_types = [e.error_type for e in result.errors]
    assert ErrorType.UNCLOSED_OPEN_BRACE in err_types
    assert ErrorType.MISSING_REQUIRED_SECTION in err_types


def test_scanner_unexpected_eof_in_name():
    """File ending in a partial device raises unclosed brace and missing section."""
    result = CircuitBuilder().write("DEVICES { x").scan()
    err_types = [e.error_type for e in result.errors]
    assert ErrorType.UNCLOSED_OPEN_BRACE in err_types
    assert ErrorType.MISSING_REQUIRED_SECTION in err_types


def test_scanner_duplicate_all_sections():
    """Duplicate section errors are raised for all sections."""
    result = (
        CircuitBuilder()
        .write("DEVICES { }")
        .write("DEVICES { }")
        .write("CONNECTIONS { }")
        .write("CONNECTIONS { }")
        .write("MONITORS { }")
        .write("MONITORS { }")
        .scan()
    )
    err_types = [e.error_type for e in result.errors]
    assert ErrorType.DUPLICATE_DEVICES_SECTION in err_types
    assert ErrorType.DUPLICATE_CONNECTIONS_SECTION in err_types
    assert ErrorType.DUPLICATE_MONITORS_SECTION in err_types


def test_scanner_invalid_characters_mixed():
    """Multiple invalid characters raise errors without crashing."""
    result = CircuitBuilder().devices("    X @ Y $ Z;").scan()
    invalid_count = sum(
        1 for e in result.errors if e.error_type == ErrorType.INVALID_CHARACTER
    )
    assert invalid_count >= 2
