"""Make devices and set device properties.

Used in the Logic Simulator project to make devices and ports and store their
properties.

Classes
-------
Device - stores device properties.
Devices - makes and stores all the devices in the logic network.
"""

import random

from errors import Errors, ErrorType
from lang.names import Names


class Device:
    """Store device properties.

    Parameters
    ----------
    device_id: device ID.

    Public methods
    --------------
    No public methods.
    """

    def __init__(self, device_id: int):
        """Initialise device properties."""
        self.device_id = device_id

        # inputs dictionary stores
        # {input_id: (connected_output_device, connected_output_port_id)}
        self.inputs: dict[int, tuple[Device, int | None] | None] = {}

        # outputs dictionary stores {output_id: output_signal}
        self.outputs: dict[int | None, int] = {}

        self.device_kind: int | None = None
        self.clock_half_period: int | None = None
        self.clock_counter: int | None = None
        self.switch_state: int | None = None
        self.dtype_memory: int | None = None
        self.rc_fall_time: int | None = None
        self.rc_counter: int | None = None
        self.siggen_sequence: str | None = None
        self.siggen_period: int | None = None
        self.siggen_counter: int | None = None


class Devices:
    """Make and store devices.

    This class contains many functions for making devices and ports.
    It stores all the devices in a list.

    Parameters
    ----------
    names: instance of the names.Names() class.

    Public methods
    --------------
    get_device(self, device_id): Returns the Device object corresponding
                                 to the device ID.

    find_devices(self, device_kind=None): Returns a list of device_ids of
                                          the specified device_kind.

    add_device(self, device_id, device_kind): Adds the specified device to the
                                              network.

    add_input(self, device_id, input_id): Adds the specified input to the
                                          specified device.

    add_output(self, device_id, output_id, signal=0): Adds the specified output
                                                      to the specified device.

    get_signal_name(self, device_id, output_id): Returns the name string of the
                                                 specified signal.

    get_signal_ids(self, signal_name): Returns the device and output IDs of
                                       the specified signal.

    set_switch(self, device_id, signal): Sets switch_state of specified device
                                         to signal.

    make_switch(self, device_id, initial_state): Makes a switch device and sets
                                                 its initial state.

    make_clock(self, device_id, clock_half_period): Makes a clock device with
                                                    the specified half period.

    make_gate(self, device_id, device_kind, no_of_inputs): Makes logic gates
                                        with the specified number of inputs.

    make_rc(self, device_id, fall_time): Makes an RC device with the specified
                                         fall time.

    make_d_type(self, device_id): Makes a D-type device.

    make_siggen(self, device_id, bit_sequence): Makes a SIGGEN device that
                                        cycles through the given bit sequence.

    make_rand(self, device_id): Makes a RAND device.

    cold_startup(self): Simulates cold start-up of D-types, clocks, RCs and
                        SIGGENs.

    make_device(self, device_id, device_kind, device_property=None): Creates
                       the specified device and returns errors if unsuccessful.
    """

    def __init__(self, names: Names, errors: Errors):
        """Initialise devices list and constants."""
        self.names: Names = names
        self.errors: Errors = errors

        self.devices_list: list[Device] = []
        self._devices_by_id: dict[int, Device] = {}
        self._device_ids: list[int] = []
        self._device_ids_by_kind: dict[int, list[int]] = {}
        self._device_objects_by_kind: dict[int, list[Device]] = {}

        gate_strings = ["AND", "OR", "NAND", "NOR", "XOR"]
        device_strings = ["CLOCK", "SWITCH", "DTYPE", "RC", "SIGGEN", "RAND"]
        dtype_inputs = ["CLK", "SET", "CLEAR", "DATA"]
        dtype_outputs = ["Q", "QBAR"]

        self.signal_types = [
            self.LOW,
            self.HIGH,
            self.RISING,
            self.FALLING,
            self.BLANK,
        ] = range(5)
        self.gate_types = [self.AND, self.OR, self.NAND, self.NOR, self.XOR] = (
            self.names.lookup(gate_strings)
        )
        self.device_types = [
            self.CLOCK,
            self.SWITCH,
            self.D_TYPE,
            self.RC,
            self.SIGGEN,
            self.RAND,
        ] = self.names.lookup(device_strings)
        self.dtype_input_ids = [
            self.CLK_ID,
            self.SET_ID,
            self.CLEAR_ID,
            self.DATA_ID,
        ] = self.names.lookup(dtype_inputs)
        self.dtype_output_ids = [self.Q_ID, self.QBAR_ID] = self.names.lookup(
            dtype_outputs
        )

        # Create all 16 gate input IDs so we know what they are in advance
        self.gate_input_ids = self.names.lookup(
            ["I" + str(device_id) for device_id in range(1, 17)]
        )

        self.max_gate_inputs = 16

    def get_device(self, device_id: int) -> Device | None:
        """Return the Device object corresponding to device_id."""
        return self._devices_by_id.get(device_id)

    def find_devices(self, device_kind=None) -> list[int]:
        """Return a list of device IDs of the specified device_kind.

        Return a list of all device IDs in the network if no device_kind is
        specified.
        """
        if device_kind is None:
            return list(self._device_ids)
        return list(self._device_ids_by_kind.get(device_kind, []))

    def add_device(self, device_id: int, device_kind: int):
        """Add the specified device to the network."""
        new_device = Device(device_id)
        new_device.device_kind = device_kind
        self.devices_list.append(new_device)
        self._devices_by_id[device_id] = new_device
        self._device_ids.append(device_id)
        self._device_ids_by_kind.setdefault(device_kind, []).append(device_id)
        self._device_objects_by_kind.setdefault(device_kind, []).append(new_device)

    def add_input(self, device_id: int, input_id: int):
        """Add the specified input to the specified device.

        Return True if successful.
        """
        device = self.get_device(device_id)
        if device is not None:
            device.inputs.setdefault(input_id)
            return True
        return False

    def add_output(self, device_id: int, output_id: int | None, signal=0):
        """Add the specified output to the specified device.

        Return True if successful. The default output signal is LOW (0).
        """
        device = self.get_device(device_id)
        if device is not None:
            device.outputs[output_id] = signal
            return True
        return False

    def get_signal_name(self, device_id: int, port_id: int | None):
        """Return the name string of the specified signal.

        The signal is specified by its device_id and port_id. Return None if
        either ID is invalid.
        """
        device = self.get_device(device_id)
        if device is not None:
            device_name = self.names.get_name_string(device_id)
            assert device_name is not None
            if port_id is None:
                return device_name
            if port_id in device.outputs or port_id in device.inputs:
                port_name = self.names.get_name_string(port_id)
                assert port_name is not None
                return ".".join([device_name, port_name])
            return None
        return None

    def get_signal_ids(self, signal_name: str):
        """Return the device and output IDs of the specified signal."""
        name_string_list = signal_name.split(".")
        name_id_list = self.names.lookup(name_string_list)
        device_id = name_id_list[0]
        if len(name_id_list) == 2:
            output_id = name_id_list[1]
        else:
            output_id = None

        return [device_id, output_id]

    def set_switch(self, device_id: int, signal: int):
        """Set the switch state of the specified device to signal.

        Return True if successful.
        """
        device = self.get_device(device_id)
        if device is None:
            return False
        if device.device_kind != self.SWITCH:
            return False
        device.switch_state = signal
        return True

    def make_switch(self, device_id: int, initial_state: int):
        """Make a switch device and set its initial state."""
        self.add_device(device_id, self.SWITCH)
        self.add_output(device_id, output_id=None)
        self.set_switch(device_id, initial_state)

    def make_clock(self, device_id: int, clock_half_period: int):
        """Make a clock device with the specified half period.

        clock_half_period is an integer > 0. It is the number of simulation
        cycles before the clock switches state.
        """
        self.add_device(device_id, self.CLOCK)
        device = self.get_device(device_id)
        assert device is not None
        device.clock_half_period = clock_half_period

        # clock initialised to a random point in its cycle
        clock_signal = random.choice([self.LOW, self.HIGH])
        self.add_output(device.device_id, output_id=None, signal=clock_signal)
        # Initialise it to a random point in its cycle.
        assert device.clock_half_period is not None
        device.clock_counter = random.randrange(device.clock_half_period)

    def make_gate(self, device_id: int, device_kind: int, no_of_inputs: int):
        """Make logic gates with the specified number of inputs."""
        self.add_device(device_id, device_kind)
        self.add_output(device_id, output_id=None)

        for input_number in range(1, no_of_inputs + 1):
            input_name = "".join(["I", str(input_number)])
            [input_id] = self.names.lookup([input_name])
            self.add_input(device_id, input_id)

    def make_rc(self, device_id: int, fall_time: int):
        """Make a RC device."""
        self.add_device(device_id, self.RC)
        self.add_output(device_id, output_id=None, signal=self.HIGH)

        device = self.get_device(device_id)
        assert device is not None
        device.rc_fall_time = fall_time
        device.rc_counter = 0

    def make_d_type(self, device_id: int):
        """Make a D-type device."""
        self.add_device(device_id, self.D_TYPE)
        for input_id in self.dtype_input_ids:
            self.add_input(device_id, input_id)
        for output_id in self.dtype_output_ids:
            self.add_output(device_id, output_id)

        device = self.get_device(device_id)
        assert device is not None
        # D-type initialised to a random state
        device.dtype_memory = random.choice([self.LOW, self.HIGH])

    def make_siggen(self, device_id: int, bit_sequence: str):
        """Make a SIGGEN device."""
        self.add_device(device_id, self.SIGGEN)
        initial_signal = self.HIGH if bit_sequence[0] == "1" else self.LOW
        self.add_output(device_id, output_id=None, signal=initial_signal)

        device = self.get_device(device_id)
        assert device is not None
        device.siggen_sequence = bit_sequence
        device.siggen_period = len(bit_sequence)
        device.siggen_counter = 0

    def make_rand(self, device_id: int):
        """Make a RAND device."""
        self.add_device(device_id, device_kind=self.RAND)
        initial_signal = random.choice([self.LOW, self.HIGH])
        self.add_output(device_id, output_id=None, signal=initial_signal)

    def cold_startup(self):
        """Simulate cold start-up of D-types, clocks, RCs and SIGGENs.

        Set the memory of the D-types to a random state and make the clocks
        begin from a random point in their cycles. Reset cycle counters for
        RC and SIGGEN devices.
        """
        dtype_devices = self._device_objects_by_kind.get(self.D_TYPE, [])
        clock_devices = self._device_objects_by_kind.get(self.CLOCK, [])
        rc_devices = self._device_objects_by_kind.get(self.RC, [])
        siggen_devices = self._device_objects_by_kind.get(self.SIGGEN, [])

        for device in dtype_devices:
            device.dtype_memory = random.choice([self.LOW, self.HIGH])

        for device in clock_devices:
            clock_signal = random.choice([self.LOW, self.HIGH])
            self.add_output(device.device_id, output_id=None, signal=clock_signal)
            # Initialise it to a random point in its cycle.
            assert device.clock_half_period is not None
            device.clock_counter = random.randrange(device.clock_half_period)

        for device in rc_devices:
            # Reset RC to HIGH and its counter to 0
            self.add_output(device.device_id, output_id=None, signal=self.HIGH)
            device.rc_counter = 0

        for device in siggen_devices:
            # Reset SIGGEN to first bit of its sequence and its counter to 0
            assert device.siggen_sequence is not None
            initial_signal = self.HIGH if device.siggen_sequence[0] == "1" else self.LOW
            self.add_output(device.device_id, output_id=None, signal=initial_signal)
            device.siggen_counter = 0

    def make_device(
        self, device_id: int, device_kind: int, device_property: str | None = None
    ) -> tuple[ErrorType | None, dict[str, str]]:
        """Create the specified device.

        Return None if successful. Return corresponding error if not.
        Additionally, returns useful details for error reporting.
        """
        # Device has already been added to the devices_list
        if self.get_device(device_id) is not None:
            return (ErrorType.DUPLICATE_DEVICES, {})

        if device_kind == self.SWITCH:
            # Device property is the switch initial state: 0(LOW) or 1(HIGH)
            if device_property is None:  # Redundant: Already checked by parser
                return (ErrorType.NO_DEVICE_QUALIFIER, {})

            device_property_num = int(device_property)

            if device_property_num not in [self.LOW, self.HIGH]:
                return (
                    ErrorType.INVALID_DEVICE_QUALIFIER,
                    {"error_details": self.errors.get_detail("DETAIL_SWITCH_INIT")},
                )

            self.make_switch(device_id, device_property_num)
            return (None, {})

        if device_kind == self.CLOCK:
            # Device property is the clock half period > 0
            if device_property is None:  # Redundant: Already checked by parser
                return (ErrorType.NO_DEVICE_QUALIFIER, {})

            device_property_num = int(device_property)

            if device_property_num <= 0:
                return (
                    ErrorType.INVALID_DEVICE_QUALIFIER,
                    {"error_details": self.errors.get_detail("DETAIL_CLOCK_PERIOD")},
                )
            self.make_clock(device_id, device_property_num)
            return (None, {})

        if device_kind in self.gate_types:
            # Device property is the number of inputs
            if device_kind == self.XOR:
                if device_property is not None:  # Redundant: Already checked by parser
                    return (ErrorType.UNNECESSARY_DEVICE_QUALIFIER, {})
                self.make_gate(device_id, device_kind, 2)
                return (None, {})
            # other gates
            if device_property is None:  # Redundant: Already checked by parser
                return (ErrorType.NO_DEVICE_QUALIFIER, {})

            device_property_num = int(device_property)

            if device_property_num not in range(1, 17):  # between 1 and 16
                return (
                    ErrorType.INVALID_DEVICE_QUALIFIER,
                    {
                        "error_details": self.errors.get_detail(
                            "DETAIL_GATE_INPUTS_RANGE"
                        ),
                    },
                )
            self.make_gate(device_id, device_kind, device_property_num)
            return (None, {})

        if device_kind == self.D_TYPE:
            if device_property is not None:  # Redundant: Already checked by parser
                return (ErrorType.UNNECESSARY_DEVICE_QUALIFIER, {})
            self.make_d_type(device_id)
            return (None, {})

        if device_kind == self.RC:
            if device_property is None:  # Redundant: Already checked by parser
                return (ErrorType.NO_DEVICE_QUALIFIER, {})

            device_property_num = int(device_property)

            if device_property_num <= 0:
                return (
                    ErrorType.INVALID_DEVICE_QUALIFIER,
                    {"error_details": self.errors.get_detail("DETAIL_RC_DELAY")},
                )

            self.make_rc(device_id, device_property_num)

            return (None, {})

        if device_kind == self.SIGGEN:
            if device_property is None:  # Redundant: Already checked by parser
                return (ErrorType.NO_DEVICE_QUALIFIER, {})

            for ch in device_property:
                if ch not in "01":
                    return (
                        ErrorType.INVALID_DEVICE_QUALIFIER,
                        {
                            "error_details": self.errors.get_detail(
                                "DETAIL_SIGGEN_SEQUENCE"
                            ),
                        },
                    )

            self.make_siggen(device_id, device_property)
            return (None, {})

        if device_kind == self.RAND:
            if device_property is not None:  # Redundant: Already checked by parser
                return (ErrorType.UNNECESSARY_DEVICE_QUALIFIER, {})

            self.make_rand(device_id)
            return (None, {})

        # Redundant: Already checked by parser
        return (ErrorType.BAD_DEVICE, {})
