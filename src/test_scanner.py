"""Test the scanner module using the circuit.txt harness."""

from errors import ErrorType
from harness import CircuitBuilder, ExpectedSymbol, ExpectedError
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
            # DEVICES section header
            ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", line=1, column=1, id=0),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=1, column=9),
            # G1 is NAND with -2 inputs;
            ExpectedSymbol(SymbolType.NAME, "G1", line=2, column=5, id=26),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=2, column=8, id=18),
            ExpectedSymbol(SymbolType.KEYWORD, "NAND", line=2, column=11, id=4),
            ExpectedSymbol(SymbolType.KEYWORD, "with", line=2, column=16, id=20),
            # '-' is invalid → UNSET symbol, '2' consumed by skip_to_next_token
            ExpectedSymbol(SymbolType.UNSET, "", line=2, column=21),
            ExpectedSymbol(SymbolType.KEYWORD, "inputs", line=2, column=24, id=23),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=2, column=30),
            # A is SWITCH initialised to 1;
            ExpectedSymbol(SymbolType.NAME, "A", line=3, column=5, id=27),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=3, column=7, id=18),
            ExpectedSymbol(SymbolType.KEYWORD, "SWITCH", line=3, column=10, id=9),
            # 'initialised' is not a keyword → NAME
            ExpectedSymbol(SymbolType.NAME, "initialised", line=3, column=17, id=28),
            ExpectedSymbol(SymbolType.KEYWORD, "to", line=3, column=29, id=25),
            ExpectedSymbol(SymbolType.NUMBER, "1", line=3, column=32, value=1),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=3, column=33),
            # CLK is CLOCK with period 2;
            ExpectedSymbol(SymbolType.KEYWORD, "CLK", line=4, column=5, id=15),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=4, column=9, id=18),
            ExpectedSymbol(SymbolType.KEYWORD, "CLOCK", line=4, column=12, id=10),
            ExpectedSymbol(SymbolType.KEYWORD, "with", line=4, column=18, id=20),
            ExpectedSymbol(SymbolType.KEYWORD, "period", line=4, column=23, id=24),
            ExpectedSymbol(SymbolType.NUMBER, "2", line=4, column=30, value=2),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=4, column=31),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=5, column=1),
            # CONNECTIONS section header
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=6, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=6, column=13),
            # CLK to G1.I1;
            ExpectedSymbol(SymbolType.KEYWORD, "CLK", line=7, column=5, id=15),
            ExpectedSymbol(SymbolType.KEYWORD, "to", line=7, column=9, id=25),
            ExpectedSymbol(SymbolType.NAME, "G1", line=7, column=12, id=26),
            ExpectedSymbol(SymbolType.DOT, ".", line=7, column=14),
            ExpectedSymbol(SymbolType.NAME, "I1", line=7, column=15, id=29),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=7, column=17),
            # A,, to G1.I2;
            ExpectedSymbol(SymbolType.NAME, "A", line=8, column=5, id=27),
            ExpectedSymbol(SymbolType.COMMA, ",", line=8, column=6),
            # Second comma triggers CONSECUTIVE_COMMAS
            ExpectedSymbol(SymbolType.COMMA, ",", line=8, column=7),
            ExpectedSymbol(SymbolType.KEYWORD, "to", line=8, column=9, id=25),
            ExpectedSymbol(SymbolType.NAME, "G1", line=8, column=12, id=26),
            ExpectedSymbol(SymbolType.DOT, ".", line=8, column=14),
            ExpectedSymbol(SymbolType.NAME, "I2", line=8, column=15, id=30),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=8, column=17),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=9, column=1),
            # MONITORS section header
            ExpectedSymbol(SymbolType.KEYWORD, "MONITORS", line=10, column=1, id=2),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=10, column=10),
            # G1;{
            ExpectedSymbol(SymbolType.NAME, "G1", line=11, column=5, id=26),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=11, column=7),
            # '{' while already inside MONITORS block → NESTED_OPEN_BRACE
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=11, column=8),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=12, column=1),
            ExpectedSymbol(SymbolType.EOF, "", line=12, column=1),
        ]
    )

    result.assert_errors(
        [
            # '-' is not a valid character
            ExpectedError(ErrorType.INVALID_CHARACTER, line=2, column=21),
            # Double comma in 'A,,'
            ExpectedError(ErrorType.CONSECUTIVE_COMMAS, line=8, column=7),
            # '{' nested inside the already-open MONITORS block
            ExpectedError(ErrorType.NESTED_OPEN_BRACE, line=11, column=8),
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
            # DEVICES section header
            ExpectedSymbol(SymbolType.KEYWORD, "DEVICES", line=1, column=1, id=0),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=1, column=9),
            # __corrupted: each leading '_' triggers NAME_MUST_START_WITH_LETTER
            ExpectedSymbol(SymbolType.UNSET, "_", line=2, column=5),
            ExpectedSymbol(SymbolType.UNSET, "_", line=2, column=6),
            ExpectedSymbol(SymbolType.NAME, "corrupted", line=2, column=7, id=26),
            # 123symbol: letter suffix after number → NUMBER_FOLLOWED_BY_UNEXPECTED_TOKEN
            ExpectedSymbol(SymbolType.NUMBER, "123", line=2, column=17, value=123),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=2, column=26),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=3, column=1),
            # G1 is NAND with ---- inputs; — all outside any section → TOKEN_OUTSIDE_SCOPE
            ExpectedSymbol(SymbolType.NAME, "G1", line=4, column=1, id=27),
            ExpectedSymbol(SymbolType.KEYWORD, "is", line=4, column=4, id=18),
            ExpectedSymbol(SymbolType.KEYWORD, "NAND", line=4, column=7, id=4),
            ExpectedSymbol(SymbolType.KEYWORD, "with", line=4, column=12, id=20),
            # '----': first '-' is INVALID_CHARACTER, rest skipped
            ExpectedSymbol(SymbolType.UNSET, "", line=4, column=17),
            ExpectedSymbol(SymbolType.KEYWORD, "inputs", line=4, column=22, id=23),
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=4, column=28),
            # CONNECTIONS section header
            ExpectedSymbol(SymbolType.KEYWORD, "CONNECTIONS", line=5, column=1, id=1),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=5, column=13),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=7, column=1),
            # ';' outside any section → TOKEN_OUTSIDE_SCOPE
            ExpectedSymbol(SymbolType.SEMICOLON, ";", line=8, column=1),
            # MONITORS section header
            ExpectedSymbol(SymbolType.KEYWORD, "MONITORS", line=9, column=1, id=2),
            ExpectedSymbol(SymbolType.OPEN_CURLY, "{", line=9, column=10),
            ExpectedSymbol(SymbolType.CLOSE_CURLY, "}", line=11, column=1),
            ExpectedSymbol(SymbolType.EOF, "", line=11, column=1),
        ]
    )

    result.assert_errors(
        [
            # '__' — each underscore is not a valid name start
            ExpectedError(ErrorType.NAME_MUST_START_WITH_LETTER, line=2, column=5),
            ExpectedError(ErrorType.NAME_MUST_START_WITH_LETTER, line=2, column=6),
            # '123symbol' — letter immediately follows number
            ExpectedError(
                ErrorType.NUMBER_FOLLOWED_BY_UNEXPECTED_TOKEN, line=2, column=20
            ),
            # 'G1 is NAND with' — all outside scope after DEVICES closed
            ExpectedError(ErrorType.TOKEN_OUTSIDE_SCOPE, line=4, column=1),
            ExpectedError(ErrorType.TOKEN_OUTSIDE_SCOPE, line=4, column=4),
            ExpectedError(ErrorType.TOKEN_OUTSIDE_SCOPE, line=4, column=7),
            ExpectedError(ErrorType.TOKEN_OUTSIDE_SCOPE, line=4, column=12),
            # '----' — first '-' is invalid, rest of dashes skipped
            ExpectedError(ErrorType.INVALID_CHARACTER, line=4, column=17),
            # 'inputs' and ';' still outside scope
            ExpectedError(ErrorType.TOKEN_OUTSIDE_SCOPE, line=4, column=22),
            ExpectedError(ErrorType.TOKEN_OUTSIDE_SCOPE, line=4, column=28),
            # ';' between CONNECTIONS and MONITORS
            ExpectedError(ErrorType.TOKEN_OUTSIDE_SCOPE, line=8, column=1),
        ]
    )
