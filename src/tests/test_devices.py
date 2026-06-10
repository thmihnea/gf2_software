"""Test the devices module."""

import pytest

from errors import Errors, ErrorType  # noqa: F401
from lang.names import Names
from simulation.devices import Devices


@pytest.fixture
def new_devices():
    """Return a new instance of the Devices class."""
    new_names = Names()
    new_errors = Errors()
    return Devices(new_names, new_errors)


@pytest.fixture
def devices_with_items():
    """Return a Devices class instance with three devices in the network."""
    new_names = Names()
    new_errors = Errors()
    new_devices = Devices(new_names, new_errors)

    [AND1_ID, NOR1_ID, SW1_ID] = new_names.lookup(["And1", "Nor1", "Sw1"])

    new_devices.make_device(AND1_ID, new_devices.AND, 2)
    new_devices.make_device(NOR1_ID, new_devices.NOR, 16)
    new_devices.make_device(SW1_ID, new_devices.SWITCH, 0)

    return new_devices


def test_get_device(devices_with_items):
    """Test if get_device returns the correct device."""
    names = devices_with_items.names
    for device in devices_with_items.devices_list:
        assert devices_with_items.get_device(device.device_id) == device

        # get_device should return None for non-device IDs
        [X_ID] = names.lookup(["Random_non_device"])
        assert devices_with_items.get_device(X_ID) is None


def test_find_devices(devices_with_items):
    """Test if find_devices returns the correct devices of the given kind."""
    devices = devices_with_items
    names = devices.names
    device_names = [AND1_ID, NOR1_ID, SW1_ID] = names.lookup(["And1", "Nor1", "Sw1"])

    assert devices.find_devices() == device_names
    assert devices.find_devices(devices.AND) == [AND1_ID]
    assert devices.find_devices(devices.NOR) == [NOR1_ID]
    assert devices.find_devices(devices.SWITCH) == [SW1_ID]
    assert devices.find_devices(devices.XOR) == []


def test_make_device(new_devices):
    """Test if make_device correctly makes devices with their properties."""
    names = new_devices.names

    [NAND1_ID, CLOCK1_ID, D1_ID, I1_ID, I2_ID] = names.lookup(
        ["Nand1", "Clock1", "D1", "I1", "I2"]
    )
    new_devices.make_device(NAND1_ID, new_devices.NAND, 2)  # 2-input NAND
    # Clock half period is 5
    new_devices.make_device(CLOCK1_ID, new_devices.CLOCK, 5)
    new_devices.make_device(D1_ID, new_devices.D_TYPE)

    nand_device = new_devices.get_device(NAND1_ID)
    clock_device = new_devices.get_device(CLOCK1_ID)
    dtype_device = new_devices.get_device(D1_ID)

    assert nand_device.inputs == {I1_ID: None, I2_ID: None}
    assert clock_device.inputs == {}
    assert dtype_device.inputs == {
        new_devices.DATA_ID: None,
        new_devices.SET_ID: None,
        new_devices.CLEAR_ID: None,
        new_devices.CLK_ID: None,
    }

    assert nand_device.outputs == {None: new_devices.LOW}

    # Clock could be anywhere in its cycle
    assert clock_device.outputs in [{None: new_devices.LOW}, {None: new_devices.HIGH}]

    assert dtype_device.outputs == {
        new_devices.Q_ID: new_devices.LOW,
        new_devices.QBAR_ID: new_devices.LOW,
    }

    assert clock_device.clock_half_period == 5
    # Clock counter and D-type memory are initially at random states
    assert clock_device.clock_counter in range(5)
    assert dtype_device.dtype_memory in [new_devices.LOW, new_devices.HIGH]


@pytest.mark.parametrize(
    "function_args, error",
    [
        ("(AND1_ID, new_devices.AND, 17)", "ErrorType.INVALID_DEVICE_QUALIFIER"),
        ("(SW1_ID, new_devices.SWITCH, None)", "ErrorType.NO_DEVICE_QUALIFIER"),
        ("(X1_ID, new_devices.XOR, 2)", "ErrorType.UNNECESSARY_DEVICE_QUALIFIER"),
        ("(D_ID, D_ID, None)", "ErrorType.BAD_DEVICE"),
        ("(CL_ID, new_devices.CLOCK, 0)", "ErrorType.INVALID_DEVICE_QUALIFIER"),
        ("(CL_ID, new_devices.CLOCK, 10)", "None"),
        # Note: XOR device X2_ID will have been made earlier in the function
        ("(X2_ID, new_devices.XOR)", "ErrorType.DUPLICATE_DEVICES"),
    ],
)
def test_make_device_gives_errors(new_devices, function_args, error):
    """Test if make_device returns the appropriate errors."""
    names = new_devices.names
    [AND1_ID, SW1_ID, CL_ID, D_ID, X1_ID, X2_ID] = names.lookup(
        ["And1", "Sw1", "Clock1", "D1", "Xor1", "Xor2"]
    )

    # Add a XOR device: X2_ID
    new_devices.make_device(X2_ID, new_devices.XOR)

    # left_expression is of the form: new_devices.make_device(...)
    left_expression, _ = eval("".join(["new_devices.make_device", function_args]))
    right_expression = eval(error)
    assert left_expression == right_expression


