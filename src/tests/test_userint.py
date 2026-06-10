"""Test the interactive command-line user interface."""

from unittest.mock import Mock

import pytest

from errors import Errors
from lang.names import Names
from simulation.devices import Devices
from simulation.monitors import Monitors
from simulation.network import Network
from userint import UserInterface


@pytest.fixture
def user_interface():
    """Return a user interface backed by a small device collection."""
    names = Names()
    errors = Errors()
    devices = Devices(names, errors)
    network = Network(names, devices, errors)
    monitors = Monitors(names, devices, network, errors)

    switch_id, dtype_id = names.lookup(["Sw1", "D1"])
    devices.make_device(switch_id, devices.SWITCH, "0")
    devices.make_device(dtype_id, devices.D_TYPE)

    return UserInterface(names, devices, network, monitors)


def set_line(user_interface, line):
    """Set a fresh command line on the interface."""
    user_interface.line = line
    user_interface.cursor = 0
    user_interface.character = ""


def test_command_interface_dispatches_commands(
    user_interface, monkeypatch, capsys
):
    """Commands are dispatched until q is entered."""
    entries = iter(["h", "s", "m", "z", "r", "c", "x", "q"])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(entries))

    handlers = {}
    for command, method_name in {
        "h": "help_command",
        "s": "switch_command",
        "m": "monitor_command",
        "z": "zap_command",
        "r": "run_command",
        "c": "continue_command",
    }.items():
        handlers[command] = Mock()
        monkeypatch.setattr(user_interface, method_name, handlers[command])

    user_interface.command_interface()

    for handler in handlers.values():
        handler.assert_called_once_with()

    output = capsys.readouterr().out
    assert "Logic Simulator: interactive command line user interface." in output
    assert "Invalid command. Enter 'h' for help." in output


def test_get_line_reprompts_after_empty_input(user_interface, monkeypatch):
    """An empty input line is ignored and the cursor is reset."""
    entries = iter(["", "run 3"])
    prompts = []

    def fake_input(prompt):
        prompts.append(prompt)
        return next(entries)

    monkeypatch.setattr("builtins.input", fake_input)
    user_interface.cursor = 7

    user_interface.get_line()

    assert user_interface.line == "run 3"
    assert user_interface.cursor == 0
    assert prompts == ["#: ", "#: "]


def test_character_and_command_reading(user_interface):
    """Characters are consumed in order and commands skip leading spaces."""
    set_line(user_interface, " \tmonitor")

    assert user_interface.read_command() == "m"
    assert user_interface.character == "m"

    set_line(user_interface, "a")
    user_interface.get_character()
    assert user_interface.character == "a"
    user_interface.get_character()
    assert user_interface.character == ""


def test_read_string(user_interface, capsys):
    """Alphanumeric names are read until the first non-name character."""
    set_line(user_interface, "  Name42!")

    assert user_interface.read_string() == "Name42"
    assert user_interface.character == "!"

    set_line(user_interface, "  42Name")
    assert user_interface.read_string() is None
    assert "Error! Expected a name." in capsys.readouterr().out


def test_read_name_known_and_unknown(user_interface, capsys):
    """Known names return their IDs and unknown names are rejected."""
    set_line(user_interface, "Sw1")
    assert user_interface.read_name() == user_interface.names.query("Sw1")

    set_line(user_interface, "Missing")
    assert user_interface.read_name() is None
    assert "Error! Unknown name." in capsys.readouterr().out


def test_read_signal_name_with_and_without_port(user_interface):
    """Signal names support both default outputs and named ports."""
    set_line(user_interface, "Sw1")
    assert user_interface.read_signal_name() == [
        user_interface.names.query("Sw1"),
        None,
    ]

    set_line(user_interface, "D1.Q")
    assert user_interface.read_signal_name() == [
        user_interface.names.query("D1"),
        user_interface.names.query("Q"),
    ]


def test_read_signal_name_rejects_unknown_port(user_interface, capsys):
    """An unknown output port makes the whole signal name invalid."""
    set_line(user_interface, "D1.Missing")

    assert user_interface.read_signal_name() is None
    assert "Error! Unknown name." in capsys.readouterr().out


@pytest.mark.parametrize(
    "line, lower_bound, upper_bound, expected",
    [
        ("  0", 0, 10, 0),
        ("10", 0, 10, 10),
        ("123x", None, None, 123),
    ],
)
def test_read_number_valid(
    user_interface, line, lower_bound, upper_bound, expected
):
    """Numbers are parsed with inclusive or omitted bounds."""
    set_line(user_interface, line)
    assert user_interface.read_number(lower_bound, upper_bound) == expected


@pytest.mark.parametrize(
    "line, lower_bound, upper_bound, message",
    [
        ("name", 0, 10, "Error! Expected a number."),
        ("1", 2, None, "Number out of range."),
        ("11", None, 10, "Number out of range."),
    ],
)
def test_read_number_invalid(
    user_interface, capsys, line, lower_bound, upper_bound, message
):
    """Missing and out-of-range numbers are rejected."""
    set_line(user_interface, line)
    assert user_interface.read_number(lower_bound, upper_bound) is None
    assert message in capsys.readouterr().out


def test_help_command(user_interface, capsys):
    """Help lists every supported command."""
    user_interface.help_command()
    output = capsys.readouterr().out

    for command in ["r N", "c N", "s X N", "m X", "z X", "h", "q"]:
        assert command in output


