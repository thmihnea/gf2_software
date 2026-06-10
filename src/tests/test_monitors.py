"""Test the monitors module."""

import pytest

from errors import Errors, ErrorType
from lang.names import Names
from simulation.devices import Devices
from simulation.monitors import Monitors
from simulation.network import Network


@pytest.fixture
def new_monitors():
    """Return a Monitors class instance with monitors set on three outputs."""
    new_names = Names()
    new_errors = Errors()
    new_devices = Devices(new_names, new_errors)
    new_network = Network(new_names, new_devices, new_errors)
    new_monitors = Monitors(new_names, new_devices, new_network, new_errors)

    [SW1_ID, SW2_ID, OR1_ID, I1, I2] = new_names.lookup(
        ["Sw1", "Sw2", "Or1", "I1", "I2"]
    )
    # Add 2 switches and an OR gate
    new_devices.make_device(SW1_ID, new_devices.SWITCH, "0")
    new_devices.make_device(SW2_ID, new_devices.SWITCH, "0")
    new_devices.make_device(OR1_ID, new_devices.OR, "2")

    # Make connections
    new_network.make_connection(SW1_ID, None, OR1_ID, I1)
    new_network.make_connection(SW2_ID, None, OR1_ID, I2)

    # Set monitors
    new_monitors.make_monitor(SW1_ID, None)
    new_monitors.make_monitor(SW2_ID, None)
    new_monitors.make_monitor(OR1_ID, None)

    return new_monitors


def test_make_monitor(new_monitors):
    """Test if make_monitor correctly updates the monitors dictionary."""
    names = new_monitors.names
    [SW1_ID, SW2_ID, OR1_ID] = names.lookup(["Sw1", "Sw2", "Or1"])

    assert new_monitors.monitors_dictionary == {
        (SW1_ID, None): [],
        (SW2_ID, None): [],
        (OR1_ID, None): [],
    }


def test_make_monitor_gives_errors(new_monitors):
    """Test if make_monitor returns the correct errors."""
    names = new_monitors.names
    _network = new_monitors.network
    devices = new_monitors.devices
    [SW1_ID, SW3_ID, OR1_ID, I1, SWITCH_ID] = names.lookup(
        ["Sw1", "Sw3", "Or1", "I1", "SWITCH"]
    )

    assert new_monitors.make_monitor(OR1_ID, I1)[0] == ErrorType.MONITORS_NOT_OUTPUT
    assert (
        new_monitors.make_monitor(SW1_ID, None)[0] == ErrorType.MONITORS_MONITOR_PRESENT
    )
    # I1 is not a device_id in the network
    assert new_monitors.make_monitor(I1, None)[0] == ErrorType.NETWORK_DEVICE_ABSENT

    # Make a new switch device
    devices.make_device(SW3_ID, SWITCH_ID, 0)

    assert new_monitors.make_monitor(SW3_ID, None)[0] is None


def test_remove_monitor(new_monitors):
    """Test if remove_monitor correctly updates the monitors dictionary."""
    names = new_monitors.names
    [SW1_ID, SW2_ID, OR1_ID] = names.lookup(["Sw1", "Sw2", "Or1"])

    new_monitors.remove_monitor(SW1_ID, None)
    assert new_monitors.monitors_dictionary == {(SW2_ID, None): [], (OR1_ID, None): []}


def test_get_signal_names(new_monitors):
    """Test if get_signal_names returns the correct signal name lists."""
    names = new_monitors.names
    devices = new_monitors.devices
    [D_ID] = names.lookup(["D1"])

    # Create a D-type device
    devices.make_device(D_ID, devices.D_TYPE)

    assert new_monitors.get_signal_names() == (
        ["Sw1", "Sw2", "Or1"],
        ["D1.Q", "D1.QBAR"],
    )


def test_record_signals(new_monitors):
    """Test if record_signals records the correct signals."""
    names = new_monitors.names
    devices = new_monitors.devices
    network = new_monitors.network

    [SW1_ID, SW2_ID, OR1_ID] = names.lookup(["Sw1", "Sw2", "Or1"])

    HIGH = devices.HIGH
    LOW = devices.LOW

    # Both switches are currently LOW
    network.execute_network()
    new_monitors.record_signals()

    # Set Sw1 to HIGH
    devices.set_switch(SW1_ID, HIGH)
    network.execute_network()
    new_monitors.record_signals()

    # Set Sw2 to HIGH
    devices.set_switch(SW2_ID, HIGH)
    network.execute_network()
    new_monitors.record_signals()

    assert new_monitors.monitors_dictionary == {
        (SW1_ID, None): [LOW, HIGH, HIGH],
        (SW2_ID, None): [LOW, LOW, HIGH],
        (OR1_ID, None): [LOW, HIGH, HIGH],
    }


def test_get_margin(new_monitors):
    """Test if get_margin returns the length of the longest monitor name."""
    names = new_monitors.names
    devices = new_monitors.devices
    [D_ID, DTYPE_ID, QBAR_ID, Q_ID] = names.lookup(["Dtype1", "DTYPE", "QBAR", "Q"])

    # Create a D-type device and set monitors on its outputs
    devices.make_device(D_ID, DTYPE_ID)
    new_monitors.make_monitor(D_ID, QBAR_ID)
    new_monitors.make_monitor(D_ID, Q_ID)

    # Longest name should be Dtype1.QBAR
    assert new_monitors.get_margin() == 11


