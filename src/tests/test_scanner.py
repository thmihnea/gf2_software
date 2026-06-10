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
            ExpectedSymbol(SymbolType.NAME, "G1", line=2, column=5, id=24),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=2, column=8, id=14),
            ExpectedSymbol(SymbolType.KEYWORD, "NAND", line=2, column=11, id=4),
            ExpectedSymbol(SymbolType.KEYWORD, "with", line=2, column=16, id=16),
            ExpectedSymbol(SymbolType.UNSET, "", line=2, column=21),
            ExpectedSymbol(SymbolType.KEYWORD, "inputs", line=2, column=24, id=19),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=2, column=30),
            # A is SWITCH with initial value 1;
            ExpectedSymbol(SymbolType.NAME, "A", line=3, column=5, id=25),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=3, column=7, id=14),
            ExpectedSymbol(SymbolType.KEYWORD, "SWITCH", line=3, column=10, id=9),
            ExpectedSymbol(SymbolType.KEYWORD, "with", line=3, column=17, id=16),
            ExpectedSymbol(SymbolType.KEYWORD, "initial", line=3, column=22, id=17),
            ExpectedSymbol(SymbolType.KEYWORD, "value", line=3, column=30, id=18),
            ExpectedSymbol(SymbolType.NUMBER, "1", line=3, column=36, value=1),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=3, column=37),
            # CLK is CLOCK with period 2;
            ExpectedSymbol(SymbolType.NAME, "CLK", line=4, column=5, id=26),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=4, column=9, id=14),
            ExpectedSymbol(SymbolType.KEYWORD, "CLOCK", line=4, column=12, id=10),
            ExpectedSymbol(SymbolType.KEYWORD, "with", line=4, column=18, id=16),
            ExpectedSymbol(SymbolType.KEYWORD, "period", line=4, column=23, id=20),
            ExpectedSymbol(SymbolType.NUMBER, "2", line=4, column=30, value=2),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=4, column=31),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=5, column=1),
            # CONNECTIONS section
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=6, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=6, column=13),
            ExpectedSymbol(SymbolType.NAME, "CLK", line=7, column=5, id=26),
            ExpectedSymbol(SymbolType.KEYWORD, "to", line=7, column=9, id=23),
            ExpectedSymbol(SymbolType.NAME, "G1", line=7, column=12, id=24),
            ExpectedSymbol(SymbolType.DOT, ".", line=7, column=14),
            ExpectedSymbol(SymbolType.NAME, "I1", line=7, column=15, id=27),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=7, column=17),
            # A,, to G1.I2;
            ExpectedSymbol(SymbolType.NAME, "A", line=8, column=5, id=25),
            ExpectedSymbol(SymbolType.COMMA, ",", line=8, column=6),
            ExpectedSymbol(SymbolType.COMMA, ",", line=8, column=7),
            ExpectedSymbol(SymbolType.KEYWORD, "to", line=8, column=9, id=23),
            ExpectedSymbol(SymbolType.NAME, "G1", line=8, column=12, id=24),
            ExpectedSymbol(SymbolType.DOT, ".", line=8, column=14),
            ExpectedSymbol(SymbolType.NAME, "I2", line=8, column=15, id=28),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=8, column=17),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=9, column=1),
            # MONITORS section
            ExpectedSymbol(SymbolType.KEYWORD, "MONITORS", line=10, column=1, id=2),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=10, column=10),
            ExpectedSymbol(SymbolType.NAME, "G1", line=11, column=5, id=24),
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
            ExpectedSymbol(SymbolType.NAME, "corrupted", line=2, column=7, id=24),
            ExpectedSymbol(SymbolType.NUMBER, "123", line=2, column=17, value=123),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=2, column=26),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=3, column=1),
            ExpectedSymbol(SymbolType.NAME, "G1", line=4, column=1, id=25),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=4, column=4, id=14),
            ExpectedSymbol(SymbolType.KEYWORD, "NAND", line=4, column=7, id=4),
            ExpectedSymbol(SymbolType.KEYWORD, "with", line=4, column=12, id=16),
            ExpectedSymbol(SymbolType.UNSET, "", line=4, column=17),
            ExpectedSymbol(SymbolType.KEYWORD, "inputs", line=4, column=22, id=19),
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
            ExpectedSymbol(SymbolType.NAME, "G1", line=2, column=5, id=24),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=2, column=8, id=14),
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
            ExpectedSymbol(SymbolType.NAME, "G1", line=2, column=5, id=24),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=2, column=8, id=14),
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
            ExpectedSymbol(SymbolType.NAME, "G1", line=2, column=5, id=24),
            ExpectedSymbol(SymbolType.DOT, ".", line=2, column=7),
            ExpectedSymbol(SymbolType.NAME, "I1", line=2, column=8, id=25),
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
            ExpectedSymbol(SymbolType.NAME, "G1", line=2, column=5, id=24),
            ExpectedSymbol(SymbolType.COMMA, ",", line=2, column=7),
            ExpectedSymbol(SymbolType.NAME, "G2", line=2, column=9, id=25),
            ExpectedSymbol(SymbolType.COMMA, ",", line=2, column=11),
            ExpectedSymbol(SymbolType.COMMA, ",", line=2, column=12),
            ExpectedSymbol(SymbolType.NAME, "G3", line=2, column=14, id=26),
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
            ExpectedSymbol(SymbolType.NAME, "G1", line=2, column=5, id=24),
            ExpectedSymbol(SymbolType.UNSET, "", line=2, column=8),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=2, column=10, id=14),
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
            ExpectedSymbol(SymbolType.NAME, "orphan", line=4, column=1, id=24),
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
            ExpectedSymbol(SymbolType.NAME, "G1", line=2, column=5, id=24),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=2, column=8, id=14),
            ExpectedSymbol(SymbolType.KEYWORD, "DTYPE", line=2, column=11, id=8),
            ExpectedSymbol(SymbolType.KEYWORD, "with", line=2, column=17, id=16),
            ExpectedSymbol(SymbolType.UNSET, "", line=2, column=22),
            ExpectedSymbol(SymbolType.KEYWORD, "inputs", line=2, column=26, id=19),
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
            ExpectedSymbol(SymbolType.NAME, "G1", line=2, column=5, id=24),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=2, column=8, id=14),
            ExpectedSymbol(SymbolType.KEYWORD, "AND", line=2, column=11, id=3),
            ExpectedSymbol(SymbolType.KEYWORD, "with", line=2, column=15, id=16),
            ExpectedSymbol(SymbolType.NUMBER, "2", line=2, column=20, value=2),
            ExpectedSymbol(SymbolType.KEYWORD, "inputs", line=2, column=22, id=19),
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
            ExpectedSymbol(SymbolType.NAME, "S1", line=2, column=5, id=24),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=2, column=8, id=14),
            ExpectedSymbol(SymbolType.KEYWORD, "SWITCH", line=2, column=11, id=9),
            ExpectedSymbol(SymbolType.KEYWORD, "initial", line=2, column=18, id=17),
            ExpectedSymbol(SymbolType.KEYWORD, "value", line=2, column=26, id=18),
            ExpectedSymbol(SymbolType.NUMBER, "0", line=2, column=32, value=0),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=2, column=33),
            ExpectedSymbol(SymbolType.NAME, "C1", line=3, column=5, id=25),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=3, column=8, id=14),
            ExpectedSymbol(SymbolType.KEYWORD, "CLOCK", line=3, column=11, id=10),
            ExpectedSymbol(SymbolType.KEYWORD, "period", line=3, column=17, id=20),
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
            ExpectedSymbol(SymbolType.NAME, "A", line=2, column=5, id=24),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=2, column=7, id=14),
            ExpectedSymbol(SymbolType.KEYWORD, "SWITCH", line=2, column=10, id=9),
            ExpectedSymbol(SymbolType.KEYWORD, "initial", line=2, column=17, id=17),
            ExpectedSymbol(SymbolType.KEYWORD, "value", line=2, column=25, id=18),
            ExpectedSymbol(SymbolType.NUMBER, "1", line=2, column=31, value=1),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=2, column=32),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=3, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=4, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=4, column=13),
            ExpectedSymbol(SymbolType.NAME, "A", line=5, column=5, id=24),
            ExpectedSymbol(SymbolType.KEYWORD, "to", line=5, column=7, id=23),
            ExpectedSymbol(SymbolType.NAME, "G1", line=5, column=10, id=25),
            ExpectedSymbol(SymbolType.DOT, ".", line=5, column=12),
            ExpectedSymbol(SymbolType.NAME, "I1", line=5, column=13, id=26),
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
            ExpectedSymbol(SymbolType.NAME, "D1", line=2, column=5, id=24),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=2, column=8, id=14),
            ExpectedSymbol(SymbolType.KEYWORD, "DTYPE", line=2, column=11, id=8),
            ExpectedSymbol(SymbolType.KEYWORD, "with", line=2, column=17, id=16),
            ExpectedSymbol(SymbolType.KEYWORD, "inputs", line=2, column=22, id=19),
            ExpectedSymbol(SymbolType.NUMBER, "1", line=2, column=29, value=1),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=2, column=30),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=3, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=4, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=4, column=13),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=6, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "MONITORS", line=7, column=1, id=2),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=7, column=10),
            ExpectedSymbol(SymbolType.NAME, "D1", line=8, column=5, id=24),
            ExpectedSymbol(SymbolType.DOT, ".", line=8, column=7),
            ExpectedSymbol(SymbolType.NAME, "Q", line=8, column=8, id=25),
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
            ExpectedSymbol(SymbolType.NAME, "G1", line=2, column=5, id=24),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=2, column=8, id=14),
            ExpectedSymbol(SymbolType.KEYWORD, "XOR", line=2, column=11, id=7),
            ExpectedSymbol(SymbolType.KEYWORD, "with", line=2, column=15, id=16),
            ExpectedSymbol(SymbolType.NUMBER, "2", line=2, column=20, value=2),
            ExpectedSymbol(SymbolType.KEYWORD, "inputs", line=2, column=22, id=19),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=2, column=28),
            ExpectedSymbol(SymbolType.NAME, "S1", line=3, column=5, id=25),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=3, column=8, id=14),
            ExpectedSymbol(SymbolType.KEYWORD, "SWITCH", line=3, column=11, id=9),
            ExpectedSymbol(SymbolType.KEYWORD, "initial", line=3, column=18, id=17),
            ExpectedSymbol(SymbolType.KEYWORD, "value", line=3, column=26, id=18),
            ExpectedSymbol(SymbolType.NUMBER, "1", line=3, column=32, value=1),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=3, column=33),
            ExpectedSymbol(SymbolType.NAME, "S2", line=4, column=5, id=26),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=4, column=8, id=14),
            ExpectedSymbol(SymbolType.KEYWORD, "SWITCH", line=4, column=11, id=9),
            ExpectedSymbol(SymbolType.KEYWORD, "initial", line=4, column=18, id=17),
            ExpectedSymbol(SymbolType.KEYWORD, "value", line=4, column=26, id=18),
            ExpectedSymbol(SymbolType.NUMBER, "0", line=4, column=32, value=0),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=4, column=33),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=5, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=6, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=6, column=13),
            ExpectedSymbol(SymbolType.NAME, "S1", line=7, column=5, id=25),
            ExpectedSymbol(SymbolType.KEYWORD, "to", line=7, column=8, id=23),
            ExpectedSymbol(SymbolType.NAME, "G1", line=7, column=11, id=24),
            ExpectedSymbol(SymbolType.DOT, ".", line=7, column=13),
            ExpectedSymbol(SymbolType.NAME, "I1", line=7, column=14, id=27),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=7, column=16),
            ExpectedSymbol(SymbolType.NAME, "S2", line=8, column=5, id=26),
            ExpectedSymbol(SymbolType.KEYWORD, "to", line=8, column=8, id=23),
            ExpectedSymbol(SymbolType.NAME, "G1", line=8, column=11, id=24),
            ExpectedSymbol(SymbolType.DOT, ".", line=8, column=13),
            ExpectedSymbol(SymbolType.NAME, "I2", line=8, column=14, id=28),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=8, column=16),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=9, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "MONITORS", line=10, column=1, id=2),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=10, column=10),
            ExpectedSymbol(SymbolType.NAME, "G1", line=11, column=5, id=24),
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
            ExpectedSymbol(SymbolType.NAME, "G", line=4, column=1, id=24),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=4, column=8, id=14),
            ExpectedSymbol(SymbolType.KEYWORD, "NAND", line=4, column=11, id=4),
            ExpectedSymbol(SymbolType.KEYWORD, "with", line=7, column=1, id=16),
            ExpectedSymbol(SymbolType.NUMBER, "4", line=9, column=1, value=4),
            ExpectedSymbol(SymbolType.KEYWORD, "inputs", line=11, column=1, id=19),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=12, column=1),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=14, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=16, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=16, column=13),
            ExpectedSymbol(SymbolType.NAME, "A", line=18, column=1, id=25),
            ExpectedSymbol(SymbolType.KEYWORD, "to", line=23, column=1, id=23),
            ExpectedSymbol(SymbolType.NAME, "B", line=25, column=1, id=26),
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
            ExpectedSymbol(SymbolType.NAME, "S1", line=2, column=9, id=24),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=2, column=17, id=14),
            ExpectedSymbol(SymbolType.KEYWORD, "SWITCH", line=2, column=25, id=9),
            ExpectedSymbol(SymbolType.KEYWORD, "with", line=3, column=9, id=16),
            ExpectedSymbol(SymbolType.KEYWORD, "initial", line=3, column=17, id=17),
            ExpectedSymbol(SymbolType.KEYWORD, "value", line=3, column=27, id=18),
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
            ExpectedSymbol(SymbolType.NAME, "A", line=2, column=5, id=24),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=2, column=7, id=14),
            ExpectedSymbol(SymbolType.KEYWORD, "SWITCH", line=2, column=10, id=9),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=2, column=16),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=3, column=1),
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=4, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=5, column=1),
            ExpectedSymbol(SymbolType.NAME, "A", line=8, column=4, id=24),
            ExpectedSymbol(SymbolType.KEYWORD, "to", line=10, column=4, id=23),
            ExpectedSymbol(SymbolType.NAME, "B", line=12, column=4, id=25),
            ExpectedSymbol(SymbolType.DOT, ".", line=12, column=5),
            ExpectedSymbol(SymbolType.NAME, "I1", line=12, column=6, id=26),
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


