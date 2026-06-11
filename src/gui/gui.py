"""Main graphical user interface wiring for the Logic Simulator."""

from __future__ import annotations

import os
import platform
import subprocess
import time

import wx
from wx.core import Size

from errors import Errors
from gui.canvas import MyGLCanvas
from gui.canvas_3d import MyGLCanvas3D
from gui.card import Card
from gui.circuit_canvas import CircuitCanvas
from gui.flat_button import FlatButton
from gui.gui_messages import GuiMessage, GuiTranslator
from gui.log_panel import LogPanel
from gui.monitor_panel import MonitorPanel
from gui.switch_panel import SwitchPanel
from gui.tabbed_panel import RoundedPanel, TabbedPanel
from gui.theme import (
    COLOUR_BACKGROUND,
    COLOUR_CARD,
    COLOUR_SECONDARY_TEXT,
    COLOUR_TEXT,
    gui_font,
    style_native_input,
)
from gui.toast_notification import ToastNotification
from lang.names import Names
from lang.parse import Parser
from lang.scanner import Scanner
from simulation.devices import Devices
from simulation.monitors import Monitors
from simulation.network import Network

MIN_CYCLES = 1
MAX_CYCLES = 1000
DEFAULT_CYCLES = 10


class Gui(wx.Frame):
    """Configure the main window and all the widgets.

    Provides a graphical user interface for the Logic Simulator and enables the
    user to change the circuit properties and run simulations.

    Parameters
    ----------
    title: title of the window.
    path: path to the circuit definition file.
    names, devices, network, monitors: the simulation backend instances.

    Public methods
    --------------
    on_menu(self, event): Event handler for the file menu.
    on_spin(self, event): Event handler for the cycle-count spin control.
    on_run_button(self, event): Run the simulation from a cold start.
    on_continue_button(self, event): Continue an existing simulation.
    """

    _SIM_TIMER_DELAY_MS = 1
    _SIM_CHUNK_SECONDS = 0.016
    _SIM_MIN_CHUNK_CYCLES = 4
    _SIM_MAX_CHUNK_CYCLES = 32
    _MIN_REFRESH_INTERVAL = 0.033

    # Minimum pane sizes, matching SetMinimumPaneSize on each splitter.
    _MIN_TOP_PANE = 80
    _MIN_LOG_PANE = 80
    _MIN_CANVAS_PANE = 200
    _MIN_SIDE_PANE = 200

    def __init__(self, title, path, names, devices, network, monitors, lang="en"):
        """Initialise widgets and layout."""
        super().__init__(parent=None, title=title, size=Size(960, 660))

        self.i18n = GuiTranslator("en")

        if lang != "en":
            if self.i18n.has_language(lang):
                self.i18n.set_language(lang)
            else:
                wx.CallAfter(
                    self.log_message,
                    self.i18n.get(GuiMessage.MSG_INVALID_LANGUAGE, lang=lang),
                    "warn",
                )

        self.SetTitle(self.i18n.get(GuiMessage.APP_TITLE))

        # Backend instances and run state.
        self.names = names
        self.devices = devices
        self.network = network
        self.monitors = monitors
        self.cycles_completed = 0
        self.current_file_path = path
        self._sim_task: dict[str, object] | None = None
        self._sim_timer = wx.Timer(self)
        self._signal_history: dict[tuple[int, int | None], list] = {}

        if path and os.path.exists(path):
            self.last_modified_time = os.path.getmtime(path)
        else:
            self.last_modified_time = 0

        self.SetBackgroundColour(COLOUR_BACKGROUND)
        self.SetFont(gui_font())

        self._build_menu_bar()

        # Set autoscroll
        self.auto_scroll = True

        # Canvas for drawing signals.  The flat (2D) canvas owns all the
        # simulation/monitor/cursor interaction; the perspective (3D) canvas is
        # a display-only mirror that shares the same signal order and colours.
        self.canvas = MyGLCanvas(self, devices, monitors, self.i18n)
        self.canvas_3d = MyGLCanvas3D(self, devices, monitors, self.i18n)
        # Schematic view of the parsed circuit itself, drawn on white.
        self.circuit_canvas = CircuitCanvas(self, devices, network)
        self._view_is_3d = False
        self._view_is_circuit = False

        # fading banner for notices that must not go unseen (reload
        # failures), shown over the top of whichever canvas is active
        self._toast = ToastNotification(self, get_anchor_cb=self._active_canvas)

        self._build_controls()
        self._lay_out_widgets()
        self._bind_events()

        # Draw the initial state.
        self._refresh_monitor_ui()
        self._refresh_switch_ui()
        wx.CallAfter(
            self.log_message,
            self.i18n.get(GuiMessage.MSG_GUI_INITIALISED),
            "ok",
        )
        wx.CallAfter(self.log_message, self.i18n.get(GuiMessage.MSG_GUI_READY), "ok")

        self._apply_language()

        # Log which language we start in
        name_keys = {
            "en": GuiMessage.LANG_ENGLISH,
            "el": GuiMessage.LANG_GREEK,
        }
        lang_name = self.i18n.get(
            name_keys.get(
                self.i18n.language,
                GuiMessage.LANG_ENGLISH,
            )
        )
        self.log_message(
            self.i18n.get(GuiMessage.MSG_LANGUAGE_CHANGED, language=lang_name),
            "info",
        )

        self._sim_last_refresh = 0.0
        # closing flag
        self._closing = False

    # ── Construction helpers ────────────────────────────────────────────────
    def _build_menu_bar(self):
        """Create the file menu and attach it to the frame."""
        self._file_menu = wx.Menu()
        menu_bar = wx.MenuBar()

        # File Menu
        self._menu_edit_item = self._file_menu.Append(
            wx.ID_EDIT, self.i18n.get(GuiMessage.MENU_EDIT)
        )
        self._menu_reload_item = self._file_menu.Append(
            wx.ID_REFRESH, self.i18n.get(GuiMessage.MENU_RELOAD)
        )
        self._file_menu.AppendSeparator()
        self._menu_exit_item = self._file_menu.Append(
            wx.ID_EXIT, self.i18n.get(GuiMessage.MENU_EXIT)
        )

        # Language sub‑menu
        self._lang_menu = wx.Menu()
        self._lang_en = self._lang_menu.AppendRadioItem(wx.ID_ANY, "EN")
        self._lang_el = self._lang_menu.AppendRadioItem(wx.ID_ANY, "EL")
        self._file_menu.AppendSeparator()
        self._lang_menu_item = self._file_menu.AppendSubMenu(
            self._lang_menu, "Language"
        )

        menu_bar.Append(self._file_menu, self.i18n.get(GuiMessage.MENU_FILE))

        # Help Menu
        self._help_menu = wx.Menu()
        self._menu_about_item = self._help_menu.Append(
            wx.ID_ABOUT, self.i18n.get(GuiMessage.MENU_ABOUT)
        )
        menu_bar.Append(self._help_menu, self.i18n.get(GuiMessage.MENU_HELP))

        # View Menu
        self._view_menu = wx.Menu()
        self._menu_reset_item = self._view_menu.Append(
            wx.ID_RESTORE_FRAME, self.i18n.get(GuiMessage.MENU_RESET_VIEW)
        )
        menu_bar.Append(self._view_menu, self.i18n.get(GuiMessage.MENU_VIEW))

        self._menu_bar = menu_bar
        self.SetMenuBar(menu_bar)

    def _section_label(self, parent, text):
        """Create a small muted caption label on a card."""
        label = wx.StaticText(parent, label=text)
        label.SetForegroundColour(COLOUR_SECONDARY_TEXT)
        label.SetBackgroundColour(COLOUR_CARD)
        return label

    def _build_controls(self):
        """Create every interactive widget, grouped into cards."""
        # Simulation card.
        self._sim_card = Card(self, self.i18n.get(GuiMessage.BOX_SIMULATION))
        self._label_cycles = self._section_label(
            self._sim_card, self.i18n.get(GuiMessage.LABEL_CYCLES)
        )
        self._last_cycle_value = DEFAULT_CYCLES
        self.spin = wx.TextCtrl(
            self._sim_card,
            wx.ID_ANY,
            str(DEFAULT_CYCLES),
            style=wx.TE_PROCESS_ENTER,
        )
        self.spin.SetMaxLength(len(str(MAX_CYCLES)))
        self.spin.SetToolTip(
            self.i18n.get(
                GuiMessage.TOOLTIP_CYCLES,
                min_cycles=MIN_CYCLES,
                max_cycles=MAX_CYCLES,
            )
        )
        style_native_input(self.spin)
        self.auto_scroll_checkbox = wx.CheckBox(
            self._sim_card, label=self.i18n.get(GuiMessage.AUTO_SCROLL)
        )
        self.auto_scroll_checkbox.SetValue(self.auto_scroll)
        self.auto_scroll_checkbox.SetForegroundColour(COLOUR_TEXT)
        self.auto_scroll_checkbox.SetBackgroundColour(COLOUR_CARD)
        self.auto_scroll_checkbox.SetFont(gui_font())
        self.run_button = FlatButton(
            self._sim_card, self.i18n.get(GuiMessage.BTN_RUN), kind="primary"
        )
        self.continue_button = FlatButton(
            self._sim_card, self.i18n.get(GuiMessage.BTN_CONTINUE), kind="secondary"
        )
        self.stop_button = FlatButton(
            self._sim_card, self.i18n.get(GuiMessage.BTN_STOP), kind="danger"
        )
        self.stop_button.Enable(False)

        # Toggle between the flat (2D) and perspective (3D) waveform views.
        self.view_toggle_button = FlatButton(
            self._sim_card, self.i18n.get(GuiMessage.BTN_VIEW_3D), kind="secondary"
        )
        self.view_toggle_button.SetToolTip(self.i18n.get(GuiMessage.TOOLTIP_VIEW_MODE))

        # Toggle between the waveform views and the circuit schematic.
        self.circuit_view_button = FlatButton(
            self._sim_card, self.i18n.get(GuiMessage.BTN_VIEW_CIRCUIT), kind="secondary"
        )
        self.circuit_view_button.SetToolTip(
            self.i18n.get(GuiMessage.TOOLTIP_VIEW_CIRCUIT)
        )

        # Bottom event log.
        self._log_card = Card(self, self.i18n.get(GuiMessage.BOX_SYSTEM_LOG))
        self.log_panel = LogPanel(self._log_card, self.i18n)

    def _lay_out_widgets(self):
        """Arrange every widget into the master sizer."""
        # Header row.  The side column is narrow, so keep the title and
        # language control on separate visual bands rather than cramming them
        # into one line on startup.

        # Simulation card content
        run_continue_sizer = wx.BoxSizer(wx.HORIZONTAL)
        run_continue_sizer.Add(self.run_button, 1, wx.EXPAND | wx.RIGHT, 4)
        run_continue_sizer.Add(self.continue_button, 1, wx.EXPAND | wx.LEFT, 4)

        self._sim_card.content.Add(self._label_cycles, 0, wx.BOTTOM, 4)
        self._sim_card.content.Add(self.spin, 0, wx.EXPAND | wx.BOTTOM, 10)
        self._sim_card.content.Add(self.auto_scroll_checkbox, 0, wx.BOTTOM, 6)
        self._sim_card.content.Add(run_continue_sizer, 0, wx.EXPAND | wx.BOTTOM, 8)
        self._sim_card.content.Add(self.stop_button, 0, wx.EXPAND | wx.BOTTOM, 8)
        self._sim_card.content.Add(self.view_toggle_button, 0, wx.EXPAND | wx.BOTTOM, 8)
        self._sim_card.content.Add(
            self.circuit_view_button, 0, wx.EXPAND | wx.BOTTOM, 8
        )

        self._log_card.content.Add(self.log_panel, 1, wx.EXPAND)
        self._log_card.SetMinSize(Size(-1, 80))

        # outer splitter
        self._splitter = wx.SplitterWindow(self, style=wx.SP_LIVE_UPDATE | wx.SP_3DSASH)
        self._splitter.SetBackgroundColour(COLOUR_BACKGROUND)

        # inner splitter
        self._h_splitter = wx.SplitterWindow(
            self._splitter, style=wx.SP_LIVE_UPDATE | wx.SP_3DSASH
        )
        self._h_splitter.SetBackgroundColour(COLOUR_BACKGROUND)

        canvas_panel = wx.Panel(self._h_splitter)
        canvas_panel.SetBackgroundColour(COLOUR_BACKGROUND)
        self.canvas.Reparent(canvas_panel)
        self.canvas_3d.Reparent(canvas_panel)
        self.circuit_canvas.Reparent(canvas_panel)
        self._canvas_panel = canvas_panel
        self._canvas_sizer = wx.BoxSizer(wx.VERTICAL)
        self._canvas_sizer.Add(self.canvas, 1, wx.EXPAND | wx.ALL, 8)
        self._canvas_sizer.Add(self.canvas_3d, 1, wx.EXPAND | wx.ALL, 8)
        self._canvas_sizer.Add(self.circuit_canvas, 1, wx.EXPAND | wx.ALL, 8)
        self.canvas_3d.Hide()
        self.circuit_canvas.Hide()
        canvas_panel.SetSizer(self._canvas_sizer)

        side_panel = wx.Panel(self._h_splitter)
        side_panel.SetBackgroundColour(COLOUR_BACKGROUND)

        # Create the tabbed panel
        self.sidebar_tabs = TabbedPanel(
            side_panel,
            self.i18n.get(GuiMessage.BOX_SWITCHES),
            self.i18n.get(GuiMessage.BOX_MONITORS),
        )

        # Switches page
        switch_page = RoundedPanel(self.sidebar_tabs.content)

        self._label_active_switches = self._section_label(
            switch_page, self.i18n.get(GuiMessage.LABEL_ACTIVE_SWITCHES)
        )
        self.switch_search = wx.TextCtrl(
            switch_page, wx.ID_ANY, "", style=wx.TE_PROCESS_ENTER
        )
        self.switch_search.SetHint(self.i18n.get(GuiMessage.HINT_SEARCH_SWITCHES))
        style_native_input(self.switch_search)
        self.switch_list_panel = SwitchPanel(
            switch_page, toggle_callback=self.on_toggle_switch, i18n=self.i18n
        )
        switch_sizer = wx.BoxSizer(wx.VERTICAL)
        switch_sizer.Add(self._label_active_switches, 0, wx.EXPAND | wx.ALL, 14)
        switch_sizer.Add(
            self.switch_search,
            0,
            wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM,
            6,
        )
        switch_sizer.Add(
            self.switch_list_panel,
            1,
            wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM,
            14,
        )
        switch_page.SetSizer(switch_sizer)

        # Monitors page
        monitor_page = RoundedPanel(self.sidebar_tabs.content)

        self._label_active_monitors = self._section_label(
            monitor_page, self.i18n.get(GuiMessage.LABEL_ACTIVE_MONITORS)
        )
        self.monitor_search = wx.TextCtrl(
            monitor_page, wx.ID_ANY, "", style=wx.TE_PROCESS_ENTER
        )
        self.monitor_search.SetHint(self.i18n.get(GuiMessage.HINT_SEARCH_MONITORS))
        style_native_input(self.monitor_search)
        self.monitor_list_panel = MonitorPanel(
            monitor_page, toggle_callback=self.on_toggle_monitor, i18n=self.i18n
        )
        monitor_sizer = wx.BoxSizer(wx.VERTICAL)
        monitor_sizer.Add(self._label_active_monitors, 0, wx.EXPAND | wx.ALL, 14)
        monitor_sizer.Add(
            self.monitor_search,
            0,
            wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM,
            6,
        )
        monitor_sizer.Add(
            self.monitor_list_panel,
            1,
            wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM,
            14,
        )
        monitor_page.SetSizer(monitor_sizer)

        self.sidebar_tabs.set_page(0, switch_page)
        self.sidebar_tabs.set_page(1, monitor_page)
        self.sidebar_tabs._on_tab_click(0)
        self._sim_card.Reparent(side_panel)

        # Side sizer now uses the tabbed panel
        side_sizer = wx.BoxSizer(wx.VERTICAL)
        side_sizer.Add(self._sim_card, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
        side_sizer.Add(
            self.sidebar_tabs.panel,
            1,
            wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM,
            8,
        )
        side_panel.SetSizer(side_sizer)

        self._h_splitter.SplitVertically(canvas_panel, side_panel)
        self._h_splitter.SetMinimumPaneSize(self._MIN_CANVAS_PANE)

        self._log_card.Reparent(self._splitter)
        self._splitter.SplitHorizontally(self._h_splitter, self._log_card)
        self._splitter.SetMinimumPaneSize(self._MIN_LOG_PANE)

        main_sizer = wx.BoxSizer(wx.VERTICAL)
        main_sizer.Add(self._splitter, 1, wx.EXPAND | wx.ALL, 8)

        # The two splitters need room for both of their minimum panes (canvas +
        # sidebar horizontally, content + log vertically) plus the toolbar.
        # Keeping the window from shrinking past that avoids the relayout thrash
        # the splitters hit when no valid sash position exists.
        self.SetSizeHints(
            self._MIN_CANVAS_PANE + self._MIN_SIDE_PANE + 40,
            self._MIN_TOP_PANE + self._MIN_LOG_PANE + 160,
        )
        self.SetSizer(main_sizer)
        self.Layout()
        self.Fit()

        self._log_pane_height = 150
        total_v = self._splitter.GetClientSize().height
        pos_v = max(
            self._MIN_TOP_PANE,
            min(total_v - self._MIN_LOG_PANE, total_v - self._log_pane_height),
        )
        self._splitter.SetSashPosition(pos_v, redraw=True)

        self._side_panel_width = 280
        total_h = self._h_splitter.GetClientSize().width
        pos_h = max(
            self._MIN_CANVAS_PANE,
            min(total_h - self._MIN_SIDE_PANE, total_h - self._side_panel_width),
        )
        self._h_splitter.SetSashPosition(pos_h, redraw=True)

    def _bind_events(self):
        """Wire every widget up to its handler."""
        self.Bind(wx.EVT_MENU, self.on_menu)
        self.Bind(wx.EVT_MENU, self.on_reset_view, id=wx.ID_RESTORE_FRAME)
        self.Bind(
            wx.EVT_MENU, lambda _: self._set_gui_language("en"), source=self._lang_en
        )
        self.Bind(
            wx.EVT_MENU, lambda _: self._set_gui_language("el"), source=self._lang_el
        )
        self._splitter.Bind(wx.EVT_SIZE, self._on_splitter_size)
        self._splitter.Bind(wx.EVT_SPLITTER_SASH_POS_CHANGED, self._on_sash_changed)
        self._h_splitter.Bind(wx.EVT_SIZE, self._on_h_splitter_size)
        self._h_splitter.Bind(wx.EVT_SPLITTER_SASH_POS_CHANGED, self._on_h_sash_changed)
        self.spin.Bind(wx.EVT_CHAR, self.on_cycle_char)
        self.spin.Bind(wx.EVT_TEXT_ENTER, self.on_spin)
        self.spin.Bind(wx.EVT_KILL_FOCUS, self.on_spin)
        self.run_button.Bind(wx.EVT_BUTTON, self.on_run_button)
        self.continue_button.Bind(wx.EVT_BUTTON, self.on_continue_button)
        self.auto_scroll_checkbox.Bind(wx.EVT_CHECKBOX, self._on_auto_scroll_toggle)
        self.stop_button.Bind(wx.EVT_BUTTON, self.on_stop_button)
        self.view_toggle_button.Bind(wx.EVT_BUTTON, self.on_toggle_view)
        self.circuit_view_button.Bind(wx.EVT_BUTTON, self.on_toggle_circuit_view)
        self.switch_search.Bind(wx.EVT_TEXT, self.on_switch_search)
        self.monitor_search.Bind(wx.EVT_TEXT, self.on_monitor_search)
        self.Bind(wx.EVT_TIMER, self._on_simulation_timer, self._sim_timer)
        self.Bind(wx.EVT_WINDOW_DESTROY, self._on_destroy)
        self.Bind(wx.EVT_CHAR_HOOK, self._on_key_hook)
        self.Bind(wx.EVT_CLOSE, self._on_close)
        self.Bind(wx.EVT_ICONIZE, self._on_iconize)
        self.Bind(wx.EVT_ACTIVATE_APP, self._on_app_activate)

    def _on_splitter_size(self, event) -> None:
        """Keep the log pane at its last user-set height when the frame resizes."""
        total = self._splitter.GetClientSize().height
        # Only reposition when both panes can satisfy their minimum size;
        # otherwise the splitter re-clamps the sash and ping-pongs size events,
        # which is what makes the window lag when shrunk very small.
        lowest = self._MIN_TOP_PANE
        highest = total - self._MIN_LOG_PANE
        if highest < lowest:
            event.Skip()
            return
        pos = max(lowest, min(highest, total - self._log_pane_height))
        self._splitter.SetSashPosition(pos)
        event.Skip()

    def _on_sash_changed(self, event) -> None:
        """Remember the log pane height whenever the user drags the sash."""
        total = self._splitter.GetClientSize().height
        # Ignore spurious positions while the window is too small to hold both
        # panes, so a forced re-clamp does not corrupt the saved height.
        if total - self._MIN_LOG_PANE < self._MIN_TOP_PANE:
            event.Skip()
            return
        sash = self._splitter.GetSashPosition()
        self._log_pane_height = max(self._MIN_LOG_PANE, total - sash)
        event.Skip()

    def _on_h_splitter_size(self, event) -> None:
        """Keep the side panel at its last user-set width when the frame resizes."""
        total = self._h_splitter.GetClientSize().width
        lowest = self._MIN_CANVAS_PANE
        highest = total - self._MIN_SIDE_PANE
        if highest < lowest:
            event.Skip()
            return
        pos = max(lowest, min(highest, total - self._side_panel_width))
        self._h_splitter.SetSashPosition(pos)
        event.Skip()

    def _on_h_sash_changed(self, event) -> None:
        """Remember the side panel width whenever the user drags the sash."""
        total = self._h_splitter.GetClientSize().width
        if total - self._MIN_SIDE_PANE < self._MIN_CANVAS_PANE:
            event.Skip()
            return
        sash = self._h_splitter.GetSashPosition()
        self._side_panel_width = max(self._MIN_SIDE_PANE, total - sash)
        event.Skip()

    def log_message(self, message: str, level: str = "info") -> None:
        """Write a status/error line to the bottom event log."""
        if hasattr(self, "log_panel"):
            self.log_panel.append(message, level)

    def on_switch_search(self, _event) -> None:
        """Live-filter the switch list as the search box changes."""
        self.switch_list_panel.set_filter(self.switch_search.GetValue())

    def on_monitor_search(self, _event) -> None:
        """Live-filter the monitor list as the search box changes."""
        self.monitor_list_panel.set_filter(self.monitor_search.GetValue())

    def _apply_language(self):
        """Retranslate every static label and menu item."""
        self.SetTitle(self.i18n.get(GuiMessage.APP_TITLE))
        self._menu_about_item.SetItemLabel(self.i18n.get(GuiMessage.MENU_ABOUT))
        self._menu_edit_item.SetItemLabel(self.i18n.get(GuiMessage.MENU_EDIT))
        self._menu_reload_item.SetItemLabel(self.i18n.get(GuiMessage.MENU_RELOAD))
        self._menu_reset_item.SetItemLabel(self.i18n.get(GuiMessage.MENU_RESET_VIEW))
        self._menu_exit_item.SetItemLabel(self.i18n.get(GuiMessage.MENU_EXIT))
        self._menu_bar.SetMenuLabel(0, self.i18n.get(GuiMessage.MENU_FILE))
        self._menu_bar.SetMenuLabel(1, self.i18n.get(GuiMessage.MENU_VIEW))
        self._menu_bar.SetMenuLabel(2, self.i18n.get(GuiMessage.MENU_HELP))
        self._sim_card.header.SetLabel(self.i18n.get(GuiMessage.BOX_SIMULATION))
        self._label_cycles.SetLabel(self.i18n.get(GuiMessage.LABEL_CYCLES))
        self.spin.SetToolTip(
            self.i18n.get(
                GuiMessage.TOOLTIP_CYCLES,
                min_cycles=MIN_CYCLES,
                max_cycles=MAX_CYCLES,
            )
        )
        self.auto_scroll_checkbox.SetLabel(self.i18n.get(GuiMessage.AUTO_SCROLL))
        self.run_button.SetLabel(self.i18n.get(GuiMessage.BTN_RUN))
        self.continue_button.SetLabel(self.i18n.get(GuiMessage.BTN_CONTINUE))
        self.stop_button.SetLabel(self.i18n.get(GuiMessage.BTN_STOP))
        self.view_toggle_button.SetLabel(
            self.i18n.get(
                GuiMessage.BTN_VIEW_2D if self._view_is_3d else GuiMessage.BTN_VIEW_3D
            )
        )
        self.view_toggle_button.SetToolTip(self.i18n.get(GuiMessage.TOOLTIP_VIEW_MODE))
        self.circuit_view_button.SetLabel(
            self.i18n.get(
                GuiMessage.BTN_VIEW_WAVES
                if self._view_is_circuit
                else GuiMessage.BTN_VIEW_CIRCUIT
            )
        )
        self.circuit_view_button.SetToolTip(
            self.i18n.get(GuiMessage.TOOLTIP_VIEW_CIRCUIT)
        )

        # Tab bar labels
        self.sidebar_tabs.set_tab_labels(
            self.i18n.get(GuiMessage.BOX_SWITCHES),
            self.i18n.get(GuiMessage.BOX_MONITORS),
        )
        # Section labels (already created, we still need to update them)
        self._label_active_switches.SetLabel(
            self.i18n.get(GuiMessage.LABEL_ACTIVE_SWITCHES)
        )
        self._label_active_monitors.SetLabel(
            self.i18n.get(GuiMessage.LABEL_ACTIVE_MONITORS)
        )
        # Search hints
        self.switch_search.SetHint(self.i18n.get(GuiMessage.HINT_SEARCH_SWITCHES))
        self.monitor_search.SetHint(self.i18n.get(GuiMessage.HINT_SEARCH_MONITORS))
        # Refresh list panel messages
        self.switch_list_panel.refresh_messages()
        self.monitor_list_panel.refresh_messages()

        self._log_card.header.SetLabel(self.i18n.get(GuiMessage.BOX_SYSTEM_LOG))

        # Repopulate scroll panels so their button labels update too.
        self._refresh_switch_ui()
        self._refresh_monitor_ui()

        # Language sub-menu update
        self._lang_menu_item.SetItemLabel(self.i18n.get(GuiMessage.LABEL_LANGUAGE))
        self._lang_en.SetItemLabel(self.i18n.get(GuiMessage.LANG_ENGLISH))
        self._lang_el.SetItemLabel(self.i18n.get(GuiMessage.LANG_GREEK))
        self._lang_en.Check(self.i18n.language == "en")
        self._lang_el.Check(self.i18n.language == "el")

        self.Layout()
        self.Refresh()

    def _open_in_default_editor(self, filepath):
        """Open the circuit file in the OS default editor and log all outcomes."""
        if not os.path.exists(filepath):
            self.log_message(
                self.i18n.get(GuiMessage.EDIT_FILE_MISSING, filepath=filepath),
                "error",
            )
            return

        try:
            if platform.system() == "Darwin":  # macOS
                result = subprocess.call(["open", filepath])
            elif platform.system() == "Windows":
                os.startfile(filepath)
                result = 0
            else:  # Linux / BSD
                result = subprocess.call(["xdg-open", filepath])

            if result == 0:
                self.log_message(
                    self.i18n.get(GuiMessage.EDIT_OPENED, filepath=filepath),
                    "ok",
                )
            else:
                self.log_message(
                    self.i18n.get(
                        GuiMessage.EDIT_EXIT_STATUS,
                        status=result,
                        filepath=filepath,
                    ),
                    "error",
                )
        except FileNotFoundError:
            self.log_message(
                self.i18n.get(GuiMessage.EDIT_NO_COMMAND, filepath=filepath),
                "error",
            )
        except PermissionError:
            self.log_message(
                self.i18n.get(GuiMessage.EDIT_PERMISSION_DENIED, filepath=filepath),
                "error",
            )
        except OSError as e:
            self.log_message(
                self.i18n.get(
                    GuiMessage.EDIT_OS_ERROR,
                    error=str(e),
                    filepath=filepath,
                ),
                "error",
            )
        except Exception as e:  # noqa: BLE001 - last-resort user-facing report
            self.log_message(
                self.i18n.get(
                    GuiMessage.EDIT_UNKNOWN_ERROR, error=str(e), filepath=filepath
                ),
                "error",
            )

    def _parse_gui_signal(self, signal_name: str) -> tuple[int | None, int | None]:
        """Convert a choice like ``'G1.Q'`` or ``'G1'`` into integer name IDs."""
        signal_name = signal_name.strip()
        if not signal_name:
            return None, None

        if "." in signal_name:
            dev_part, port_part = signal_name.split(".", 1)
            return self.names.query(dev_part), self.names.query(port_part)
        return self.names.query(signal_name), None

    def _refresh_switch_ui(self):
        """Rebuild the switch panel from the current backend state."""
        active_switches = []
        for device_id in self.devices.find_devices(self.devices.SWITCH):
            name = self.names.get_name_string(device_id)
            device = self.devices.get_device(device_id)
            if name and device:
                is_on = device.switch_state == self.devices.HIGH
                active_switches.append((name, is_on))
        self.switch_list_panel.populate_switches(active_switches)

    def _refresh_monitor_ui(self):
        """Rebuild the monitor panel from the current backend state."""
        monitored_signals, non_monitored_signals = self.monitors.get_signal_names()
        monitor_rows = [(signal_name, True) for signal_name in monitored_signals] + [
            (signal_name, False) for signal_name in non_monitored_signals
        ]
        monitor_rows.sort(key=lambda row: row[0])
        self.monitor_list_panel.populate_monitors(monitor_rows)

    def on_menu(self, event):
        """Handle a file-menu selection."""
        item_id = event.GetId()

        if item_id == wx.ID_EXIT:
            self._closing = True
            if self._sim_timer.IsRunning():
                self._sim_timer.Stop()
            self.Close(True)

        elif item_id == wx.ID_ABOUT:
            self.log_message(self.i18n.get(GuiMessage.ABOUT_TEXT), "info")

        elif item_id == wx.ID_EDIT:
            if self.current_file_path:
                self._open_in_default_editor(self.current_file_path)
                self.canvas.Refresh()
            else:
                self.log_message(self.i18n.get(GuiMessage.EDIT_NO_FILE), "error")

        elif item_id == wx.ID_REFRESH:
            self._reload_if_changed()

    def _reload_if_changed(self):
        """Reload the circuit file, but only if it exists and has changed."""
        if not self.current_file_path:
            self.log_message(self.i18n.get(GuiMessage.RELOAD_NO_FILE_OPEN), "warn")
            return

        if not os.path.exists(self.current_file_path):
            self.log_message(self.i18n.get(GuiMessage.RELOAD_MISSING), "error")
            return

        current_mtime = os.path.getmtime(self.current_file_path)
        if current_mtime == self.last_modified_time:
            self.log_message(self.i18n.get(GuiMessage.RELOAD_UP_TO_DATE), "info")
            return

        self.reload_simulation()

    def on_reset_view(self, _event):
        """Reset the active canvas zoom/pan (or 3D camera) to defaults."""
        if self._view_is_circuit:
            self.circuit_canvas.reset_view()
        elif self._view_is_3d:
            self.canvas_3d.reset_view()
        else:
            self.canvas.reset_view()
        self.log_message(self.i18n.get(GuiMessage.MSG_TRACE_VIEW_RESET), "info")

    def on_toggle_circuit_view(self, _event):
        """Swap the canvas panel between the waveform views and the schematic."""
        self._view_is_circuit = not self._view_is_circuit

        if self._view_is_circuit:
            self.canvas.Hide()
            self.canvas.hide_floating_overlays()
            self.canvas_3d.Hide()
            self.circuit_canvas.rebuild_layout()
            self.circuit_canvas.Show()
            self.circuit_view_button.SetLabel(self.i18n.get(GuiMessage.BTN_VIEW_WAVES))
            self.log_message(
                self.i18n.get(GuiMessage.MSG_VIEW_SWITCHED_CIRCUIT), "info"
            )
        else:
            self.circuit_canvas.Hide()
            if self._view_is_3d:
                self.canvas_3d.Show()
                self.canvas_3d.set_simulation_running(self._simulation_busy())
                self.canvas_3d.set_signal_order(self.canvas.signal_order)  # pyright: ignore[reportArgumentType]
                self.canvas_3d.SetFocus()
            else:
                self.canvas.Show()
            self.circuit_view_button.SetLabel(
                self.i18n.get(GuiMessage.BTN_VIEW_CIRCUIT)
            )
            self.log_message(self.i18n.get(GuiMessage.MSG_VIEW_SWITCHED_WAVES), "info")

        self._canvas_panel.Layout()
        self._active_canvas().Refresh(False)

    def on_toggle_view(self, _event):
        """Swap the canvas panel between the flat (2D) and perspective (3D) views."""
        # The 2D/3D toggle always returns to the waveforms, so leave the
        # schematic first if it is the one currently on screen.
        if self._view_is_circuit:
            self.on_toggle_circuit_view(None)

        self._view_is_3d = not self._view_is_3d

        if self._view_is_3d:
            self.canvas.Hide()
            # handle cursor popup
            self.canvas.hide_floating_overlays()
            self.canvas_3d.Show()
            # Hand the 3D canvas the same lane list (and therefore the same
            # per-signal colours) the 2D canvas is showing.  Done after Show()
            # so the glow animator sees the canvas as visible and starts.
            self.canvas_3d.set_simulation_running(self._simulation_busy())
            self.canvas_3d.set_signal_order(self.canvas.signal_order)  # pyright: ignore[reportArgumentType]
            # Give the 3D canvas keyboard focus immediately so Esc dismisses the
            # pause card without the user first having to click into the canvas
            # or the log panel (a GTK focus quirk seen on Linux).
            self.canvas_3d.SetFocus()
            self.view_toggle_button.SetLabel(self.i18n.get(GuiMessage.BTN_VIEW_2D))
            self.log_message(self.i18n.get(GuiMessage.MSG_VIEW_SWITCHED_3D), "info")
        else:
            self.canvas_3d.Hide()
            self.canvas.Show()
            self.view_toggle_button.SetLabel(self.i18n.get(GuiMessage.BTN_VIEW_3D))
            self.log_message(self.i18n.get(GuiMessage.MSG_VIEW_SWITCHED_2D), "info")

        self._canvas_panel.Layout()
        self._active_canvas().Refresh(False)

    def _active_canvas(self):
        """Return the canvas currently visible in the canvas panel."""
        if self._view_is_circuit:
            return self.circuit_canvas
        return self.canvas_3d if self._view_is_3d else self.canvas

    def on_cycle_char(self, event):
        """Allow only numeric editing keys in the cycle-count field."""
        key = event.GetKeyCode()
        navigation_keys = {
            wx.WXK_BACK,
            wx.WXK_DELETE,
            wx.WXK_TAB,
            wx.WXK_RETURN,
            getattr(wx, "WXK_NUMPAD_ENTER", wx.WXK_RETURN),
            wx.WXK_LEFT,
            wx.WXK_RIGHT,
            wx.WXK_HOME,
            wx.WXK_END,
        }

        if event.ControlDown() or event.CmdDown() or key in navigation_keys:
            event.Skip()
            return

        if ord("0") <= key <= ord("9") or wx.WXK_NUMPAD0 <= key <= wx.WXK_NUMPAD9:
            event.Skip()
            return

        # drop all other chars

    def _get_cycle_count(self, normalise_control: bool = True) -> int:
        """Return a validated cycle count from the editable text field.

        ``wx.SpinCtrl`` can clamp partial edits such as an empty field or a
        temporarily invalid number to its maximum value.  A plain ``TextCtrl``
        plus explicit validation avoids that surprise while the user is typing.
        """
        text = self.spin.GetValue().strip()
        try:
            value = int(text)
        except ValueError:
            value = self._last_cycle_value

        value = max(MIN_CYCLES, min(MAX_CYCLES, value))
        self._last_cycle_value = value

        if normalise_control and self.spin.GetValue() != str(value):
            self.spin.ChangeValue(str(value))

        return value

    def on_spin(self, event):
        """Validate the cycle-count field on Enter or when it loses focus."""
        self._get_cycle_count(normalise_control=True)
        self.canvas.Refresh()
        event.Skip()

    def _simulation_busy(self) -> bool:
        """Return whether a chunked simulation/replay is currently running."""
        return self._sim_task is not None

    def _set_simulation_busy(self, busy: bool) -> None:
        """Disable controls that would mutate simulation state while a task runs."""
        enabled = not busy
        for control in (
            self.spin,
            self.run_button,
            self.continue_button,
            self.switch_search,
            self.monitor_search,
            self.switch_list_panel,
            self.monitor_list_panel,
        ):
            control.Enable(enabled)
        # Stop button is only enabled when a simulation is running.
        self.stop_button.Enable(busy)

        # Disabling whichever of these controls held keyboard focus (e.g. the
        # cycle spinner the user just typed into) drops focus to nothing on
        # GTK, and with no focused child the frame's EVT_CHAR_HOOK no longer
        # fires - Esc could then never dismiss the 3D pause card. Re-home
        # orphaned focus on the active canvas so shortcuts keep working.
        focused = wx.Window.FindFocus()
        if focused is None or not focused.IsEnabled():
            self._active_canvas().SetFocus()

    def _start_simulation_task(self, task: dict[str, object]) -> bool:
        """Start a timer-driven simulation task without blocking the event loop."""
        if self._simulation_busy():
            self.log_message(self.i18n.get(GuiMessage.MSG_SIM_BUSY), "warn")
            return False

        self._sim_task = task
        self._set_simulation_busy(True)
        self._active_canvas().Refresh(False)
        self._sim_timer.StartOnce(self._SIM_TIMER_DELAY_MS)
        return True

    def _run_cycle_chunk(self, remaining_cycles: int) -> tuple[int, bool]:
        """Run a small bounded amount of simulation work.

        Returns ``(completed, ok)`` where ``ok`` is false if the network failed to
        settle before the requested chunk was complete.
        """
        completed = 0
        deadline = time.perf_counter() + self._SIM_CHUNK_SECONDS
        next_yield = time.perf_counter() + 0.010

        while completed < remaining_cycles:
            if self._sim_task is None:
                return completed, True
            if not self.network.execute_network():
                return completed, False
            self.monitors.record_signals()
            self._record_all_signals()
            completed += 1

            now = time.perf_counter()
            if now >= next_yield:
                wx.GetApp().Yield(True)
                next_yield = now + 0.010
            if completed >= self._SIM_MAX_CHUNK_CYCLES:
                break
            if (
                completed >= self._SIM_MIN_CHUNK_CYCLES
                and time.perf_counter() >= deadline
            ):
                break

        return completed, True

    def _record_all_signals(self) -> None:
        """Append the current output level of every device port to the history."""
        for device_id in self.devices.find_devices():
            device = self.devices.get_device(device_id)
            if device is None:
                continue
            for output_id in device.outputs:
                key = (device_id, output_id)
                if key not in self._signal_history:
                    self._signal_history[key] = []
                signal = device.outputs[output_id]
                self._signal_history[key].append(signal)

    def _populate_monitor_from_history(
        self, device_id: int, port_id: int | None
    ) -> None:
        """Fill a freshly-added monitor's trace from the stored signal history."""
        key = (device_id, port_id)
        history = self._signal_history.get(key)
        if history is not None and key in self.monitors.monitors_dictionary:
            self.monitors.monitors_dictionary[key] = list(history)

    def _on_simulation_timer(self, _event) -> None:
        """Advance the current simulation task by one chunk."""
        if self._closing:
            return

        task = self._sim_task
        if task is None:
            return

        requested = int(task["requested_cycles"])  # pyright: ignore[reportArgumentType]
        completed_so_far = int(task["completed_cycles"])  # pyright: ignore[reportArgumentType]
        remaining = requested - completed_so_far
        if remaining <= 0:
            self._finish_simulation_task(ok=True)
            return

        completed, ok = self._run_cycle_chunk(remaining)
        task["completed_cycles"] = completed_so_far + completed
        self.cycles_completed = int(task["base_cycles"]) + int(task["completed_cycles"])  # pyright: ignore[reportArgumentType]

        if self.auto_scroll:
            self.canvas.scroll_to_end()

        now = time.perf_counter()
        if now - self._sim_last_refresh >= self._MIN_REFRESH_INTERVAL:
            # Invalidating the 2D cache is cheap and keeps it correct for when
            # the user switches back, but only the *visible* canvas is asked to
            # repaint so the hidden one does no OpenGL work.
            self.canvas.invalidate_trace_cache()
            self._active_canvas().Refresh(False)
            self._sim_last_refresh = now

        if not ok or int(task["completed_cycles"]) >= requested:
            self._finish_simulation_task(ok=ok)
            return
        self._sim_timer.StartOnce(self._SIM_TIMER_DELAY_MS)

    def _finish_simulation_task(self, ok: bool) -> None:
        """Clean up and log the outcome of a chunked simulation task."""
        task = self._sim_task
        if task is None:
            return

        self._sim_task = None
        if self._sim_timer.IsRunning():
            self._sim_timer.Stop()

        mode = str(task["mode"])
        requested = int(task["requested_cycles"])  # pyright: ignore[reportArgumentType]
        completed = int(task["completed_cycles"])  # pyright: ignore[reportArgumentType]
        base_cycles = int(task["base_cycles"])  # pyright: ignore[reportArgumentType]
        self.cycles_completed = base_cycles + completed

        trace_top_anchor = task.get("trace_top_anchor")
        if trace_top_anchor is not None:
            self.canvas.restore_trace_top_anchor(float(trace_top_anchor))  # pyright: ignore[reportArgumentType]

        self._set_simulation_busy(False)
        self.canvas.set_simulation_running(False)
        self.canvas.renderer.start_pulse_fade_in()
        self.canvas_3d.set_simulation_running(False)
        self._active_canvas().Refresh(False)
        if self.monitors.monitors_dictionary:
            self.canvas.animator.sync(True)

        finished_all = ok and completed >= requested
        if mode == "run":
            if finished_all:
                self.log_message(
                    self.i18n.get(GuiMessage.MSG_RUN_COMPLETE, cycles=requested),
                    "ok",
                )
            else:
                self.log_message(
                    self.i18n.get(
                        GuiMessage.MSG_RUN_STOPPED,
                        completed=completed,
                        requested=requested,
                    ),
                    "warn",
                )
        elif mode == "continue":
            if finished_all:
                self.log_message(
                    self.i18n.get(
                        GuiMessage.MSG_CONTINUE_COMPLETE,
                        cycles=requested,
                        total=self.cycles_completed,
                    ),
                    "ok",
                )
            else:
                self.log_message(
                    self.i18n.get(
                        GuiMessage.MSG_CONTINUE_STOPPED,
                        completed=completed,
                        requested=requested,
                    ),
                    "warn",
                )

    def _on_destroy(self, event):
        """Stop the chunked simulation timer when the frame is destroyed."""
        if event.GetEventObject() is self and self._sim_timer.IsRunning():
            self._sim_timer.Stop()
        event.Skip()

    def on_run_button(self, _event):
        """GUI mirror of the console ``run`` command in userint.py."""
        if self._simulation_busy():
            self.log_message(self.i18n.get(GuiMessage.MSG_SIM_BUSY), "warn")
            return

        cycles = self._get_cycle_count()

        self.cycles_completed = 0
        self._signal_history.clear()
        self.monitors.reset_monitors()
        self.devices.cold_startup()
        self.canvas.reset_view()
        # always respawn the 3D camera too: without this the eye only moved
        # when the empty post-reset scene's fallback bounds happened to clamp
        # it, so whether RUN "teleported" the user depended on how far from
        # spawn they had flown
        self.canvas_3d.reset_view()

        self.canvas.cursor_a = None
        self.canvas.cursor_b = None

        self._start_simulation_task(
            {
                "mode": "run",
                "requested_cycles": cycles,
                "completed_cycles": 0,
                "base_cycles": 0,
                "trace_top_anchor": None,
            }
        )
        self.canvas.animator.stop()
        self.canvas.set_simulation_running(True)
        self.canvas_3d.set_simulation_running(True)

    def on_continue_button(self, _event):
        """GUI mirror of the console ``continue`` command in userint.py."""
        if self._simulation_busy():
            self.log_message(self.i18n.get(GuiMessage.MSG_SIM_BUSY), "warn")
            return

        if self.cycles_completed == 0:
            run_label = self.i18n.get(GuiMessage.BTN_RUN)
            self.log_message(
                self.i18n.get(GuiMessage.NO_ACTIVE_SIM, run_label=run_label), "error"
            )
            return

        cycles = self._get_cycle_count()
        self._start_simulation_task(
            {
                "mode": "continue",
                "requested_cycles": cycles,
                "completed_cycles": 0,
                "base_cycles": self.cycles_completed,
                "trace_top_anchor": None,
            }
        )
        self.canvas.animator.stop()
        self.canvas.set_simulation_running(True)
        self.canvas_3d.set_simulation_running(True)

    def on_stop_button(self, _event):
        """Stop the running simulation immediately."""
        if not self._simulation_busy():
            return

        task = self._sim_task
        self._sim_task = None

        if self._sim_timer.IsRunning():
            self._sim_timer.Stop()

        if task is not None:
            completed = int(task["completed_cycles"])  # pyright: ignore[reportArgumentType]
            self.cycles_completed = int(task["base_cycles"]) + completed  # pyright: ignore[reportArgumentType]

        self._set_simulation_busy(False)
        self.canvas.set_simulation_running(False)
        self.canvas.renderer.start_pulse_fade_in()
        self.canvas.animator.sync(True)  # Remove to stop glow when sim stopped
        self.canvas_3d.set_simulation_running(False)
        self._active_canvas().Refresh(False)
        self.log_message(self.i18n.get(GuiMessage.MSG_SIM_STOPPED), "warn")

    def on_toggle_switch(self, switch_name: str, state: bool):
        """Apply a switch toggle from the SwitchPanel to the backend."""
        if self._simulation_busy():
            self._refresh_switch_ui()
            self.log_message(
                self.i18n.get(GuiMessage.MSG_SWITCH_CHANGE_BUSY),
                "warn",
            )
            return

        device_id, _ = self._parse_gui_signal(switch_name)
        if device_id is None:
            return

        level = self.devices.HIGH if state else self.devices.LOW
        self.devices.set_switch(device_id, level)
        # The schematic colours switches by their live state.
        self.circuit_canvas.Refresh(False)
        state_text = self.i18n.get(
            GuiMessage.STATE_ON if state else GuiMessage.STATE_OFF
        )

        run_label = self.i18n.get(GuiMessage.BTN_RUN)
        continue_label = self.i18n.get(GuiMessage.BTN_CONTINUE)
        self.log_message(
            self.i18n.get(
                GuiMessage.MSG_SWITCH_SET_REFRESHED,
                switch_name=switch_name,
                state=state_text,
                run_label=run_label,
                continue_label=continue_label,
            ),
            "info",
        )

    def on_toggle_monitor(self, signal_name: str, state: bool):
        """Add or remove a monitor from the virtual MonitorPanel."""
        if self._simulation_busy():
            self._refresh_monitor_ui()
            self.log_message(
                self.i18n.get(GuiMessage.MSG_MONITOR_CHANGE_BUSY),
                "warn",
            )
            return

        device_id, port_id = self._parse_gui_signal(signal_name)
        if device_id is None:
            self.log_message(self.i18n.get(GuiMessage.INVALID_NAME), "error")
            self._refresh_monitor_ui()
            return

        trace_top_anchor = self.canvas.capture_trace_top_anchor()

        if state:
            error_code, _ = self.monitors.make_monitor(
                device_id, port_id, self.cycles_completed
            )
            if error_code is not None:
                self.log_message(
                    self.i18n.get(
                        GuiMessage.MSG_MONITOR_ADD_FAILED,
                        signal=signal_name,
                        code=error_code,
                    ),
                    "error",
                )
                # resync the visible toggle state if the backend refused it.
                self._refresh_monitor_ui()
                self.canvas.Refresh()
                return

            self._populate_monitor_from_history(device_id, port_id)
            self.canvas.restore_trace_top_anchor(trace_top_anchor)
            self.canvas._add_to_signal_order(device_id, port_id)
            self.log_message(
                self.i18n.get(
                    GuiMessage.MSG_MONITOR_ENABLED_BACKFILLED,
                    signal=signal_name,
                ),
                "ok",
            )
        else:
            if not self.monitors.remove_monitor(device_id, port_id):
                self.log_message(
                    self.i18n.get(
                        GuiMessage.MSG_MONITOR_REMOVE_FAILED,
                        signal=signal_name,
                    ),
                    "error",
                )
                # resync the visible toggle state if the backend refused it.
                self._refresh_monitor_ui()
            else:
                self.log_message(
                    self.i18n.get(
                        GuiMessage.MSG_MONITOR_DISABLED,
                        signal=signal_name,
                    ),
                    "info",
                )
                self.canvas._remove_from_signal_order(device_id, port_id)

            self.canvas.restore_trace_top_anchor(trace_top_anchor)

        # _remove_from_signal_order assigns a fresh list, so re-share it with
        # the 3D canvas to keep its lanes in sync (mirrors reload_simulation).
        self.canvas_3d.set_signal_order(self.canvas.signal_order)  # pyright: ignore[reportArgumentType]

    def _on_key_hook(self, event: wx.KeyEvent):
        """Global keyboard shortcuts for Run / Continue."""
        key = event.GetKeyCode()

        # In 3D mode, ESC toggles the camera pause from anywhere in the window
        # (e.g. while the user has clicked into a sidebar field), Minecraft-style.
        if key == wx.WXK_ESCAPE and self._view_is_3d and not self._view_is_circuit:
            self.canvas_3d.toggle_pause()
            return

        if event.ControlDown() and key == wx.WXK_RETURN:
            self.on_run_button(None)
            return

        # Check if only enter is pressed
        if key == wx.WXK_RETURN and not event.ControlDown() and not event.ShiftDown():
            focused = wx.Window.FindFocus()

            if not isinstance(focused, (wx.TextCtrl, wx.ComboBox, wx.SpinCtrl)):
                self.on_continue_button(None)
                return

        event.Skip()

    def _on_auto_scroll_toggle(self, _event):
        """Set auto-scroll flag."""
        self.auto_scroll = self.auto_scroll_checkbox.IsChecked()

    def _on_close(self, _event):
        """Stop the simulation and allow the window to close immediately."""
        self._closing = True
        if self._sim_timer.IsRunning():
            self._sim_timer.Stop()
        self.Destroy()

    def _on_iconize(self, event):
        """Hide the cursor info popup when the window is minimised."""
        if event.IsIconized():
            self.canvas._cursor_info.hide()
        event.Skip()

    def _on_app_activate(self, event):
        self.canvas.set_app_active(event.GetActive())
        event.Skip()

    def _set_gui_language(self, lang: str) -> None:
        if self.i18n.language == lang:
            return
        if not self.i18n.has_language(lang):
            self.log_message(
                self.i18n.get(GuiMessage.MSG_INVALID_LANGUAGE, lang=lang),
                "warn",
            )
            return
        self.i18n.set_language(lang)
        self._apply_language()
        # Log the change using the translated language name
        if lang == "el":
            lang_name = self.i18n.get(GuiMessage.LANG_GREEK)
        elif lang == "en":
            lang_name = self.i18n.get(GuiMessage.LANG_ENGLISH)

        self.log_message(
            self.i18n.get(GuiMessage.MSG_LANGUAGE_CHANGED, language=lang_name),
            "info",
        )

    def reload_simulation(self):
        """Rebuild the simulation from the (modified) circuit file.

        On success the GUI swaps in the freshly built backend; on a parse
        failure the existing simulation is left untouched.
        """
        if self._simulation_busy():
            self.log_message(self.i18n.get(GuiMessage.MSG_RELOAD_BUSY), "warn")
            return

        active_monitor_names = []
        for dev_id, port_id in self.monitors.monitors_dictionary:
            name = self.devices.get_signal_name(dev_id, port_id)
            if name:
                active_monitor_names.append(name)

        active_switch_states = {}
        for dev_id in self.devices.find_devices(self.devices.SWITCH):
            name = self.names.get_name_string(dev_id)
            device = self.devices.get_device(dev_id)
            if name and device:
                active_switch_states[name] = device.switch_state

        new_names = Names()
        new_errors = Errors()
        new_errors.set_language(self.i18n.language)
        new_devices = Devices(new_names, new_errors)
        new_network = Network(new_names, new_devices, new_errors)
        new_monitors = Monitors(new_names, new_devices, new_network, new_errors)

        scanner = Scanner(self.current_file_path, new_names, new_errors)
        parser = Parser(
            new_names, new_devices, new_network, new_monitors, scanner, new_errors
        )

        parse_result = parser.parse_network()

        if not parse_result[0]:
            # Temporary solution is to not use the colorful error reporting for the GUI.
            error_message = new_errors.report_all_errors(
                parse_result[1], self.current_file_path, False
            )
            self.log_message(
                self.i18n.get(GuiMessage.MSG_RELOAD_ERROR_BOX, error=error_message),
                "error",
            )
            self._toast.show_error(self.i18n.get(GuiMessage.MSG_RELOAD_FAILED_TOAST))
            self.canvas.Refresh()
            return

        # Swap the old backend for the new one.
        self.names = new_names
        self.devices = new_devices
        self.network = new_network
        self.monitors = new_monitors

        self.canvas.devices = new_devices
        self.canvas.monitors = new_monitors
        self.canvas.init = False  # force OpenGL re-init on next paint
        self.canvas_3d.set_backend(new_devices, new_monitors)
        self.circuit_canvas.set_backend(new_devices, new_network)

        self.cycles_completed = 0
        self._signal_history.clear()

        self.canvas._rebuild_signal_order()
        # _rebuild_signal_order assigns a fresh list, so re-share it with 3D.
        self.canvas_3d.set_signal_order(self.canvas.signal_order)  # pyright: ignore[reportArgumentType]
        self.canvas.reset_view()
        # Mirror the 2D reset: send the 3D camera back to its spawn position.
        self.canvas_3d.reset_view()
        self.canvas.cursor_a = None
        self.canvas.cursor_b = None
        self.last_modified_time = os.path.getmtime(self.current_file_path)

        self._refresh_monitor_ui()
        self._refresh_switch_ui()
        self.canvas.Refresh()
        if self._view_is_3d:
            self.canvas_3d.Refresh(False)
        self.log_message(self.i18n.get(GuiMessage.MSG_RELOAD_SUCCESS_BOX), "ok")