def test_get_signal_name(devices_with_items):
    """Test if get_signal_name returns the correct signal name."""
    devices = devices_with_items
    names = devices.names
    [AND1, I1] = names.lookup(["And1", "I1"])

    assert devices.get_signal_name(AND1, I1) == "And1.I1"
    assert devices.get_signal_name(AND1, None) == "And1"


def test_get_signal_ids(devices_with_items):
    """Test if get_signal_ids returns the correct signal IDs."""
    devices = devices_with_items
    names = devices.names
    [AND1, I1] = names.lookup(["And1", "I1"])

    assert devices.get_signal_ids("And1.I1") == [AND1, I1]
    assert devices.get_signal_ids("And1") == [AND1, None]


def test_set_switch(new_devices):
    """Test if set_switch changes the switch state correctly."""
    names = new_devices.names
    # Make a switch
    [SW1_ID] = names.lookup(["Sw1"])
    new_devices.make_device(SW1_ID, new_devices.SWITCH, 1)
    switch_object = new_devices.get_device(SW1_ID)

    assert switch_object.switch_state == new_devices.HIGH

    # Set switch Sw1 to LOW
    new_devices.set_switch(SW1_ID, new_devices.LOW)
    assert switch_object.switch_state == new_devices.LOW


# ---------------------------------------------------------------------------
# SIGGEN, RC, and RAND construction
# ---------------------------------------------------------------------------


def test_make_rc_device(new_devices):
    """An RC device starts HIGH with its fall time stored and counter at 0."""
    names = new_devices.names
    [RC1_ID] = names.lookup(["Rc1"])

    error, _ = new_devices.make_device(RC1_ID, new_devices.RC, "5")
    assert error is None

    rc = new_devices.get_device(RC1_ID)
    assert rc.device_kind == new_devices.RC
    assert rc.inputs == {}
    assert rc.outputs == {None: new_devices.HIGH}
    assert rc.rc_fall_time == 5
    assert rc.rc_counter == 0


def test_make_siggen_device(new_devices):
    """A SIGGEN stores its raw bit string and starts on the first bit."""
    names = new_devices.names
    [S0_ID, S1_ID] = names.lookup(["Sig0", "Sig1"])

    error, _ = new_devices.make_device(S0_ID, new_devices.SIGGEN, "0110")
    assert error is None
    siggen0 = new_devices.get_device(S0_ID)
    assert siggen0.device_kind == new_devices.SIGGEN
    assert siggen0.inputs == {}
    assert siggen0.siggen_sequence == "0110"
    assert siggen0.siggen_period == 4
    assert siggen0.siggen_counter == 0
    # First bit 0: output starts LOW
    assert siggen0.outputs == {None: new_devices.LOW}

    error, _ = new_devices.make_device(S1_ID, new_devices.SIGGEN, "10")
    assert error is None
    siggen1 = new_devices.get_device(S1_ID)
    # First bit 1: output starts HIGH
    assert siggen1.outputs == {None: new_devices.HIGH}


def test_make_siggen_keeps_leading_zeros(new_devices):
    """A sequence of all zeros is stored verbatim, not collapsed to '0'."""
    names = new_devices.names
    [S_ID] = names.lookup(["Sig"])

    error, _ = new_devices.make_device(S_ID, new_devices.SIGGEN, "00001")
    assert error is None

    siggen = new_devices.get_device(S_ID)
    assert siggen.siggen_sequence == "00001"
    assert siggen.siggen_period == 5


@pytest.mark.parametrize(
    "kind_attr, prop, expected_error",
    [
        # RC: delay must be a strictly positive integer
        ("RC", "0", ErrorType.INVALID_DEVICE_QUALIFIER),
        ("RC", "-3", ErrorType.INVALID_DEVICE_QUALIFIER),
        ("RC", None, ErrorType.NO_DEVICE_QUALIFIER),
        ("RC", "7", None),
        # SIGGEN: sequence must contain only 0s and 1s
        ("SIGGEN", "0102031", ErrorType.INVALID_DEVICE_QUALIFIER),
        ("SIGGEN", "2", ErrorType.INVALID_DEVICE_QUALIFIER),
        ("SIGGEN", "abc", ErrorType.INVALID_DEVICE_QUALIFIER),
        ("SIGGEN", None, ErrorType.NO_DEVICE_QUALIFIER),
        ("SIGGEN", "01", None),
    ],
)
def test_make_rc_siggen_malicious_qualifiers(
    new_devices, kind_attr, prop, expected_error
):
    """RC/SIGGEN reject malicious qualifiers and accept valid ones."""
    names = new_devices.names
    [DEV_ID] = names.lookup(["Dev"])
    kind = getattr(new_devices, kind_attr)

    error, _ = new_devices.make_device(DEV_ID, kind, prop)
    assert error == expected_error

    if expected_error is None:
        assert new_devices.get_device(DEV_ID) is not None
    else:
        assert new_devices.get_device(DEV_ID) is None


