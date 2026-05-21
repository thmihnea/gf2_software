"""
This is a utility module. Contains various useful methods.

The ASCII methods are used instead of the basic Python
methods for alphanumeric checks. This is because certain
characters such as ă are allowed by Python. Not
allowed in our language.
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
