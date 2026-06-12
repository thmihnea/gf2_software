"""Test the parser module using the harness."""

from errors import ErrorType, HelpType
from tests import (
    CircuitBuilder,
    DeviceKind,
    ExpectedConnection,
    ExpectedDevice,
    ExpectedError,
    ExpectedMonitor,
    InputPort,
    OutputPort,
)


def test_malicious_names_example():
    """Device names resembling keywords, inline comments, irregular spacing."""
    result = (
        CircuitBuilder()
        .write(
            "# Device names that resemble keywords (Nand, Switch1, Clk2) sit next to"
        )
        .write(
            "# real keywords on the same lines.  Every line carries a comment to stress"
        )
        .write(
            "# comment-skipping, and spacing between tokens is intentionally irregular."
        )
        .write("")
        .write("DEVICES { # open devices")
        .write(
            "    Switch1,   Switch2   are   SWITCH   with   initial"
            "   value   0 ; # two inputs"
        )
        .write(
            "    Nand        is        NAND   with   2   inputs"
            " ; # looks like keyword, is a name"
        )
        .write("    Clk2        is        CLOCK  with   period   3 ; # same for Clk2")
        .write("}")
        .write("")
        .write("CONNECTIONS { # open connections")
        .write("    Switch1   to   Nand.I1 ; # first input")
        .write("    Switch2   to   Nand.I2 ; # second input")
        .write(
            "    Clk2      to   Nand.I1"
            " ; # intentional double-connect for error coverage"
        )
        .write("}")
        .write("")
        .write("MONITORS { # open monitors")
        .write("    Nand ; # watch the gate output")
        .write("}")
        .parse()
    )

    result.assert_devices(
        [
            ExpectedDevice("Clk2", DeviceKind.CLOCK),
            ExpectedDevice("Nand", DeviceKind.NAND),
            ExpectedDevice("Switch1", DeviceKind.SWITCH),
            ExpectedDevice("Switch2", DeviceKind.SWITCH),
        ]
    )
    result.assert_connections(
        [
            ExpectedConnection("Switch1", OutputPort.NONE, "Nand", InputPort.I1),
            ExpectedConnection("Switch2", OutputPort.NONE, "Nand", InputPort.I2),
        ]
    )
    result.assert_monitors([ExpectedMonitor("Nand", OutputPort.NONE)])
    result.assert_errors(
        [ExpectedError(ErrorType.NETWORK_INPUT_CONNECTED, (14, 5), (14, 28))]
    )


def test_extreme_whitespace_nand_tokens_on_separate_lines():
    """NAND declaration with each keyword on its own line parses correctly."""
    result = (
        CircuitBuilder()
        .write("DEVICES {")
        .write("G      is      NAND")
        .write("")
        .write("with")
        .write("")
        .write("4")
        .write("")
        .write("inputs")
        .write(";")
        .write("}")
        .write("CONNECTIONS {")
        .write("")
        .write("}")
        .write("MONITORS {")
        .write("")
        .write("}")
        .parse()
    )

    result.assert_devices([ExpectedDevice("G", DeviceKind.NAND)])
    result.assert_connections([])
    result.assert_monitors([])
    result.assert_errors(
        [ExpectedError(ErrorType.NETWORK_INPUT_NOT_CONNECTED, None, None)]
    )


def test_extreme_whitespace_connection_each_token_on_own_line():
    """Connection 'SW to G.I1' with every token on its own line parses correctly."""
    result = (
        CircuitBuilder()
        .write("DEVICES {")
        .write("   SW     is     SWITCH     with     initial     value     0     ;")
        .write("   G      is     AND        with                 2         inputs ;")
        .write("}")
        .write("CONNECTIONS {")
        .write("")
        .write("")
        .write("   SW")
        .write("")
        .write("   to")
        .write("")
        .write("   G.I1")
        .write("")
        .write("   ;")
        .write("")
        .write("   SW")
        .write("")
        .write("   to")
        .write("")
        .write("   G.I2")
        .write("")
        .write("   ;")
        .write("")
        .write("}")
        .write("MONITORS {")
        .write("   G   ;")
        .write("}")
        .parse()
    )

    result.assert_devices(
        [
            ExpectedDevice("G", DeviceKind.AND),
            ExpectedDevice("SW", DeviceKind.SWITCH),
        ]
    )
    result.assert_connections(
        [
            ExpectedConnection("SW", OutputPort.NONE, "G", InputPort.I1),
            ExpectedConnection("SW", OutputPort.NONE, "G", InputPort.I2),
        ]
    )
    result.assert_monitors([ExpectedMonitor("G", OutputPort.NONE)])
    result.assert_errors([])


def test_extreme_whitespace_unknown_device_type_on_own_line():
    """Unknown device type on its own line raises EXPECTED_DEVICE_TYPE correctly."""
    result = (
        CircuitBuilder()
        .write("DEVICES {")
        .write("   G")
        .write("")
        .write("   is")
        .write("")
        .write("   WILEURHIWEHIEWHVIUERVILUESHJVIUESRJV")
        .write("")
        .write("   with")
        .write("")
        .write("   2")
        .write("")
        .write("   inputs")
        .write("")
        .write("   ;")
        .write("}")
        .write("CONNECTIONS {")
        .write("}")
        .write("MONITORS {")
        .write("}")
        .parse()
    )

    result.assert_devices([])
    result.assert_connections([])
    result.assert_monitors([])
    result.assert_errors(
        [ExpectedError(ErrorType.EXPECTED_DEVICE_TYPE, (6, 4), (6, 39))]
    )


def test_duplicate_monitor():
    """Test that monitoring the same port twice raises MONITORS_MONITOR_PRESENT."""
    result = (
        CircuitBuilder()
        .devices("SW is SWITCH with initial value 0;")
        .connections("")
        .monitors("SW;\nSW;")
        .parse()
    )

    result.assert_devices([ExpectedDevice("SW", DeviceKind.SWITCH)])
    result.assert_connections([])
    result.assert_monitors([ExpectedMonitor("SW", OutputPort.NONE)])
    result.assert_errors(
        [ExpectedError(ErrorType.MONITORS_MONITOR_PRESENT, (9, 1), (9, 3))]
    )


def test_monitor_clock_q_port():
    """Test that monitoring a CLOCK with .Q raises MONITORS_NOT_OUTPUT."""
    result = (
        CircuitBuilder()
        .devices("CLK1 is CLOCK with period 2;")
        .connections("")
        .monitors("CLK1.Q;")
        .parse()
    )

    result.assert_devices([ExpectedDevice("CLK1", DeviceKind.CLOCK)])
    result.assert_connections([])
    result.assert_errors([ExpectedError(ErrorType.MONITORS_NOT_OUTPUT, (8, 1), (8, 7))])