def test_reset_monitors(new_monitors):
    """Test if reset_monitors clears the signal lists of all the monitors."""
    names = new_monitors.names
    devices = new_monitors.devices
    [SW1_ID, SW2_ID, OR1_ID] = names.lookup(["Sw1", "Sw2", "Or1"])

    LOW = devices.LOW
    new_monitors.record_signals()
    new_monitors.record_signals()
    assert new_monitors.monitors_dictionary == {
        (SW1_ID, None): [LOW, LOW],
        (SW2_ID, None): [LOW, LOW],
        (OR1_ID, None): [LOW, LOW],
    }
    new_monitors.reset_monitors()
    assert new_monitors.monitors_dictionary == {
        (SW1_ID, None): [],
        (SW2_ID, None): [],
        (OR1_ID, None): [],
    }


def test_display_signals(capsys, new_monitors):
    """Test if signal traces are displayed correctly on the console."""
    names = new_monitors.names
    devices = new_monitors.devices
    network = new_monitors.network

    [SW1_ID, CLOCK_ID, CL_ID] = names.lookup(["Sw1", "CLOCK", "Clock1"])

    HIGH = devices.HIGH

    # Make a clock and set a monitor on its output
    devices.make_device(CL_ID, CLOCK_ID, 2)
    new_monitors.make_monitor(CL_ID, None)

    # Both switches are currently LOW
    for _ in range(10):
        network.execute_network()
        new_monitors.record_signals()

    # Set Sw1 to HIGH
    devices.set_switch(SW1_ID, HIGH)
    for _ in range(10):
        network.execute_network()
        new_monitors.record_signals()

    new_monitors.display_signals()

    # Get std_output
    out, _ = capsys.readouterr()

    traces = out.split("\n")
    assert len(traces) == 5
    assert "Sw1   : __________----------" in traces
    assert "Sw2   : ____________________" in traces
    assert "Or1   : __________----------" in traces

    # Clock could be anywhere in its cycle, but its half period is 2
    assert (
        "Clock1: __--__--__--__--__--" in traces
        or "Clock1: _--__--__--__--__--_" in traces
        or "Clock1: --__--__--__--__--__" in traces
        or "Clock1: -__--__--__--__--__-" in traces
    )

    assert "" in traces  # additional empty line at the end


# ---------------------------------------------------------------------------
# Monitors coverage: removal, missing-monitor getters, and display glyphs
# ---------------------------------------------------------------------------


def test_remove_monitor_new(new_monitors):
    """remove_monitor deletes existing monitors and rejects unknown ones."""
    names = new_monitors.names
    [SW1_ID, GHOST_ID] = names.lookup(["Sw1", "Ghost"])

    assert new_monitors.remove_monitor(SW1_ID, None) is True
    assert (SW1_ID, None) not in new_monitors.monitors_dictionary
    # Removing it again (or anything unknown) fails
    assert new_monitors.remove_monitor(SW1_ID, None) is False
    assert new_monitors.remove_monitor(GHOST_ID, None) is False


def test_get_monitor_signal_missing(new_monitors):
    """get_monitor_signal returns None for signals that are not monitored."""
    names = new_monitors.names
    [GHOST_ID] = names.lookup(["Ghost"])

    assert new_monitors.get_monitor_signal(GHOST_ID, None) is None


def test_get_margin_empty():
    """get_margin returns None when nothing is monitored."""
    new_names = Names()
    new_errors = Errors()
    new_devices = Devices(new_names, new_errors)
    new_network = Network(new_names, new_devices, new_errors)
    empty_monitors = Monitors(new_names, new_devices, new_network, new_errors)

    assert empty_monitors.get_margin() is None


def test_display_signals_all_glyphs(new_monitors, capsys):
    """display_signals prints '-', '_', '/', '\\', and ' ' for the signals."""
    names = new_monitors.names
    devices = new_monitors.devices
    [SW1_ID, SW2_ID, OR1_ID] = names.lookup(["Sw1", "Sw2", "Or1"])

    new_monitors.remove_monitor(SW2_ID, None)
    new_monitors.remove_monitor(OR1_ID, None)
    new_monitors.monitors_dictionary[(SW1_ID, None)] = [
        devices.HIGH,
        devices.LOW,
        devices.RISING,
        devices.FALLING,
        devices.BLANK,
    ]

    new_monitors.display_signals()
    captured = capsys.readouterr()
    assert "Sw1: -_/\\ " in captured.out


def test_signal_getters_missing_monitor(new_monitors):
    """The signal getters return empty values for unknown monitors."""
    names = new_monitors.names
    [GHOST_ID] = names.lookup(["Ghost"])

    assert new_monitors.get_signal_values(GHOST_ID, None) == []
    assert new_monitors.get_signal_trace(GHOST_ID, None) == []
    assert new_monitors.get_signal_length(GHOST_ID, None) == 0


def test_record_signals_appends_levels(new_monitors):
    """record_signals appends the current level of every monitored output."""
    names = new_monitors.names
    devices = new_monitors.devices
    [SW1_ID] = names.lookup(["Sw1"])

    new_monitors.record_signals()
    new_monitors.record_signals()
    assert new_monitors.get_signal_length(SW1_ID, None) == 2
    assert new_monitors.get_signal_values(SW1_ID, None) == [
        devices.LOW,
        devices.LOW,
    ]

    new_monitors.reset_monitors()
    assert new_monitors.get_signal_length(SW1_ID, None) == 0