# ---------------------------------------------------------------------------
# SIGGEN and RC scanning
# ---------------------------------------------------------------------------


def test_scanner_rc_declaration_symbols():
    """An RC declaration lexes into the exact expected keyword/number symbols."""
    result = (
        CircuitBuilder()
        .devices("    R1 is RC with delay 5;")
        .connections("")
        .monitors("")
        .scan()
    )

    result.assert_symbols(
        [
            ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", line=1, column=1, id=0),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=1, column=9),
            ExpectedSymbol(SymbolType.NAME, "R1", line=2, column=5, id=24),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=2, column=8, id=14),
            ExpectedSymbol(SymbolType.KEYWORD, "RC", line=2, column=11, id=11),
            ExpectedSymbol(SymbolType.KEYWORD, "with", line=2, column=14, id=16),
            ExpectedSymbol(SymbolType.KEYWORD, "delay", line=2, column=19, id=21),
            ExpectedSymbol(SymbolType.NUMBER, "5", line=2, column=25, value=5),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=2, column=26),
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


def test_scanner_siggen_declaration_symbols_keep_leading_zero():
    """A SIGGEN bit sequence lexes as one NUMBER whose raw keeps leading zeros.

    The parser builds the device from the raw string, so "01011" must not be
    collapsed to its numeric value 1011.
    """
    result = (
        CircuitBuilder()
        .devices("    SG is SIGGEN with sequence 01011;")
        .connections("")
        .monitors("")
        .scan()
    )

    result.assert_symbols(
        [
            ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", line=1, column=1, id=0),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=1, column=9),
            ExpectedSymbol(SymbolType.NAME, "SG", line=2, column=5, id=24),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=2, column=8, id=14),
            ExpectedSymbol(SymbolType.KEYWORD, "SIGGEN", line=2, column=11, id=12),
            ExpectedSymbol(SymbolType.KEYWORD, "with", line=2, column=18, id=16),
            ExpectedSymbol(SymbolType.KEYWORD, "sequence", line=2, column=23, id=22),
            ExpectedSymbol(SymbolType.NUMBER, "01011", line=2, column=32, value=1011),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=2, column=37),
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