def test_double_connection_and_absent_port():
    """Test double-connecting an input and connecting to a non-existent input."""
    result = (
        CircuitBuilder()
        .devices(
            "G1 is NAND with 2 inputs;\nSA, SB, SC, SD are SWITCH with initial value 0;"
        )
        .connections("SA to G1.I1;\nSB to G1.I2;\nSC to G1.I2;\nSD to G1.I3;")
        .monitors("")
        .parse()
    )

    result.assert_devices(
        [
            ExpectedDevice("G1", DeviceKind.NAND),
            ExpectedDevice("SA", DeviceKind.SWITCH),
            ExpectedDevice("SB", DeviceKind.SWITCH),
            ExpectedDevice("SC", DeviceKind.SWITCH),
            ExpectedDevice("SD", DeviceKind.SWITCH),
        ]
    )

    result.assert_connections(
        [
            ExpectedConnection("SA", OutputPort.NONE, "G1", InputPort.I1),
            ExpectedConnection("SB", OutputPort.NONE, "G1", InputPort.I2),
        ]
    )

    result.assert_errors(
        [
            ExpectedError(ErrorType.NETWORK_INPUT_CONNECTED, (8, 1), (8, 12)),
            ExpectedError(ErrorType.NETWORK_PORT_ABSENT, (9, 1), (9, 12)),
        ]
    )


def test_reversed_connection_order():
    """Test that connections written input-first (G.I2 to SB) are accepted."""
    result = (
        CircuitBuilder()
        .devices("G is NAND with 2 inputs;\nSA, SB are SWITCH with initial value 0;")
        .connections("SA to G.I1;\nG.I2 to SB;")
        .monitors("")
        .parse()
    )

    result.assert_devices(
        [
            ExpectedDevice("G", DeviceKind.NAND),
            ExpectedDevice("SA", DeviceKind.SWITCH),
            ExpectedDevice("SB", DeviceKind.SWITCH),
        ]
    )

    result.assert_connections(
        [
            ExpectedConnection("SA", OutputPort.NONE, "G", InputPort.I1),
            ExpectedConnection("SB", OutputPort.NONE, "G", InputPort.I2),
        ]
    )

    result.assert_errors([])


def test_clock_period_zero():
    """Test that CLOCK with period 0 raises INVALID_DEVICE_QUALIFIER."""
    result = (
        CircuitBuilder()
        .devices("CLK is CLOCK with period 0;")
        .connections("")
        .monitors("")
        .parse()
    )
    result.assert_devices([])
    result.assert_errors(
        [ExpectedError(ErrorType.INVALID_DEVICE_QUALIFIER, (2, 1), (2, 27))]
    )


def test_switch_invalid_value():
    """Test that SWITCH with initial value 2 raises INVALID_DEVICE_QUALIFIER."""
    result = (
        CircuitBuilder()
        .devices("SW is SWITCH with initial value 2;")
        .connections("")
        .monitors("")
        .parse()
    )
    result.assert_devices([])
    result.assert_errors(
        [ExpectedError(ErrorType.INVALID_DEVICE_QUALIFIER, (2, 1), (2, 34))]
    )


def test_gate_zero_inputs():
    """Test that AND with 0 inputs raises INVALID_DEVICE_QUALIFIER."""
    result = (
        CircuitBuilder()
        .devices("G is AND with 0 inputs;")
        .connections("")
        .monitors("")
        .parse()
    )
    result.assert_devices([])
    result.assert_errors(
        [ExpectedError(ErrorType.INVALID_DEVICE_QUALIFIER, (2, 1), (2, 23))]
    )


def test_gate_too_many_inputs():
    """Test that AND with 17 inputs raises INVALID_DEVICE_QUALIFIER."""
    result = (
        CircuitBuilder()
        .devices("G is AND with 17 inputs;")
        .connections("")
        .monitors("")
        .parse()
    )
    result.assert_devices([])
    result.assert_errors(
        [ExpectedError(ErrorType.INVALID_DEVICE_QUALIFIER, (2, 1), (2, 24))]
    )


def test_missing_is():
    """Test that omitting 'is'/'are' raises EXPECTED_IS_OR_ARE."""
    result = (
        CircuitBuilder()
        .devices("G NAND with 2 inputs;")
        .connections("")
        .monitors("")
        .parse()
    )
    result.assert_devices([])
    result.assert_errors([ExpectedError(ErrorType.EXPECTED_IS_OR_ARE, (2, 3), (2, 6))])


def test_unknown_device_type():
    """Test that an unknown device type raises EXPECTED_DEVICE_TYPE."""
    result = (
        CircuitBuilder()
        .devices("G is BLAHsjkld1021 with 2 inputs;")
        .connections("")
        .monitors("")
        .parse()
    )
    result.assert_devices([])
    result.assert_errors(
        [ExpectedError(ErrorType.EXPECTED_DEVICE_TYPE, (2, 6), (2, 18))]
    )


def test_clock_missing_with():
    """Test that omitting 'with' in CLOCK definition raises INVALID_SYMBOL."""
    result = (
        CircuitBuilder()
        .devices("CLK is CLOCK period 2;")
        .connections("")
        .monitors("")
        .parse()
    )
    result.assert_devices([])
    result.assert_errors([ExpectedError(ErrorType.INVALID_SYMBOL, (2, 14), (2, 19))])


def test_clock_missing_period():
    """Test that omitting 'period' in CLOCK definition raises INVALID_SYMBOL."""
    result = (
        CircuitBuilder()
        .devices("CLK is CLOCK with 2;")
        .connections("")
        .monitors("")
        .parse()
    )
    result.assert_devices([])
    result.assert_errors([ExpectedError(ErrorType.INVALID_SYMBOL, (2, 19), (2, 19))])


def test_clock_non_numeric_period():
    """Test that a non-numeric period in CLOCK definition raises EXPECTED_NUMBER."""
    result = (
        CircuitBuilder()
        .devices("CLK is CLOCK with period X;")
        .connections("")
        .monitors("")
        .parse()
    )
    result.assert_devices([])
    result.assert_errors([ExpectedError(ErrorType.EXPECTED_NUMBER, (2, 26), (2, 26))])


def test_gate_missing_inputs_keyword():
    """Test that replacing 'inputs' with another word raises INVALID_SYMBOL."""
    result = (
        CircuitBuilder()
        .devices("G is AND with 2 gates;")
        .connections("")
        .monitors("")
        .parse()
    )
    result.assert_devices([])
    result.assert_errors([ExpectedError(ErrorType.INVALID_SYMBOL, (2, 17), (2, 21))])


