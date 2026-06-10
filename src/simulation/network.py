"""Build and execute the network.

Used in the Logic Simulator project to add and connect devices together.

Classes
--------
Network - builds and executes the network.
"""

import random

from errors import Errors, ErrorType
from lang.names import Names
from simulation.devices import Device, Devices


class Network:
    """Build and execute the network.

    This class contains many functions required for connecting devices together
    in the network, getting information about connections, and executing all
    the devices in the network.

    Parameters
    ----------
    devices - instance of the devices.Devices() class.

    Public methods
    --------------
    get_connected_output(self, device_id, input_id): Returns the device and
                                              port id of the connected output.

    get_input_signal(self, device_id, input_id): Returns the signal level at
                                     the output connected to the given input.

    get_output_signal(self, device_id, output_id): Returns the signal level at
                                                   the given output.

    make_connection(self, first_device_id, first_port_id, second_device_id,
                    second_port_id): Connects the first device to the second
                                     device.

    check_network(self): Checks if all inputs in the network are connected.

    find_unconnected_inputs(self): Returns the (device_id, input_id) pairs of
                                   all unconnected inputs.

    update_signal(self, signal, target): Updates the signal in the direction of
                                         the target.

    invert_signal(self, signal): Returns the inverse of the signal if the
                                 signal is HIGH or LOW.

    execute_switch(self, device_id): Simulates a switch press.

    execute_gate(self, device, x, y): Simulates an AND/OR/NAND/NOR gate and
                                      updates its output signal value.

    execute_xor(self, device): Simulates an XOR gate and updates its output
                               signal value.

    execute_d_type(self, device_id): Simulates a D-type device and updates its
                                     output signal value.

    execute_rc(self, device): Simulates an RC device and updates its output
                              signal value.

    execute_siggen(self, device): Simulates a SIGGEN device and updates its
                                  output signal value.

    execute_rand(self, device): Simulates a RAND device and updates its output
                                signal value.

    execute_clock(self, device_id): Simulates a clock and updates its output
                                    signal value.

    update_clocks(self): If it is time to do so, sets clock signals to RISING
                         or FALLING.

    update_rc(self): Sets RC signals to FALLING at the correct time.

    update_siggen(self): Sets SIGGEN signals to RISING or FALLING to follow
                         their sequences.

    update_rand(self): Sets RAND signals to RISING or FALLING at random.

    execute_network(self): Executes all the devices in the network for one
                           simulation cycle.
    """

    def __init__(self, names: Names, devices: Devices, errors: Errors):
        """Initialise network errors and the steady_state variable."""
        self.names: Names = names
        self.devices: Devices = devices
        self.errors: Errors = errors

        self.steady_state = True  # for checking if signals have settled

        self._LOW = devices.LOW
        self._HIGH = devices.HIGH
        self._RISING = devices.RISING
        self._FALLING = devices.FALLING

        # Signal-transition table indexed by the current signal. Each entry is
        #   (new_if_target_low, new_if_target_not_low). For BLANK source signals,
        #   update_signal returns None, hence we have None here.
        # This is done for speed improvements.
        self._transition = [
            (devices.LOW, devices.RISING),  # LOW
            (devices.FALLING, devices.HIGH),  # HIGH
            (devices.FALLING, devices.HIGH),  # RISING
            (devices.LOW, devices.RISING),  # FALLING
            None,  # BLANK
        ]

        # Inversion table indexed by signal. Only HIGH and LOW invert.
        self._invert = [
            devices.HIGH,  # LOW -> HIGH
            devices.LOW,  # HIGH -> LOW
            None,  # RISING
            None,  # FALLING
            None,  # BLANK
        ]

        self._clock_devices: list[Device] | None = None
        self._switch_devices: list[Device] | None = None
        self._d_type_devices: list[Device] | None = None
        self._and_devices: list[Device] | None = None
        self._or_devices: list[Device] | None = None
        self._nand_devices: list[Device] | None = None
        self._nor_devices: list[Device] | None = None
        self._xor_devices: list[Device] | None = None
        self._rc_devices: list[Device] | None = None
        self._siggen_devices: list[Device] | None = None
        self._rand_devices: list[Device] | None = None

    def _build_device_lists(self):
        """Populate per-kind device object lists from the devices registry."""
        by_kind = self.devices._device_objects_by_kind
        d = self.devices
        self._clock_devices = by_kind.get(d.CLOCK, [])
        self._switch_devices = by_kind.get(d.SWITCH, [])
        self._d_type_devices = by_kind.get(d.D_TYPE, [])
        self._and_devices = by_kind.get(d.AND, [])
        self._or_devices = by_kind.get(d.OR, [])
        self._nand_devices = by_kind.get(d.NAND, [])
        self._nor_devices = by_kind.get(d.NOR, [])
        self._xor_devices = by_kind.get(d.XOR, [])
        self._rc_devices = by_kind.get(d.RC, [])
        self._siggen_devices = by_kind.get(d.SIGGEN, [])
        self._rand_devices = by_kind.get(d.RAND, [])

    def get_connected_output(self, device_id, input_id):
        """Return the output connected to the given input.

        Return None if either of the specified IDs is invalid or the input is
        unconnected. The output is of the form (device ID, port ID).
        """
        device = self.devices.get_device(device_id)
        if device is not None:
            if input_id in device.inputs:
                connected = device.inputs[input_id]
                if connected is not None:
                    return (connected[0].device_id, connected[1])
        return None

    def get_input_signal(self, device_id, input_id):
        """Return the signal level at the output connected to the given input.

        Return None if the input is unconnected or the specified IDs are
        invalid.
        """
        connected_output = self.get_connected_output(device_id, input_id)
        if connected_output is None:  # invalid IDs or unconnected input
            return None
        (output_device_id, output_port_id) = connected_output
        return self.get_output_signal(output_device_id, output_port_id)

    def get_output_signal(self, device_id: int, output_id: int | None):
        """Return the signal level at the given output.

        Return None if either of the specified IDs is invalid.
        """
        device = self.devices.get_device(device_id)
        if device is not None:
            if output_id in device.outputs:
                return device.outputs[output_id]
        return None

    def make_connection(
        self,
        first_device_id: int,
        first_port_id: int | None,
        second_device_id: int,
        second_port_id: int | None,
    ) -> tuple[ErrorType | None, dict[str, str]]:
        """Connect the first device to the second device.

        Return None if successful, or the corresponding error if not.
        """
        first_device = self.devices.get_device(first_device_id)
        second_device = self.devices.get_device(second_device_id)

        if first_device is None:
            first_device_name = self.names.get_name_string(first_device_id)
            assert first_device_name is not None
            return (ErrorType.NETWORK_DEVICE_ABSENT, {"device_name": first_device_name})

        if second_device is None:
            second_device_name = self.names.get_name_string(second_device_id)
            assert second_device_name is not None
            return (
                ErrorType.NETWORK_DEVICE_ABSENT,
                {"device_name": second_device_name},
            )

        if first_port_id in first_device.inputs:
            if first_device.inputs[first_port_id] is not None:
                # Input is already in a connection
                return (ErrorType.NETWORK_INPUT_CONNECTED, {})
            if second_port_id in second_device.inputs:
                # Both ports are inputs
                return (ErrorType.NETWORK_INPUT_TO_INPUT, {})
            if second_port_id in second_device.outputs:
                # Added: A stateless device (anything that's not a DTYPE) cannot be
                #   connected to itself
                if (
                    first_device_id == second_device_id
                    and first_device.device_kind != self.devices.D_TYPE
                ):
                    return (ErrorType.NETWORK_SELF_LOOP, {})

                # Make connection
                first_device.inputs[first_port_id] = (second_device, second_port_id)
                return (None, {})

            # second_port_id is not a valid input or output port
            second_device_name = self.names.get_name_string(second_device_id)
            assert second_device_name is not None
            second_port_name = (
                self.names.get_name_string(second_port_id)
                if second_port_id is not None
                else None
            )

            return (
                ErrorType.NETWORK_PORT_ABSENT,
                {"device_name": second_device_name, "port_name": str(second_port_name)},
            )

        if first_port_id in first_device.outputs:
            if second_port_id in second_device.outputs:
                # Both ports are outputs
                return (ErrorType.NETWORK_OUTPUT_TO_OUTPUT, {})
            if second_port_id in second_device.inputs:
                if second_device.inputs[second_port_id] is not None:
                    # Input is already in a connection
                    return (ErrorType.NETWORK_INPUT_CONNECTED, {})
                # Added: A stateless device (anything that's not a DTYPE) cannot be
                #   connected to itself
                if (
                    first_device_id == second_device_id
                    and first_device.device_kind != self.devices.D_TYPE
                ):
                    return (ErrorType.NETWORK_SELF_LOOP, {})

                second_device.inputs[second_port_id] = (
                    first_device,
                    first_port_id,
                )
                return (None, {})

            # second_port_id is not a valid input or output port
            second_device_name = self.names.get_name_string(second_device_id)
            assert second_device_name is not None
            second_port_name = (
                self.names.get_name_string(second_port_id)
                if second_port_id is not None
                else None
            )

            return (
                ErrorType.NETWORK_PORT_ABSENT,
                {"device_name": second_device_name, "port_name": str(second_port_name)},
            )

        # first_port_id not a valid input or output port
        first_device_name = self.names.get_name_string(first_device_id)
        assert first_device_name is not None
        first_port_name = (
            self.names.get_name_string(first_port_id)
            if first_port_id is not None
            else None
        )

        return (
            ErrorType.NETWORK_PORT_ABSENT,
            {"device_name": first_device_name, "port_name": str(first_port_name)},
        )

    def check_network(self):
        """Return True if all inputs in the network are connected."""
        for device_id in self.devices.find_devices():
            device = self.devices.get_device(device_id)
            assert device is not None
            for input_id in device.inputs:
                if self.get_connected_output(device_id, input_id) is None:
                    return False
        return True

    def find_unconnected_inputs(self) -> list[tuple[int, int]]:
        """Return the (device_id, input_id) pairs of all unconnected inputs."""
        unconnected: list[tuple[int, int]] = []
        for device_id in self.devices.find_devices():
            device = self.devices.get_device(device_id)
            assert device is not None
            unconnected.extend(
                [
                    (device_id, input_id)
                    for input_id in device.inputs
                    if self.get_connected_output(device_id, input_id) is None
                ]
            )

        return unconnected

    def update_signal(self, signal, target):
        """Update the signal in the direction of the target.

        Return updated signal, and set steady_state to false if the new signal
        is different from the old signal.
        """
        row = self._transition[signal]
        if row is None:  # invalid source signal (e.g. BLANK)
            return None
        new_signal = row[0] if target == self._LOW else row[1]
        if signal != new_signal:
            self.steady_state = False
        return new_signal

    def invert_signal(self, signal):
        """Return the inverse of the signal if the signal is HIGH or LOW.

        Return None if the signal is not HIGH or LOW.
        """
        return self._invert[signal]

    def execute_switch(self, device: Device):
        """Simulate a switch.

        The output signal is updated to the switch_state target. Return True
        if successful.
        """
        assert device.switch_state is not None
        updated_signal = self.update_signal(device.outputs[None], device.switch_state)
        if updated_signal is None:  # signal update is unsuccessful
            return False
        device.outputs[None] = updated_signal
        return True

    def execute_gate(self, device: Device, x: int, y: int):
        """Simulate a logic gate (AND/OR/NAND/NOR) and update its output.

        The rule is: if all its inputs are x, then its output is y, else its
        output is the inverse of y.
        Note: (x, y) pairs for AND, OR, NOR, NAND are: (HIGH, HIGH), (LOW, LOW),
        (LOW, HIGH), (HIGH, LOW). XOR is handled separately by execute_xor.
        Return True if successful.
        """
        output_signal = y
        inverted_y = self._invert[y]

        for connection in device.inputs.values():
            if connection is None:  # unconnected input
                return False
            (src_device, src_port_id) = connection
            input_signal = src_device.outputs.get(src_port_id)
            if input_signal is None:
                return False
            if input_signal != x:
                output_signal = inverted_y
                break

        updated_signal = self.update_signal(device.outputs[None], output_signal)
        if updated_signal is None:  # if the update is unsuccessful
            return False
        device.outputs[None] = updated_signal
        return True

    def execute_xor(self, device: Device):
        """Simulate an XOR gate and update its output signal value.

        The output is HIGH when its two inputs differ and LOW when they match.
        Return True if successful.
        """
        output_signal = None
        first_input_signal = None

        for connection in device.inputs.values():
            if connection is None:  # unconnected input
                return False
            (src_device, src_port_id) = connection
            input_signal = src_device.outputs.get(src_port_id)
            if input_signal is None:
                return False
            if first_input_signal is None:
                first_input_signal = input_signal
            else:
                output_signal = (
                    self._LOW if first_input_signal == input_signal else self._HIGH
                )

        updated_signal = self.update_signal(device.outputs[None], output_signal)
        if updated_signal is None:  # if the update is unsuccessful
            return False
        device.outputs[None] = updated_signal
        return True

    def execute_d_type(self, device: Device):
        """Simulate a D-type device and update its output signal value.

        Return True if successful.
        """
        assert device.dtype_memory is not None
        d = self.devices
        clock_signal = data_signal = set_signal = clear_signal = None

        for input_id, connection in device.inputs.items():
            if connection is None:  # unconnected input
                return False
            (src_device, src_port_id) = connection
            input_signal = src_device.outputs.get(src_port_id)
            if input_signal is None:
                return False
            if input_id == d.CLK_ID:
                clock_signal = input_signal
            elif input_id == d.DATA_ID:
                data_signal = input_signal
            elif input_id == d.CLEAR_ID:
                clear_signal = input_signal
            elif input_id == d.SET_ID:
                set_signal = input_signal

        # Set D-type memory depending on the input signal
        if clock_signal == d.RISING:
            if data_signal in (d.HIGH, d.FALLING):
                device.dtype_memory = d.HIGH
            elif data_signal in (d.LOW, d.RISING):
                device.dtype_memory = d.LOW
        if set_signal == d.HIGH:
            device.dtype_memory = d.HIGH
        if clear_signal == d.HIGH:
            device.dtype_memory = d.LOW

        if d.Q_ID not in device.outputs and d.QBAR_ID not in device.outputs:
            return False
        new_Q = self.update_signal(device.outputs[d.Q_ID], device.dtype_memory)
        new_QBAR = self.update_signal(
            device.outputs[d.QBAR_ID], self.invert_signal(device.dtype_memory)
        )
        if new_Q is None or new_QBAR is None:  # if the update is unsuccessful
            return False
        device.outputs[d.Q_ID] = new_Q
        device.outputs[d.QBAR_ID] = new_QBAR
        return True

    def execute_rc(self, device: Device):
        """
        Simulate an RC device and update its output signal value.

        The FALLING edge (set by update_rc) is resolved to a steady LOW
        signal. Return True if successful, False otherwise.
        """
        output_signal = device.outputs[None]
        d = self.devices

        if output_signal == d.FALLING:
            new_signal = self.update_signal(output_signal, d.LOW)
            if new_signal is None:  # update unsuccessful
                return False
            device.outputs[None] = new_signal
            return True

        if output_signal == d.HIGH or output_signal == d.LOW:
            return True
        return False

    def execute_siggen(self, device: Device):
        """
        Simulate a SIGGEN device and update its output signal value.

        The pending RISING/FALLING edge (set by update_siggen) is resolved to a
        steady HIGH/LOW signal. Return True if successful.
        """
        output_signal = device.outputs[None]
        d = self.devices

        if output_signal == d.RISING:
            new_signal = self.update_signal(output_signal, d.HIGH)
            if new_signal is None:  # update unsuccessful
                return False
            device.outputs[None] = new_signal
            return True

        if output_signal == d.FALLING:
            new_signal = self.update_signal(output_signal, d.LOW)
            if new_signal is None:  # update unsuccessful
                return False
            device.outputs[None] = new_signal
            return True

        if output_signal == d.HIGH or output_signal == d.LOW:
            return True

        return False

    def execute_rand(self, device: Device):
        """
        Simulate a RAND device and update its output signal value.

        The pending RISING/FALLING edge (set by update_rand) is resolved to a
        steady HIGH/LOW signal. Return True if successful.
        """
        output_signal = device.outputs[None]
        d = self.devices

        if output_signal == d.RISING:
            new_signal = self.update_signal(output_signal, d.HIGH)
            if new_signal is None:  # update unsuccessful
                return False
            device.outputs[None] = new_signal
            return True

        if output_signal == d.FALLING:
            new_signal = self.update_signal(output_signal, d.LOW)
            if new_signal is None:  # update unsuccessful
                return False
            device.outputs[None] = new_signal
            return True

        if output_signal == d.HIGH or output_signal == d.LOW:
            return True

        return False

    def execute_clock(self, device: Device):
        """Simulate a clock and update its output signal value.

        Return True if successful.
        """
        output_signal = device.outputs[None]
        d = self.devices

        if output_signal == d.RISING:
            new_signal = self.update_signal(output_signal, d.HIGH)
            if new_signal is None:  # update is unsuccessful
                return False
            device.outputs[None] = new_signal
            return True
        if output_signal == d.FALLING:
            new_signal = self.update_signal(output_signal, d.LOW)
            if new_signal is None:  # update is unsuccessful
                return False
            device.outputs[None] = new_signal
            return True
        if output_signal == d.HIGH or output_signal == d.LOW:
            return True
        return False

    def update_clocks(self, clock_devices=None):
        """If it is time to do so, set clock signals to RISING or FALLING."""
        if clock_devices is None:
            clock_devices = self.devices._device_objects_by_kind.get(
                self.devices.CLOCK, []
            )
        for device in clock_devices:
            assert device.clock_counter is not None
            assert device.clock_half_period is not None
            if device.clock_counter == device.clock_half_period:
                device.clock_counter = 0
                output_signal = device.outputs[None]
                if output_signal == self._HIGH:
                    device.outputs[None] = self._FALLING
                elif output_signal == self._LOW:
                    device.outputs[None] = self._RISING
            device.clock_counter += 1

    def update_rc(self, rc_devices=None):
        """Set RC to falling at the correct time."""
        if rc_devices is None:
            rc_devices = self.devices._device_objects_by_kind.get(self.devices.RC, [])

        for device in rc_devices:
            assert device.rc_fall_time is not None
            assert device.rc_counter is not None
            if (
                device.rc_counter == device.rc_fall_time
                and device.outputs[None] == self._HIGH
            ):
                device.outputs[None] = self._FALLING

            device.rc_counter += 1

    def update_siggen(self, siggen_devices=None):
        """Set SIGGEN signals to RISING or FALLING to follow their sequences."""
        if siggen_devices is None:
            siggen_devices = self.devices._device_objects_by_kind.get(
                self.devices.SIGGEN, []
            )

        for device in siggen_devices:
            assert device.siggen_sequence is not None
            assert device.siggen_period is not None
            assert device.siggen_counter is not None

            bit = device.siggen_sequence[device.siggen_counter % device.siggen_period]
            target = self._HIGH if bit == "1" else self._LOW
            output_signal = device.outputs[None]
            if output_signal == self._HIGH and target == self._LOW:
                device.outputs[None] = self._FALLING
            elif output_signal == self._LOW and target == self._HIGH:
                device.outputs[None] = self._RISING
            device.siggen_counter += 1

    def update_rand(self, rand_devices=None):
        """Set RAND signals to RISING or FALLING depending on randomness."""
        if rand_devices is None:
            rand_devices = self.devices._device_objects_by_kind.get(
                self.devices.RAND, []
            )

        for device in rand_devices:
            new_bit = self._HIGH if random.getrandbits(1) else self._LOW
            output_signal = device.outputs[None]
            if output_signal == self._HIGH and new_bit == self._LOW:
                device.outputs[None] = self._FALLING
            elif output_signal == self._LOW and new_bit == self._HIGH:
                device.outputs[None] = self._RISING

    def execute_network(self):
        """Execute all the devices in the network for one simulation cycle.

        Return True if successful and the network does not oscillate.
        """
        if self._clock_devices is None:
            self._build_device_lists()
        clock_devices = self._clock_devices
        switch_devices = self._switch_devices
        d_type_devices = self._d_type_devices
        and_devices = self._and_devices
        or_devices = self._or_devices
        nand_devices = self._nand_devices
        nor_devices = self._nor_devices
        xor_devices = self._xor_devices
        rc_devices = self._rc_devices
        siggen_devices = self._siggen_devices
        rand_devices = self._rand_devices

        # Set CLOCK, RC, SIGGEN and RAND devices to RISING or FALLING if necessary.
        self.update_clocks(clock_devices)
        self.update_rc(rc_devices)
        self.update_siggen(siggen_devices)
        self.update_rand(rand_devices)

        # Number of iterations to wait for the signals to settle before
        # declaring the network unstable
        iteration_limit = 20

        iterations = 0
        while iterations < iteration_limit:
            iterations += 1
            self.steady_state = True

            for device in (
                switch_devices
            ):  # execute switch devices  # pyright: ignore[reportOptionalIterable]
                if not self.execute_switch(device):
                    return False
            # Execute D-type devices before clocks to catch the rising edge of
            # the clock
            for device in (
                d_type_devices
            ):  # execute DTYPE devices  # pyright: ignore[reportOptionalIterable]
                if not self.execute_d_type(device):
                    return False
            for device in (
                clock_devices
            ):  # complete clock executions  # pyright: ignore[reportOptionalIterable]
                if not self.execute_clock(device):
                    return False
            for device in (
                rc_devices
            ):  # execute RC devices   # pyright: ignore[reportOptionalIterable]
                if not self.execute_rc(device):
                    return False
            for device in (
                siggen_devices
            ):  # execute SIGGEN devices   # pyright: ignore[reportOptionalIterable]
                if not self.execute_siggen(device):
                    return False
            for device in (
                rand_devices
            ):  # execute RAND devices   # pyright: ignore[reportOptionalIterable]
                if not self.execute_rand(device):
                    return False
            for device in (
                and_devices
            ):  # execute AND gate devices  # pyright: ignore[reportOptionalIterable]
                if not self.execute_gate(device, self._HIGH, self._HIGH):
                    return False
            for device in (
                or_devices
            ):  # execute OR gate devices  # pyright: ignore[reportOptionalIterable]
                if not self.execute_gate(device, self._LOW, self._LOW):
                    return False
            for device in (
                nand_devices
            ):  # execute NAND gate devices  # pyright: ignore[reportOptionalIterable]
                if not self.execute_gate(device, self._HIGH, self._LOW):
                    return False
            for device in (
                nor_devices
            ):  # execute NOR gate devices  # pyright: ignore[reportOptionalIterable]
                if not self.execute_gate(device, self._LOW, self._HIGH):
                    return False
            for device in (
                xor_devices
            ):  # execute XOR devices  # pyright: ignore[reportOptionalIterable]
                if not self.execute_xor(device):
                    return False

            if self.steady_state:
                break
        return self.steady_state