def test_scanner_all_zero_siggen_sequence():
    """An all-zero sequence keeps every zero in raw while its value is 0."""
    result = (
        CircuitBuilder()
        .devices("S is SIGGEN with sequence 0000;")
        .connections("")
        .monitors("")
        .scan()
    )

    result.assert_errors([])
    numbers = [s for s in result.symbols if s.type == SymbolType.NUMBER]
    assert len(numbers) == 1
    assert numbers[0].raw == "0000"
    assert numbers[0].value == 0


def test_scanner_rc_siggen_lookalike_names_are_names():
    """Names that merely resemble RC/SIGGEN keywords lex as NAME symbols."""
    result = (
        CircuitBuilder()
        .devices("RCX, SIGGEN2 are RC with delay 7;")
        .connections("")
        .monitors("")
        .scan()
    )

    result.assert_errors([])
    by_raw = {s.raw: s for s in result.symbols}
    assert by_raw["RCX"].type == SymbolType.NAME
    assert by_raw["SIGGEN2"].type == SymbolType.NAME
    assert by_raw["RC"].type == SymbolType.KEYWORD
    assert by_raw["delay"].type == SymbolType.KEYWORD


def test_scanner_siggen_malicious_sequence_with_letters():
    """A bitstream glued to letters (01a01) raises a scanner error."""
    result = (
        CircuitBuilder()
        .devices("S is SIGGEN with sequence 01a01;")
        .connections("")
        .monitors("")
        .scan()
    )

    result.assert_errors(
        [
            ExpectedError(
                ErrorType.NUMBER_FOLLOWED_BY_UNEXPECTED_TOKEN, (2, 29), None
            )
        ]
    )


