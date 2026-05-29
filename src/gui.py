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
import wx.lib.scrolledpanel as scrolled
from OpenGL import GL, GLUT
import os
import platform
import subprocess
from gui_messages import GuiTranslator, GuiMessage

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
        self.i18n = GuiTranslator("en")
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
        """Handle all drawing operations using real monitor data."""
        self.SetCurrent(self.context)
        if not self.init:
            self.init_gl()
            self.init = True

        GL.glClear(GL.GL_COLOR_BUFFER_BIT)

        # Draw the status text at the bottom left
        self.render_text(text, 10, 10)

        # Canvas layout metrics
        base_y = 60.0  # How high up the first trace starts
        lane_spacing = 50.0  # How much vertical space between each trace
        start_x = 100.0  # Leave 100 pixels on the left for the text labels

        # Ensure monitors exist before trying to loop
        if hasattr(self, "monitors") and hasattr(self.monitors, "monitors_dictionary"):
            for device_id, port_id in self.monitors.monitors_dictionary:
                signal_name = self.devices.get_signal_name(device_id, port_id)
                self.render_text(signal_name, 10, base_y + 5)

                # Get Trace coordinates
                if hasattr(self.monitors, "get_signal_trace_coordinates"):
                    points = self.monitors.get_signal_trace_coordinates(
                        device_id, port_id, start_x, base_y
                    )

                    if points:
                        GL.glColor3f(0.0, 0.0, 1.0)  # Blue trace line
                        GL.glBegin(GL.GL_LINE_STRIP)
                        for x, y in points:
                            GL.glVertex2f(x, y)
                        GL.glEnd()

                # Step up vertically
                base_y += lane_spacing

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
                self.i18n.get(GuiMessage.CANVAS_REDRAWN),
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
                    self.i18n.get(GuiMessage.MOUSE_PRESSED),
                    str(event.GetX()),
                    ", ",
                    str(event.GetY()),
                ]
            )
        if event.ButtonUp():
            text = "".join(
                [
                    self.i18n.get(GuiMessage.MOUSE_RELEASED),
                    str(event.GetX()),
                    ", ",
                    str(event.GetY()),
                ]
            )
        if event.Leaving():
            text = "".join(
                [
                    self.i18n.get(GuiMessage.MOUSE_LEFT),
                    str(event.GetX()),
                    ", ",
                    str(event.GetY()),
                ]
            )
        if event.Dragging():
            self.pan_x += event.GetX() - self.last_mouse_x
            self.pan_y -= event.GetY() - self.last_mouse_y
            self.last_mouse_x = event.GetX()
            self.last_mouse_y = event.GetY()
            self.init = False
            text = "".join(
                [
                    self.i18n.get(GuiMessage.MOUSE_DRAGGED),
                    str(event.GetX()),
                    ", ",
                    str(event.GetY()),
                    self.i18n.get(GuiMessage.PAN_IS_NOW),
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
            text = "".join([self.i18n.get(GuiMessage.MOUSE_WHEEL_NEG), str(self.zoom)])
        if event.GetWheelRotation() > 0:
            self.zoom /= 1.0 - (event.GetWheelRotation() / (20 * event.GetWheelDelta()))
            # Adjust pan so as to zoom around the mouse position
            self.pan_x -= (self.zoom - old_zoom) * ox
            self.pan_y -= (self.zoom - old_zoom) * oy
            self.init = False
            text = "".join([self.i18n.get(GuiMessage.MOUSE_WHEEL_POS), str(self.zoom)])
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


class SwitchPanel(scrolled.ScrolledPanel):
    """A custom scrollable list where every item is a toggleable switch."""

    def __init__(self, parent, toggle_callback):
        """Initialize the switchbox."""
        super().__init__(parent, style=wx.VSCROLL)
        self.toggle_callback = toggle_callback
        self.i18n = GuiTranslator("en")

        self.main_sizer = wx.BoxSizer(wx.VERTICAL)
        self.SetSizer(self.main_sizer)
        self.SetupScrolling(scroll_x=False, scroll_y=True)

    def populate_switches(self, active_switches: list[tuple[str, bool]]):
        """Clear the current list and draw a new row for each switch (name, state)."""
        self.main_sizer.Clear(True)

        for switch_name, current_state in active_switches:
            row_sizer = wx.BoxSizer(wx.HORIZONTAL)
            label = wx.StaticText(self, label=switch_name)

            # Initialize the button state from the backend
            btn_label = (
                self.i18n.get(GuiMessage.STATE_ON)
                if current_state
                else self.i18n.get(GuiMessage.STATE_OFF)
            )
            toggle_btn = wx.ToggleButton(self, label=btn_label, size=(50, -1))
            toggle_btn.SetValue(current_state)

            toggle_btn.Bind(
                wx.EVT_TOGGLEBUTTON,
                lambda evt, name=switch_name, btn=toggle_btn: self._on_toggle(
                    evt, name, btn
                ),
            )

            row_sizer.Add(label, 1, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)
            row_sizer.Add(toggle_btn, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 2)
            self.main_sizer.Add(row_sizer, 0, wx.EXPAND | wx.BOTTOM, 2)

        self.Layout()
        self.SetupScrolling(scroll_x=False, scroll_y=True)

    def _on_toggle(self, event, switch_name, button):
        """Update the button's visual label, then update the backend of GUI."""
        is_on = button.GetValue()
        button.SetLabel(
            self.i18n.get(GuiMessage.STATE_ON)
            if is_on
            else self.i18n.get(GuiMessage.STATE_OFF)
        )

        self.toggle_callback(switch_name, is_on)


class MonitorPanel(scrolled.ScrolledPanel):
    """A custom scrollable list where every item has a delete button."""

    def __init__(self, parent, zap_callback):
        """Initialize the monitor box."""
        super().__init__(parent, style=wx.VSCROLL)
        self.zap_callback = zap_callback
        self.i18n = GuiTranslator("en")

        self.main_sizer = wx.BoxSizer(wx.VERTICAL)
        self.SetSizer(self.main_sizer)
        self.SetupScrolling(scroll_x=False, scroll_y=True)

    def populate_monitors(self, active_monitors: list[str]):
        """Clear the current list and draw a new row for each monitor."""
        self.main_sizer.Clear(True)

        for signal_name in active_monitors:
            row_sizer = wx.BoxSizer(wx.HORIZONTAL)
            label = wx.StaticText(self, label=signal_name)

            # Create the interactive delete button for this specific row
            zap_btn = wx.Button(
                self, label=self.i18n.get(GuiMessage.BTN_ZAP), size=(50, -1)
            )

            # Bind the button to pass the signal name back to the main GUI
            zap_btn.Bind(
                wx.EVT_BUTTON, lambda evt, name=signal_name: self.zap_callback(name)
            )

            row_sizer.Add(label, 1, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)
            row_sizer.Add(zap_btn, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 2)
            self.main_sizer.Add(row_sizer, 0, wx.EXPAND | wx.BOTTOM, 2)

        self.Layout()

        self.SetupScrolling(scroll_x=False, scroll_y=True)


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

        self.i18n = GuiTranslator("en")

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
        fileMenu.Append(wx.ID_ABOUT, self.i18n.get(GuiMessage.MENU_ABOUT))
        fileMenu.Append(wx.ID_EDIT, self.i18n.get(GuiMessage.MENU_EDIT))
        fileMenu.Append(wx.ID_REFRESH, self.i18n.get(GuiMessage.MENU_RELOAD))
        fileMenu.AppendSeparator()
        fileMenu.Append(wx.ID_EXIT, self.i18n.get(GuiMessage.MENU_EXIT))
        menuBar.Append(fileMenu, self.i18n.get(GuiMessage.MENU_FILE))
        self.SetMenuBar(menuBar)

        # Canvas for drawing signals
        self.canvas = MyGLCanvas(self, devices, monitors)

        sim_box = wx.StaticBox(
            self, wx.ID_ANY, self.i18n.get(GuiMessage.BOX_SIMULATION)
        )
        sim_sizer = wx.StaticBoxSizer(sim_box, wx.VERTICAL)
        self.spin = wx.SpinCtrl(self, wx.ID_ANY, "10")
        self.run_button = wx.Button(self, wx.ID_ANY, self.i18n.get(GuiMessage.BTN_RUN))
        self.continue_button = wx.Button(
            self, wx.ID_ANY, self.i18n.get(GuiMessage.BTN_CONTINUE)
        )

        sim_sizer.Add(
            wx.StaticText(self, wx.ID_ANY, self.i18n.get(GuiMessage.LABEL_CYCLES)),
            0,
            wx.ALL,
            5,
        )
        sim_sizer.Add(self.spin, 0, wx.EXPAND | wx.ALL, 5)
        sim_sizer.Add(self.run_button, 0, wx.EXPAND | wx.ALL, 5)
        sim_sizer.Add(self.continue_button, 0, wx.EXPAND | wx.ALL, 5)

        switch_box = wx.StaticBox(
            self, wx.ID_ANY, self.i18n.get(GuiMessage.BOX_SWITCHES)
        )
        switch_sizer = wx.StaticBoxSizer(switch_box, wx.VERTICAL)

        self.switch_list_panel = SwitchPanel(
            self, toggle_callback=self.on_toggle_switch
        )

        switch_sizer.Add(
            wx.StaticText(
                self, wx.ID_ANY, self.i18n.get(GuiMessage.LABEL_ACTIVE_SWITCHES)
            ),
            0,
            wx.BOTTOM,
            2,
        )
        switch_sizer.Add(self.switch_list_panel, 1, wx.EXPAND | wx.ALL, 0)

        monitor_box = wx.StaticBox(
            self, wx.ID_ANY, self.i18n.get(GuiMessage.BOX_MONITORS)
        )
        monitor_sizer = wx.StaticBoxSizer(monitor_box, wx.VERTICAL)

        add_sizer = wx.BoxSizer(wx.HORIZONTAL)
        self.signal_input = wx.TextCtrl(self, wx.ID_ANY, "")
        self.signal_input.SetHint(self.i18n.get(GuiMessage.HINT_SIGNAL))
        self.add_monitor_button = wx.Button(
            self, wx.ID_ANY, self.i18n.get(GuiMessage.BTN_ADD)
        )

        self.monitor_list_panel = MonitorPanel(self, zap_callback=self.on_zap_monitor)

        add_sizer.Add(self.signal_input, 1, wx.EXPAND | wx.RIGHT, 5)
        add_sizer.Add(self.add_monitor_button, 0, wx.EXPAND)

        monitor_sizer.Add(
            wx.StaticText(self, wx.ID_ANY, self.i18n.get(GuiMessage.LABEL_ADD_SIGNAL)),
            0,
            wx.BOTTOM,
            2,
        )
        monitor_sizer.Add(add_sizer, 0, wx.EXPAND | wx.BOTTOM, 10)
        monitor_sizer.Add(
            wx.StaticText(
                self, wx.ID_ANY, self.i18n.get(GuiMessage.LABEL_ACTIVE_MONITORS)
            ),
            0,
            wx.BOTTOM,
            2,
        )
        monitor_sizer.Add(self.monitor_list_panel, 1, wx.EXPAND | wx.ALL, 0)

        # Master Layout
        main_sizer = wx.BoxSizer(wx.HORIZONTAL)
        side_sizer = wx.BoxSizer(wx.VERTICAL)

        side_sizer.Add(sim_sizer, 0, wx.EXPAND | wx.ALL, 5)
        side_sizer.Add(switch_sizer, 1, wx.EXPAND | wx.ALL, 5)
        side_sizer.Add(monitor_sizer, 1, wx.EXPAND | wx.ALL, 5)

        # This adds the main canvas for traces
        main_sizer.Add(self.canvas, 7, wx.EXPAND | wx.ALL, 5)
        # This adds the sidebar
        main_sizer.Add(side_sizer, 3, wx.EXPAND | wx.ALL, 5)

        self.SetSizeHints(800, 600)
        self.SetSizer(main_sizer)

        # Bind events to widgets
        self.Bind(wx.EVT_MENU, self.on_menu)
        self.spin.Bind(wx.EVT_SPINCTRL, self.on_spin)
        self.run_button.Bind(wx.EVT_BUTTON, self.on_run_button)
        self.continue_button.Bind(wx.EVT_BUTTON, self.on_continue_button)
        self.add_monitor_button.Bind(wx.EVT_BUTTON, self.on_add_monitor_button)

        # Inject Mock data
        self.load_dummy_simulation()

        self._refresh_monitor_ui()
        self._refresh_switch_ui()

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

    def _refresh_switch_ui(self):
        """Fetch the active switches and their states from the backend."""
        # Fake data for now: SW_A is ON (True), SW_B is OFF (False)
        # Eventually, this will query self.devices to find all switches and their levels
        mock_switches = [("SW_A", True), ("SW_B", False)]

        self.switch_list_panel.populate_switches(mock_switches)

    def _refresh_monitor_ui(self):
        """Fetch the active monitor strings and update the scroll panel."""
        monitored_signals, _ = self.monitors.get_signal_names()
        self.monitor_list_panel.populate_monitors(monitored_signals)

    # def _get_all_switches:
    # def _get_current_monitors:

    def on_menu(self, event):
        """Handle the event when the user selects a menu item."""
        Id = event.GetId()
        if Id == wx.ID_EXIT:
            self.Close(True)
        if Id == wx.ID_ABOUT:
            wx.MessageBox(
                self.i18n.get(GuiMessage.ABOUT_TEXT),
                self.i18n.get(GuiMessage.ABOUT_TITLE),
                wx.ICON_INFORMATION | wx.OK,
            )
        if Id == wx.ID_EDIT:
            if hasattr(self, "current_file_path") and self.current_file_path:
                self._open_in_default_editor(self.current_file_path)
                self.canvas.render(self.i18n.get(GuiMessage.MSG_EXTERNAL_EDITOR))
            else:
                wx.MessageBox(
                    self.i18n.get(GuiMessage.EDIT_NO_FILE),
                    self.i18n.get(GuiMessage.TITLE_ERROR),
                    wx.ICON_ERROR,
                )

        if Id == wx.ID_REFRESH:
            if hasattr(self, "current_file_path") and self.current_file_path:
                if not os.path.exists(self.current_file_path):
                    wx.MessageBox(
                        self.i18n.get(GuiMessage.RELOAD_MISSING),
                        self.i18n.get(GuiMessage.TITLE_ERROR),
                        wx.ICON_ERROR,
                    )
                    return

                currentm_time = os.path.getmtime(self.current_file_path)
                if currentm_time == self.last_modified_time:
                    wx.MessageBox(
                        self.i18n.get(GuiMessage.RELOAD_UP_TO_DATE),
                        self.i18n.get(GuiMessage.TITLE_INFO),
                        wx.ICON_INFORMATION,
                    )
                    return

                self.reload_simulation()

    def on_spin(self, event):
        """Handle the event when the user changes the spin control value."""
        spin_value = self.spin.GetValue()
        text = "".join([self.i18n.get(GuiMessage.SPIN_VALUE), str(spin_value)])
        self.canvas.render(text)

    def on_run_button(self, event):
        """GUI mirror of console run_command in userint.py."""
        self.cycles_completed = 0
        cycles = self.spin.GetValue()

        self.monitors.reset_monitors()
        self.devices.cold_startup()
        self.canvas.render(
            self.i18n.get(GuiMessage.MSG_COLD_RESTART, cycles=str(cycles))
        )

        for _ in range(cycles):
            if self.network.execute_network():
                self.monitors.record_signals()
            else:
                self.canvas.render(self.i18n.get(GuiMessage.MSG_OSCILLATIONS))
                return

        self.cycles_completed += cycles
        self.canvas.Refresh()

    def on_continue_button(self, event):
        """GUI mirror of console continue_command in userint.py."""
        cycles = self.spin.GetValue()

        if self.cycles_completed == 0:
            wx.MessageBox(
                self.i18n.get(GuiMessage.NO_ACTIVE_SIM),
                self.i18n.get(GuiMessage.TITLE_ERROR),
            )
            return

        self.canvas.render(self.i18n.get(GuiMessage.MSG_RESUMING, cycles=str(cycles)))

        for _ in range(cycles):
            if self.network.execute_network():
                self.monitors.record_signals()
            else:
                self.canvas.render(self.i18n.get(GuiMessage.MSG_OSCILLATIONS))
                return

        self.cycles_completed += cycles
        self.canvas.Refresh()

    def on_toggle_switch(self, switch_name: str, state: bool):
        """Triggered directly by the Toggle buttons inside the SwitchPanel."""
        device_id, port_id = self._parse_gui_signal(switch_name)

        if device_id is None:
            return

        # Update backend swicth level
        # level = self.devices.HIGH if state else self.devices.LOW

        # Future set_switch from devices used to set switch level
        # self.devices.set_switch(device_id, level)

        # Inform user and redraw
        state_str = (
            self.i18n.get(GuiMessage.STATE_ON)
            if state
            else self.i18n.get(GuiMessage.STATE_OFF)
        )
        self.canvas.render(
            self.i18n.get(
                GuiMessage.SWITCH_FLIPPED, switch_name=switch_name, state=state_str
            )
        )
        self.canvas.Refresh()

    def on_add_monitor_button(self, event):
        """Triggered when the user types a signal and clicks Add."""
        signal_name = self.signal_input.GetValue().strip()
        device_id, port_id = self._parse_gui_signal(signal_name)

        if device_id is None:
            wx.MessageBox(
                self.i18n.get(GuiMessage.INVALID_NAME),
                self.i18n.get(GuiMessage.TITLE_ERROR),
                wx.ICON_ERROR,
            )
            return

        error_code = self.monitors.make_monitor(
            device_id, port_id, self.cycles_completed
        )

        if error_code == self.monitors.NO_ERROR:
            self.signal_input.Clear()
            self._refresh_monitor_ui()
            self.canvas.render(
                self.i18n.get(GuiMessage.ADD_SUCCESS, signal=signal_name)
            )
            self.canvas.Refresh()
        else:
            self.canvas.render(
                self.i18n.get(GuiMessage.MSG_ADD_MONITOR_ERROR, code=str(error_code))
            )

    def on_zap_monitor(self, signal_name: str):
        """Triggered directly by the Zap buttons inside the MonitorPanel."""
        device_id, port_id = self._parse_gui_signal(signal_name)

        if device_id is None:
            return

        success = self.monitors.remove_monitor(device_id, port_id)

        if success:
            self._refresh_monitor_ui()  # Remove it from the sidebar
            self.canvas.render(
                self.i18n.get(GuiMessage.ZAP_SUCCESS, signal=signal_name)
            )
            self.canvas.Refresh()
        else:
            self.canvas.render(self.i18n.get(GuiMessage.ZAP_ERROR, signal=signal_name))

    def load_dummy_simulation(self):
        """Injects fake data and mock objects to test the GUI visually."""
        fake_name_map = {100: "CLOCK_1", 101: "G1.Q", 102: "SW_A"}

        class MockDevices:
            HIGH, LOW, RISING, FALLING, BLANK = 1, 0, 2, 3, 4

            def get_signal_name(self, dev_id, port_id):
                # Fetch the name from fake name dictionary
                return fake_name_map.get(dev_id, f"SIGNAL_{dev_id}")

            def cold_startup(self):
                pass

        class MockMonitors:
            NO_ERROR = 0

            def __init__(self):
                self.monitors_dictionary = {
                    (100, None): [],
                    (101, None): [],
                    (102, None): [],
                }
                self.cycles = 20

            def get_signal_names(self):
                # Dynamically build the list based on what is in the dictionary
                active_names = [
                    fake_name_map.get(d_id, f"SIGNAL_{d_id}")
                    for d_id, p_id in self.monitors_dictionary.keys()
                ]
                return active_names, []

            def make_monitor(self, dev_id, port_id, cycles):
                if (dev_id, port_id) in self.monitors_dictionary:
                    return 2  # Fake MONITOR_PRESENT error
                self.monitors_dictionary[(dev_id, port_id)] = []
                return self.NO_ERROR

            def remove_monitor(self, dev_id, port_id):
                if (dev_id, port_id) in self.monitors_dictionary:
                    del self.monitors_dictionary[(dev_id, port_id)]
                    return True
                return False

            def reset_monitors(self):
                pass

            def record_signals(self):
                pass

            def get_signal_trace_coordinates(self, dev_id, port_id, start_x, base_y):
                """Generate fake square waves so OpenGL has something to draw."""
                points = []
                cycle_width = 20.0
                trace_height = 25.0
                frequency = {100: 1, 101: 2, 102: 4}.get(dev_id, 3)  # Default to 3

                last_y = base_y
                for i in range(self.cycles):
                    x_start = start_x + (i * cycle_width)
                    x_end = x_start + cycle_width
                    is_high = (i // frequency) % 2 == 0
                    current_y = base_y + trace_height if is_high else base_y

                    if current_y != last_y:
                        points.append((x_start, last_y))
                        points.append((x_start, current_y))

                    points.append((x_start, current_y))
                    points.append((x_end, current_y))
                    last_y = current_y
                return points

        class MockNetwork:
            DEVICE_ABSENT = 1

            def execute_network(self):
                return True

        # Inject mocks into GUI
        self.devices = MockDevices()
        self.monitors = MockMonitors()
        self.network = MockNetwork()
        self.cycles_completed = 20

        self.canvas.devices = self.devices
        self.canvas.monitors = self.monitors

        def fake_parse(name):
            if not name:
                return None, None

            # Reverse lookup for existing names
            for existing_id, existing_name in fake_name_map.items():
                if existing_name == name:
                    return existing_id, None

            # Generate a new ID
            new_id = hash(name) % 1000
            fake_name_map[new_id] = name
            return new_id, None

        self._parse_gui_signal = fake_parse

    def reload_simulation(self):
        """Wipe the current simulation state and rebuild it from the modified file."""
        # This function is due to change and is placeholder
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

            self._refresh_monitor_ui()
            # Update the UI dropdown choices with the new devices/signals
            if hasattr(self, "switch_choice"):
                self.switch_choice.SetItems(self._get_all_switches())

            # Reset canvas and notify user
            self.canvas.render(self.i18n.get(GuiMessage.MSG_RELOAD_SUCCESS_CANVAS))
            self.canvas.Refresh()
            wx.MessageBox(
                self.i18n.get(GuiMessage.MSG_RELOAD_SUCCESS_BOX),
                self.i18n.get(GuiMessage.TITLE_RELOAD_SUCCESS),
                wx.ICON_INFORMATION,
            )

        else:
            # FAILURE: The user introduced an error in their text editor.
            # We do NOT overwrite the old simulation.
            error_message = new_errors.report_all_errors()
            wx.MessageBox(
                self.i18n.get(GuiMessage.MSG_RELOAD_ERROR_BOX, error=error_message),
                self.i18n.get(GuiMessage.TITLE_PARSE_ERROR),
                wx.ICON_ERROR,
            )
            self.canvas.render(self.i18n.get(GuiMessage.MSG_RELOAD_ABORTED))
