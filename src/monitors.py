"""Record and display output signals.

Used in the Logic Simulator project to record and display specified output
signals.

Classes
-------
Monitors - records and displays specified output signals.

"""

import collections

from devices import Devices
from errors import ErrorType, Errors
from names import Names
from network import Network


class Monitors:
    """Record and display output signals.

    This class contains functions for recording and displaying the signal state
    of outputs specified by their device and port IDs.

    Parameters
    ----------
    names: instance of the names.Names() class.
    devices: instance of the devices.Devices() class.
    network: instance of the network.Network() class.

    Public methods
    --------------
    make_monitor(self, device_id, output_id): Sets a specified monitor on the
                                              specified output.

    remove_monitor(self, device_id, output_id): Removes a monitor from the
                                                specified output.

    get_monitor_signal(self, device_id, output_id): Returns the signal level of
                                                    the specified monitor.

    record_signals(self): Records the current signal level of all monitors.

    get_signal_names(self): Returns two lists of signal names: monitored and
                            not monitored.

    reset_monitors(self): Clears the memory of all monitors.

    get_margin(self): Returns the length of the longest monitor's name.

    display_signals(self): Displays signal trace(s) in the text console.
    """

    def __init__(
        self, names: Names, devices: Devices, network: Network, errors: Errors
    ):
        """Initialise the monitors dictionary and monitor errors."""
        self.names: Names = names
        self.network: Network = network
        self.devices: Devices = devices
        self.errors: Errors = errors

        # monitors_dictionary stores
        # {(device_id, output_id): [signal_list]}
        self.monitors_dictionary = collections.OrderedDict()

    def make_monitor(self, device_id: int, output_id: int | None, cycles_completed=0):
        """Add the specified signal to the monitors dictionary.

        Return ErrorType.MONITORS_OK if successful, or the corresponding error if not.
        """
        monitor_device = self.devices.get_device(device_id)
        if monitor_device is None:
            return ErrorType.NETWORK_DEVICE_ABSENT
        elif output_id not in monitor_device.outputs:
            return ErrorType.MONITORS_NOT_OUTPUT
        elif (device_id, output_id) in self.monitors_dictionary:
            return ErrorType.MONITORS_MONITOR_PRESENT
        else:
            # If n simulation cycles have been completed before making this
            # monitor, then initialise the signal trace with an n-length list
            # of BLANK signals. Otherwise, initialise the trace with an empty
            # list.
            self.monitors_dictionary[(device_id, output_id)] = [
                self.devices.BLANK
            ] * cycles_completed
            return ErrorType.MONITORS_OK

    def remove_monitor(self, device_id, output_id):
        """Remove the specified signal from the monitors dictionary.

        Return True if successful.
        """
        if (device_id, output_id) not in self.monitors_dictionary:
            return False
        else:
            del self.monitors_dictionary[(device_id, output_id)]
            return True

    def get_monitor_signal(self, device_id, output_id):
        """Return the signal level of the specified monitor.

        If the monitor does not exist, return None.
        """
        if (device_id, output_id) in self.monitors_dictionary:
            return self.network.get_output_signal(device_id, output_id)
        else:
            return None

    def record_signals(self):
        """Record the current signal level for every monitor.

        This function is called at every simulation cycle.
        """
        for device_id, output_id in self.monitors_dictionary:
            signal_level = self.get_monitor_signal(device_id, output_id)
            self.monitors_dictionary[(device_id, output_id)].append(signal_level)

    def get_signal_names(self):
        """Return two signal name lists: monitored and not monitored."""
        non_monitored_signal_list = []
        monitored_signal_list = []
        for device_id, output_id in self.monitors_dictionary:
            monitor_name = self.devices.get_signal_name(device_id, output_id)
            monitored_signal_list.append(monitor_name)

        for device_id in self.devices.find_devices():
            device = self.devices.get_device(device_id)
            assert device is not None
            for output_id in device.outputs:
                if (device_id, output_id) not in self.monitors_dictionary:
                    signal_name = self.devices.get_signal_name(device_id, output_id)
                    non_monitored_signal_list.append(signal_name)

        return [monitored_signal_list, non_monitored_signal_list]

    def reset_monitors(self):
        """Clear the memory of all the monitors.

        The list of stored signal levels for each monitor is deleted.
        """
        for device_id, output_id in self.monitors_dictionary:
            self.monitors_dictionary[(device_id, output_id)] = []

    def get_margin(self) -> int | None:
        """Return the length of the longest monitor's name.

        Return None if no signals are being monitored. This is useful for
        finding out how much space to leave after each monitor's name before
        starting to draw the signal trace.
        """
        length_list = []  # for storing name lengths
        for device_id, output_id in self.monitors_dictionary:
            monitor_name = self.devices.get_signal_name(device_id, output_id)
            assert monitor_name is not None
            name_length = len(monitor_name)
            length_list.append(name_length)
        if length_list:  # if the list is not empty
            return max(length_list)
        else:
            return None

    def display_signals(self):
        """Display the signal trace(s) in the text console."""
        margin = self.get_margin()
        for device_id, output_id in self.monitors_dictionary:
            monitor_name = self.devices.get_signal_name(device_id, output_id)
            assert monitor_name is not None
            name_length = len(monitor_name)
            signal_list = self.monitors_dictionary[(device_id, output_id)]
            assert margin is not None
            print(monitor_name + (margin - name_length) * " ", end=": ")
            for signal in signal_list:
                if signal == self.devices.HIGH:
                    print("-", end="")
                if signal == self.devices.LOW:
                    print("_", end="")
                if signal == self.devices.RISING:
                    print("/", end="")
                if signal == self.devices.FALLING:
                    print("\\", end="")
                if signal == self.devices.BLANK:
                    print(" ", end="")
            print("\n", end="")

    def get_signal_trace(
        self, device_id: int, output_id: int, start_x: float, base_y: float
    ) -> list[list[tuple[float, float]]]:
        """OpenGL signal helper function.

        Translate the recorded signal states into 2D coordinates for OpenGL.
        Returns a list of paths (line strips), allowing for gaps when signals are BLANK.
        """
        if (device_id, output_id) not in self.monitors_dictionary:
            return []

        signal_list = self.monitors_dictionary[(device_id, output_id)]
        paths = []
        current_path = []

        cycle_width = 20.0
        trace_height = 25.0
        low_y = base_y
        high_y = base_y + trace_height

        last_y = None

        for i, signal in enumerate(signal_list):
            x_start = start_x + i * cycle_width
            x_end = x_start + cycle_width

            # Determine the start and end levels for this cycle.
            # For stable states the start and end are the same; for edges they differ.
            match signal:
                case self.devices.BLANK:
                    if current_path:
                        paths.append(current_path)
                        current_path = []
                    last_y = None
                    continue

                case self.devices.HIGH:
                    start_level = high_y
                    end_level = high_y

                case self.devices.LOW:
                    start_level = low_y
                    end_level = low_y

                case self.devices.RISING:
                    start_level = low_y
                    end_level = high_y

                case self.devices.FALLING:
                    start_level = high_y
                    end_level = low_y

                case _:
                    # Unknown signal – treat as a blank to avoid a misleading trace
                    if current_path:
                        paths.append(current_path)
                        current_path = []
                    last_y = None
                    continue

            # If the previous cycle ended at a different level, draw a vertical
            # connection at the start of this cycle.
            if last_y is not None and last_y != start_level:
                current_path.append((x_start, last_y))

            # Draw the vertical edge inside the cycle (if start != end)
            if start_level != end_level:
                current_path.append((x_start, start_level))
                current_path.append((x_start, end_level))

            # Horizontal line for the rest of the cycle
            # (from x_start to x_end at end_level)
            current_path.append((x_start, end_level))
            current_path.append((x_end, end_level))

            last_y = end_level

        if current_path:
            paths.append(current_path)

        return paths