def test_scanner_siggen_malicious_negative_sequence():
    """A negative bitstream (-0101) raises INVALID_CHARACTER for the minus."""
    result = (
        CircuitBuilder()
        .devices("S is SIGGEN with sequence -0101;")
        .connections("")
        .monitors("")
        .scan()
    )

    result.assert_errors([ExpectedError(ErrorType.INVALID_CHARACTER, (2, 27), None)])


def test_scanner_rc_malicious_delay_with_underscore():
    """A delay written 5_0 raises NUMBER_FOLLOWED_BY_UNEXPECTED_TOKEN."""
    result = (
        CircuitBuilder()
        .devices("R is RC with delay 5_0;")
        .connections("")
        .monitors("")
        .scan()
    )

    result.assert_errors(
        [
            ExpectedError(
                ErrorType.NUMBER_FOLLOWED_BY_UNEXPECTED_TOKEN, (2, 21), None
            )
        ]
    )


def test_scanner_siggen_sequence_split_by_space():
    """A sequence broken by a space lexes as two NUMBER symbols (no error).

    Rejecting the second number is the parser's job; the scanner must simply
    deliver both symbols with their raw strings intact.
    """
    result = (
        CircuitBuilder()
        .devices("S is SIGGEN with sequence 01 01;")
        .connections("")
        .monitors("")
        .scan()
    )

    result.assert_errors([])
    numbers = [s for s in result.symbols if s.type == SymbolType.NUMBER]
    assert [(n.raw, n.line, n.column) for n in numbers] == [
        ("01", 2, 27),
        ("01", 2, 30),
    ]


