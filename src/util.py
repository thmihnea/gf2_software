"""
ASCII character classification utilities.

Using Python's built-in str.isalpha(), str.isdigit(), str.isalnum(), and
str.isspace() is Unicode-aware and would accept characters outside the ASCII
range defined by the EBNF (letters A-Z / a-z, digits 0-9). These helpers
restrict classification to those exact ranges.
"""


def is_ascii_alpha(c: str) -> bool:
    """Return True iff c is an ASCII letter (A-Z or a-z)."""
    return "A" <= c <= "Z" or "a" <= c <= "z"


def is_ascii_digit(c: str) -> bool:
    """Return True iff c is an ASCII decimal digit (0-9)."""
    return "0" <= c <= "9"


def is_ascii_alnum(c: str) -> bool:
    """Return True iff c is an ASCII letter or decimal digit."""
    return is_ascii_alpha(c) or is_ascii_digit(c)


def is_ascii_space(c: str) -> bool:
    """Return True iff c is an ASCII whitespace character."""
    return c in " \t\n\r\f\v"