def test_xor_with_qualifier():
    """Test that giving XOR a qualifier raises INVALID_SYMBOL (expects ';')."""
    result = (
        CircuitBuilder()
        .devices("X is XOR with 2 inputs;")
        .connections("")
        .monitors("")
        .parse()
    )
    result.assert_devices([])
    result.assert_errors([ExpectedError(ErrorType.INVALID_SYMBOL, (2, 10), (2, 13))])


def test_device_absent():
    """Test that referencing an undeclared device raises NETWORK_DEVICE_ABSENT."""
    result = (
        CircuitBuilder()
        .devices("SW is SWITCH with initial value 0;")
        .connections("SW to G.I1;")
        .monitors("")
        .parse()
    )

    result.assert_devices([ExpectedDevice("SW", DeviceKind.SWITCH)])
    result.assert_connections([])
    result.assert_monitors([])
    result.assert_errors(
        [ExpectedError(ErrorType.NETWORK_DEVICE_ABSENT, (5, 1), (5, 11))]
    )


def test_input_to_input():
    """Test that connecting two inputs directly raises NETWORK_INPUT_TO_INPUT."""
    result = (
        CircuitBuilder()
        .devices("G1, G2 are AND with 2 inputs;")
        .connections("G1.I1 to G2.I1;")
        .monitors("")
        .parse()
    )

    result.assert_devices(
        [
            ExpectedDevice("G1", DeviceKind.AND),
            ExpectedDevice("G2", DeviceKind.AND),
        ]
    )

    result.assert_connections([])

    result.assert_errors(
        [
            ExpectedError(ErrorType.NETWORK_INPUT_TO_INPUT, (5, 1), (5, 15)),
            ExpectedError(ErrorType.NETWORK_INPUT_NOT_CONNECTED, None, None),
        ]
    )


def test_output_to_output():
    """Test that connecting two switch outputs together raises an error."""
    result = (
        CircuitBuilder()
        .devices("SA, SB are SWITCH with initial value 0;")
        .connections("SA to SB;")
        .monitors("")
        .parse()
    )

    result.assert_devices(
        [
            ExpectedDevice("SA", DeviceKind.SWITCH),
            ExpectedDevice("SB", DeviceKind.SWITCH),
        ]
    )

    result.assert_connections([])

    result.assert_errors(
        [ExpectedError(ErrorType.NETWORK_OUTPUT_TO_OUTPUT, (5, 1), (5, 9))]
    )


def test_gate_self_loop():
    """Test that connecting an AND gate to itself raises NETWORK_SELF_LOOP."""
    result = (
        CircuitBuilder()
        .devices("G is AND with 2 inputs;\nSW is SWITCH with initial value 0;")
        .connections("SW to G.I1;\nG to G.I2;")
        .monitors("")
        .parse()
    )

    result.assert_devices(
        [
            ExpectedDevice("G", DeviceKind.AND),
            ExpectedDevice("SW", DeviceKind.SWITCH),
        ]
    )

    result.assert_connections(
        [ExpectedConnection("SW", OutputPort.NONE, "G", InputPort.I1)]
    )

    result.assert_errors(
        [
            ExpectedError(ErrorType.NETWORK_SELF_LOOP, (7, 1), (7, 10)),
            ExpectedError(ErrorType.NETWORK_INPUT_NOT_CONNECTED, None, None),
        ]
    )


def test_dtype_self_loop():
    """Test that connecting a DTYPE Q output back to DATA is allowed."""
    result = (
        CircuitBuilder()
        .devices(
            "F is DTYPE;CLK is CLOCK with period 1;SW is SWITCH with initial value 0;"
        )
        .connections("CLK to F.CLK;SW to F.SET;SW to F.CLEAR;F.Q to F.DATA;")
        .monitors("F.Q;F.QBAR;")
        .parse()
    )

    result.assert_devices(
        [
            ExpectedDevice("CLK", DeviceKind.CLOCK),
            ExpectedDevice("F", DeviceKind.DTYPE),
            ExpectedDevice("SW", DeviceKind.SWITCH),
        ]
    )

    result.assert_connections(
        [
            ExpectedConnection("CLK", OutputPort.NONE, "F", InputPort.CLK),
            ExpectedConnection("F", OutputPort.Q, "F", InputPort.DATA),
            ExpectedConnection("SW", OutputPort.NONE, "F", InputPort.CLEAR),
            ExpectedConnection("SW", OutputPort.NONE, "F", InputPort.SET),
        ]
    )

    result.assert_monitors(
        [
            ExpectedMonitor("F", OutputPort.Q),
            ExpectedMonitor("F", OutputPort.QBAR),
        ]
    )

    result.assert_errors([])


def test_sr_latch():
    """Test that an SR latch parses without errors."""
    result = (
        CircuitBuilder()
        .devices("G1, G2 are NOR with 2 inputs;\nS, R are SWITCH with initial value 0;")
        .connections("S to G1.I1;\nG2 to G1.I2;\nR to G2.I1;\nG1 to G2.I2;")
        .monitors("G1;\nG2;")
        .parse()
    )

    result.assert_devices(
        [
            ExpectedDevice("G1", DeviceKind.NOR),
            ExpectedDevice("G2", DeviceKind.NOR),
            ExpectedDevice("R", DeviceKind.SWITCH),
            ExpectedDevice("S", DeviceKind.SWITCH),
        ]
    )

    result.assert_connections(
        [
            ExpectedConnection("G1", OutputPort.NONE, "G2", InputPort.I2),
            ExpectedConnection("G2", OutputPort.NONE, "G1", InputPort.I2),
            ExpectedConnection("R", OutputPort.NONE, "G2", InputPort.I1),
            ExpectedConnection("S", OutputPort.NONE, "G1", InputPort.I1),
        ]
    )

    result.assert_monitors(
        [ExpectedMonitor("G1", OutputPort.NONE), ExpectedMonitor("G2", OutputPort.NONE)]
    )

    result.assert_errors([])


