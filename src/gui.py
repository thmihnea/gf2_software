"""Implement the graphical user interface for the Logic Simulator.

Used in the Logic Simulator project to enable the user to run the simulation
or adjust the network properties.

Classes:
--------
MyGLCanvas - handles all canvas drawing operations.
Gui - configures the main window and all the widgets.
"""

import wx
import wx.glcanvas as wxcanvas
from OpenGL import GL, GLUT
import os
import platform
import subprocess

from names import Names  # noqa
from devices import Devices  # noqa
from network import Network  # noqa
from monitors import Monitors  # noqa
from scanner import Scanner  # noqa
from parse import Parser  # noqa
from errors import Errors


class MyGLCanvas(wxcanvas.GLCanvas):
    """Handle all drawing operations.

    This class contains functions for drawing onto the canvas. It
    also contains handlers for events relating to the canvas.

    Parameters
    ----------
    parent: parent window.
    devices: instance of the devices.Devices() class.
    monitors: instance of the monitors.Monitors() class.

    Public methods
    --------------
    init_gl(self): Configures the OpenGL context.

    render(self, text): Handles all drawing operations.

    on_paint(self, event): Handles the paint event.

    on_size(self, event): Handles the canvas resize event.

    on_mouse(self, event): Handles mouse events.

    render_text(self, text, x_pos, y_pos): Handles text drawing
                                           operations.
    """

    def __init__(self, parent, devices, monitors):
        """Initialise canvas properties and useful variables."""
        super().__init__(
            parent,
            -1,
            attribList=[
                wxcanvas.WX_GL_RGBA,
                wxcanvas.WX_GL_DOUBLEBUFFER,
                wxcanvas.WX_GL_DEPTH_SIZE,
                16,
                0,
            ],
        )
        GLUT.glutInit()
        self.init = False
        self.context = wxcanvas.GLContext(self)

        # Initialise variables for panning
        self.pan_x = 0
        self.pan_y = 0
        self.last_mouse_x = 0  # previous mouse x position
        self.last_mouse_y = 0  # previous mouse y position

        # Initialise variables for zooming
        self.zoom = 1

        # Bind events to the canvas
        self.Bind(wx.EVT_PAINT, self.on_paint)
        self.Bind(wx.EVT_SIZE, self.on_size)
        self.Bind(wx.EVT_MOUSE_EVENTS, self.on_mouse)

    def init_gl(self):
        """Configure and initialise the OpenGL context."""
        size = self.GetClientSize()
        self.SetCurrent(self.context)
        GL.glDrawBuffer(GL.GL_BACK)
        GL.glClearColor(1.0, 1.0, 1.0, 0.0)
        GL.glViewport(0, 0, size.width, size.height)
        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glLoadIdentity()
        GL.glOrtho(0, size.width, 0, size.height, -1, 1)
        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glLoadIdentity()
        GL.glTranslated(self.pan_x, self.pan_y, 0.0)
        GL.glScaled(self.zoom, self.zoom, self.zoom)

    def render(self, text):
        """Handle all drawing operations."""
        self.SetCurrent(self.context)
        if not self.init:
            # Configure the viewport, modelview and projection matrices
            self.init_gl()
            self.init = True

        # Clear everything
        GL.glClear(GL.GL_COLOR_BUFFER_BIT)

        # Draw specified text at position (10, 10)
        self.render_text(text, 10, 10)

        # Draw a sample signal trace
        GL.glColor3f(0.0, 0.0, 1.0)  # signal trace is blue
        GL.glBegin(GL.GL_LINE_STRIP)
        for i in range(100):
            x = (i * 20) + 10
            x_next = (i * 20) + 30
            if i % 2 == 0:
                y = 75
            else:
                y = 100
            GL.glVertex2f(x, y)
            GL.glVertex2f(x_next, y)
        GL.glEnd()

        # We have been drawing to the back buffer, flush the graphics pipeline
        # and swap the back buffer to the front
        GL.glFlush()
        self.SwapBuffers()

    def on_paint(self, event):
        """Handle the paint event."""
        self.SetCurrent(self.context)
        if not self.init:
            # Configure the viewport, modelview and projection matrices
            self.init_gl()
            self.init = True

        size = self.GetClientSize()
        text = "".join(
            [
                "Canvas redrawn on paint event, size is ",
                str(size.width),
                ", ",
                str(size.height),
            ]
        )
        self.render(text)

    def on_size(self, event):
        """Handle the canvas resize event."""
        # Forces reconfiguration of the viewport, modelview and projection
        # matrices on the next paint event
        self.init = False

    def on_mouse(self, event):
        """Handle mouse events."""
        text = ""
        # Calculate object coordinates of the mouse position
        size = self.GetClientSize()
        ox = (event.GetX() - self.pan_x) / self.zoom
        oy = (size.height - event.GetY() - self.pan_y) / self.zoom
        old_zoom = self.zoom
        if event.ButtonDown():
            self.last_mouse_x = event.GetX()
            self.last_mouse_y = event.GetY()
            text = "".join(
                [
                    "Mouse button pressed at: ",
                    str(event.GetX()),
                    ", ",
                    str(event.GetY()),
                ]
            )
        if event.ButtonUp():
            text = "".join(
                [
                    "Mouse button released at: ",
                    str(event.GetX()),
                    ", ",
                    str(event.GetY()),
                ]
            )
        if event.Leaving():
            text = "".join(
                ["Mouse left canvas at: ", str(event.GetX()), ", ", str(event.GetY())]
            )
        if event.Dragging():
            self.pan_x += event.GetX() - self.last_mouse_x
            self.pan_y -= event.GetY() - self.last_mouse_y
            self.last_mouse_x = event.GetX()
            self.last_mouse_y = event.GetY()
            self.init = False
            text = "".join(
                [
                    "Mouse dragged to: ",
                    str(event.GetX()),
                    ", ",
                    str(event.GetY()),
                    ". Pan is now: ",
                    str(self.pan_x),
                    ", ",
                    str(self.pan_y),
                ]
            )
        if event.GetWheelRotation() < 0:
            self.zoom *= 1.0 + (event.GetWheelRotation() / (20 * event.GetWheelDelta()))
            # Adjust pan so as to zoom around the mouse position
            self.pan_x -= (self.zoom - old_zoom) * ox
            self.pan_y -= (self.zoom - old_zoom) * oy
            self.init = False
            text = "".join(
                ["Negative mouse wheel rotation. Zoom is now: ", str(self.zoom)]
            )
        if event.GetWheelRotation() > 0:
            self.zoom /= 1.0 - (event.GetWheelRotation() / (20 * event.GetWheelDelta()))
            # Adjust pan so as to zoom around the mouse position
            self.pan_x -= (self.zoom - old_zoom) * ox
            self.pan_y -= (self.zoom - old_zoom) * oy
            self.init = False
            text = "".join(
                ["Positive mouse wheel rotation. Zoom is now: ", str(self.zoom)]
            )
        if text:
            self.render(text)
        else:
            self.Refresh()  # triggers the paint event

    def render_text(self, text, x_pos, y_pos):
        """Handle text drawing operations."""
        GL.glColor3f(0.0, 0.0, 0.0)  # text is black
        GL.glRasterPos2f(x_pos, y_pos)
        font = GLUT.GLUT_BITMAP_HELVETICA_12

        for character in text:
            if character == "\n":
                y_pos = y_pos - 20
                GL.glRasterPos2f(x_pos, y_pos)
            else:
                GLUT.glutBitmapCharacter(font, ord(character))


