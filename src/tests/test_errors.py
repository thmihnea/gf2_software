"""Test the errors module's report formatting and language facilities."""

from errors import ErrorClass, Errors, ErrorType, HelpType


def test_report_scanner_and_syntax_errors_merged():
    """Scanner errors merge with syntax errors into one sorted plain report."""
    errors = Errors()

    errors.raise_error(
        ErrorType.CONSECUTIVE_COMMAS,
        ErrorClass.SCANNER_ERROR,
        [(2, "A,, to G;")],
        2,
        3,
        None,
        None,
    )
    errors.raise_error(
        ErrorType.INVALID_SYMBOL,
        ErrorClass.PARSER_SYNTAX_ERROR,
        [(1, "A to to G;")],
        1,
        3,
        1,
        4,
        expected_symbol=";",
        received_symbol="to",
    )

    assert not errors.scanner_ok()
    assert not errors.is_ok()

    report = errors.report_all_errors(2, "circuit.txt", use_colour=False)

    # Scanner-failed summary mentions both errors
    assert "Scanning failed" in report
    assert "2 syntax errors" in report
    # Semantic analysis was skipped, so the warning is attached
    assert "Semantic validation was not performed" in report
    # Both errors appear, sorted by position: line 1 before line 2
    assert report.index("circuit.txt: line 1, col 3") < report.index(
        "circuit.txt: line 2, col 3"
    )
    assert 'expected ";", got "to"' in report
    assert "consecutive commas" in report
    # Source lines are echoed with caret pointers underneath
    assert "A to to G;" in report
    assert "^^" in report
    # No ANSI colour codes in plain mode
    assert "\033[" not in report


def test_report_syntax_error_with_help_note_in_colour():
    """A syntax error with a help note renders desc + example, with colour."""
    errors = Errors()

    errors.raise_error(
        ErrorType.EXPECTED_NUMBER,
        ErrorClass.PARSER_SYNTAX_ERROR,
        [(2, "R is RC with delay XYZ;")],
        2,
        20,
        2,
        22,
        help_type=HelpType.DEVICE_RC,
        help_kwargs={"name": "R"},
        received_symbol="XYZ",
    )

    plain = errors.report_all_errors(2, "circuit.txt", use_colour=False)
    assert "Parsing failed" in plain
    assert "Syntax Error: " in plain
    assert "Help: " in plain
    # The RC help example is formatted with the device name substituted
    assert "R is/are RC with delay 5;" in plain

    colourful = errors.report_all_errors(2, "circuit.txt", use_colour=True)
    assert "\033[31m" in colourful
    assert "R is/are RC with delay 5;" in colourful


def test_report_semantic_errors_with_spans_and_no_location():
    """Semantic reports cover multi-line spans, gap lines, and no-location."""
    errors = Errors()

    # Spans three lines, but line 2 produced no symbols (gap branch)
    errors.raise_error(
        ErrorType.INVALID_DEVICE_QUALIFIER,
        ErrorClass.PARSER_SEMANTIC_ERROR,
        [(1, "S is SIGGEN with"), (3, "sequence 0102;")],
        1,
        1,
        3,
        14,
        error_details="SIGGEN binary sequence must only consist of 0s and 1s",
    )
    # No location at all
    errors.raise_error(
        ErrorType.NETWORK_INPUT_NOT_CONNECTED,
        ErrorClass.PARSER_SEMANTIC_ERROR,
        [],
        None,
        None,
        None,
        None,
        unconnected_inputs="G.I1, G.I2",
    )

    assert errors.scanner_ok()
    assert errors.parser_syntax_ok()
    assert not errors.parser_semantic_ok()

    report = errors.report_all_errors(3, "circuit.txt", use_colour=False)

    assert "2 semantic errors" in report
    assert "Semantic Error: " in report
    # Both source lines of the span are echoed
    assert "S is SIGGEN with" in report
    assert "sequence 0102;" in report
    assert "SIGGEN binary sequence" in report
    # The location-less error is still reported
    assert "G.I1, G.I2" in report
    # No semantic-skipped warning when syntax was clean
    assert "Semantic validation was not performed" not in report


def test_report_with_no_errors():
    """Reporting with a clean error state produces the success summary."""
    errors = Errors()
    report = errors.report_all_errors(1, "circuit.txt", use_colour=False)
    assert "completed successfully" in report

    colourful = errors.report_all_errors(1, "circuit.txt", use_colour=True)
    assert "\033[32m" in colourful  # green summary


def test_get_meta_and_language_fallback():
    """get_meta falls back to the default; unknown languages fall back to en."""
    errors = Errors()

    assert errors.get_meta("DOES_NOT_EXIST", "fallback") == "fallback"
    assert errors.get_meta("META_HELP_PREFIX") == "Help: "

    # An unavailable language silently falls back to English templates
    errors.set_language("zz")
    assert errors.error_messages[ErrorType.CONSECUTIVE_COMMAS]
    assert errors.help_messages[HelpType.DEVICE_SIGGEN]["example"]
