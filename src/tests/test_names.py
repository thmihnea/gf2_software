"""Unit tests for the Names class."""

import pytest

from lang.names import Names


def test_names_query_invalid_type():
    """Check that query() raises TypeError for a non‑string argument."""
    n = Names()
    with pytest.raises(TypeError):
        n.query(42)


def test_names_query_empty_string():
    """Check that query() raises ValueError for an empty string."""
    n = Names()
    with pytest.raises(ValueError):
        n.query("")


def test_names_lookup_non_list():
    """Check that lookup() raises TypeError for a non‑list argument."""
    n = Names()
    with pytest.raises(TypeError):
        n.lookup("not_a_list")


def test_names_lookup_non_string_elements():
    """Check that lookup() raises TypeError for list with non‑string elements."""
    n = Names()
    with pytest.raises(TypeError):
        n.lookup(["valid", 123])


def test_names_lookup_empty_string_element():
    """Check that lookup() raises TypeError for list with an empty string."""
    n = Names()
    with pytest.raises(TypeError):
        n.lookup(["valid", ""])


def test_names_get_name_string_invalid_type():
    """Check that get_name_string() raises TypeError for non‑integer input."""
    n = Names()
    with pytest.raises(TypeError):
        n.get_name_string("not_an_int")


def test_names_get_name_string_negative_id():
    """Check that get_name_string() raises ValueError for a negative id."""
    n = Names()
    with pytest.raises(ValueError):
        n.get_name_string(-1)


def test_names_get_name_string_nonexistent():
    """Check that get_name_string() returns None for a nonexistent id."""
    n = Names()
    assert n.get_name_string(999) is None


def test_names_query_nonexistent():
    """Check that query() returns None for a name not present."""
    n = Names()
    assert n.query("nonexistent") is None


def test_names_lookup_adds_new_names():
    """Verify lookup() adds new names and returns sequential IDs."""
    n = Names()
    ids = n.lookup(["a", "b"])
    assert ids == [0, 1]
    assert n.query("a") == 0
    assert n.get_name_string(1) == "b"


def test_names_lookup_existing_and_duplicates():
    """Check that lookup() handles duplicates and already existing names correctly."""
    n = Names()
    ids1 = n.lookup(["a", "b"])
    assert ids1 == [0, 1]

    ids2 = n.lookup(["b", "c", "b", "a"])
    assert ids2 == [1, 2, 1, 0]

    assert n.get_name_string(3) is None


def test_names_lookup_empty_list():
    """Check that lookup() returns an empty list when given an empty list."""
    n = Names()
    assert n.lookup([]) == []


def test_names_lookup_partial_state_mutation():
    """Check that valid names before a TypeError are still added to the system."""
    n = Names()
    with pytest.raises(TypeError):
        n.lookup(["valid", 123])

    assert n.query("valid") == 0
