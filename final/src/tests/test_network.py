"""Test the network module."""

import pytest

from errors import Errors, ErrorType  # noqa: F401
from lang.names import Names
from simulation.devices import Devices
from simulation.network import Network


@pytest.fixture
def new_network():
    """Return a new instance of the Network class."""
    new_names = Names()
    new_errors = Errors()
    new_devices = Devices(new_names, new_errors)
    return Network(new_names, new_devices, new_errors)


@pytest.fixture
def network_with_devices():
    """Return a Network class instance with three devices in the network."""
    new_names = Names()
    new_errors = Errors()
    new_devices = Devices(new_names, new_errors)
    new_network = Network(new_names, new_devices, new_errors)

    [SW1_ID, SW2_ID, OR1_ID] = new_names.lookup(["Sw1", "Sw2", "Or1"])

    # Add devices
    new_devices.make_device(SW1_ID, new_devices.SWITCH, "0")
    new_devices.make_device(SW2_ID, new_devices.SWITCH, "0")
    new_devices.make_device(OR1_ID, new_devices.OR, "2")

    return new_network


def test_get_connected_output(network_with_devices):
    """Test if the output connected to a given input port is correct."""
    network = network_with_devices
    devices = network.devices
    names = devices.names

    [SW1_ID, SW2_ID, OR1_ID, I1, I2] = names.lookup(["Sw1", "Sw2", "Or1", "I1", "I2"])
    # Inputs are unconnected, get_connected_output should return None
    assert network.get_connected_output(OR1_ID, I1) is None
    assert network.get_connected_output(OR1_ID, I2) is None

    # Make connections
    network.make_connection(SW1_ID, None, OR1_ID, I1)
    network.make_connection(SW2_ID, None, OR1_ID, I2)

    assert network.get_connected_output(OR1_ID, I1) == (SW1_ID, None)
    assert network.get_connected_output(OR1_ID, I2) == (SW2_ID, None)

    # Not a valid port for Sw1, get_connected_output should return None
    assert network.get_connected_output(SW1_ID, I2) is None


def test_get_input_signal(network_with_devices):
    """Test if the signal at a given input port is correct."""
    network = network_with_devices
    devices = network.devices
    names = devices.names

    [SW1_ID, SW2_ID, OR1_ID, I1, I2] = names.lookup(["Sw1", "Sw2", "Or1", "I1", "I2"])
    # Inputs are unconnected, get_input_signal should return None
    assert network.get_input_signal(OR1_ID, I1) is None
    assert network.get_input_signal(OR1_ID, I2) is None

    # Make connections
    network.make_connection(SW1_ID, None, OR1_ID, I1)
    network.make_connection(SW2_ID, None, OR1_ID, I2)

    # Set Sw2 output to HIGH
    switch2 = devices.get_device(SW2_ID)
    switch2.outputs[None] = devices.HIGH

    assert network.get_input_signal(OR1_ID, I1) == devices.LOW
    assert network.get_input_signal(OR1_ID, I2) == devices.HIGH


def test_get_output_signal(network_with_devices):
    """Test if the signal level at the given output is correct."""
    network = network_with_devices
    devices = network.devices
    names = devices.names

    [OR1_ID] = names.lookup(["Or1"])

    assert network.get_output_signal(OR1_ID, None) == devices.LOW

    # Set Or1 output to HIGH
    or1 = devices.get_device(OR1_ID)
    or1.outputs[None] = devices.HIGH

    assert network.get_output_signal(OR1_ID, None) == devices.HIGH


def test_check_network(network_with_devices):
    """Test if the signal at a given input port is correct."""
    network = network_with_devices
    devices = network.devices
    names = devices.names

    [SW1_ID, SW2_ID, OR1_ID, I1, I2] = names.lookup(["Sw1", "Sw2", "Or1", "I1", "I2"])

    # Inputs are unconnected, check_network() should return False
    assert not network.check_network()

    # Make connections
    network.make_connection(SW1_ID, None, OR1_ID, I1)
    network.make_connection(SW2_ID, None, OR1_ID, I2)

    # Inputs are now connected, check_network() should return True
    assert network.check_network()