def test_scanner_rc_malicious_decimal_delay():
    """A decimal delay (0.5) lexes as NUMBER, DOT, NUMBER without scanner errors."""
    result = (
        CircuitBuilder()
        .devices("R is RC with delay 0.5;")
        .connections("")
        .monitors("")
        .scan()
    )

    result.assert_errors([])
    tail = [
        (s.type, s.raw)
        for s in result.symbols
        if s.line == 2 and s.column >= 20 and s.type != SymbolType.SEMICOLON
    ]
    assert tail == [
        (SymbolType.NUMBER, "0"),
        (SymbolType.DOT, "."),
        (SymbolType.NUMBER, "5"),
    ]


def test_scanner_siggen_huge_sequence():
    """A 2000-bit SIGGEN sequence lexes as a single NUMBER with raw preserved."""
    bits = "01" * 1000
    result = (
        CircuitBuilder()
        .devices(f"S is SIGGEN with sequence {bits};")
        .connections("")
        .monitors("")
        .scan()
    )

    result.assert_errors([])
    numbers = [s for s in result.symbols if s.type == SymbolType.NUMBER]
    assert len(numbers) == 1
    assert numbers[0].raw == bits
    assert numbers[0].value == int(bits)


# ---------------------------------------------------------------------------
# Scanner coverage: brace/section edge cases and defensive helper branches
# ---------------------------------------------------------------------------


def test_scanner_unclosed_brace_before_next_section():
    """A section header inside an open brace raises UNCLOSED_OPEN_BRACE."""
    result = (
        CircuitBuilder()
        .write("DEVICES {")
        .write("CONNECTIONS {")
        .write("}")
        .write("MONITORS {")
        .write("}")
        .scan()
    )

    result.assert_errors([ExpectedError(ErrorType.UNCLOSED_OPEN_BRACE, (2, 1), None)])


def test_scanner_close_brace_right_after_header():
    """A '}' straight after a section header raises UNEXPECTED_CLOSE_BRACE."""
    result = CircuitBuilder().write("DEVICES }").scan()

    result.assert_errors(
        [
            ExpectedError(ErrorType.UNEXPECTED_CLOSE_BRACE, (1, 9), None),
            ExpectedError(ErrorType.EXPECTED_OPEN_BRACE_AFTER_HEADER, (1, 10), None),
            ExpectedError(ErrorType.MISSING_REQUIRED_SECTION, (1, 10), None),
        ]
    )


