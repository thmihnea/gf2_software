#!/usr/bin/env python3
"""Parse command line options and arguments for the Logic Simulator.

This script parses options and arguments specified on the command line, and
runs either the command line user interface or the graphical user interface.

Usage
-----
Show help: logsim.py -h
Command line user interface: logsim.py -c <file path>
Graphical user interface: logsim.py <file path>

The interface language is selected from the environment variable LANG.
E.g., LANG=el_GR.utf8 ./logsim.py <file path>.
"""

import getopt
import os
import sys

import wx

from errors import Errors
from gui import Gui
from lang.names import Names
from lang.parse import Parser
from lang.scanner import Scanner
from simulation.devices import Devices
from simulation.monitors import Monitors
from simulation.network import Network
from userint import UserInterface


def detect_language(supported_langs: list[str]):
    """Detect language from LANG env var and returns two-letter code."""
    value = os.environ.get("LANG")
    if value:
        # Strip territory, codeset and modifier: "el_GR.utf8" -> "el".
        code = value.split("@")[0].split(".")[0].split("_")[0].lower()
        if code in supported_langs:
            return code

    return "en"


def main(arg_list):
    """Parse the command line options and arguments specified in arg_list.

    Run either the command line user interface, the graphical user interface,
    or display the usage message.
    """
    usage_message = (
        "Usage:\n"
        "Show help: logsim.py -h\n"
        "Command line user interface: logsim.py -c <file path>\n"
        "Graphical user interface: logsim.py <file path>"
    )
    try:
        options, arguments = getopt.gnu_getopt(arg_list, "hc:", [])
    except getopt.GetoptError:
        print("Error: invalid command line arguments\n")
        print(usage_message)
        sys.exit()

    # Initialise instances of the four inner simulator classes
    names = Names()
    errors = Errors()
    devices = Devices(names, errors)
    network = Network(names, devices, errors)
    monitors = Monitors(names, devices, network, errors)

    # State Variables for CLI flags
    cli_path = None
    show_help = False

    # Order dependant argument extraction
    for option, path in options:
        if option == "-h":
            show_help = True
        elif option == "-c":
            cli_path = path

    if show_help:
        print(usage_message)
        sys.exit()

    supported_langs = ["en", "el"]
    gui_lang = detect_language(supported_langs)
    errors.set_language(gui_lang)

    if cli_path is not None:
        scanner = Scanner(cli_path, names, errors)
        parser = Parser(names, devices, network, monitors, scanner, errors)
        parse_result = parser.parse_network()

        if parse_result[0]:
            userint = UserInterface(names, devices, network, monitors)
            userint.command_interface()
        else:
            print(errors.report_all_errors(parse_result[1], cli_path), file=sys.stderr)
            sys.exit(1)

    else:
        if len(arguments) != 1:  # wrong number of arguments
            print("Error: one file path required\n")
            print(usage_message)
            sys.exit()

        [path] = arguments
        scanner = Scanner(path, names, errors)
        parser = Parser(names, devices, network, monitors, scanner, errors)
        parse_result = parser.parse_network()

        if parse_result[0]:
            app = wx.App()
            gui = Gui(
                "Logic Simulator",
                path,
                names,
                devices,
                network,
                monitors,
                lang=gui_lang,
            )
            gui.Show(True)
            app.MainLoop()
        else:
            print(errors.report_all_errors(parse_result[1], path), file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1:])