def test_simple_circuit():
    """Test case for a simple NAND circuit."""
    result = (
        CircuitBuilder()
        .devices(
            "G1, G2 are NAND with 2 inputs;\n"
            "S1, S2, S3 are SWITCH with initial value 0;"
        )
        .connections("S1 to G1.I1;\nS2 to G1.I2;\nG1 to G2.I1;\nS3 to G2.I2;")
        .monitors("G1;\nG2;")
        .parse()
    )

    result.assert_devices(
        [
            ExpectedDevice("S1", DeviceKind.SWITCH),
            ExpectedDevice("S2", DeviceKind.SWITCH),
            ExpectedDevice("S3", DeviceKind.SWITCH),
            ExpectedDevice("G1", DeviceKind.NAND),
            ExpectedDevice("G2", DeviceKind.NAND),
        ]
    )

    result.assert_connections(
        [
            ExpectedConnection("S1", OutputPort.NONE, "G1", InputPort.I1),
            ExpectedConnection("S2", OutputPort.NONE, "G1", InputPort.I2),
            ExpectedConnection("S3", OutputPort.NONE, "G2", InputPort.I2),
            ExpectedConnection("G1", OutputPort.NONE, "G2", InputPort.I1),
        ]
    )

    result.assert_monitors(
        [ExpectedMonitor("G1", OutputPort.NONE), ExpectedMonitor("G2", OutputPort.NONE)]
    )

    result.assert_errors([])


def test_unassigned_input():
    """Test case for an unassigned input."""
    result = (
        CircuitBuilder()
        .devices("A is NAND with 2 inputs;LOW is SWITCH with initial value 0;")
        .connections("LOW to A.I1;")
        .monitors("")
        .parse()
    )

    result.assert_devices(
        [ExpectedDevice("A", DeviceKind.NAND), ExpectedDevice("LOW", DeviceKind.SWITCH)]
    )

    result.assert_connections(
        [ExpectedConnection("LOW", OutputPort.NONE, "A", InputPort.I1)]
    )

    result.assert_errors(
        [ExpectedError(ErrorType.NETWORK_INPUT_NOT_CONNECTED, None, None)]
    )


def test_10k_gates():
    """Test that 10000 SWITCH devices can be declared and parsed."""
    n = 10000
    names = [f"S{i}" for i in range(n)]
    devices_str = ", ".join(names) + " are SWITCH with initial value 0;"

    result = CircuitBuilder().devices(devices_str).connections("").monitors("").parse()

    result.assert_devices(
        [ExpectedDevice(name, DeviceKind.SWITCH) for name in sorted(names)]
    )
    result.assert_connections([])
    result.assert_monitors([])
    result.assert_errors([])


def test_multi_instantiation():
    """Test that A,B,C,D,E,F,G,H are all created from a single declaration."""
    result = (
        CircuitBuilder()
        .devices("A, B, C, D, E, F, G, H are AND with 2 inputs;")
        .connections("")
        .monitors("")
        .parse()
    )

    result.assert_devices(
        [
            ExpectedDevice("A", DeviceKind.AND),
            ExpectedDevice("B", DeviceKind.AND),
            ExpectedDevice("C", DeviceKind.AND),
            ExpectedDevice("D", DeviceKind.AND),
            ExpectedDevice("E", DeviceKind.AND),
            ExpectedDevice("F", DeviceKind.AND),
            ExpectedDevice("G", DeviceKind.AND),
            ExpectedDevice("H", DeviceKind.AND),
        ]
    )

    result.assert_connections([])
    result.assert_monitors([])
    result.assert_errors(
        [ExpectedError(ErrorType.NETWORK_INPUT_NOT_CONNECTED, None, None)]
    )


def test_clock_invalid_input():
    """Test that connecting to CLK.I3 raises NETWORK_PORT_ABSENT."""
    result = (
        CircuitBuilder()
        .devices("CLK is CLOCK with period 1;\nSW is SWITCH with initial value 0;")
        .connections("SW to CLK.I3;")
        .monitors("")
        .parse()
    )

    result.assert_devices(
        [
            ExpectedDevice("CLK", DeviceKind.CLOCK),
            ExpectedDevice("SW", DeviceKind.SWITCH),
        ]
    )
    result.assert_connections([])
    result.assert_monitors([])
    result.assert_errors(
        [ExpectedError(ErrorType.NETWORK_PORT_ABSENT, (6, 1), (6, 13))]
    )


def test_dtype_invalid_input():
    """Test that connecting to F.I1 raises NETWORK_PORT_ABSENT (DTYPE has no I1)."""
    result = (
        CircuitBuilder()
        .devices("F is DTYPE;\nSW is SWITCH with initial value 0;")
        .connections("SW to F.I1;")
        .monitors("")
        .parse()
    )

    result.assert_devices(
        [
            ExpectedDevice("F", DeviceKind.DTYPE),
            ExpectedDevice("SW", DeviceKind.SWITCH),
        ]
    )
    result.assert_connections([])
    result.assert_monitors([])
    result.assert_errors(
        [
            ExpectedError(ErrorType.NETWORK_PORT_ABSENT, (6, 1), (6, 11)),
            ExpectedError(ErrorType.NETWORK_INPUT_NOT_CONNECTED, None, None),
        ]
    )


def test_xor_invalid_input():
    """Test that connecting to X.I3 raises NETWORK_PORT_ABSENT (XOR only has I1/I2)."""
    result = (
        CircuitBuilder()
        .devices("X is XOR;\nSW is SWITCH with initial value 0;")
        .connections("SW to X.I3;")
        .monitors("")
        .parse()
    )

    result.assert_devices(
        [
            ExpectedDevice("SW", DeviceKind.SWITCH),
            ExpectedDevice("X", DeviceKind.XOR),
        ]
    )
    result.assert_connections([])
    result.assert_monitors([])
    result.assert_errors(
        [
            ExpectedError(ErrorType.NETWORK_PORT_ABSENT, (6, 1), (6, 11)),
            ExpectedError(ErrorType.NETWORK_INPUT_NOT_CONNECTED, None, None),
        ]
    )


def test_gate_invalid_output():
    """Test that connecting to G.Q raises NETWORK_PORT_ABSENT (AND gates have no Q)."""
    result = (
        CircuitBuilder()
        .devices("G is AND with 2 inputs;\nSW is SWITCH with initial value 0;")
        .connections("SW to G.Q;")
        .monitors("")
        .parse()
    )

    result.assert_devices(
        [
            ExpectedDevice("G", DeviceKind.AND),
            ExpectedDevice("SW", DeviceKind.SWITCH),
        ]
    )
    result.assert_connections([])
    result.assert_monitors([])
    result.assert_errors(
        [
            ExpectedError(ErrorType.NETWORK_PORT_ABSENT, (6, 1), (6, 10)),
            ExpectedError(ErrorType.NETWORK_INPUT_NOT_CONNECTED, None, None),
        ]
    )