def test_scanner_eof_right_after_section_header():
    """EOF straight after a header raises EXPECTED_OPEN_BRACE_AFTER_HEADER."""
    result = (
        CircuitBuilder()
        .write("DEVICES {")
        .write("}")
        .write("CONNECTIONS {")
        .write("}")
        .write("MONITORS")
        .scan()
    )

    result.assert_errors(
        [ExpectedError(ErrorType.EXPECTED_OPEN_BRACE_AFTER_HEADER, (5, 9), None)]
    )


def _make_raw_scanner(source: str):
    """Build a Scanner over literal source text, for white-box helper tests."""
    import tempfile

    from errors import Errors
    from lang.names import Names
    from lang.scanner import Scanner

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".txt", delete=False, encoding="utf-8"
    ) as f:
        f.write(source)
        path = f.name
    errors = Errors()
    return Scanner(path, Names(), errors), errors


def test_scanner_defensive_read_helpers_at_eof():
    """_read_name/_read_number at EOF raise their unexpected-EOF errors.

    get_symbol never calls these helpers at EOF (it emits an EOF symbol
    first), so the guards are exercised directly.
    """
    scanner, errors = _make_raw_scanner("")

    assert scanner._read_name() == ""
    assert scanner._read_number() == (-1, "")
    assert scanner._current_char() == ""
    assert scanner._advance() == ""

    err_types = [e.error_type for e in errors._scanner_errors]
    assert err_types == [
        ErrorType.UNEXPECTED_EOF_NAME,
        ErrorType.UNEXPECTED_EOF_NUMBER,
    ]


def test_scanner_symbol_repr():
    """Symbol.__repr__ includes the type, raw string, and position."""
    result = CircuitBuilder().devices("R is RC with delay 5;").scan()
    text = repr(result.symbols[0])
    assert "KEYWORD" in text
    assert "'DEVICES'" in text
    assert "line=1" in text


def test_scanner_defensive_read_helpers_wrong_start():
    """_read_name on a digit and _read_number on a letter raise errors."""
    from lang.scanner import Symbol

    scanner, errors = _make_raw_scanner("5x")
    assert scanner._read_name() == ""

    # _read_name_symbol returns early when the name read fails
    scanner_b, errors_b = _make_raw_scanner("5x")
    symbol_b = Symbol()
    scanner_b._read_name_symbol(symbol_b)
    assert symbol_b.type == SymbolType.UNSET
    assert [e.error_type for e in errors_b._scanner_errors] == [
        ErrorType.NAME_MUST_START_WITH_LETTER
    ]

    scanner2, errors2 = _make_raw_scanner("x5")
    assert scanner2._read_number() == (-1, "")

    # _read_number_symbol leaves the symbol UNSET when the read fails
    scanner3, _errors3 = _make_raw_scanner("x5")
    symbol = Symbol()
    scanner3._read_number_symbol(symbol)
    assert symbol.type == SymbolType.UNSET

    assert [e.error_type for e in errors._scanner_errors] == [
        ErrorType.NAME_MUST_START_WITH_LETTER
    ]
    assert [e.error_type for e in errors2._scanner_errors] == [
        ErrorType.NUMBER_MUST_START_WITH_DIGIT
    ]


def test_scanner_defensive_punctuation_fallbacks():
    """_read_punctuation_symbol covers the '_' and catch-all branches."""
    from lang.scanner import Symbol

    # A name may not start with an underscore
    scanner, errors = _make_raw_scanner("_x")
    symbol = Symbol()
    scanner._read_punctuation_symbol(symbol)
    assert [e.error_type for e in errors._scanner_errors] == [
        ErrorType.NAME_MUST_START_WITH_LETTER
    ]

    # A letter is never punctuation: the catch-all raises INVALID_CHARACTER
    scanner2, errors2 = _make_raw_scanner("x")
    symbol2 = Symbol()
    scanner2._read_punctuation_symbol(symbol2)
    assert [e.error_type for e in errors2._scanner_errors] == [
        ErrorType.INVALID_CHARACTER
    ]

    # An invalid character makes _advance error out and return ""
    scanner3, errors3 = _make_raw_scanner("@")
    symbol3 = Symbol()
    scanner3._read_punctuation_symbol(symbol3)
    assert symbol3.raw == ""
    assert [e.error_type for e in errors3._scanner_errors] == [
        ErrorType.INVALID_CHARACTER
    ]