def test_make_connection(network_with_devices):
    """Test if the make_connection function correctly connects devices."""
    network = network_with_devices
    devices = network.devices
    names = devices.names

    [SW1_ID, SW2_ID, OR1_ID, I1, I2] = names.lookup(["Sw1", "Sw2", "Or1", "I1", "I2"])

    or1 = devices.get_device(OR1_ID)

    # or1 inputs are initially unconnected
    assert or1.inputs == {I1: None, I2: None}

    # Make connections
    network.make_connection(SW1_ID, None, OR1_ID, I1)
    network.make_connection(SW2_ID, None, OR1_ID, I2)

    # or1 inputs should now be connected
    sw1 = devices.get_device(SW1_ID)
    sw2 = devices.get_device(SW2_ID)
    assert or1.inputs == {I1: (sw1, None), I2: (sw2, None)}


@pytest.mark.parametrize(
    "function_args, error",
    [
        # I1 is not a valid device id
        ("(I1, I1, OR1_ID, I2)", "ErrorType.NETWORK_DEVICE_ABSENT"),
        ("(OR1_ID, I2, OR1_ID, I2)", "ErrorType.NETWORK_INPUT_TO_INPUT"),
        ("(SW1_ID, None, OR1_ID, None)", "ErrorType.NETWORK_OUTPUT_TO_OUTPUT"),
        # Switch device does not have port I1, so give PORT_ABSENT_ERROR
        ("(SW1_ID, I1, OR1_ID, I2)", "ErrorType.NETWORK_PORT_ABSENT"),
        # Output first
        ("(SW2_ID, None, OR1_ID, I2)", "None"),
        # Input first
        ("(OR1_ID, I2, SW2_ID, None)", "None"),
        # Note: Or1.I1 will have been connected earlier in the function
        ("(SW1_ID, None, OR1_ID, I1)", "ErrorType.NETWORK_INPUT_CONNECTED"),
    ],
)
def test_make_connection_gives_error(network_with_devices, function_args, error):
    """Test if the make_connection function returns the correct errors."""
    network = network_with_devices
    devices = network.devices
    names = devices.names

    [SW1_ID, SW2_ID, OR1_ID, I1, I2] = names.lookup(["Sw1", "Sw2", "Or1", "I1", "I2"])

    # Connect Or1.I1 to Sw1
    network.make_connection(SW1_ID, None, OR1_ID, I1)

    # left_expression is of the form: network.make_connection(...)
    left_expression = eval("".join(["network.make_connection", function_args]))
    right_expression = eval(error)
    assert left_expression[0] == right_expression


def test_execute_xor(new_network):
    """Test if execute_network returns the correct output for XOR gates."""
    network = new_network
    devices = network.devices
    names = devices.names

    [SW1_ID, SW2_ID, XOR1_ID, I1, I2] = names.lookup(["Sw1", "Sw2", "Xor1", "I1", "I2"])

    # Make devices
    devices.make_device(XOR1_ID, devices.XOR)
    devices.make_device(SW1_ID, devices.SWITCH, 0)
    devices.make_device(SW2_ID, devices.SWITCH, 0)

    # Make connections
    network.make_connection(SW1_ID, None, XOR1_ID, I1)
    network.make_connection(SW2_ID, None, XOR1_ID, I2)

    network.execute_network()
    assert new_network.get_output_signal(XOR1_ID, None) == devices.LOW

    # Set Sw1 to HIGH
    devices.set_switch(SW1_ID, devices.HIGH)
    network.execute_network()
    assert network.get_output_signal(XOR1_ID, None) == devices.HIGH

    # Set Sw2 to HIGH
    devices.set_switch(SW2_ID, devices.HIGH)
    network.execute_network()
    assert network.get_output_signal(XOR1_ID, None) == devices.LOW