def test_double_instantiation():
    """Test that declaring the same device name twice raises DUPLICATE_DEVICES."""
    result = (
        CircuitBuilder()
        .devices("G1 is NAND with 2 inputs;\nG1 is AND with 2 inputs;")
        .connections("")
        .monitors("")
        .parse()
    )

    result.assert_devices([ExpectedDevice("G1", DeviceKind.NAND)])
    result.assert_connections([])
    result.assert_monitors([])
    result.assert_errors(
        [
            ExpectedError(ErrorType.DUPLICATE_DEVICES, (3, 1), (3, 24)),
            ExpectedError(ErrorType.NETWORK_INPUT_NOT_CONNECTED, None, None),
        ]
    )


def test_premature_section_ending_devices():
    """Test that a missing ';' at end of DEVICES raises PREMATURE_SECTION_ENDING."""
    result = (
        CircuitBuilder()
        .devices("SW is SWITCH with initial value 0")
        .connections("")
        .monitors("")
        .parse()
    )

    result.assert_devices([])
    result.assert_errors(
        [
            ExpectedError(ErrorType.INVALID_SYMBOL, (3, 1), (3, 1)),
            ExpectedError(ErrorType.PREMATURE_SECTION_ENDING, (3, 1), None),
        ]
    )


def test_premature_section_ending_connections():
    """Test that a missing ';' at end of CONNECTIONS raises PREMATURE_SECTION_ENDING."""
    result = (
        CircuitBuilder()
        .devices("SW is SWITCH with initial value 0;")
        .connections("SW to SW")
        .monitors("")
        .parse()
    )

    result.assert_devices([ExpectedDevice("SW", DeviceKind.SWITCH)])
    result.assert_connections([])
    result.assert_errors(
        [
            ExpectedError(ErrorType.INVALID_SYMBOL, (6, 1), (6, 1)),
            ExpectedError(ErrorType.PREMATURE_SECTION_ENDING, (6, 1), None),
        ]
    )


def test_premature_section_ending_monitors():
    """Test that a missing ';' at end of MONITORS raises PREMATURE_SECTION_ENDING."""
    result = (
        CircuitBuilder()
        .devices("SW is SWITCH with initial value 0;")
        .connections("")
        .monitors("SW")
        .parse()
    )

    result.assert_devices([ExpectedDevice("SW", DeviceKind.SWITCH)])
    result.assert_connections([])
    result.assert_monitors([])
    result.assert_errors(
        [
            ExpectedError(ErrorType.INVALID_SYMBOL, (9, 1), (9, 1)),
            ExpectedError(ErrorType.PREMATURE_SECTION_ENDING, (9, 1), None),
        ]
    )


def test_missing_semicolon_connections():
    """Test that a missing semicolon mid-connections section raises INVALID_SYMBOL."""
    result = (
        CircuitBuilder()
        .devices("SA, SB are SWITCH with initial value 0;\nG is AND with 2 inputs;")
        .connections("SA to G.I1\nSB to G.I2;")
        .monitors("")
        .parse()
    )

    result.assert_devices(
        [
            ExpectedDevice("G", DeviceKind.AND),
            ExpectedDevice("SA", DeviceKind.SWITCH),
            ExpectedDevice("SB", DeviceKind.SWITCH),
        ]
    )
    result.assert_connections([])
    result.assert_errors([ExpectedError(ErrorType.INVALID_SYMBOL, (7, 1), (7, 2))])


def test_missing_semicolon_monitors():
    """Test that a missing semicolon mid-monitors section raises INVALID_SYMBOL."""
    result = (
        CircuitBuilder()
        .devices("SW1, SW2 are SWITCH with initial value 0;")
        .connections("")
        .monitors("SW1\nSW2;")
        .parse()
    )

    result.assert_devices(
        [
            ExpectedDevice("SW1", DeviceKind.SWITCH),
            ExpectedDevice("SW2", DeviceKind.SWITCH),
        ]
    )
    result.assert_connections([])
    result.assert_monitors([])
    result.assert_errors([ExpectedError(ErrorType.INVALID_SYMBOL, (9, 1), (9, 3))])


def test_duplicate_devices():
    """Test case for duplicate devices."""
    result = (
        CircuitBuilder()
        .devices(
            "G1, G1 are NAND with 2 inputs;\nG1, S2 are SWITCH with initial value 0;"
        )
        .connections("S2 to G1.I1;\nS2 to G1.I2;")
        .monitors("")
        .parse()
    )

    result.assert_devices(
        [ExpectedDevice("G1", DeviceKind.NAND), ExpectedDevice("S2", DeviceKind.SWITCH)]
    )

    result.assert_connections(
        [
            ExpectedConnection("S2", OutputPort.NONE, "G1", InputPort.I1),
            ExpectedConnection("S2", OutputPort.NONE, "G1", InputPort.I2),
        ]
    )

    result.assert_monitors([])

    result.assert_errors(
        [
            ExpectedError(ErrorType.DUPLICATE_DEVICES, (2, 1), (2, 30)),
            ExpectedError(ErrorType.DUPLICATE_DEVICES, (3, 1), (3, 39)),
        ]
    )


def test_monitor_absent_device():
    """Test that monitoring an undeclared device raises NETWORK_DEVICE_ABSENT."""
    result = (
        CircuitBuilder()
        .devices("SW is SWITCH with initial value 0;")
        .connections("")
        .monitors("HAHAHAHAHA;")
        .parse()
    )

    result.assert_devices([ExpectedDevice("SW", DeviceKind.SWITCH)])
    result.assert_connections([])
    result.assert_monitors([])
    result.assert_errors(
        [ExpectedError(ErrorType.NETWORK_DEVICE_ABSENT, (8, 1), (8, 11))]
    )


def test_monitor_absent_port():
    """Test that monitoring SW.Q raises MONITORS_NOT_OUTPUT (SWITCH has no Q output)."""
    result = (
        CircuitBuilder()
        .devices("SW is SWITCH with initial value 0;")
        .connections("")
        .monitors("SW.Q;")
        .parse()
    )

    result.assert_devices([ExpectedDevice("SW", DeviceKind.SWITCH)])
    result.assert_connections([])
    result.assert_monitors([])
    result.assert_errors([ExpectedError(ErrorType.MONITORS_NOT_OUTPUT, (8, 1), (8, 5))])


def test_empty_sections():
    """Test that a circuit with all three sections empty parses without errors."""
    result = CircuitBuilder().devices("").connections("").monitors("").parse()

    result.assert_devices([])
    result.assert_connections([])
    result.assert_monitors([])
    result.assert_errors([])


def test_help_xor_qualifier():
    """A qualifier on XOR attaches the XOR device help note."""
    result = (
        CircuitBuilder()
        .devices("G1 is XOR with 2 inputs;")
        .connections("")
        .monitors("")
        .parse()
    )
    result.assert_errors(
        [ExpectedError(ErrorType.INVALID_SYMBOL, (2, 11), (2, 14), HelpType.DEVICE_XOR)]
    )


