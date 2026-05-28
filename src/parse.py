"""Parse the definition file and build the logic network.

Used in the Logic Simulator project to analyse the syntactic and semantic
correctness of the symbols received from the scanner and then builds the
logic network.

Classes
-------
Parser - parses the definition file and builds the logic network.
"""

from typing import Any


from devices import Devices
from errors import ErrorType, Errors
from monitors import Monitors
from names import Names
from network import Network
from scanner import Scanner, Symbol, SymbolType

class Parser:
    """Parse the definition file and build the logic network.

    The parser deals with error handling. It analyses the syntactic and
    semantic correctness of the symbols it receives from the scanner, and
    then builds the logic network. If there are errors in the definition file,
    the parser detects this and tries to recover from it, giving helpful
    error messages.

    Parameters
    ----------
    names: instance of the names.Names() class.
    devices: instance of the devices.Devices() class.
    network: instance of the network.Network() class.
    monitors: instance of the monitors.Monitors() class.
    scanner: instance of the scanner.Scanner() class.
    errors: instance of the errors.Errors() class.

    Public methods
    --------------
    parse_network(self): Parses the circuit definition file.
    """

    def __init__(
        self,
        names: Names,
        devices: Devices,
        network: Network,
        monitors: Monitors,
        scanner: Scanner,
        errors: Errors,
    ):
        """Initialise constants."""
        self._names: Names = names
        self._devices: Devices = devices
        self._network: Network = network
        self._monitors: Monitors = monitors
        self._scanner: Scanner = scanner
        self._errors: Errors = errors
        
        self._initialised_device_ids: set[int] = set()
    
    @staticmethod
    def _validate_symbol(ch: Symbol, expected_type: SymbolType | None, expected_id: int | None) -> bool:
        """Simple validator to check if a symbol is what is expected."""

        if expected_type is not None and ch.type != expected_type:
            return False
        
        if expected_id is not None and ch.type != expected_id:
            return False
            
        return True
    
    def _parse_device_initialiser_string(self, expected_symbol_data: list[tuple[SymbolType | None, int | None]]) -> list[int] | None:
        """
        Parse and validate a device initialiser string, such as "with initial value 4;", and return the numbers within.
        Each item in expected_symbol must be (expected_type, expected_id). expected_id should be None for numbers. 
        Only use this method for keywords, punctuation and numbers.
        
        Returns a list of all numerical parameters specified in order of appearance. 
        If a syntax error occurs, that is raised directly and a None is returned instead.
        """

        nums = []

        for (expected_type, expected_id) in expected_symbol_data:
            ch = self._scanner.get_symbol()
            if not self._validate_symbol(ch, expected_type, expected_id):
                # raise syntax error here: expected ..., actual ...
                return None
            
            if ch.type == SymbolType.NUMBER:
                assert ch.value is not None
                nums.append(ch.value)
        
        return nums
    
    def _parse_devices_line(self):
        ch = self._scanner.get_symbol()
        
        if ch.type != SymbolType.NAME:
            # TO-DO: raise syntax error: expected name
            pass # return ...
        
        # removed: handled in devices
        #if ch.id in self._initialised_device_ids:
        #    # TO-DO: Semantic error: duplicate device initialisation
        #    pass # return ...
        
        assert ch.id is not None
        new_device_ids = [ch.id]
        
        ch = self._scanner.get_symbol()
        while ch.type == SymbolType.COMMA:
            ch = self._scanner.get_symbol()
            if ch.type != SymbolType.NAME:
                # TO-DO: raise syntax error: expected name
                pass # return ...
            
            assert ch.id is not None
            new_device_ids.append(ch.id)
            
            ch = self._scanner.get_symbol()

        if ch.type != SymbolType.KEYWORD or (ch.id != self._scanner.IS_ID and ch.id != self._scanner.ARE_ID):
            # TO-DO: raise syntax error: expected is/are
            pass # return ...
        
        ch = self._scanner.get_symbol()
        
        match (ch.type, ch.id):
            case (SymbolType.KEYWORD, self._scanner.XOR_ID | self._scanner.DTYPE_ID):
                # expect: ";"
                parse_result = self._parse_device_initialiser_string([(SymbolType.SEMICOLON, None)])
                
                if parse_result is None:
                    # TO-DO: propagate syntax error before returning
                    return
                
                device_kind_map = {self._scanner.XOR_ID: self._devices.XOR, self._scanner.DTYPE_ID: self._devices.D_TYPE}
                # TO-DO: Check this: These two should give the same IDs, so we shouldn't actually need mapping
                
                for device_id in new_device_ids:
                    if self._devices.make_device(device_id, device_kind_map[ch.id], None) != ErrorType.DEVICES_OK:
                        # TO-DO: raise semantic error
                        pass # return ..
                    
            case (SymbolType.KEYWORD, self._scanner.AND_ID | self._scanner.OR_ID | self._scanner.NAND_ID | self._scanner.NOR_ID):
                # expect: "with", number, "inputs", ";"
                parse_result = self._parse_device_initialiser_string([(SymbolType.KEYWORD, self._scanner.WITH_ID), (SymbolType.NUMBER, None), (SymbolType.KEYWORD, self._scanner.INPUTS_ID), (SymbolType.SEMICOLON, None)])
                
                if parse_result is None:
                    # TO-DO: propagate syntax error before returning
                    return
                
                [num_inputs] = parse_result
                
                device_kind_map = {self._scanner.AND_ID: self._devices.AND, self._scanner.OR_ID: self._devices.OR, self._scanner.NAND_ID: self._devices.NAND, self._scanner.NOR_ID: self._devices.NOR}
                # TO-DO: Check this: These two should give the same IDs, so we shouldn't actually need mapping
                
                for device_id in new_device_ids:
                    if self._devices.make_device(ch.id, device_kind_map[ch.id], num_inputs) != ErrorType.DEVICES_OK:
                        # TO-DO: raise semantic error
                        pass # return ...
        
            case (SymbolType.KEYWORD, self._scanner.CLOCK_ID):
                # expect: "with", "period", number, ";"
                parse_result = self._parse_device_initialiser_string([(SymbolType.KEYWORD, self._scanner.WITH_ID), (SymbolType.KEYWORD, self._scanner.PERIOD_ID), (SymbolType.NUMBER, None), (SymbolType.SEMICOLON, None)])
                
                if parse_result is None:
                    # TO-DO: propagate syntax error before returning
                    return
                
                [num_period] = parse_result
                
                for device_id in new_device_ids:
                    if self._devices.make_device(ch.id, self._devices.CLOCK, num_period) != ErrorType.DEVICES_OK:
                        # TO-DO: raise semantic error
                        pass # return ...
            
            case (SymbolType.KEYWORD, self._scanner.SWITCH_ID):
                # expect: "with", "initial", "value", number, ";"
                parse_result = self._parse_device_initialiser_string([(SymbolType.KEYWORD, self._scanner.WITH_ID), (SymbolType.KEYWORD, self._scanner.INITIAL_ID), (SymbolType.KEYWORD, self._scanner.VALUE_ID), (SymbolType.NUMBER, None), (SymbolType.SEMICOLON, None)])
                
                if parse_result is None:
                    # TO-DO: propagate syntax error before returning
                    return
                
                [initial_value] = parse_result
                
                for device_id in new_device_ids:
                    if self._devices.make_device(ch.id, self._devices.SWITCH, initial_value) != ErrorType.DEVICES_OK:
                        # TO-DO: raise semantic error
                        pass # return ...
            
            case _:
                # TO-DO: raise syntax error: Expected device type
                return

        return

    def parse_network(self):
        """Parse the circuit definition file."""
        
        # Scanner guarantees DEVICES { ... } CONNECTIONS { ... } MONITORS { ... }
        
        ch = self._scanner.get_symbol()
        assert ch.type == SymbolType.KEYWORD
        assert ch.id == self._scanner.DEVICES_ID
        
        ch = self._scanner.get_symbol()
        assert ch.type == SymbolType.OPEN_CURLY
        
        # Parse DEVICES section
        
        



        print(self._names._name_to_id)

        return self._errors.is_ok()