@pytest.mark.parametrize(
    "gate_id, switch_outputs, gate_output, gate_kind",
    [
        ("AND1_ID", ["LOW", "HIGH", "LOW"], "LOW", "devices.AND"),
        ("AND1_ID", ["HIGH", "HIGH", "HIGH"], "HIGH", "devices.AND"),
        ("NAND1_ID", ["HIGH", "HIGH", "HIGH"], "LOW", "devices.NAND"),
        ("NAND1_ID", ["HIGH", "HIGH", "LOW"], "HIGH", "devices.NAND"),
        ("OR1_ID", ["LOW", "LOW", "LOW"], "LOW", "devices.OR"),
        ("OR1_ID", ["LOW", "HIGH", "HIGH"], "HIGH", "devices.OR"),
        ("NOR1_ID", ["HIGH", "LOW", "HIGH"], "LOW", "devices.NOR"),
        ("NOR1_ID", ["LOW", "LOW", "LOW"], "HIGH", "devices.NOR"),
    ],
)
def test_execute_non_xor_gates(
    new_network, gate_id, switch_outputs, gate_output, gate_kind
):
    """Test if execute_network returns the correct output for non-XOR gates."""
    network = new_network
    devices = network.devices
    names = devices.names

    [AND1_ID, OR1_ID, NAND1_ID, NOR1_ID, SW1_ID, SW2_ID, SW3_ID, I1, I2, I3] = (
        names.lookup(
            ["And1", "Or1", "Nand1", "Nor1", "Sw1", "Sw2", "Sw3", "I1", "I2", "I3"]
        )
    )

    # Ruff cannot detect these two since they are
    # referenced as strings passed into eval().
    LOW = devices.LOW  # noqa: F841
    HIGH = devices.HIGH  # noqa: F841

    # Make devices
    gate_id = eval(gate_id)
    gate_kind = eval(gate_kind)
    devices.make_device(gate_id, gate_kind, 3)
    devices.make_device(SW1_ID, devices.SWITCH, 0)
    devices.make_device(SW2_ID, devices.SWITCH, 0)
    devices.make_device(SW3_ID, devices.SWITCH, 0)

    # Make connections
    network.make_connection(SW1_ID, None, gate_id, I1)
    network.make_connection(SW2_ID, None, gate_id, I2)
    network.make_connection(SW3_ID, None, gate_id, I3)

    # Set switches
    switches = [SW1_ID, SW2_ID, SW3_ID]
    for i, switch_output in enumerate(switch_outputs):
        devices.set_switch(switches[i], eval(switch_output))

    network.execute_network()
    assert network.get_output_signal(gate_id, None) == eval(gate_output)


def test_execute_non_gates(new_network):
    """Test if execute_network returns the correct output for non-gate devices.

    Tests switches, D-types and clocks.
    """
    network = new_network
    devices = network.devices
    names = devices.names

    LOW = devices.LOW
    HIGH = devices.HIGH

    # Make different devices
    [SW1_ID, SW2_ID, SW3_ID, CL_ID, D_ID] = names.lookup(
        ["Sw1", "Sw2", "Sw3", "Clock1", "D1"]
    )
    devices.make_device(SW1_ID, devices.SWITCH, 1)
    devices.make_device(SW2_ID, devices.SWITCH, 0)
    devices.make_device(SW3_ID, devices.SWITCH, 0)
    devices.make_device(CL_ID, devices.CLOCK, 1)
    devices.make_device(D_ID, devices.D_TYPE)

    # Make connections
    network.make_connection(SW1_ID, None, D_ID, devices.DATA_ID)
    network.make_connection(CL_ID, None, D_ID, devices.CLK_ID)
    network.make_connection(SW2_ID, None, D_ID, devices.SET_ID)
    network.make_connection(SW3_ID, None, D_ID, devices.CLEAR_ID)

    # Get device outputs, the expression is in a string here so that it
    # can be re-evaluated again after executing devices
    sw1_output = "network.get_output_signal(SW1_ID, None)"
    sw2_output = "network.get_output_signal(SW2_ID, None)"
    sw3_output = "network.get_output_signal(SW3_ID, None)"
    clock_output = "network.get_output_signal(CL_ID, None)"
    dtype_Q = "network.get_output_signal(D_ID, devices.Q_ID)"
    dtype_QBAR = "network.get_output_signal(D_ID, devices.QBAR_ID)"

    # Execute devices until the clock is LOW at the start of its
    # period
    clock_device = devices.get_device(CL_ID)
    network.execute_network()
    while clock_device.clock_counter != 1 or eval(clock_output) != LOW:
        network.execute_network()

    # The clock is not rising yet, Q could be (randomly) HIGH or LOW
    assert [
        eval(sw1_output),
        eval(sw2_output),
        eval(sw3_output),
        eval(clock_output),
    ] == [HIGH, LOW, LOW, LOW]

    assert eval(dtype_Q) in [HIGH, LOW]
    assert eval(dtype_QBAR) == network.invert_signal(eval(dtype_Q))

    network.execute_network()  # the clock has risen
    # While sw1(DATA) is high, Q has now changed to HIGH
    assert [
        eval(sw1_output),
        eval(sw2_output),
        eval(sw3_output),
        eval(clock_output),
        eval(dtype_Q),
        eval(dtype_QBAR),
    ] == [HIGH, LOW, LOW, HIGH, HIGH, LOW]

    devices.set_switch(SW1_ID, LOW)  # Sw1 is connected to DATA
    devices.set_switch(SW2_ID, HIGH)  # Sw2 is connected to SET
    network.execute_network()  # the clock is not rising yet
    network.execute_network()  # the clock has risen
    # Even if sw1(DATA) is LOW, and the clock is rising,
    # sw2(SET) is HIGH, so Q is HIGH
    assert [
        eval(sw1_output),
        eval(sw2_output),
        eval(sw3_output),
        eval(clock_output),
        eval(dtype_Q),
        eval(dtype_QBAR),
    ] == [LOW, HIGH, LOW, HIGH, HIGH, LOW]

    devices.set_switch(SW1_ID, HIGH)  # Sw1 is connected to DATA
    devices.set_switch(SW2_ID, LOW)  # Sw2 is connected to SET
    devices.set_switch(SW3_ID, HIGH)  # Sw3 is connected to CLEAR
    network.execute_network()  # the clock is not rising yet
    network.execute_network()  # the clock has risen
    # Even if sw1(DATA) is HIGH, and the clock is rising,
    # sw3(CLEAR) is HIGH, so Q is LOW
    assert [
        eval(sw1_output),
        eval(sw2_output),
        eval(sw3_output),
        eval(clock_output),
        eval(dtype_Q),
        eval(dtype_QBAR),
    ] == [HIGH, LOW, HIGH, HIGH, LOW, HIGH]