def test_make_rand_device(new_devices):
    """A RAND device is created outputting either HIGH or LOW."""
    names = new_devices.names
    [RAND1_ID, RAND2_ID] = names.lookup(["Rand1", "Rand2"])

    error, _ = new_devices.make_device(RAND1_ID, new_devices.RAND)
    assert error is None
    rand = new_devices.get_device(RAND1_ID)
    assert rand.device_kind == new_devices.RAND
    assert rand.outputs[None] in [new_devices.LOW, new_devices.HIGH]

    # RAND takes no qualifier
    error, _ = new_devices.make_device(RAND2_ID, new_devices.RAND, "1")
    assert error == ErrorType.UNNECESSARY_DEVICE_QUALIFIER


def test_dtype_with_qualifier_rejected(new_devices):
    """A DTYPE declared with a qualifier raises UNNECESSARY_DEVICE_QUALIFIER."""
    names = new_devices.names
    [D_ID] = names.lookup(["D1"])

    error, _ = new_devices.make_device(D_ID, new_devices.D_TYPE, "1")
    assert error == ErrorType.UNNECESSARY_DEVICE_QUALIFIER


def test_clock_and_gate_missing_qualifier(new_devices):
    """CLOCK and gate devices require a qualifier."""
    names = new_devices.names
    [CL_ID, G_ID] = names.lookup(["Clk", "G"])

    error, _ = new_devices.make_device(CL_ID, new_devices.CLOCK, None)
    assert error == ErrorType.NO_DEVICE_QUALIFIER

    error, _ = new_devices.make_device(G_ID, new_devices.AND, None)
    assert error == ErrorType.NO_DEVICE_QUALIFIER


def test_cold_startup_resets_rc_and_siggen(new_devices):
    """cold_startup restores RC/SIGGEN outputs and counters after running."""
    names = new_devices.names
    [RC_ID, SIG_ID, CLK_ID, D_ID] = names.lookup(["Rc", "Sig", "Clk", "D"])

    new_devices.make_device(RC_ID, new_devices.RC, "2")
    new_devices.make_device(SIG_ID, new_devices.SIGGEN, "01")
    new_devices.make_device(CLK_ID, new_devices.CLOCK, "3")
    new_devices.make_device(D_ID, new_devices.D_TYPE)

    rc = new_devices.get_device(RC_ID)
    siggen = new_devices.get_device(SIG_ID)
    clock = new_devices.get_device(CLK_ID)
    dtype = new_devices.get_device(D_ID)

    # Pretend the simulation ran for a while
    rc.outputs[None] = new_devices.LOW
    rc.rc_counter = 9
    siggen.outputs[None] = new_devices.HIGH
    siggen.siggen_counter = 7

    new_devices.cold_startup()

    assert rc.outputs[None] == new_devices.HIGH
    assert rc.rc_counter == 0
    # First bit of "01" is 0: back to LOW
    assert siggen.outputs[None] == new_devices.LOW
    assert siggen.siggen_counter == 0
    assert clock.clock_counter in range(3)
    assert clock.outputs[None] in [new_devices.LOW, new_devices.HIGH]
    assert dtype.dtype_memory in [new_devices.LOW, new_devices.HIGH]


# ---------------------------------------------------------------------------
# Devices coverage: invalid-ID and invalid-kind branches
# ---------------------------------------------------------------------------


def test_add_input_output_invalid_device(new_devices):
    """add_input/add_output return False for unknown device IDs."""
    names = new_devices.names
    [GHOST_ID, I1_ID] = names.lookup(["Ghost", "I1"])

    assert new_devices.add_input(GHOST_ID, I1_ID) is False
    assert new_devices.add_output(GHOST_ID, None) is False


def test_get_signal_name_invalid(devices_with_items):
    """get_signal_name returns None for unknown ports or devices."""
    devices = devices_with_items
    names = devices.names
    [AND1, GHOST, Q] = names.lookup(["And1", "Ghost", "Q"])

    # Q is neither an input nor an output of an AND gate
    assert devices.get_signal_name(AND1, Q) is None
    assert devices.get_signal_name(GHOST, None) is None


def test_set_switch_invalid(devices_with_items):
    """set_switch returns False for unknown devices and non-switches."""
    devices = devices_with_items
    names = devices.names
    [AND1, GHOST] = names.lookup(["And1", "Ghost"])

    assert devices.set_switch(GHOST, devices.HIGH) is False
    assert devices.set_switch(AND1, devices.HIGH) is False
