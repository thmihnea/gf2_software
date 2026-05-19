"""
Map variable names and string names to unique integers.

Used in the Logic Simulator project. Most of the modules in the project
use this module either directly or indirectly.

Classes
-------
Names - maps variable names and string names to unique integers.
"""
from typing import Dict, List, Optional


class Names:
    """
    Map variable names and string names to unique integers.

    This class deals with storing grammatical keywords and user-defined words,
    and their corresponding name IDs, which are internal indexing integers. It
    provides functions for looking up either the name ID or the name string.
    It also keeps track of the number of error codes defined by other classes,
    and allocates new, unique error codes on demand.

    Parameters
    ----------
    No parameters.

    Public methods
    -------------
    unique_error_codes(self, num_error_codes): Returns a list of unique integer
                                               error codes.

    query(self, name_string): Returns the corresponding name ID for the
                        name string. Returns None if the string is not present.

    lookup(self, name_string_list): Returns a list of name IDs for each
                        name string. Adds a name if not already present.

    get_name_string(self, name_id): Returns the corresponding name string for
                        the name ID. Returns None if the ID is not present.
    """

    def __init__(self) -> None:
        """Initialise names list."""
        self._error_code_count: int = 0  # how many error codes have been declared

        # We use a bi-directional way of storing the mappings.
        # These allow for O(1) lookup at the cost of a bit
        # more memory.
        self._name_to_id: Dict[str, int] = {}
        self._id_to_name: Dict[int, str] = {}
        self._next_id: int = 0

    def unique_error_codes(self, num_error_codes: int) -> range:
        """Return a list of unique integer error codes."""
        if not isinstance(num_error_codes, int):
            raise TypeError("Expected num_error_codes to be an integer.")
        self._error_code_count += num_error_codes
        return range(self._error_code_count - num_error_codes,
                     self._error_code_count)

    def query(self, name_string: str) -> Optional[int]:
        """
        Return the corresponding name ID for name_string.

        If the name string is not present in the names list, return None.
        """
        if not isinstance(name_string, str):
            raise TypeError("Expected name_string to be a string.")
        if not name_string:
            raise ValueError("The input must not be empty.")
        return self._name_to_id.get(name_string, None)

    def lookup(self, name_string_list: List[str]) -> List[int]:
        """
        Return a list of name IDs for each name string in name_string_list.

        If the name string is not present in the names list, add it.
        """
        if not isinstance(name_string_list, list):
            raise TypeError("Expected name_string_list to be a list.")

        ids: List = []
        for name in name_string_list:
            if not isinstance(name, str) or not name:
                raise TypeError("Each name must be a non-empty string.")
            if name not in self._name_to_id:
                # If the name does not exist, assign it to
                # the the next free ID.
                self._name_to_id[name] = self._next_id
                self._id_to_name[self._next_id] = name

                # Increment the next ID at the end.
                self._next_id += 1

            # Add the resulting or newly assigned ID
            # to the list.
            ids.append(self._name_to_id[name])
        return ids

    def get_name_string(self, name_id: int) -> Optional[str]:
        """
        Return the corresponding name string for name_id.

        If the name_id is not an index in the names list, return None.
        """
        if not isinstance(name_id, int):
            raise TypeError("Expected name_id to be an integer.")

        # We do not allow negative IDs.
        if name_id < 0:
            raise ValueError("Expected name_id to be a non-negative integer.")
        return self._id_to_name.get(name_id, None)
