#!/usr/bin/env python3
"""Parse command line options and arguments for the Logic Simulator.

This script parses options and arguments specified on the command line, and
runs either the command line user interface or the graphical user interface.

Usage
-----
Show help: logsim.py -h
Command line user interface: logsim.py -c <file path> [-l <language>]
Graphical user interface: logsim.py <file path>
"""

import getopt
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


def main(arg_list):
    """Parse the command line options and arguments specified in arg_list.

    Run either the command line user interface, the graphical user interface,
    or display the usage message.
    """
    usage_message = (
        "Usage:\n"
        "Show help: logsim.py -h\n"
        "Command line user interface: logsim.py -c <file path> [-l <language>]\n"
        "Graphical user interface: logsim.py <file path> [-l <language>]"
    )
    try:
        options, arguments = getopt.gnu_getopt(arg_list, "hc:l:", ["lang="])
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

    gui_lang = "en"

    for option, path in options:
        if option == "-h":  # print the usage message
            print(usage_message)
            sys.exit()
        elif option == "-c":  # use the command line user interface
            scanner = Scanner(path, names, errors)
            parser = Parser(names, devices, network, monitors, scanner, errors)
            parse_result = parser.parse_network()
            if parse_result[0]:
                # Initialise an instance of the userint.UserInterface() class
                userint = UserInterface(names, devices, network, monitors)
                userint.command_interface()
            else:
                print(errors.report_all_errors(parse_result[1], path), file=sys.stderr)
                sys.exit(1)

        elif option in ("-l", "--lang"):
            gui_lang = path

    if gui_lang != "en":
        errors.set_language(gui_lang)

    # Launch GUI unless the CLI flag (-c) was used
    if not any(opt == "-c" for opt, _ in options):
        if len(arguments) != 1:  # wrong number of arguments
            print("Error: one file path required\n")
            print(usage_message)
            sys.exit()

        [path] = arguments
        scanner = Scanner(path, names, errors)
        parser = Parser(names, devices, network, monitors, scanner, errors)
        parse_result = parser.parse_network()
        if parse_result[0]:
            # Initialise an instance of the gui.Gui() class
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