class Gui(wx.Frame):
    """Configure the main window and all the widgets.

    This class provides a graphical user interface for the Logic Simulator and
    enables the user to change the circuit properties and run simulations.

    Parameters
    ----------
    title: title of the window.

    Public methods
    --------------
    on_menu(self, event): Event handler for the file menu.

    on_spin(self, event): Event handler for when the user changes the spin
                           control value.

    on_run_button(self, event): Event handler for when the user clicks the run
                                button.

    """

    def __init__(self, title, path, names, devices, network, monitors):
        """Initialise widgets and layout."""
        super().__init__(parent=None, title=title, size=(800, 600))

        # Save instances
        self.names = names
        self.devices = devices
        self.network = network
        self.monitors = monitors
        self.cycles_completed = 0
        self.current_file_path = path

        if path and os.path.exists(path):
            self.last_modified_time = os.path.getmtime(path)
        else:
            self.last_modified_time = 0

        # Configure the file menu
        fileMenu = wx.Menu()
        menuBar = wx.MenuBar()
        fileMenu.Append(wx.ID_ABOUT, "&About")
        fileMenu.Append(wx.ID_EDIT, "&Edit")
        fileMenu.Append(wx.ID_REFRESH, "&Reload")
        fileMenu.AppendSeparator()
        fileMenu.Append(wx.ID_EXIT, "&Exit")
        menuBar.Append(fileMenu, "&File")
        self.SetMenuBar(menuBar)

        # Canvas for drawing signals
        self.canvas = MyGLCanvas(self, devices, monitors)

        sim_box = wx.StaticBox(self, wx.ID_ANY, "Simulation")
        sim_sizer = wx.StaticBoxSizer(sim_box, wx.VERTICAL)
        self.spin = wx.SpinCtrl(self, wx.ID_ANY, "10")
        self.run_button = wx.Button(self, wx.ID_ANY, "Run")
        self.continue_button = wx.Button(self, wx.ID_ANY, "Continue")

        sim_sizer.Add(wx.StaticText(self, wx.ID_ANY, "Cycles:"), 0, wx.ALL, 5)
        sim_sizer.Add(self.spin, 0, wx.EXPAND | wx.ALL, 5)
        sim_sizer.Add(self.run_button, 0, wx.EXPAND | wx.ALL, 5)
        sim_sizer.Add(self.continue_button, 0, wx.EXPAND | wx.ALL, 5)

        switch_box = wx.StaticBox(self, wx.ID_ANY, "Switches")
        switch_sizer = wx.StaticBoxSizer(switch_box, wx.VERTICAL)

        # choices will in the future be dynamically populated from self.devices
        self.switch_choice = wx.ListBox(
            self, wx.ID_ANY, choices=["Switch1", "Switch2"]
        )  # could use listctrl or dataview.DataViewCtrl
        self.toggle_button = wx.ToggleButton(self, wx.ID_ANY, "Toggle")

        switch_sizer.Add(wx.StaticText(self, wx.ID_ANY, "Select Switch:"), 0, wx.ALL, 5)
        switch_sizer.Add(self.switch_choice, 0, wx.EXPAND | wx.ALL, 5)
        switch_sizer.Add(self.toggle_button, 0, wx.EXPAND | wx.ALL, 5)

        monitor_box = wx.StaticBox(self, wx.ID_ANY, "Monitors")
        monitor_sizer = wx.StaticBoxSizer(monitor_box, wx.VERTICAL)

        self.signal_choice = wx.ListBox(
            self, wx.ID_ANY, choices=["G1", "D1.Q"]
        )  # could use listctrl or dataview.DataViewCtrl
        self.add_monitor_button = wx.Button(self, wx.ID_ANY, "Add Monitor")
        self.zap_monitor_button = wx.Button(self, wx.ID_ANY, "Zap Monitor")

        monitor_sizer.Add(
            wx.StaticText(self, wx.ID_ANY, "Select Signal:"), 0, wx.ALL, 5
        )
        monitor_sizer.Add(self.signal_choice, 0, wx.EXPAND | wx.ALL, 5)
        monitor_sizer.Add(self.add_monitor_button, 0, wx.EXPAND | wx.ALL, 5)
        monitor_sizer.Add(self.zap_monitor_button, 0, wx.EXPAND | wx.ALL, 5)

        # Master Layout
        main_sizer = wx.BoxSizer(wx.HORIZONTAL)
        side_sizer = wx.BoxSizer(wx.VERTICAL)

        side_sizer.Add(sim_sizer, 0, wx.EXPAND | wx.ALL, 5)
        side_sizer.Add(switch_sizer, 0, wx.EXPAND | wx.ALL, 5)
        side_sizer.Add(monitor_sizer, 0, wx.EXPAND | wx.ALL, 5)

        # This adds the main canvas for traces
        main_sizer.Add(self.canvas, 7, wx.EXPAND | wx.ALL, 5)
        # This adds the sidebar
        main_sizer.Add(side_sizer, 3, wx.ALL, 5)

        self.SetSizeHints(800, 600)
        self.SetSizer(main_sizer)

        # Bind events to widgets
        self.Bind(wx.EVT_MENU, self.on_menu)
        self.spin.Bind(wx.EVT_SPINCTRL, self.on_spin)
        self.run_button.Bind(wx.EVT_BUTTON, self.on_run_button)
        self.continue_button.Bind(wx.EVT_BUTTON, self.on_continue_button)
        self.add_monitor_button.Bind(wx.EVT_BUTTON, self.on_add_monitor_button)
        self.zap_monitor_button.Bind(wx.EVT_BUTTON, self.on_zap_monitor_button)

    def _open_in_default_editor(self, filepath):
        """Open a file using the operating system's default text editor."""
        try:
            if platform.system() == "Darwin":  # macOS
                subprocess.call(("open", filepath))
            elif platform.system() == "Windows":  # Windows
                os.startfile(filepath)
            else:  # Linux variants
                subprocess.call(("xdg-open", filepath))
        except Exception as e:
            wx.MessageBox(f"Could not open editor: {e}", "Error", wx.ICON_ERROR)

    def _parse_gui_signal(self, signal_name: str) -> tuple[int | None, int | None]:
        """Convert choices like 'G1.Q' or 'G1' into integer name IDs."""
        signal_name = signal_name.strip()
        if not signal_name:
            return None, None

        if "." in signal_name:
            dev_part, port_part = signal_name.split(".", 1)
            return self.names.query(dev_part), self.names.query(port_part)
        return self.names.query(signal_name), None

    # def _get_all_switches:
    # def _get_current_monitors:

    def on_menu(self, event):
        """Handle the event when the user selects a menu item."""
        Id = event.GetId()
        if Id == wx.ID_EXIT:
            self.Close(True)
        if Id == wx.ID_ABOUT:
            wx.MessageBox(
                "Logic Simulator\nCreated by Mojisola Agboola\n2017",
                "About Logsim",
                wx.ICON_INFORMATION | wx.OK,
            )
        if Id == wx.ID_EDIT:
            if hasattr(self, "current_file_path") and self.current_file_path:
                self._open_in_default_editor(self.current_file_path)
                self.canvas.render(
                    "File opened in external editor. Click 'File > Refresh' when done."
                )
            else:
                wx.MessageBox("No active file to edit.", "Error", wx.ICON_ERROR)

        if Id == wx.ID_REFRESH:
            if hasattr(self, "current_file_path") and self.current_file_path:
                if not os.path.exists(self.current_file_path):
                    wx.MessageBox(
                        "Error: File no longer exists", "File Missing", wx.ICON_ERROR
                    )
                    return

                currentm_time = os.path.getmtime(self.current_file_path)
                if currentm_time == self.last_modified_time:
                    wx.MessageBox(
                        "The circuit file has not been modified since the last load. "
                        "No reload needed.",
                        "Up to Date",
                        wx.ICON_INFORMATION,
                    )
                    return

                self.reload_simulation()

    def on_spin(self, event):
        """Handle the event when the user changes the spin control value."""
        spin_value = self.spin.GetValue()
        text = "".join(["New spin control value: ", str(spin_value)])
        self.canvas.render(text)

    def on_run_button(self, event):
        """GUI mirror of console run_command in userint.py."""
        self.cycles_completed = 0
        cycles = self.spin.GetValue()

        self.monitors.reset_monitors()
        self.devices.cold_startup()
        self.canvas.render(f"Cold restart. Running for {cycles} steps")

        for _ in range(cycles):
            if self.network.execute_network():
                self.monitors.record_signals()
            else:
                self.canvas.render("Simulation failed to render: Oscillations detected")
                return

        self.cycles_completed += cycles
        self.canvas.Refresh()

    def on_continue_button(self, event):
        """GUI mirror of console continue_command in userint.py."""
        cycles = self.spin.GetValue()

        if self.cycles_completed == 0:
            wx.MessageBox(
                "No active simulation detected. Please initiate a 'Run' step first"
            )
            return

        self.canvas.render(f"Resuming active simulation for {cycles} updates")

        for _ in range(cycles):
            if self.network.execute_network():
                self.monitors.record_signals()
            else:
                self.canvas.render("Simulation failed to render: Oscillations detected")
                return

        self.cycles_completed += cycles
        self.canvas.Refresh()

    def on_add_monitor_button(self, event):
        """Handle the event when the user clicks the add monitor button."""
        signal_name = self.signal_choice.GetStringSelection()
        device_id, port_id = self._parse_gui_signal(signal_name)

        if device_id is None:
            wx.MessageBox("Invalid signal selection.", "Error", wx.ICON_ERROR)
            return

        error_code = self.monitors.make_monitor(
            device_id, port_id, self.cycles_completed
        )

        if error_code == self.monitors.NO_ERROR:
            self.canvas.render(f"Successfully added monitor: {signal_name}")
        else:
            self.canvas.render(f"Error adding monitor: Code {error_code}")

    def on_zap_monitor_button(self, event):
        """Handle the event when the user clicks the zap monitor button."""
        signal_name = self.signal_choice.GetStringSelection()
        device_id, port_id = self._parse_gui_signal(signal_name)

        if device_id is None:
            return

        error_code = self.monitors.remove_monitor(
            device_id, port_id, self.cycles_completed
        )

        if error_code == self.monitors.NO_ERROR:
            self.canvas.render(f"Successfully zapped monitor: {signal_name}")
            self.canvas.Refresh()
        else:
            self.canvas.render(f"Error could not zap monitor: {signal_name}")

    def reload_simulation(self):
        """Wipe the current simulation state and rebuild it from the modified file."""
        # This function is due to change and is mainly placeholder
        # Initialize again, as done in logsim
        new_names = Names()
        new_errors = Errors()
        new_devices = Devices(new_names, new_errors)
        new_network = Network(new_names, new_devices, new_errors)
        new_monitors = Monitors(new_names, new_devices, new_network, new_errors)

        # Scan and parse the saved file
        scanner = Scanner(self.current_file_path, new_names, new_errors)
        parser = Parser(
            new_names, new_devices, new_network, new_monitors, scanner, new_errors
        )

        if parser.parse_network():
            # On success swap out the old GUI engines for the new ones
            self.names = new_names
            self.devices = new_devices
            self.network = new_network
            self.monitors = new_monitors

            self.canvas.devices = new_devices
            self.canvas.monitors = new_monitors

            self.cycles_completed = 0

            # Update the UI dropdown choices with the new devices/signals
            # if hasattr(self, 'switch_choice'):
            # self.switch_choice.SetItems(self._get_all_switches())

            # Reset canvas and notify user
            self.canvas.render("Simulation successfully reloaded from file")
            self.canvas.Refresh()
            wx.MessageBox(
                "Circuit successfully parsed and reloaded",
                "Reload Success",
                wx.ICON_INFORMATION,
            )

        else:
            # FAILURE: The user introduced an error in their text editor.
            # We do NOT overwrite the old simulation.
            error_message = new_errors.report_all_errors()
            wx.MessageBox(
                f"Failed to reload circuit due to errors:\n\n{error_message}",
                "Parse Error",
                wx.ICON_ERROR,
            )
            self.canvas.render("Reload aborted: Errors detected in file.")
