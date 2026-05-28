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
    
    def _parse_device_initialiser_string_and_return_one_number(self, expected_symbol_data: list[tuple[SymbolType | None, int | None]]) -> list[int]:
        """Parse and validate a device initialiser string, such as "with initial value 4;", and return the numbers within.
        Each item in expected_symbol must be (expected_type, expected_id). expected_id should be None for numbers. Only use this method for keywords, punctuation and numbers."""

        nums = []

        for (expected_type, expected_id) in expected_symbol_data:
            ch = self._scanner.get_symbol()
            self._validate_symbol(ch, expected_type, expected_id)
            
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
                ch_next = self._scanner.get_symbol()
                if not self._validate_symbol(ch_next, SymbolType.SEMICOLON, None):
                    # TO-DO: raise syntax error: expected;
                    pass # return ...
                
                device_kind_map = {self._scanner.XOR_ID: self._devices.XOR, self._scanner.DTYPE_ID: self._devices.D_TYPE}
                # TO-DO: Check this: These two should give the same IDs, so we shouldn't actually need mapping
                
                for device_id in new_device_ids:
                    if self._devices.make_device(device_id, device_kind_map[ch.id], None) != ErrorType.DEVICES_OK:
                        # TO-DO: raise semantic error
                        pass # return ..
                    
            case (SymbolType.KEYWORD, self._scanner.AND_ID | self._scanner.OR_ID | self._scanner.NAND_ID | self._scanner.NOR_ID):
                # expect: "with", ..., "inputs", ";"
                ch_next = self._scanner.get_symbol()
                if not self._validate_symbol(ch_next, SymbolType.KEYWORD, self._scanner.WITH_ID):
                    # TO-DO: raise syntax error: expected "with {val} inputs"
                    pass # return ...
                
                ch_next = self._scanner.get_symbol()
                if ch_next.type != SymbolType.NUMBER:
                    # TO-DO: raise syntax error: expected numerical parameter
                    pass # return ...
                
                num_inputs = ch_next.value
                assert num_inputs is not None 
                
                ch_next = self._scanner.get_symbol()
                if not self._validate_symbol(ch_next, SymbolType.KEYWORD, self._scanner.INPUTS_ID):
                    # TO-DO: raise syntax error: expected "inputs"
                    pass # return ...
                
                ch_next = self._scanner.get_symbol()
                if not self._validate_symbol(ch_next, SymbolType.SEMICOLON, None):
                    # TO-DO: raise syntax error: expected;
                    pass # return ...
                
                device_kind_map = {self._scanner.AND_ID: self._devices.AND, self._scanner.OR_ID: self._devices.OR, self._scanner.NAND_ID: self._devices.NAND, self._scanner.NOR_ID: self._devices.NOR}
                # TO-DO: Check this: These two should give the same IDs, so we shouldn't actually need mapping
                
                for device_id in new_device_ids:
                    if self._devices.make_device(ch.id, device_kind_map[ch.id], num_inputs) != ErrorType.DEVICES_OK:
                        # TO-DO: raise semantic error
                        pass # return ...
        
            case (SymbolType.KEYWORD, self._scanner.CLOCK_ID):
                # expect: with period ... ;
                ch_next = self._scanner.get_symbol()
                if not self._validate_symbol(ch_next, SymbolType.KEYWORD, self._scanner.WITH_ID):
                    # TO-DO: raise syntax error: expected "with {val} inputs"
                    pass # return ...
                
                ch_next = self._scanner.get_symbol()
                if not self._validate_symbol(ch_next, SymbolType.KEYWORD, self._scanner.PERIOD_ID):
                    # TO-DO: raise syntax error: expected "with {val} inputs"
                    pass # return ...
                
                ch_next = self._scanner.get_symbol()
                if ch_next.type != SymbolType.NUMBER:
                    # TO-DO: raise syntax error: expected numerical parameter
                    pass # return ...
                
                ch_next = self._scanner.get_symbol()
                if not self._validate_symbol(ch_next, SymbolType.SEMICOLON, None):
                    # TO-DO: raise syntax error: expected;
                    pass # return ...
                
                
                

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