def test_help_clock_non_numeric_period():
    """A non-numeric CLOCK period attaches the CLOCK device help note."""
    result = (
        CircuitBuilder()
        .devices("CLK is CLOCK with period X;")
        .connections("")
        .monitors("")
        .parse()
    )
    result.assert_errors(
        [
            ExpectedError(
                ErrorType.EXPECTED_NUMBER, (2, 26), (2, 26), HelpType.DEVICE_CLOCK
            )
        ]
    )


def test_help_gate_bad_inputs_number():
    """A non-numeric gate input count attaches the gate device help note."""
    result = (
        CircuitBuilder()
        .devices("G is AND with two inputs;")
        .connections("")
        .monitors("")
        .parse()
    )
    result.assert_errors(
        [
            ExpectedError(
                ErrorType.EXPECTED_NUMBER, (2, 15), (2, 17), HelpType.DEVICE_GATE
            )
        ]
    )


def test_help_missing_is_or_are():
    """A missing 'is'/'are' attaches the device declaration help note."""
    result = (
        CircuitBuilder().devices("G NAND with 2 inputs;").connections("").monitors("")
    ).parse()
    result.assert_errors(
        [
            ExpectedError(
                ErrorType.EXPECTED_IS_OR_ARE,
                (2, 3),
                (2, 6),
                HelpType.DEVICE_DECLARATION,
            )
        ]
    )


def test_help_connection_missing_to():
    """A missing 'to' in a connection attaches the connection help note."""
    result = (
        CircuitBuilder()
        .devices("G1 is AND with 2 inputs;\nG2 is XOR;")
        .connections("G2 G1.I1;")
        .monitors("")
        .parse()
    )
    result.assert_errors(
        [ExpectedError(ErrorType.INVALID_SYMBOL, (6, 4), (6, 5), HelpType.CONNECTION)]
    )


def test_help_invalid_port():
    """An invalid port attaches the port help note."""
    result = (
        CircuitBuilder()
        .devices("G1 is AND with 2 inputs;\nG2 is XOR;")
        .connections("G2 to G1.bad;")
        .monitors("")
        .parse()
    )
    result.assert_errors(
        [ExpectedError(ErrorType.INVALID_PORT, (6, 10), (6, 12), HelpType.PORT)]
    )


def test_help_monitor_missing_semicolon():
    """A malformed monitor line attaches the monitor help note."""
    result = (
        CircuitBuilder()
        .devices("G1 is AND with 2 inputs;")
        .connections("")
        .monitors("G1 foo;")
        .parse()
    )
    result.assert_errors(
        [ExpectedError(ErrorType.INVALID_SYMBOL, (8, 4), (8, 6), HelpType.MONITOR)]
    )


# ---------------------------------------------------------------------------
# SIGGEN and RC parsing
# ---------------------------------------------------------------------------


def test_rc_device_instantiation():
    """An RC device declared with a positive delay is created without errors."""
    result = (
        CircuitBuilder()
        .devices("R1 is RC with delay 5;")
        .connections("")
        .monitors("R1;")
        .parse()
    )

    result.assert_devices([ExpectedDevice("R1", DeviceKind.RC)])
    result.assert_connections([])
    result.assert_monitors([ExpectedMonitor("R1", OutputPort.NONE)])
    result.assert_errors([])


def test_siggen_device_instantiation():
    """A SIGGEN device declared with a binary sequence is created cleanly."""
    result = (
        CircuitBuilder()
        .devices("SG is SIGGEN with sequence 01011;")
        .connections("")
        .monitors("SG;")
        .parse()
    )

    result.assert_devices([ExpectedDevice("SG", DeviceKind.SIGGEN)])
    result.assert_connections([])
    result.assert_monitors([ExpectedMonitor("SG", OutputPort.NONE)])
    result.assert_errors([])


def test_rc_multi_instantiation():
    """Several RC devices can share a single declaration line."""
    result = (
        CircuitBuilder()
        .devices("R1, R2, R3 are RC with delay 3;")
        .connections("")
        .monitors("")
        .parse()
    )

    result.assert_devices(
        [
            ExpectedDevice("R1", DeviceKind.RC),
            ExpectedDevice("R2", DeviceKind.RC),
            ExpectedDevice("R3", DeviceKind.RC),
        ]
    )
    result.assert_errors([])


def test_rc_and_siggen_drive_gate():
    """RC and SIGGEN outputs connect to gate inputs like any other output."""
    result = (
        CircuitBuilder()
        .devices(
            "R is RC with delay 2;\n"
            "S is SIGGEN with sequence 10;\n"
            "G is AND with 2 inputs;"
        )
        .connections("R to G.I1;\nS to G.I2;")
        .monitors("G;")
        .parse()
    )

    result.assert_devices(
        [
            ExpectedDevice("G", DeviceKind.AND),
            ExpectedDevice("R", DeviceKind.RC),
            ExpectedDevice("S", DeviceKind.SIGGEN),
        ]
    )
    result.assert_connections(
        [
            ExpectedConnection("R", OutputPort.NONE, "G", InputPort.I1),
            ExpectedConnection("S", OutputPort.NONE, "G", InputPort.I2),
        ]
    )
    result.assert_monitors([ExpectedMonitor("G", OutputPort.NONE)])
    result.assert_errors([])


def test_rc_zero_delay_rejected():
    """An RC with delay 0 raises INVALID_DEVICE_QUALIFIER and is not created."""
    result = (
        CircuitBuilder()
        .devices("R is RC with delay 0;")
        .connections("")
        .monitors("")
        .parse()
    )

    result.assert_devices([])
    result.assert_errors(
        [ExpectedError(ErrorType.INVALID_DEVICE_QUALIFIER, (2, 1), (2, 21))]
    )


def test_siggen_non_binary_sequence_rejected():
    """A SIGGEN sequence containing digits other than 0/1 is rejected."""
    result = (
        CircuitBuilder()
        .devices("S is SIGGEN with sequence 0120;")
        .connections("")
        .monitors("")
        .parse()
    )

    result.assert_devices([])
    result.assert_errors(
        [ExpectedError(ErrorType.INVALID_DEVICE_QUALIFIER, (2, 1), (2, 31))]
    )


def test_siggen_split_sequence_rejected():
    """A malicious sequence broken by a space (01 01) fails at the parser.

    The scanner happily produces two NUMBER symbols; the parser must reject
    the second one where it expects the terminating ';'.
    """
    result = (
        CircuitBuilder()
        .devices("S is SIGGEN with sequence 01 01;")
        .connections("")
        .monitors("")
        .parse()
    )

    result.assert_devices([])
    result.assert_errors(
        [
            ExpectedError(
                ErrorType.INVALID_SYMBOL, (2, 30), (2, 31), HelpType.DEVICE_SIGGEN
            )
        ]
    )