def test_oscillating_network(new_network):
    """Test if the execute_network returns False for oscillating networks."""
    network = new_network
    devices = network.devices
    names = devices.names

    [NOR1, I1] = names.lookup(["Nor1", "I1"])
    # Make NOR gate
    devices.make_device(NOR1, devices.NOR, 1)

    # Connect the NOR gate to itself
    network.make_connection(NOR1, None, NOR1, I1)

    assert not network.execute_network()


# ---------------------------------------------------------------------------
# SIGGEN and RC runtime behaviour
# ---------------------------------------------------------------------------


def _settled_output(network, device_id):
    """Return a device's settled output signal after an execute_network call."""
    return network.get_output_signal(device_id, None)


def test_rc_stays_high_then_falls(new_network):
    """An RC outputs HIGH for exactly its delay, then LOW forever after."""
    network = new_network
    devices = network.devices
    names = devices.names
    [RC_ID] = names.lookup(["Rc"])

    devices.make_device(RC_ID, devices.RC, "3")

    trace = []
    for _ in range(6):
        assert network.execute_network()
        trace.append(_settled_output(network, RC_ID))

    H, L = devices.HIGH, devices.LOW
    assert trace == [H, H, H, L, L, L]


def test_rc_delay_one_falls_after_first_cycle(new_network):
    """An RC with delay 1 is HIGH for one cycle only."""
    network = new_network
    devices = network.devices
    names = devices.names
    [RC_ID] = names.lookup(["Rc"])

    devices.make_device(RC_ID, devices.RC, "1")

    trace = []
    for _ in range(4):
        assert network.execute_network()
        trace.append(_settled_output(network, RC_ID))

    H, L = devices.HIGH, devices.LOW
    assert trace == [H, L, L, L]


def test_siggen_follows_pattern_cyclically(new_network):
    """A SIGGEN replays its bit pattern cyclically, starting at the first bit."""
    network = new_network
    devices = network.devices
    names = devices.names
    [SIG_ID] = names.lookup(["Sig"])

    devices.make_device(SIG_ID, devices.SIGGEN, "0110")
    # Before any cycle runs, the output already shows the first bit
    assert _settled_output(network, SIG_ID) == devices.LOW

    trace = []
    for _ in range(8):
        assert network.execute_network()
        trace.append(_settled_output(network, SIG_ID))

    H, L = devices.HIGH, devices.LOW
    assert trace == [L, H, H, L, L, H, H, L]


def test_siggen_constant_patterns(new_network):
    """Single-bit sequences produce constant outputs."""
    network = new_network
    devices = network.devices
    names = devices.names
    [HI_ID, LO_ID] = names.lookup(["Hi", "Lo"])

    devices.make_device(HI_ID, devices.SIGGEN, "1")
    devices.make_device(LO_ID, devices.SIGGEN, "0")

    for _ in range(4):
        assert network.execute_network()
        assert _settled_output(network, HI_ID) == devices.HIGH
        assert _settled_output(network, LO_ID) == devices.LOW


