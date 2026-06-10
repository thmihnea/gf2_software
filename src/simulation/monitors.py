"""Record and display output signals.

Used in the Logic Simulator project to record and display specified output
signals.

Classes
-------
Monitors - records and displays specified output signals.

"""

from collections import OrderedDict

from errors import Errors, ErrorType
from lang.names import Names
from simulation.devices import Devices
from simulation.network import Network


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

    get_signal_values(self, device_id, output_id): Returns a copy of the
                                            recorded signal list for a monitor.

    get_signal_trace(self, device_id, output_id): Returns the stored trace list
                                                  for a monitor without copying.

    get_signal_length(self, device_id, output_id): Returns the number of
                                            recorded samples for a monitor.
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
        self.monitors_dictionary: OrderedDict[tuple[int, int | None], list[int]] = (
            OrderedDict()
        )

    def make_monitor(
        self, device_id: int, output_id: int | None, cycles_completed=0
    ) -> tuple[ErrorType | None, dict[str, str]]:
        """Add the specified signal to the monitors dictionary.

        Return None if successful, or the corresponding error if not.
        """
        monitor_device = self.devices.get_device(device_id)
        if monitor_device is None:
            device_name = self.names.get_name_string(device_id)
            assert device_name is not None
            return (
                ErrorType.NETWORK_DEVICE_ABSENT,
                {"device_name": device_name},
            )
        if output_id not in monitor_device.outputs:
            return (ErrorType.MONITORS_NOT_OUTPUT, {})
        if (device_id, output_id) in self.monitors_dictionary:
            return (ErrorType.MONITORS_MONITOR_PRESENT, {})
        # If n simulation cycles have been completed before making this
        # monitor, then initialise the signal trace with an n-length list
        # of BLANK signals. Otherwise, initialise the trace with an empty
        # list.
        self.monitors_dictionary[(device_id, output_id)] = [
            self.devices.BLANK
        ] * cycles_completed
        return (None, {})

    def remove_monitor(self, device_id: int, output_id: int | None):
        """Remove the specified signal from the monitors dictionary.

        Return True if successful.
        """
        if (device_id, output_id) not in self.monitors_dictionary:
            return False
        del self.monitors_dictionary[(device_id, output_id)]
        return True

    def get_monitor_signal(self, device_id: int, output_id: int | None):
        """Return the signal level of the specified monitor.

        If the monitor does not exist, return None.
        """
        if (device_id, output_id) in self.monitors_dictionary:
            return self.network.get_output_signal(device_id, output_id)
        return None

    def record_signals(self):
        """Record the current signal level for every monitor.

        This function is called at every simulation cycle.
        """
        for device_id, output_id in self.monitors_dictionary:
            signal_level = self.get_monitor_signal(device_id, output_id)
            assert signal_level is not None
            self.monitors_dictionary[(device_id, output_id)].append(signal_level)

    def get_signal_names(self) -> tuple[list[str], list[str]]:
        """Return two signal name lists: monitored and not monitored."""
        non_monitored_signal_list: list[str] = []
        monitored_signal_list: list[str] = []
        for device_id, output_id in self.monitors_dictionary:
            monitor_name = self.devices.get_signal_name(device_id, output_id)
            assert monitor_name is not None
            monitored_signal_list.append(monitor_name)

        for device_id in self.devices.find_devices():
            device = self.devices.get_device(device_id)
            assert device is not None
            for output_id in device.outputs:
                if (device_id, output_id) not in self.monitors_dictionary:
                    signal_name = self.devices.get_signal_name(device_id, output_id)
                    assert signal_name is not None
                    non_monitored_signal_list.append(signal_name)

        return (monitored_signal_list, non_monitored_signal_list)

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

    def get_signal_values(self, device_id: int, output_id: int | None) -> list[int]:
        """Return the recorded signal list for a monitor as plain int values.

        Each entry is one of the Devices signal constants (HIGH, LOW, RISING,
        FALLING, BLANK) or empty list if the key is not found.
        """
        return list(self.monitors_dictionary.get((device_id, output_id), []))

    def get_signal_trace(self, device_id: int, output_id: int | None) -> list[int]:
        """Return the stored trace list without copying it."""
        return self.monitors_dictionary.get((device_id, output_id), [])

    def get_signal_length(self, device_id: int, output_id: int | None) -> int:
        """Return the number of recorded samples for a monitor."""
        return len(self.monitors_dictionary.get((device_id, output_id), []))