def test_switch_command_sets_switch(user_interface, capsys):
    """A valid switch command changes the requested switch state."""
    set_line(user_interface, "Sw1 1")

    user_interface.switch_command()

    switch_id = user_interface.names.query("Sw1")
    switch = user_interface.devices.get_device(switch_id)
    assert switch.switch_state == user_interface.devices.HIGH
    assert "Successfully set switch." in capsys.readouterr().out


def test_switch_command_rejects_non_switch(user_interface, capsys):
    """A device that is not a switch cannot be set."""
    set_line(user_interface, "D1 1")

    user_interface.switch_command()

    assert "Error! Invalid switch." in capsys.readouterr().out


def test_monitor_and_zap_commands(user_interface, capsys):
    """Monitors can be created with history and then removed."""
    user_interface.cycles_completed = 3
    switch_id = user_interface.names.query("Sw1")

    set_line(user_interface, "Sw1")
    user_interface.monitor_command()

    assert user_interface.monitors.monitors_dictionary[(switch_id, None)] == [
        user_interface.devices.BLANK
    ] * 3
    assert "Successfully made monitor." in capsys.readouterr().out

    set_line(user_interface, "Sw1")
    user_interface.monitor_command()
    assert "Error! Could not make monitor." in capsys.readouterr().out

    set_line(user_interface, "Sw1")
    user_interface.zap_command()
    assert (switch_id, None) not in user_interface.monitors.monitors_dictionary
    assert "Successfully zapped monitor" in capsys.readouterr().out

    set_line(user_interface, "Sw1")
    user_interface.zap_command()
    assert "Error! Could not zap monitor." in capsys.readouterr().out


def test_run_network_records_and_displays_each_cycle(user_interface, monkeypatch):
    """A stable network records every cycle and displays the traces."""
    execute_network = Mock(return_value=True)
    record_signals = Mock()
    display_signals = Mock()
    monkeypatch.setattr(user_interface.network, "execute_network", execute_network)
    monkeypatch.setattr(user_interface.monitors, "record_signals", record_signals)
    monkeypatch.setattr(user_interface.monitors, "display_signals", display_signals)

    assert user_interface.run_network(3) is True
    assert execute_network.call_count == 3
    assert record_signals.call_count == 3
    display_signals.assert_called_once_with()


def test_run_network_stops_if_network_oscillates(
    user_interface, monkeypatch, capsys
):
    """An oscillating cycle stops execution without displaying traces."""
    execute_network = Mock(side_effect=[True, False])
    record_signals = Mock()
    display_signals = Mock()
    monkeypatch.setattr(user_interface.network, "execute_network", execute_network)
    monkeypatch.setattr(user_interface.monitors, "record_signals", record_signals)
    monkeypatch.setattr(user_interface.monitors, "display_signals", display_signals)

    assert user_interface.run_network(3) is False
    assert execute_network.call_count == 2
    record_signals.assert_called_once_with()
    display_signals.assert_not_called()
    assert "Error! Network oscillating." in capsys.readouterr().out


def test_run_command_starts_fresh_simulation(
    user_interface, monkeypatch, capsys
):
    """Run resets state, cold-starts devices, and stores completed cycles."""
    reset_monitors = Mock()
    cold_startup = Mock()
    run_network = Mock(return_value=True)
    monkeypatch.setattr(user_interface.monitors, "reset_monitors", reset_monitors)
    monkeypatch.setattr(user_interface.devices, "cold_startup", cold_startup)
    monkeypatch.setattr(user_interface, "run_network", run_network)
    user_interface.cycles_completed = 9
    set_line(user_interface, "4")

    user_interface.run_command()

    reset_monitors.assert_called_once_with()
    cold_startup.assert_called_once_with()
    run_network.assert_called_once_with(4)
    assert user_interface.cycles_completed == 4
    assert "Running for 4 cycles" in capsys.readouterr().out


def test_run_command_does_not_count_failed_run(user_interface, monkeypatch):
    """A failed run leaves the completed-cycle count at zero."""
    monkeypatch.setattr(user_interface.monitors, "reset_monitors", Mock())
    monkeypatch.setattr(user_interface.devices, "cold_startup", Mock())
    monkeypatch.setattr(user_interface, "run_network", Mock(return_value=False))
    user_interface.cycles_completed = 5
    set_line(user_interface, "2")

    user_interface.run_command()

    assert user_interface.cycles_completed == 0


def test_continue_command_requires_previous_run(
    user_interface, monkeypatch, capsys
):
    """Continue is rejected until a successful run has completed."""
    run_network = Mock()
    monkeypatch.setattr(user_interface, "run_network", run_network)
    set_line(user_interface, "2")

    user_interface.continue_command()

    run_network.assert_not_called()
    assert "Error! Nothing to continue. Run first." in capsys.readouterr().out


def test_continue_command_updates_total(user_interface, monkeypatch, capsys):
    """A successful continuation adds cycles to the running total."""
    run_network = Mock(return_value=True)
    monkeypatch.setattr(user_interface, "run_network", run_network)
    user_interface.cycles_completed = 3
    set_line(user_interface, "2")

    user_interface.continue_command()

    run_network.assert_called_once_with(2)
    assert user_interface.cycles_completed == 5
    assert "Continuing for 2 cycles. Total: 5" in capsys.readouterr().out


def test_continue_command_does_not_count_failed_run(
    user_interface, monkeypatch, capsys
):
    """A failed continuation preserves the previous cycle count."""
    monkeypatch.setattr(user_interface, "run_network", Mock(return_value=False))
    user_interface.cycles_completed = 3
    set_line(user_interface, "2")

    user_interface.continue_command()

    assert user_interface.cycles_completed == 3
    assert "Continuing for" not in capsys.readouterr().out
