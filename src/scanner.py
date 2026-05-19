"""
Read the circuit definition file and translate the characters into symbols.

Used in the Logic Simulator project to read the characters in the definition
file and translate them into symbols that are usable by the parser.

Classes
-------
Scanner - reads definition file and translates characters into symbols.
Symbol - encapsulates a symbol and stores its properties.
"""

from typing import Optional


class Symbol:
    """
    Encapsulate a symbol and store its properties.

    Parameters
    ----------
    No parameters.

    Public methods
    --------------
    No public methods.
    """

    KEYWORD = 0
    NAME = 1
    NUMBER = 2
    COMMA = 3
    SEMICOLON = 4
    OPEN_CURLY = 5
    CLOSE_CURLY = 6
    DOT = 7
    EOF = 8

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
        self.type: int = 0
        self.id: int = 0
        self.line: int = 0
        self.column: int = 0
        self.value: Optional[int] = None
        self.raw: str = ""

    def __repr__(self) -> str:
        """Return a string representation of the symbol for debugging."""
        return (
            f"Symbol(type={self.type}, raw={self.raw!r}, "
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

    Public methods
    -------------
    get_symbol(self): Translates the next sequence of characters into a symbol
                      and returns the symbol.
    """

    def __init__(self, path, names):
        """Open specified file and initialise reserved words and IDs."""

    def get_symbol(self):
        """Translate the next sequence of characters into a symbol."""