def test_siggen_decimal_sequence_rejected():
    """A malicious sequence with a decimal point (0.101) fails at the parser."""
    result = (
        CircuitBuilder()
        .devices("S is SIGGEN with sequence 0.101;")
        .connections("")
        .monitors("")
        .parse()
    )

    result.assert_devices([])
    result.assert_errors(
        [
            ExpectedError(
                ErrorType.INVALID_SYMBOL, (2, 28), (2, 28), HelpType.DEVICE_SIGGEN
            )
        ]
    )


def test_rc_non_numeric_delay():
    """A non-numeric RC delay raises EXPECTED_NUMBER with the RC help note."""
    result = (
        CircuitBuilder()
        .devices("R is RC with delay XYZ;")
        .connections("")
        .monitors("")
        .parse()
    )

    result.assert_devices([])
    result.assert_errors(
        [ExpectedError(ErrorType.EXPECTED_NUMBER, (2, 20), (2, 22), HelpType.DEVICE_RC)]
    )


def test_rc_missing_delay_value():
    """An RC declaration ending right after 'delay' raises EXPECTED_NUMBER."""
    result = (
        CircuitBuilder()
        .devices("R is RC with delay;")
        .connections("")
        .monitors("")
        .parse()
    )

    result.assert_devices([])
    result.assert_errors(
        [ExpectedError(ErrorType.EXPECTED_NUMBER, (2, 19), (2, 19), HelpType.DEVICE_RC)]
    )


def test_siggen_missing_sequence_keyword():
    """Omitting 'sequence' raises INVALID_SYMBOL with the SIGGEN help note."""
    result = (
        CircuitBuilder()
        .devices("S is SIGGEN with 0101;")
        .connections("")
        .monitors("")
        .parse()
    )

    result.assert_devices([])
    result.assert_errors(
        [
            ExpectedError(
                ErrorType.INVALID_SYMBOL, (2, 18), (2, 21), HelpType.DEVICE_SIGGEN
            )
        ]
    )