def test_rc_gates_a_siggen_through_and(new_network):
    """An AND of a constant-1 SIGGEN and an RC mirrors the RC's fall-off."""
    network = new_network
    devices = network.devices
    names = devices.names
    [SIG_ID, RC_ID, G_ID, I1, I2] = names.lookup(["Sig", "Rc", "G", "I1", "I2"])

    devices.make_device(SIG_ID, devices.SIGGEN, "1")
    devices.make_device(RC_ID, devices.RC, "2")
    devices.make_device(G_ID, devices.AND, "2")

    assert network.make_connection(SIG_ID, None, G_ID, I1) == (None, {})
    assert network.make_connection(RC_ID, None, G_ID, I2) == (None, {})

    trace = []
    for _ in range(4):
        assert network.execute_network()
        trace.append(_settled_output(network, G_ID))

    H, L = devices.HIGH, devices.LOW
    assert trace == [H, H, L, L]


def test_siggen_rc_full_pipeline_via_monitors():
    """A parsed SIGGEN+RC circuit records the expected monitor traces."""
    import tempfile

    from lang.parse import Parser
    from lang.scanner import Scanner
    from simulation.monitors import Monitors

    source = (
        "DEVICES {\n"
        "SG is SIGGEN with sequence 0101;\n"
        "R is RC with delay 2;\n"
        "}\n"
        "CONNECTIONS {\n}\n"
        "MONITORS {\nSG;\nR;\n}"
    )
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".txt", delete=False, encoding="utf-8"
    ) as f:
        f.write(source)
        path = f.name

    names = Names()
    errors = Errors()
    devices = Devices(names, errors)
    network = Network(names, devices, errors)
    monitors = Monitors(names, devices, network, errors)
    parser = Parser(
        names, devices, network, monitors, Scanner(path, names, errors), errors
    )
    ok, _ = parser.parse_network()
    assert ok

    for _ in range(6):
        assert network.execute_network()
        monitors.record_signals()

    [SG_ID, R_ID] = names.lookup(["SG", "R"])
    H, L = devices.HIGH, devices.LOW
    assert monitors.get_signal_values(SG_ID, None) == [L, H, L, H, L, H]
    assert monitors.get_signal_values(R_ID, None) == [H, H, L, L, L, L]


# ---------------------------------------------------------------------------
# Network coverage: failure paths and signal-table edges
# ---------------------------------------------------------------------------


def test_oscillating_network_returns_false(new_network):
    """A ring of three inverters never settles, so execute_network fails."""
    network = new_network
    devices = network.devices
    names = devices.names
    [G1, G2, G3, I1] = names.lookup(["G1", "G2", "G3", "I1"])

    for gate_id in (G1, G2, G3):
        devices.make_device(gate_id, devices.NAND, "1")

    assert network.make_connection(G3, None, G1, I1) == (None, {})
    assert network.make_connection(G1, None, G2, I1) == (None, {})
    assert network.make_connection(G2, None, G3, I1) == (None, {})

    assert network.execute_network() is False


@pytest.mark.parametrize(
    "kind_attr, prop",
    [
        ("SWITCH", "0"),
        ("CLOCK", "2"),
        ("RC", "2"),
        ("SIGGEN", "01"),
        ("RAND", None),
    ],
)
def test_execute_network_fails_on_corrupted_output(new_network, kind_attr, prop):
    """A BLANK output makes the corresponding execute_* helper fail."""
    network = new_network
    devices = network.devices
    names = devices.names
    [DEV_ID] = names.lookup(["Dev"])

    error, _ = devices.make_device(DEV_ID, getattr(devices, kind_attr), prop)
    assert error is None

    devices.get_device(DEV_ID).outputs[None] = devices.BLANK
    assert network.execute_network() is False


@pytest.mark.parametrize(
    "kind_attr, prop",
    [
        ("AND", "2"),
        ("OR", "2"),
        ("NAND", "2"),
        ("NOR", "2"),
        ("XOR", None),
        ("D_TYPE", None),
    ],
)
def test_execute_network_fails_on_unconnected_inputs(new_network, kind_attr, prop):
    """Gates and D-types with unconnected inputs make execution fail."""
    network = new_network
    devices = network.devices
    names = devices.names
    [DEV_ID] = names.lookup(["Dev"])

    error, _ = devices.make_device(DEV_ID, getattr(devices, kind_attr), prop)
    assert error is None

    assert network.execute_network() is False


