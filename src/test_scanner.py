"""Test the scanner module using the circuit.txt harness."""

from errors import ErrorType
from harness import CircuitBuilder, ExpectedError, ExpectedSymbol
from scanner import SymbolType


def test_circuit_txt():
    """Symbols and errors produced by the circuit.txt input match exactly."""
    result = (
        CircuitBuilder()
        .devices(
            "    G1 is NAND with -2 inputs;\n"
            "    A is SWITCH initialised to 1;\n"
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
            # A is SWITCH initialised to 1;
            ExpectedSymbol(SymbolType.NAME, "A", line=3, column=5, id=20),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=3, column=7, id=11),
            ExpectedSymbol(SymbolType.KEYWORD, "SWITCH", line=3, column=10, id=9),
            ExpectedSymbol(SymbolType.NAME, "initialised", line=3, column=17, id=21),
            ExpectedSymbol(SymbolType.KEYWORD, "to", line=3, column=29, id=18),
            ExpectedSymbol(SymbolType.NUMBER, "1", line=3, column=32, value=1),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=3, column=33),
            # CLK is CLOCK with period 2;
            ExpectedSymbol(SymbolType.NAME, "CLK", line=4, column=5, id=22),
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
            ExpectedSymbol(SymbolType.NAME, "CLK", line=7, column=5, id=22),
            ExpectedSymbol(SymbolType.KEYWORD, "to", line=7, column=9, id=18),
            ExpectedSymbol(SymbolType.NAME, "G1", line=7, column=12, id=19),
            ExpectedSymbol(SymbolType.DOT, ".", line=7, column=14),
            ExpectedSymbol(SymbolType.NAME, "I1", line=7, column=15, id=23),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=7, column=17),
            # A,, to G1.I2;
            ExpectedSymbol(SymbolType.NAME, "A", line=8, column=5, id=20),
            ExpectedSymbol(SymbolType.COMMA, ",", line=8, column=6),
            ExpectedSymbol(SymbolType.COMMA, ",", line=8, column=7),
            ExpectedSymbol(SymbolType.KEYWORD, "to", line=8, column=9, id=18),
            ExpectedSymbol(SymbolType.NAME, "G1", line=8, column=12, id=19),
            ExpectedSymbol(SymbolType.DOT, ".", line=8, column=14),
            ExpectedSymbol(SymbolType.NAME, "I2", line=8, column=15, id=24),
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
    """Several errors collected from different sections."""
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
