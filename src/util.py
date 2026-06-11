"""
This is a utility module. Contains various useful methods.

The ASCII methods are used instead of the basic Python
methods for alphanumeric checks. This is because certain
characters such as ă are allowed by Python. Not
allowed in our language.
"""

import os
import sys


def resource_path(*relative_parts: str) -> str:
    """Return an absolute path to a bundled data file.

    Works both when running from source (resolved relative to the ``src``
    directory) and when frozen by PyInstaller, which unpacks bundled data
    files into a temporary directory exposed as ``sys._MEIPASS``.
    """
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base = sys._MEIPASS  # pyright: ignore[reportAttributeAccessIssue]
    else:
        # This file lives in the ``src`` directory.
        base = os.path.dirname(os.path.abspath(__file__))

    return os.path.join(base, *relative_parts)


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