def test_execute_dtype_with_corrupted_outputs(new_network):
    """A D-type whose Q/QBAR signals are corrupted fails to execute."""
    network = new_network
    devices = network.devices
    names = devices.names
    [D_ID, CLK_ID, SW_ID] = names.lookup(["D", "Clk", "Sw"])

    devices.make_device(D_ID, devices.D_TYPE, None)
    devices.make_device(CLK_ID, devices.CLOCK, "2")
    devices.make_device(SW_ID, devices.SWITCH, "0")

    assert network.make_connection(CLK_ID, None, D_ID, devices.CLK_ID) == (None, {})
    assert network.make_connection(SW_ID, None, D_ID, devices.SET_ID) == (None, {})
    assert network.make_connection(SW_ID, None, D_ID, devices.CLEAR_ID) == (None, {})
    assert network.make_connection(SW_ID, None, D_ID, devices.DATA_ID) == (None, {})

    # Sanity: the wired D-type executes fine
    assert network.execute_network() is True

    dtype = devices.get_device(D_ID)
    dtype.outputs[devices.Q_ID] = devices.BLANK
    assert network.execute_network() is False

    # Remove the outputs entirely: execute_d_type bails out early
    del dtype.outputs[devices.Q_ID]
    del dtype.outputs[devices.QBAR_ID]
    assert network.execute_network() is False


def test_update_and_invert_signal_edges(new_network):
    """update_signal rejects BLANK sources; invert_signal only flips H/L."""
    network = new_network
    devices = network.devices

    assert network.update_signal(devices.BLANK, devices.LOW) is None
    assert network.invert_signal(devices.LOW) == devices.HIGH
    assert network.invert_signal(devices.HIGH) == devices.LOW
    assert network.invert_signal(devices.RISING) is None
    assert network.invert_signal(devices.FALLING) is None


def test_get_output_signal_invalid_ids(network_with_devices):
    """get_output_signal returns None for unknown devices or ports."""
    network = network_with_devices
    names = network.devices.names
    [SW1_ID, GHOST_ID, Q_ID] = names.lookup(["Sw1", "Ghost", "Q"])

    assert network.get_output_signal(GHOST_ID, None) is None
    assert network.get_output_signal(SW1_ID, Q_ID) is None


def test_make_connection_error_paths(network_with_devices):
    """make_connection reports absent devices/ports and double connections."""
    network = network_with_devices
    devices = network.devices
    names = devices.names
    [SW1_ID, SW2_ID, OR1_ID, GHOST_ID, I1, Q] = names.lookup(
        ["Sw1", "Sw2", "Or1", "Ghost", "I1", "Q"]
    )

    # Second device absent
    error, details = network.make_connection(SW1_ID, None, GHOST_ID, None)
    assert error == ErrorType.NETWORK_DEVICE_ABSENT
    assert details == {"device_name": "Ghost"}

    # First port absent (Sw1 has no I1 input and no I1 output)
    error, details = network.make_connection(SW1_ID, I1, SW2_ID, None)
    assert error == ErrorType.NETWORK_PORT_ABSENT
    assert details["device_name"] == "Sw1"

    # Input already connected, reported in both connection directions
    assert network.make_connection(SW1_ID, None, OR1_ID, I1) == (None, {})
    error, _ = network.make_connection(SW2_ID, None, OR1_ID, I1)
    assert error == ErrorType.NETWORK_INPUT_CONNECTED
    error, _ = network.make_connection(OR1_ID, I1, SW2_ID, None)
    assert error == ErrorType.NETWORK_INPUT_CONNECTED

    # Two outputs cannot be wired together
    error, _ = network.make_connection(SW1_ID, None, OR1_ID, None)
    assert error == ErrorType.NETWORK_OUTPUT_TO_OUTPUT

    # Second port absent in the output-first direction (Or1 has no Q port)
    error, details = network.make_connection(SW1_ID, None, OR1_ID, Q)
    assert error == ErrorType.NETWORK_PORT_ABSENT
    assert details["device_name"] == "Or1"
    assert details["port_name"] == "Q"