def test_siggen_parsed_sequence_keeps_leading_zeros():
    """The instantiated SIGGEN stores the raw bit string, not its int value."""
    import tempfile

    from errors import Errors
    from lang.names import Names
    from lang.parse import Parser
    from lang.scanner import Scanner
    from simulation.devices import Devices
    from simulation.monitors import Monitors
    from simulation.network import Network

    source = (
        "DEVICES {\nS is SIGGEN with sequence 00101;\nR is RC with delay 4;\n}\n"
        "CONNECTIONS {\n}\nMONITORS {\nS;\nR;\n}"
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

    [S_ID, R_ID] = names.lookup(["S", "R"])
    siggen = devices.get_device(S_ID)
    assert siggen is not None
    assert siggen.siggen_sequence == "00101"
    assert siggen.siggen_period == 5
    assert siggen.siggen_counter == 0
    # First bit is 0, so the output must start LOW
    assert siggen.outputs[None] == devices.LOW

    rc = devices.get_device(R_ID)
    assert rc is not None
    assert rc.rc_fall_time == 4
    assert rc.rc_counter == 0
    # RC starts HIGH and only falls after its delay
    assert rc.outputs[None] == devices.HIGH


# ---------------------------------------------------------------------------
# Parser coverage: error-recovery branches in all three sections
# ---------------------------------------------------------------------------


def test_devices_line_starting_with_keyword():
    """A devices line starting with a keyword raises EXPECTED_NAME_GOT_KEYWORD."""
    result = (
        CircuitBuilder()
        .devices("with is AND with 2 inputs;")
        .connections("")
        .monitors("")
        .parse()
    )

    result.assert_devices([])
    result.assert_errors(
        [
            ExpectedError(
                ErrorType.EXPECTED_NAME_GOT_KEYWORD,
                (2, 1),
                (2, 4),
                HelpType.DEVICE_DECLARATION,
            )
        ]
    )


def test_devices_line_starting_with_number():
    """A devices line starting with a number raises EXPECTED_NAME."""
    result = (
        CircuitBuilder()
        .devices("2 is AND with 2 inputs;")
        .connections("")
        .monitors("")
        .parse()
    )

    result.assert_devices([])
    result.assert_errors([ExpectedError(ErrorType.EXPECTED_NAME, (2, 1), (2, 1))])


def test_devices_comma_followed_by_keyword():
    """A keyword after a comma in a device list raises EXPECTED_NAME_GOT_KEYWORD."""
    result = (
        CircuitBuilder()
        .devices("G1, with are AND with 2 inputs;")
        .connections("")
        .monitors("")
        .parse()
    )

    result.assert_devices([])
    result.assert_errors(
        [ExpectedError(ErrorType.EXPECTED_NAME_GOT_KEYWORD, (2, 5), (2, 8))]
    )


def test_devices_syntax_error_skips_later_creations():
    """After a syntax error, later valid device lines are parsed but not built."""
    result = (
        CircuitBuilder()
        .devices("G ix AND with 2 inputs;\nH is XOR;")
        .connections("")
        .monitors("")
        .parse()
    )

    result.assert_devices([])
    result.assert_errors([ExpectedError(ErrorType.EXPECTED_IS_OR_ARE, (2, 3), (2, 4))])


def test_devices_drain_reaches_close_brace():
    """Draining an erroneous line that hits '}' raises PREMATURE_SECTION_ENDING."""
    result = (
        CircuitBuilder()
        .write("DEVICES {")
        .write("G is AND qq 2 inputs }")
        .write("CONNECTIONS {")
        .write("}")
        .write("MONITORS {")
        .write("}")
        .parse()
    )

    result.assert_devices([])
    result.assert_errors(
        [
            ExpectedError(ErrorType.INVALID_SYMBOL, (2, 10), (2, 11)),
            ExpectedError(ErrorType.PREMATURE_SECTION_ENDING, (2, 22), None),
        ]
    )


def test_connections_line_starting_with_number():
    """A connections line starting with a number raises EXPECTED_NAME."""
    result = (
        CircuitBuilder()
        .devices("G is AND with 2 inputs;")
        .connections("2 to G.I1;")
        .monitors("")
        .parse()
    )

    result.assert_connections([])
    result.assert_errors([ExpectedError(ErrorType.EXPECTED_NAME, (5, 1), (5, 1))])


def test_connection_first_port_invalid():
    """An invalid port on the first signal raises INVALID_PORT with PORT help."""
    result = (
        CircuitBuilder()
        .devices("G is AND with 2 inputs;\nSW is SWITCH with initial value 0;")
        .connections("G.BAD to SW;")
        .monitors("")
        .parse()
    )

    result.assert_connections([])
    result.assert_errors(
        [ExpectedError(ErrorType.INVALID_PORT, (6, 3), (6, 5), HelpType.PORT)]
    )


def test_connection_dot_followed_by_number():
    """A number after the first signal's dot raises EXPECTED_NAME."""
    result = (
        CircuitBuilder()
        .devices("G is AND with 2 inputs;\nSW is SWITCH with initial value 0;")
        .connections("G. 2 to SW;")
        .monitors("")
        .parse()
    )

    result.assert_connections([])
    result.assert_errors([ExpectedError(ErrorType.EXPECTED_NAME, (6, 4), (6, 4))])


def test_connection_second_signal_is_number():
    """A number where the second signal name should be raises EXPECTED_NAME."""
    result = (
        CircuitBuilder()
        .devices("SW is SWITCH with initial value 0;")
        .connections("SW to 2;")
        .monitors("")
        .parse()
    )

    result.assert_connections([])
    result.assert_errors([ExpectedError(ErrorType.EXPECTED_NAME, (5, 7), (5, 7))])


def test_connection_second_port_dot_followed_by_number():
    """A number after the second signal's dot raises EXPECTED_NAME."""
    result = (
        CircuitBuilder()
        .devices("G is AND with 2 inputs;\nSW is SWITCH with initial value 0;")
        .connections("SW to G.2;")
        .monitors("")
        .parse()
    )

    result.assert_connections([])
    result.assert_errors([ExpectedError(ErrorType.EXPECTED_NAME, (6, 9), (6, 9))])


def test_connection_second_port_invalid():
    """An invalid port on the second signal raises INVALID_PORT."""
    result = (
        CircuitBuilder()
        .devices("G is AND with 2 inputs;\nSW is SWITCH with initial value 0;")
        .connections("SW to G.NOPE;")
        .monitors("")
        .parse()
    )

    result.assert_connections([])
    result.assert_errors(
        [ExpectedError(ErrorType.INVALID_PORT, (6, 9), (6, 12), HelpType.PORT)]
    )


def test_connections_syntax_error_skips_later_lines():
    """After a syntax error, later valid connections are parsed but not made."""
    result = (
        CircuitBuilder()
        .devices("G is AND with 2 inputs;\nSW is SWITCH with initial value 0;")
        .connections("SW ti G.I1;\nSW to G.I2;")
        .monitors("")
        .parse()
    )

    result.assert_connections([])
    result.assert_errors([ExpectedError(ErrorType.INVALID_SYMBOL, (6, 4), (6, 5))])


def test_monitors_line_starting_with_number():
    """A monitors line starting with a number raises EXPECTED_NAME."""
    result = (
        CircuitBuilder()
        .devices("SW is SWITCH with initial value 0;")
        .connections("")
        .monitors("2;")
        .parse()
    )

    result.assert_monitors([])
    result.assert_errors([ExpectedError(ErrorType.EXPECTED_NAME, (8, 1), (8, 1))])


def test_monitor_dot_followed_by_number():
    """A number after a monitor's dot raises EXPECTED_NAME."""
    result = (
        CircuitBuilder()
        .devices("SW is SWITCH with initial value 0;")
        .connections("")
        .monitors("SW.2;")
        .parse()
    )

    result.assert_monitors([])
    result.assert_errors([ExpectedError(ErrorType.EXPECTED_NAME, (8, 4), (8, 4))])


def test_monitor_invalid_port_name():
    """A monitor port outside the EBNF port set raises INVALID_PORT."""
    result = (
        CircuitBuilder()
        .devices("SW is SWITCH with initial value 0;")
        .connections("")
        .monitors("SW.NOPE;")
        .parse()
    )

    result.assert_monitors([])
    result.assert_errors(
        [ExpectedError(ErrorType.INVALID_PORT, (8, 4), (8, 7), HelpType.PORT)]
    )


def test_monitors_syntax_error_skips_later_lines():
    """After a syntax error, later valid monitor lines are parsed but skipped."""
    result = (
        CircuitBuilder()
        .devices("SW1, SW2 are SWITCH with initial value 0;")
        .connections("")
        .monitors("SW1 foo;\nSW2;")
        .parse()
    )

    result.assert_monitors([])
    result.assert_errors([ExpectedError(ErrorType.INVALID_SYMBOL, (8, 5), (8, 7))])


def test_scanner_error_aborts_parsing():
    """A scanner error makes the parser abort without creating anything."""
    result = (
        CircuitBuilder()
        .devices("G @ is AND with 2 inputs;")
        .connections("")
        .monitors("")
        .parse()
    )

    # The abort consumes all remaining symbols; nothing is created and no
    # parser errors are raised (the scanner error itself is reported
    # separately).
    result.assert_devices([])
    result.assert_connections([])
    result.assert_monitors([])
    result.assert_errors([])


def test_print_symbol_helper_branches():
    """_print_symbol renders punctuation/EOF and rejects names and numbers."""
    import tempfile

    import pytest

    from errors import Errors
    from lang.names import Names
    from lang.parse import Parser
    from lang.scanner import Scanner, SymbolType
    from simulation.devices import Devices
    from simulation.monitors import Monitors
    from simulation.network import Network

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".txt", delete=False, encoding="utf-8"
    ) as f:
        f.write("DEVICES {\n}\nCONNECTIONS {\n}\nMONITORS {\n}")
        path = f.name

    names = Names()
    errors = Errors()
    devices = Devices(names, errors)
    network = Network(names, devices, errors)
    monitors = Monitors(names, devices, network, errors)
    scanner = Scanner(path, names, errors)
    parser = Parser(names, devices, network, monitors, scanner, errors)

    assert parser._print_symbol(SymbolType.COMMA, None) == ","
    assert parser._print_symbol(SymbolType.SEMICOLON, None) == ";"
    assert parser._print_symbol(SymbolType.OPEN_CURLY, None) == "{"
    assert parser._print_symbol(SymbolType.CLOSE_CURLY, None) == "}"
    assert parser._print_symbol(SymbolType.DOT, None) == "."
    assert parser._print_symbol(SymbolType.EOF, None) == "EOF"
    assert parser._print_symbol(SymbolType.KEYWORD, scanner.RC_ID) == "RC"
    assert parser._print_symbol(SymbolType.KEYWORD, scanner.SIGGEN_ID) == "SIGGEN"

    with pytest.raises(Exception, match="does not accept numbers or names"):
        parser._print_symbol(SymbolType.NAME, None)
