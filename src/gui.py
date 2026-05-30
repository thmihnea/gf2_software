"""Implement the graphical user interface for the Logic Simulator.

Used in the Logic Simulator project to enable the user to run the simulation
or adjust the network properties.

Classes
-------
FlatButton - flat, rounded, accent-coloured push button.
PillToggle - iOS-style sliding on/off switch.
Card - rounded white panel with a bold header, used to group controls.
MyGLCanvas - handles all canvas drawing, panning and zooming.
SwitchPanel - scrollable list of toggleable switches.
MonitorPanel - fast, scrollable list of toggleable monitors.
Gui - configures the main window and all the widgets.
"""

from __future__ import annotations

import os
import platform
import subprocess

import wx
import wx.glcanvas as wxcanvas
from OpenGL import GL, GLUT

from gui_messages import GuiTranslator, GuiMessage
from names import Names
from devices import Devices
from network import Network
from monitors import Monitors
from scanner import Scanner
from parse import Parser
from errors import Errors, ErrorType


# ── Palette ──────────────────────────────────────────────────────────────────
# Dark, violet-grey interface palette.  Native wx controls can otherwise become
# unreadable on some platforms when the OS theme supplies white text/backgrounds.
COL_BG = wx.Colour(17, 18, 29)           # window background
COL_CARD = wx.Colour(29, 31, 48)         # card surface
COL_CARD_HOVER = wx.Colour(39, 42, 63)   # row hover surface
COL_INPUT = wx.Colour(42, 44, 65)        # text/combo input surface
COL_BORDER = wx.Colour(70, 73, 103)      # hairline borders
COL_TEXT = wx.Colour(235, 238, 248)      # primary text
COL_MUTED = wx.Colour(154, 160, 186)     # secondary text
COL_ACCENT = wx.Colour(151, 101, 255)    # violet accent
COL_DANGER = wx.Colour(255, 112, 116)    # destructive accent
COL_TRACK_OFF = wx.Colour(76, 81, 108)   # pill toggle, off state

APP_TITLE = "Logic Simulator"
MIN_CYCLES = 1
MAX_CYCLES = 1000
DEFAULT_CYCLES = 10


def _gui_font(delta: int = 0, bold: bool = False) -> wx.Font:
    """Return a copy of the system GUI font, optionally resized and bolded."""
    font = wx.Font(wx.SystemSettings.GetFont(wx.SYS_DEFAULT_GUI_FONT))
    if delta:
        font.SetPointSize(max(6, font.GetPointSize() + delta))
    if bold:
        font.SetWeight(wx.FONTWEIGHT_BOLD)
    return font


def _shift(colour: wx.Colour, amount: int) -> wx.Colour:
    """Brighten (amount > 0) or darken (amount < 0) a colour."""
    clamp = lambda v: max(0, min(255, int(v + amount)))
    return wx.Colour(clamp(colour.Red()), clamp(colour.Green()), clamp(colour.Blue()))


def _mix(a: wx.Colour, b: wx.Colour, t: float) -> wx.Colour:
    """Linearly interpolate between two colours (t in [0, 1])."""
    lerp = lambda x, y: int(round(x * (1 - t) + y * t))
    return wx.Colour(
        lerp(a.Red(), b.Red()), lerp(a.Green(), b.Green()), lerp(a.Blue(), b.Blue())
    )


def _style_native_input(control: wx.Window) -> None:
    """Give native wx controls explicit dark-theme colours."""
    control.SetForegroundColour(COL_TEXT)
    control.SetBackgroundColour(COL_INPUT)
    control.SetFont(_gui_font())


class FlatButton(wx.Control):
    """A flat, rounded, owner-drawn button that emits ``wx.EVT_BUTTON``.

    Behaves like ``wx.Button`` for binding purposes (``Bind(wx.EVT_BUTTON, ...)``,
    ``SetLabel``/``GetLabel``, ``Enable``) but renders a modern accent style with
    hover and pressed states.

    Parameters
    ----------
    kind: one of ``"primary"``, ``"secondary"`` or ``"danger"``.
    """

    _RADIUS = 8

    def __init__(self, parent, label="", kind="primary", min_width=0):
        super().__init__(parent, style=wx.BORDER_NONE)
        self._label = label
        self._kind = kind
        self._min_width = min_width
        self._hover = False
        self._pressed = False

        self.SetFont(_gui_font(bold=(kind == "primary")))
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.SetCursor(wx.Cursor(wx.CURSOR_HAND))

        self.Bind(wx.EVT_PAINT, self._on_paint)
        self.Bind(wx.EVT_ERASE_BACKGROUND, lambda _e: None)
        self.Bind(wx.EVT_LEFT_DOWN, self._on_down)
        self.Bind(wx.EVT_LEFT_UP, self._on_up)
        self.Bind(wx.EVT_ENTER_WINDOW, self._on_enter)
        self.Bind(wx.EVT_LEAVE_WINDOW, self._on_leave)
        self.Bind(wx.EVT_MOTION, self._on_motion)
        self.Bind(wx.EVT_MOUSE_CAPTURE_LOST, self._on_capture_lost)

    # -- sizing -------------------------------------------------------------
    def DoGetBestSize(self):
        dc = wx.ClientDC(self)
        dc.SetFont(self.GetFont())
        tw, th = dc.GetTextExtent(self._label or "Ag")
        width = max(tw + 28, self._min_width)
        return wx.Size(width, th + 18)

    # -- label / enabled state ----------------------------------------------
    def SetLabel(self, label):
        self._label = label
        self.InvalidateBestSize()
        self.Refresh()

    def GetLabel(self):
        return self._label

    def Enable(self, enable=True):
        result = super().Enable(enable)
        self.Refresh()
        return result

    # -- palette ------------------------------------------------------------
    def _colours(self):
        """Return (fill, text, border-or-None) for the current state."""
        if not self.IsEnabled():
            return _mix(COL_BG, COL_CARD, 0.5), COL_MUTED, COL_BORDER

        if self._kind == "primary":
            fill = COL_ACCENT
            if self._pressed:
                fill = _shift(COL_ACCENT, -36)
            elif self._hover:
                fill = _shift(COL_ACCENT, -18)
            return fill, wx.Colour(255, 255, 255), None

        if self._kind == "danger":
            accent = COL_DANGER
        else:  # secondary
            accent = COL_ACCENT

        fill = COL_CARD
        if self._pressed:
            fill = _mix(COL_CARD, accent, 0.16)
        elif self._hover:
            fill = _mix(COL_CARD, accent, 0.08)
        return fill, accent, _mix(accent, COL_CARD, 0.55)

    # -- drawing ------------------------------------------------------------
    def _on_paint(self, _event):
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(self.GetParent().GetBackgroundColour()))
        dc.Clear()

        gc = wx.GraphicsContext.Create(dc)
        if gc is None:
            return
        w, h = self.GetClientSize()
        fill, text_colour, border = self._colours()

        gc.SetBrush(wx.Brush(fill))
        gc.SetPen(wx.Pen(border, 1) if border else wx.Pen(fill, 1))
        gc.DrawRoundedRectangle(0.5, 0.5, w - 1, h - 1, self._RADIUS)

        gc.SetFont(self.GetFont(), text_colour)
        tw, th = gc.GetTextExtent(self._label)
        gc.DrawText(self._label, (w - tw) / 2, (h - th) / 2)

    # -- interaction --------------------------------------------------------
    def _inside(self, event) -> bool:
        return wx.Rect(self.GetSize()).Contains(event.GetPosition())

    def _on_down(self, _event):
        if not self.IsEnabled():
            return
        self._pressed = True
        if not self.HasCapture():
            self.CaptureMouse()
        self.Refresh()

    def _on_up(self, event):
        if self.HasCapture():
            self.ReleaseMouse()
        fire = self._pressed and self.IsEnabled() and self._inside(event)
        self._pressed = False
        self.Refresh()
        if fire:
            evt = wx.CommandEvent(wx.wxEVT_BUTTON, self.GetId())
            evt.SetEventObject(self)
            wx.PostEvent(self.GetEventHandler(), evt)

    def _on_enter(self, _event):
        self._hover = True
        self.Refresh()

    def _on_leave(self, _event):
        self._hover = False
        self.Refresh()

    def _on_motion(self, _event):
        if self._pressed:
            self.Refresh()

    def _on_capture_lost(self, _event):
        self._pressed = False
        self.Refresh()


class PillToggle(wx.Control):
    """An iOS-style sliding switch that emits ``wx.EVT_TOGGLEBUTTON``.

    Supports ``GetValue``/``SetValue`` so it can stand in for
    ``wx.ToggleButton``.
    """

    _W, _H, _MARGIN = 48, 28, 4

    def __init__(self, parent, value=False):
        super().__init__(parent, style=wx.BORDER_NONE)
        self._value = bool(value)
        self._hover = False

        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.SetCursor(wx.Cursor(wx.CURSOR_HAND))

        self.Bind(wx.EVT_PAINT, self._on_paint)
        self.Bind(wx.EVT_ERASE_BACKGROUND, lambda _e: None)
        self.Bind(wx.EVT_LEFT_UP, self._on_up)
        self.Bind(wx.EVT_ENTER_WINDOW, self._on_enter)
        self.Bind(wx.EVT_LEAVE_WINDOW, self._on_leave)

    def DoGetBestSize(self):
        return wx.Size(self._W, self._H)

    def GetValue(self):
        return self._value

    def SetValue(self, value):
        self._value = bool(value)
        self.Refresh()

    def _on_paint(self, _event):
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(self.GetParent().GetBackgroundColour()))
        dc.Clear()

        gc = wx.GraphicsContext.Create(dc)
        if gc is None:
            return
        w, h = self.GetClientSize()

        track = COL_ACCENT if self._value else COL_TRACK_OFF
        if self._hover:
            track = _shift(track, -12)
        gc.SetPen(wx.TRANSPARENT_PEN)
        gc.SetBrush(wx.Brush(track))
        gc.DrawRoundedRectangle(0.5, 0.5, w - 1, h - 1, (h - 1) / 2)

        diameter = h - 2 * self._MARGIN
        knob_x = (w - self._MARGIN - diameter) if self._value else self._MARGIN
        gc.SetPen(wx.Pen(wx.Colour(0, 0, 0, 30), 1))
        gc.SetBrush(wx.Brush(wx.Colour(255, 255, 255)))
        gc.DrawEllipse(knob_x, self._MARGIN, diameter, diameter)

    def _on_up(self, _event):
        self._value = not self._value
        self.Refresh()
        evt = wx.CommandEvent(wx.wxEVT_TOGGLEBUTTON, self.GetId())
        evt.SetInt(int(self._value))
        evt.SetEventObject(self)
        wx.PostEvent(self.GetEventHandler(), evt)

    def _on_enter(self, _event):
        self._hover = True
        self.Refresh()

    def _on_leave(self, _event):
        self._hover = False
        self.Refresh()


class Card(wx.Panel):
    """A rounded white panel with a bold header used to group related controls.

    Add child widgets to :attr:`content` (a vertical ``BoxSizer``); update the
    title via :attr:`header`.
    """

    _PAD = 14
    _RADIUS = 12

    def __init__(self, parent, title):
        super().__init__(parent)
        self._frame_bg = parent.GetBackgroundColour()
        self.SetBackgroundColour(COL_CARD)  # so child labels blend
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.Bind(wx.EVT_PAINT, self._on_paint)
        self.Bind(wx.EVT_ERASE_BACKGROUND, lambda _e: None)

        self.header = wx.StaticText(self, label=title)
        self.header.SetForegroundColour(COL_TEXT)
        self.header.SetBackgroundColour(COL_CARD)
        self.header.SetFont(_gui_font(delta=1, bold=True))

        self.content = wx.BoxSizer(wx.VERTICAL)

        inner = wx.BoxSizer(wx.VERTICAL)
        inner.Add(self.header, 0, wx.EXPAND | wx.BOTTOM, 10)
        inner.Add(self.content, 1, wx.EXPAND)

        outer = wx.BoxSizer(wx.VERTICAL)
        outer.Add(inner, 1, wx.EXPAND | wx.ALL, self._PAD)
        self.SetSizer(outer)

    def _on_paint(self, _event):
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(self._frame_bg))
        dc.Clear()  # paint rounded-corner gaps in the window colour

        gc = wx.GraphicsContext.Create(dc)
        if gc is None:
            return
        w, h = self.GetClientSize()
        gc.SetBrush(wx.Brush(COL_CARD))
        gc.SetPen(wx.Pen(COL_BORDER, 1))
        gc.DrawRoundedRectangle(0.5, 0.5, w - 1, h - 1, self._RADIUS)


class MyGLCanvas(wxcanvas.GLCanvas):
    """Handle all drawing, panning and zooming for the signal traces.

    The canvas uses a browser-style view model: a single pan offset (in screen
    pixels) and a uniform zoom factor are applied to the OpenGL modelview matrix
    once per frame. Trace geometry is laid out in fixed world units, so the
    traces never move relative to one another - only the camera moves.

    Parameters
    ----------
    parent: parent window.
    devices: instance of the devices.Devices() class.
    monitors: instance of the monitors.Monitors() class.
    i18n: translator used for any on-canvas text.

    Public methods
    --------------
    init_gl(self): Configure the OpenGL context.
    render(self): Draw every visible trace lane.
    on_paint(self, event): Handle the paint event.
    on_size(self, event): Handle the canvas resize event.
    on_mouse(self, event): Drag to pan, wheel to pan, Ctrl+wheel to zoom.
    on_gesture_zoom(self, event): Two-finger trackpad pinch-zoom.
    reset_view(self): Restore the default pan and zoom.
    render_text(self, text, x, y): Draw small (12px) bitmap text.
    render_text_large(self, text, x, y): Draw large (18px) bitmap text.
    """

    # ── Layout constants (world units, zoom-independent) ────────────────────
    _CYCLE_WIDTH: float = 28.0
    _TRACE_HEIGHT: float = 30.0
    _LANE_HEIGHT: float = 70.0
    _LANE_PADDING: float = 20.0
    _LABEL_AREA_WIDTH: float = 126.0
    _FIRST_LANE_Y: float = 30.0

    # ── View constants ──────────────────────────────────────────────────────
    _MIN_ZOOM: float = 0.25
    _MAX_ZOOM: float = 8.0
    _EDGE_MARGIN: float = 24.0
    _WHEEL_PAN_STEP: float = 40.0

    # ── Palette: one colour per signal, cycling when signals exceed colours ──
    _TRACE_COLOURS: list[tuple[float, float, float]] = [
        (0.60, 0.40, 1.00),  # violet
        (0.25, 0.78, 0.95),  # cyan
        (0.36, 0.90, 0.68),  # mint
        (1.00, 0.58, 0.36),  # coral
        (0.96, 0.78, 0.32),  # amber
        (0.74, 0.55, 1.00),  # lavender
    ]
    _CANVAS_BG: tuple[float, float, float] = (0.045, 0.047, 0.072)
    _LANE_BG: tuple[float, float, float] = (0.090, 0.095, 0.140)
    _GRID: tuple[float, float, float] = (0.230, 0.245, 0.330)

    def __init__(self, parent, devices, monitors, i18n: GuiTranslator):
        """Initialise canvas properties and the view transform."""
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
        self.i18n = i18n
        self.devices = devices
        self.monitors = monitors

        GLUT.glutInit()
        self.init = False
        self.context = wxcanvas.GLContext(self)

        # Browser-style view transform:
        #   pan_x / pan_y - screen-pixel offset of the world origin
        #   zoom          - uniform scale factor
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.zoom = 1.0

        self._last_mouse_x = 0
        self._last_mouse_y = 0
        self._is_panning = False
        self._gesture_last_scale = 1.0

        self.Bind(wx.EVT_PAINT, self.on_paint)
        self.Bind(wx.EVT_SIZE, self.on_size)
        self.Bind(wx.EVT_MOUSE_EVENTS, self.on_mouse)

        try:
            self.EnableTouchEvents(wx.TOUCH_ZOOM_GESTURE)
            self.Bind(wx.EVT_GESTURE_ZOOM, self.on_gesture_zoom)
        except (AttributeError, NotImplementedError):
            pass

    # ── OpenGL setup ─────────────────────────────────────────────────────────
    def init_gl(self):
        """Configure and initialise the OpenGL context."""
        size = self.GetClientSize()
        self.SetCurrent(self.context)
        GL.glDrawBuffer(GL.GL_BACK)
        GL.glClearColor(*self._CANVAS_BG, 1.0)
        GL.glViewport(0, 0, size.width, size.height)
        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glLoadIdentity()
        GL.glOrtho(0, size.width, 0, size.height, -1, 1)
        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glEnable(GL.GL_BLEND)
        GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)
        GL.glEnable(GL.GL_LINE_SMOOTH)
        GL.glHint(GL.GL_LINE_SMOOTH_HINT, GL.GL_NICEST)
        self.init = True

    # ── Low-level drawing helpers ────────────────────────────────────────────
    def _gl_colour(self, r: float, g: float, b: float, a: float = 1.0) -> None:
        GL.glColor4f(r, g, b, a)

    def _fill_rect(self, x, y, w, h, colour, alpha=1.0):
        """Draw a filled axis-aligned rectangle."""
        self._gl_colour(*colour, alpha)
        GL.glBegin(GL.GL_QUADS)
        GL.glVertex2f(x, y)
        GL.glVertex2f(x + w, y)
        GL.glVertex2f(x + w, y + h)
        GL.glVertex2f(x, y + h)
        GL.glEnd()

    def _stroke_rect(self, x, y, w, h, colour, alpha=1.0, line_width=1.0):
        """Draw the outline of an axis-aligned rectangle."""
        self._gl_colour(*colour, alpha)
        GL.glLineWidth(line_width)
        GL.glBegin(GL.GL_LINE_LOOP)
        GL.glVertex2f(x, y)
        GL.glVertex2f(x + w, y)
        GL.glVertex2f(x + w, y + h)
        GL.glVertex2f(x, y + h)
        GL.glEnd()

    # ── Trace geometry ────────────────────────────────────────────────────────
    def _build_trace_paths(self, values, start_x, lane_y, cycle_w, pad, trace_h):
        """Convert signal values into OpenGL polyline paths.

        Each path is a contiguous run of defined samples; blank or unknown
        samples break the line into separate paths.
        """
        low_y = lane_y + pad
        high_y = low_y + trace_h

        paths: list[list[tuple[float, float]]] = []
        current_path: list[tuple[float, float]] = []
        prev_y: float | None = None

        blank = self.monitors.devices.BLANK
        high = self.monitors.devices.HIGH
        low = self.monitors.devices.LOW
        rising = self.monitors.devices.RISING
        falling = self.monitors.devices.FALLING

        for i, signal in enumerate(values):
            x = start_x + i * cycle_w
            x_next = x + cycle_w

            if signal in (blank, None):
                if current_path:
                    paths.append(current_path)
                    current_path = []
                prev_y = None
                continue

            if signal == high:
                y_start, y_end = high_y, high_y
            elif signal == low:
                y_start, y_end = low_y, low_y
            elif signal == rising:
                y_start, y_end = low_y, high_y
            elif signal == falling:
                y_start, y_end = high_y, low_y
            else:
                if current_path:
                    paths.append(current_path)
                    current_path = []
                prev_y = None
                continue

            if prev_y is not None and prev_y != y_start:
                current_path.append((x, prev_y))
                current_path.append((x, y_start))
            elif not current_path:
                current_path.append((x, y_start))

            if y_start != y_end:
                current_path.append((x, y_start))
                current_path.append((x, y_end))

            current_path.append((x_next, y_end))
            prev_y = y_end

        if current_path:
            paths.append(current_path)

        return paths

    def _lane_y_for_index(self, display_index: int, total_lanes: int) -> float:
        """Return the lane y-position for a top-to-bottom monitor ordering."""
        return self._FIRST_LANE_Y + (total_lanes - 1 - display_index) * self._LANE_HEIGHT

    def _visible_world_x_range(self) -> tuple[float, float]:
        """Return the visible world-space x range under the current pan/zoom."""
        size = self.GetClientSize()
        left = (0.0 - self.pan_x) / self.zoom
        right = (float(size.width) - self.pan_x) / self.zoom
        return left, right

    def _draw_cycle_numbers(self, n_cycles: int, start_x: float, lane_y: float) -> None:
        """Draw cycle numbers above the visible grid cells for timing context."""
        if n_cycles <= 0:
            return

        visible_left, visible_right = self._visible_world_x_range()
        first = max(0, int((visible_left - start_x) // self._CYCLE_WIDTH) - 1)
        last = min(
            n_cycles,
            int((visible_right - start_x) // self._CYCLE_WIDTH) + 2,
        )

        # At very low zoom levels, drawing every label produces an unreadable
        # black mass and burns frame time.  Still number the timeline, but skip
        # labels just enough to keep them legible on screen.
        screen_cycle_w = self._CYCLE_WIDTH * self.zoom
        stride = max(1, int(18 / max(1.0, screen_cycle_w)))

        self._gl_colour(0.62, 0.66, 0.82, 0.85)
        for cycle in range(first, last):
            if cycle % stride != 0:
                continue
            label = str(cycle + 1)
            label_x = start_x + cycle * self._CYCLE_WIDTH + 6.0
            self.render_text(label, label_x, lane_y + self._LANE_HEIGHT - 17.0)

    def _draw_lane(
        self, idx: int, total_lanes: int, device_id: int, port_id: int | None
    ) -> None:
        """Draw a single monitor lane: background, grid, waveform and labels."""
        start_x = self._LABEL_AREA_WIDTH + 4.0
        lane_h = self._LANE_HEIGHT
        cycle_w = self._CYCLE_WIDTH
        pad = self._LANE_PADDING
        trace_h = self._TRACE_HEIGHT

        lane_y = self._lane_y_for_index(idx, total_lanes)
        low_y = lane_y + pad
        high_y = low_y + trace_h
        colour = self._TRACE_COLOURS[idx % len(self._TRACE_COLOURS)]

        values = self.monitors.get_signal_values(device_id, port_id)
        n = len(values)
        lane_w = (n * cycle_w) if n else cycle_w * 2
        box_h = lane_h - 4.0

        # Lane background and border.
        self._fill_rect(start_x, lane_y, lane_w, box_h, self._LANE_BG)
        self._stroke_rect(start_x, lane_y, lane_w, box_h, colour, alpha=0.25)

        # Per-cycle grid lines.
        self._gl_colour(*self._GRID)
        GL.glLineWidth(1.0)
        GL.glBegin(GL.GL_LINES)
        for j in range(n + 1):
            gx = start_x + j * cycle_w
            GL.glVertex2f(gx, lane_y + 2)
            GL.glVertex2f(gx, lane_y + lane_h - 6)
        GL.glEnd()

        # Cycle count labels.
        self._draw_cycle_numbers(n, start_x, lane_y)

        # HIGH / LOW baseline guides.
        self._gl_colour(*colour, 0.18)
        GL.glLineWidth(1.0)
        GL.glBegin(GL.GL_LINES)
        GL.glVertex2f(start_x, high_y)
        GL.glVertex2f(start_x + lane_w, high_y)
        GL.glVertex2f(start_x, low_y)
        GL.glVertex2f(start_x + lane_w, low_y)
        GL.glEnd()

        # Waveform.
        paths = self._build_trace_paths(
            values, start_x, lane_y, cycle_w, pad, trace_h
        )
        self._gl_colour(*colour)
        GL.glLineWidth(2.5)
        for path in paths:
            GL.glBegin(GL.GL_LINE_STRIP)
            for x, y in path:
                GL.glVertex2f(x, y)
            GL.glEnd()

        # Signal name (large) and device kind (small), in world space.
        signal_name = self.devices.get_signal_name(device_id, port_id) or ""
        self._gl_colour(*colour)
        self.render_text_large(signal_name, 10, lane_y + 30)

        device = self.devices.get_device(device_id)
        if device is not None and device.device_kind is not None:
            kind_str = (
                self.devices.names.get_name_string(device.device_kind) or ""
            )
            self._gl_colour(*colour, 0.6)
            self.render_text(kind_str, 10, lane_y + 14)

        # Coloured left-edge bar.
        self._gl_colour(*colour)
        GL.glLineWidth(4.0)
        GL.glBegin(GL.GL_LINES)
        GL.glVertex2f(2, lane_y + 2)
        GL.glVertex2f(2, lane_y + lane_h - 6)
        GL.glEnd()

        # Tinted label-area background.
        self._fill_rect(
            6, lane_y + 2, self._LABEL_AREA_WIDTH - 6, lane_h - 8, colour, alpha=0.08
        )

    def _apply_view_transform(self) -> None:
        """Apply pan and zoom to the modelview matrix for the current frame."""
        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glLoadIdentity()
        GL.glTranslatef(self.pan_x, self.pan_y, 0.0)
        GL.glScalef(self.zoom, self.zoom, 1.0)

    def render(self):
        """Draw every visible trace lane under the current view transform."""
        self.SetCurrent(self.context)
        if not self.init:
            self.init_gl()

        GL.glClear(GL.GL_COLOR_BUFFER_BIT)
        self._apply_view_transform()

        monitors = self.monitors.monitors_dictionary
        if monitors:
            monitor_keys = list(monitors.keys())
            total_lanes = len(monitor_keys)
            for idx, (device_id, port_id) in enumerate(monitor_keys):
                self._draw_lane(idx, total_lanes, device_id, port_id)

        GL.glLineWidth(1.0)
        GL.glFlush()
        self.SwapBuffers()

    # ── Event handlers ────────────────────────────────────────────────────────
    def on_paint(self, event):
        """Handle the paint event."""
        self.SetCurrent(self.context)
        if not self.init:
            self.init_gl()
        self.render()

    def on_size(self, event):
        """Handle the canvas resize event."""
        self.SetCurrent(self.context)
        self.init_gl()
        self._clamp_pan()
        self.Refresh()
        event.Skip()

    def on_mouse(self, event):
        """Drag to pan; wheel/two-finger scroll to pan; Ctrl+wheel to zoom."""
        size = self.GetClientSize()
        mx = event.GetX()
        my = size.height - event.GetY()  # flip to OpenGL (bottom-left origin)

        if event.ButtonDown():
            self._last_mouse_x = mx
            self._last_mouse_y = my
            self._is_panning = True
            if not self.HasCapture():
                self.CaptureMouse()

        if event.ButtonUp() or event.Leaving():
            self._is_panning = False
            if self.HasCapture():
                self.ReleaseMouse()

        if event.Dragging() and self._is_panning:
            self.pan_x += mx - self._last_mouse_x
            self.pan_y += my - self._last_mouse_y
            self._last_mouse_x = mx
            self._last_mouse_y = my
            self._clamp_pan()
            self.Refresh()
            return

        rotation = event.GetWheelRotation()
        delta = event.GetWheelDelta()
        if rotation != 0 and delta != 0:
            notches = rotation / delta
            if event.ControlDown():
                # Ctrl + wheel = zoom (browser convention).
                self._zoom_at(mx, my, 1.1 ** notches)
            else:
                # Plain wheel / two-finger scroll = pan.
                step = notches * self._WHEEL_PAN_STEP
                horizontal = (
                    event.GetWheelAxis() == wx.MOUSE_WHEEL_HORIZONTAL
                    or event.ShiftDown()
                )
                if horizontal:
                    # Horizontal wheel rotation is signed opposite to
                    # vertical on most platforms, hence the negation.
                    self.pan_x -= step
                else:
                    # Positive wheel rotation means “scroll up” in wx.  Because
                    # OpenGL uses a bottom-left world origin, the pan delta must
                    # be inverted to make the visible traces move like a normal
                    # webpage: wheel up reveals earlier/top lanes, wheel down
                    # reveals later/bottom lanes.
                    self.pan_y -= step
                self._clamp_pan()
            self.Refresh()
            return

        self.Refresh()

    def on_gesture_zoom(self, event):
        """Two-finger pinch-zoom, anchored under the gesture centre."""
        if event.IsGestureStart():
            self._gesture_last_scale = 1.0

        cumulative = event.GetZoomFactor()
        factor = cumulative / self._gesture_last_scale
        self._gesture_last_scale = cumulative

        size = self.GetClientSize()
        centre = event.GetPosition()
        self._zoom_at(centre.x, size.height - centre.y, factor)
        self.Refresh()

    # ── View maths ──────────────────────────────────────────────────────────
    def _content_extent(self) -> tuple[float, float]:
        """Return the world-space (width, height) of all rendered traces."""
        monitors = self.monitors.monitors_dictionary
        if not monitors:
            return 400.0, 200.0

        start_x = self._LABEL_AREA_WIDTH + 4.0
        max_cycles = max(
            (len(self.monitors.get_signal_values(d, p)) for d, p in monitors),
            default=0,
        )
        content_w = start_x + max(1, max_cycles) * self._CYCLE_WIDTH + 10.0
        content_h = self._FIRST_LANE_Y + len(monitors) * self._LANE_HEIGHT
        return content_w, content_h

    def _clamp_pan(self) -> None:
        """Constrain panning the way a browser constrains a scrolled page."""
        size = self.GetClientSize()
        content_w, content_h = self._content_extent()
        margin = self._EDGE_MARGIN

        scaled_w = content_w * self.zoom
        scaled_h = content_h * self.zoom

        if scaled_w > size.width:
            self.pan_x = max(size.width - scaled_w - margin, min(margin, self.pan_x))
        else:
            self.pan_x = margin

        if scaled_h > size.height:
            self.pan_y = max(size.height - scaled_h - margin, min(margin, self.pan_y))
        else:
            # Small trace sets are always top-aligned, so adding the first few
            # monitors does not leave an empty-looking gap above them.
            self.pan_y = size.height - scaled_h - margin

    def capture_trace_top_anchor(self) -> float:
        """Return the current screen y-position of the trace-content top edge."""
        size = self.GetClientSize()
        if not self.monitors.monitors_dictionary:
            return float(size.height - self._EDGE_MARGIN)

        _, content_h = self._content_extent()
        return self.pan_y + content_h * self.zoom

    def restore_trace_top_anchor(self, anchor_screen_y: float) -> None:
        """Restore the trace-content top edge after monitors are added/removed."""
        _, content_h = self._content_extent()
        self.pan_y = anchor_screen_y - content_h * self.zoom
        self._clamp_pan()

    def _zoom_at(self, screen_x: float, screen_y: float, factor: float) -> None:
        """Scale by ``factor`` while keeping the world point under the cursor fixed."""
        new_zoom = max(self._MIN_ZOOM, min(self._MAX_ZOOM, self.zoom * factor))
        if new_zoom == self.zoom:
            return

        world_x = (screen_x - self.pan_x) / self.zoom
        world_y = (screen_y - self.pan_y) / self.zoom
        self.zoom = new_zoom
        self.pan_x = screen_x - world_x * self.zoom
        self.pan_y = screen_y - world_y * self.zoom
        self._clamp_pan()

    def reset_view(self):
        """Restore the default pan and zoom."""
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.zoom = 1.0
        self._clamp_pan()
        self.Refresh()

    # ── Text ────────────────────â──────────────────────────────────────────
    def render_text(self, text, x_pos, y_pos):
        """Draw text at (x_pos, y_pos) using the small 12px bitmap font."""
        GL.glRasterPos2f(x_pos, y_pos)
        for character in text:
            if character == "\n":
                y_pos -= 20
                GL.glRasterPos2f(x_pos, y_pos)
            else:
                GLUT.glutBitmapCharacter(GLUT.GLUT_BITMAP_HELVETICA_12, ord(character))

    def render_text_large(self, text, x_pos, y_pos):
        """Draw text at (x_pos, y_pos) using the large 18px bitmap font."""
        GL.glRasterPos2f(x_pos, y_pos)
        for character in text:
            if character == "\n":
                y_pos -= 24
                GL.glRasterPos2f(x_pos, y_pos)
            else:
                GLUT.glutBitmapCharacter(GLUT.GLUT_BITMAP_HELVETICA_18, ord(character))


class SwitchPanel(wx.ScrolledWindow):
    """Fast, virtual switch list.

    The previous implementation created three child windows per switch
    (``StaticText``, ``StaticText`` and ``PillToggle``) inside a
    ``ScrolledPanel``.  That makes scrolling expensive because wx has to move
    and repaint every child window.  This version keeps the same public
    ``populate_switches`` API, but draws only the visible rows in one window and
    uses hit-testing to toggle switches.
    """

    _ROW_H = 40
    _PAD_X = 10
    _TOGGLE_W = PillToggle._W
    _TOGGLE_H = PillToggle._H
    _TOGGLE_MARGIN = PillToggle._MARGIN
    _WHEEL_STEP = 18

    def __init__(self, parent, toggle_callback, i18n: GuiTranslator):
        """Initialise the virtual switch list."""
        super().__init__(parent, style=wx.VSCROLL | wx.BORDER_NONE)
        self.toggle_callback = toggle_callback
        self.i18n = i18n

        self._switches: list[list[str | bool]] = []
        self._hover_index: int | None = None
        self._hover_on_toggle = False
        self._wheel_remainder_y = 0.0

        self.SetBackgroundColour(COL_CARD)
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.SetScrollRate(0, 1)  # pixel scrolling rather than coarse row jumps.

        self.Bind(wx.EVT_PAINT, self._on_paint)
        self.Bind(wx.EVT_ERASE_BACKGROUND, lambda _e: None)
        self.Bind(wx.EVT_SIZE, self._on_size)
        self.Bind(wx.EVT_LEFT_UP, self._on_left_up)
        self.Bind(wx.EVT_MOTION, self._on_motion)
        self.Bind(wx.EVT_LEAVE_WINDOW, self._on_leave)
        self.Bind(wx.EVT_MOUSEWHEEL, self._on_mousewheel)

    def populate_switches(self, active_switches: list[tuple[str, bool]]):
        """Replace the backing data without rebuilding child widgets."""
        _, scroll_y = self.GetViewStart()
        self._switches = [[name, bool(state)] for name, state in active_switches]
        self._update_virtual_size()

        max_scroll = self._max_scroll_y()
        self.Scroll(0, min(scroll_y, max_scroll))
        self.Refresh(False)

    # ── Layout / scrolling -------------------------------------------------
    def _content_height(self) -> int:
        """Return the virtual content height in pixels."""
        return len(self._switches) * self._ROW_H

    def _max_scroll_y(self) -> int:
        """Return the largest valid vertical scroll position in pixels."""
        return max(0, self._content_height() - self.GetClientSize().height)

    def _update_virtual_size(self) -> None:
        """Keep the virtual canvas just tall enough for all rows."""
        client = self.GetClientSize()
        virtual_h = max(client.height, self._content_height())
        self.SetVirtualSize((max(1, client.width), max(1, virtual_h)))

    def _on_size(self, event):
        self._update_virtual_size()
        self.Refresh(False)
        event.Skip()

    def _scroll_to_y(self, y_pos: int) -> None:
        """Scroll to an exact pixel offset and repaint the visible rows."""
        self.Scroll(0, max(0, min(self._max_scroll_y(), int(y_pos))))
        self.Refresh(False)

    def _scroll_by(self, delta_y: float) -> None:
        """Scroll by a fractional pixel delta, preserving sub-pixel wheel input."""
        _, current_y = self.GetViewStart()
        target_y = current_y + delta_y + self._wheel_remainder_y
        whole_y = int(round(target_y))
        self._wheel_remainder_y = target_y - whole_y
        self._scroll_to_y(whole_y)

    def _on_mousewheel(self, event):
        """Use small pixel deltas so trackpads/wheels feel less jumpy."""
        rotation = event.GetWheelRotation()
        delta = event.GetWheelDelta()
        if rotation == 0 or delta == 0:
            event.Skip()
            return

        # Leave horizontal wheel events to wx in case the platform emits them.
        if (
            hasattr(event, "GetWheelAxis")
            and event.GetWheelAxis() == wx.MOUSE_WHEEL_HORIZONTAL
        ):
            event.Skip()
            return

        notches = rotation / delta
        self._scroll_by(-notches * self._WHEEL_STEP)

    # ── Hit testing --------------------------------------------------------
    def _row_at_window_pos(self, x: int, y: int) -> int | None:
        """Return the row index under the given window coordinates."""
        _, logical_y = self.CalcUnscrolledPosition(x, y)
        index = logical_y // self._ROW_H
        if 0 <= index < len(self._switches):
            return int(index)
        return None

    def _toggle_rect(self, index: int) -> wx.Rect:
        """Return the logical-coordinate rectangle of a row's pill toggle."""
        width = self.GetClientSize().width
        x = max(self._PAD_X, width - self._PAD_X - self._TOGGLE_W)
        y = index * self._ROW_H + (self._ROW_H - self._TOGGLE_H) // 2
        return wx.Rect(x, y, self._TOGGLE_W, self._TOGGLE_H)

    def _event_hits_toggle(self, event, index: int) -> bool:
        x, y = self.CalcUnscrolledPosition(event.GetX(), event.GetY())
        return self._toggle_rect(index).Contains(int(x), int(y))

    def _on_left_up(self, event):
        index = self._row_at_window_pos(event.GetX(), event.GetY())
        if index is None:
            return

        # Make the whole row clickable, while preserving toggle hit-testing for
        # cursor feedback.  This matches the feel of web settings panels.
        switch_name, current_state = self._switches[index]
        new_state = not bool(current_state)
        self._switches[index][1] = new_state
        self.Refresh(False)
        self.toggle_callback(str(switch_name), new_state)

    def _on_motion(self, event):
        index = self._row_at_window_pos(event.GetX(), event.GetY())
        on_toggle = bool(index is not None and self._event_hits_toggle(event, index))

        if index != self._hover_index or on_toggle != self._hover_on_toggle:
            self._hover_index = index
            self._hover_on_toggle = on_toggle
            self.SetCursor(wx.Cursor(wx.CURSOR_HAND if index is not None else wx.CURSOR_ARROW))
            self.Refresh(False)

    def _on_leave(self, _event):
        if self._hover_index is not None:
            self._hover_index = None
            self._hover_on_toggle = False
            self.SetCursor(wx.Cursor(wx.CURSOR_ARROW))
            self.Refresh(False)

    # ── Painting -----------------------------------------------------------
    def _visible_rows(self) -> tuple[int, int]:
        """Return the half-open range of rows that intersects the viewport."""
        _, top = self.GetViewStart()
        height = self.GetClientSize().height
        first = max(0, top // self._ROW_H)
        last = min(len(self._switches), (top + height) // self._ROW_H + 2)
        return int(first), int(last)

    def _draw_pill(self, dc: wx.DC, rect: wx.Rect, is_on: bool, hovered: bool):
        """Draw a pill toggle matching the old ``PillToggle`` visual style."""
        gc = wx.GraphicsContext.Create(dc)
        if gc is None:
            return

        track = COL_ACCENT if is_on else COL_TRACK_OFF
        if hovered:
            track = _shift(track, -12)

        gc.SetPen(wx.TRANSPARENT_PEN)
        gc.SetBrush(wx.Brush(track))
        gc.DrawRoundedRectangle(
            rect.x + 0.5,
            rect.y + 0.5,
            rect.width - 1,
            rect.height - 1,
            (rect.height - 1) / 2,
        )

        diameter = rect.height - 2 * self._TOGGLE_MARGIN
        knob_x = (
            rect.x + rect.width - self._TOGGLE_MARGIN - diameter
            if is_on
            else rect.x + self._TOGGLE_MARGIN
        )
        knob_y = rect.y + self._TOGGLE_MARGIN

        gc.SetPen(wx.Pen(wx.Colour(0, 0, 0, 30), 1))
        gc.SetBrush(wx.Brush(wx.Colour(255, 255, 255)))
        gc.DrawEllipse(knob_x, knob_y, diameter, diameter)

    def _on_paint(self, _event):
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(COL_CARD))
        dc.Clear()
        self.PrepareDC(dc)

        width = self.GetClientSize().width
        font = self.GetFont()
        dc.SetFont(font)

        first, last = self._visible_rows()
        for index in range(first, last):
            switch_name, current_state = self._switches[index]
            is_on = bool(current_state)
            row_y = index * self._ROW_H
            row_rect = wx.Rect(0, row_y, width, self._ROW_H)
            hovered = index == self._hover_index

            if hovered:
                dc.SetPen(wx.TRANSPARENT_PEN)
                dc.SetBrush(wx.Brush(COL_CARD_HOVER))
                dc.DrawRectangle(row_rect)

            if index > 0:
                dc.SetPen(wx.Pen(COL_BORDER, 1))
                dc.DrawLine(self._PAD_X, row_y, width - self._PAD_X, row_y)

            toggle_rect = self._toggle_rect(index)
            caption = self.i18n.get(GuiMessage.STATE_ON if is_on else GuiMessage.STATE_OFF)
            dc.SetTextForeground(COL_ACCENT if is_on else COL_MUTED)
            caption_w, caption_h = dc.GetTextExtent(caption)
            caption_x = toggle_rect.x - caption_w - 10
            caption_y = row_y + (self._ROW_H - caption_h) // 2
            dc.DrawText(caption, caption_x, caption_y)

            label_rect = wx.Rect(
                self._PAD_X,
                row_y,
                max(1, caption_x - self._PAD_X - 8),
                self._ROW_H,
            )
            dc.SetTextForeground(COL_TEXT)
            dc.DrawLabel(str(switch_name), label_rect, wx.ALIGN_LEFT | wx.ALIGN_CENTER_VERTICAL)

            self._draw_pill(
                dc,
                toggle_rect,
                is_on,
                hovered and self._hover_on_toggle,
            )


class MonitorPanel(SwitchPanel):
    """Fast, virtual monitor list.

    This reuses the same owner-drawn, pixel-scrolled list implementation as
    :class:`SwitchPanel`, but the rows represent monitorable signals instead of
    input switches.  A row in the ON state is currently monitored and therefore
    drawn on the canvas; a row in the OFF state is available but not monitored.
    """

    def __init__(self, parent, toggle_callback, i18n: GuiTranslator):
        """Initialise the virtual monitor list."""
        super().__init__(parent, toggle_callback=toggle_callback, i18n=i18n)

    def populate_monitors(self, monitor_signals: list[tuple[str, bool]]):
        """Replace the backing data with ``(signal_name, monitored)`` rows."""
        self.populate_switches(monitor_signals)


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

    def __init__(self, title, path, names, devices, network, monitors):
        """Initialise widgets and layout."""
        super().__init__(parent=None, title=title, size=(960, 660))

        self.i18n = GuiTranslator("en")

        # Backend instances and run state.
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

        self.SetBackgroundColour(COL_BG)
        self.SetFont(_gui_font())

        self._build_menu_bar()

        # Canvas for drawing signals.
        self.canvas = MyGLCanvas(self, devices, monitors, self.i18n)

        self._build_controls()
        self._lay_out_widgets()
        self._bind_events()

        # Draw the initial state.
        self._refresh_monitor_ui()
        self._refresh_switch_ui()

    # ── Construction helpers ────────────────────────────────────────────────
    def _build_menu_bar(self):
        """Create the file menu and attach it to the frame."""
        self._file_menu = wx.Menu()
        menu_bar = wx.MenuBar()

        self._menu_about_item = self._file_menu.Append(
            wx.ID_ABOUT, self.i18n.get(GuiMessage.MENU_ABOUT)
        )
        self._menu_edit_item = self._file_menu.Append(
            wx.ID_EDIT, self.i18n.get(GuiMessage.MENU_EDIT)
        )
        self._menu_reload_item = self._file_menu.Append(
            wx.ID_REFRESH, self.i18n.get(GuiMessage.MENU_RELOAD)
        )
        self._file_menu.AppendSeparator()
        self._menu_reset_item = self._file_menu.Append(
            wx.ID_RESTORE_FRAME, self.i18n.get(GuiMessage.MENU_RESET_VIEW)
        )
        self._file_menu.AppendSeparator()
        self._menu_exit_item = self._file_menu.Append(
            wx.ID_EXIT, self.i18n.get(GuiMessage.MENU_EXIT)
        )

        menu_bar.Append(self._file_menu, self.i18n.get(GuiMessage.MENU_FILE))
        self._menu_bar = menu_bar
        self.SetMenuBar(menu_bar)

    def _section_label(self, parent, text):
        """Create a small muted caption label on a card."""
        label = wx.StaticText(parent, label=text)
        label.SetForegroundColour(COL_MUTED)
        label.SetBackgroundColour(COL_CARD)
        return label

    def _build_controls(self):
        """Create every interactive widget, grouped into cards."""
        # Header: app title + language selector.
        self._app_title = wx.StaticText(self, label=APP_TITLE)
        self._app_title.SetForegroundColour(COL_TEXT)
        self._app_title.SetBackgroundColour(COL_BG)
        self._app_title.SetFont(_gui_font(delta=5, bold=True))

        self._lang_label = wx.StaticText(
            self, label=self.i18n.get(GuiMessage.LABEL_LANGUAGE)
        )
        self._lang_label.SetForegroundColour(COL_MUTED)
        self._lang_label.SetBackgroundColour(COL_BG)
        self._lang_choice = FlatButton(
            self, self.i18n.language, kind="secondary", min_width=96
        )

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
            f"Cycles to run ({MIN_CYCLES}–{MAX_CYCLES}). Press Enter to validate."
        )
        _style_native_input(self.spin)
        self.run_button = FlatButton(
            self._sim_card, self.i18n.get(GuiMessage.BTN_RUN), kind="primary"
        )
        self.continue_button = FlatButton(
            self._sim_card, self.i18n.get(GuiMessage.BTN_CONTINUE), kind="secondary"
        )

        # Switches card.
        self._switch_card = Card(self, self.i18n.get(GuiMessage.BOX_SWITCHES))
        self._label_active_switches = self._section_label(
            self._switch_card, self.i18n.get(GuiMessage.LABEL_ACTIVE_SWITCHES)
        )
        self.switch_list_panel = SwitchPanel(
            self._switch_card, toggle_callback=self.on_toggle_switch, i18n=self.i18n
        )

        # Monitors card.
        self._monitor_card = Card(self, self.i18n.get(GuiMessage.BOX_MONITORS))
        self._label_active_monitors = self._section_label(
            self._monitor_card, self.i18n.get(GuiMessage.LABEL_ACTIVE_MONITORS)
        )
        self.monitor_list_panel = MonitorPanel(
            self._monitor_card, toggle_callback=self.on_toggle_monitor, i18n=self.i18n
        )

    def _lay_out_widgets(self):
        """Arrange every widget into the master sizer."""
        # Header row.
        header_sizer = wx.BoxSizer(wx.HORIZONTAL)
        header_sizer.Add(self._app_title, 0, wx.ALIGN_CENTER_VERTICAL)
        header_sizer.AddStretchSpacer()
        header_sizer.Add(
            self._lang_label, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6
        )
        header_sizer.Add(self._lang_choice, 0, wx.ALIGN_CENTER_VERTICAL)

        # Simulation card content.
        self._sim_card.content.Add(self._label_cycles, 0, wx.BOTTOM, 4)
        self._sim_card.content.Add(self.spin, 0, wx.EXPAND | wx.BOTTOM, 10)
        self._sim_card.content.Add(self.run_button, 0, wx.EXPAND | wx.BOTTOM, 8)
        self._sim_card.content.Add(self.continue_button, 0, wx.EXPAND)

        # Switches card content.
        self._switch_card.content.Add(self._label_active_switches, 0, wx.BOTTOM, 6)
        self._switch_card.content.Add(self.switch_list_panel, 1, wx.EXPAND)

        # Monitors card content.
        self._monitor_card.content.Add(self._label_active_monitors, 0, wx.BOTTOM, 6)
        self._monitor_card.content.Add(self.monitor_list_panel, 1, wx.EXPAND)

        # Side column.
        side_sizer = wx.BoxSizer(wx.VERTICAL)
        side_sizer.Add(header_sizer, 0, wx.EXPAND | wx.ALL, 8)
        side_sizer.Add(self._sim_card, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
        side_sizer.Add(
            self._switch_card, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8
        )
        side_sizer.Add(
            self._monitor_card, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8
        )

        main_sizer = wx.BoxSizer(wx.HORIZONTAL)
        main_sizer.Add(self.canvas, 7, wx.EXPAND | wx.ALL, 8)
        main_sizer.Add(side_sizer, 3, wx.EXPAND)

        self.SetSizeHints(820, 600)
        self.SetSizer(main_sizer)

    def _bind_events(self):
        """Wire every widget up to its handler."""
        self.Bind(wx.EVT_MENU, self.on_menu)
        self.Bind(wx.EVT_MENU, self.on_reset_view, id=wx.ID_RESTORE_FRAME)
        self.spin.Bind(wx.EVT_CHAR, self.on_cycle_char)
        self.spin.Bind(wx.EVT_TEXT_ENTER, self.on_spin)
        self.spin.Bind(wx.EVT_KILL_FOCUS, self.on_spin)
        self.run_button.Bind(wx.EVT_BUTTON, self.on_run_button)
        self.continue_button.Bind(wx.EVT_BUTTON, self.on_continue_button)
        self._lang_choice.Bind(wx.EVT_BUTTON, self.on_language_menu)

    # ── Language ──────────────────────────────────────────────────────────────
    def on_language_menu(self, _event):
        """Open a small language menu from the custom dark-theme selector."""
        menu = wx.Menu()
        for lang in self.i18n.available_languages:
            item_id = wx.NewIdRef()
            item = menu.AppendRadioItem(item_id, lang)
            item.Check(lang == self.i18n.language)
            menu.Bind(
                wx.EVT_MENU,
                lambda event, selected_lang=lang: self.on_language_change(selected_lang),
                id=item_id,
            )
        self._lang_choice.PopupMenu(menu)
        menu.Destroy()

    def on_language_change(self, lang: str):
        """Switch UI language when the user selects a different entry."""
        self.i18n.set_language(lang)
        self._lang_choice.SetLabel(self.i18n.language)
        self._apply_language()

    def _apply_language(self):
        """Retranslate every static label and menu item."""
        self._menu_about_item.SetItemLabel(self.i18n.get(GuiMessage.MENU_ABOUT))
        self._menu_edit_item.SetItemLabel(self.i18n.get(GuiMessage.MENU_EDIT))
        self._menu_reload_item.SetItemLabel(self.i18n.get(GuiMessage.MENU_RELOAD))
        self._menu_reset_item.SetItemLabel(self.i18n.get(GuiMessage.MENU_RESET_VIEW))
        self._menu_exit_item.SetItemLabel(self.i18n.get(GuiMessage.MENU_EXIT))
        self._menu_bar.SetMenuLabel(0, self.i18n.get(GuiMessage.MENU_FILE))

        self._lang_label.SetLabel(self.i18n.get(GuiMessage.LABEL_LANGUAGE))
        self._lang_choice.SetLabel(self.i18n.language)

        self._sim_card.header.SetLabel(self.i18n.get(GuiMessage.BOX_SIMULATION))
        self._label_cycles.SetLabel(self.i18n.get(GuiMessage.LABEL_CYCLES))
        self.run_button.SetLabel(self.i18n.get(GuiMessage.BTN_RUN))
        self.continue_button.SetLabel(self.i18n.get(GuiMessage.BTN_CONTINUE))

        self._switch_card.header.SetLabel(self.i18n.get(GuiMessage.BOX_SWITCHES))
        self._label_active_switches.SetLabel(
            self.i18n.get(GuiMessage.LABEL_ACTIVE_SWITCHES)
        )

        self._monitor_card.header.SetLabel(self.i18n.get(GuiMessage.BOX_MONITORS))
        self._label_active_monitors.SetLabel(
            self.i18n.get(GuiMessage.LABEL_ACTIVE_MONITORS)
        )

        # Repopulate scroll panels so their button labels update too.
        self._refresh_switch_ui()
        self._refresh_monitor_ui()

        self.Layout()
        self.Refresh()

    # ── File helpers ────────────────────────────────────────────────────────
    def _open_in_default_editor(self, filepath):
        """Open the circuit file in the OS default editor with clear errors."""
        if not os.path.exists(filepath):
            wx.MessageBox(
                self.i18n.get(GuiMessage.EDIT_FILE_MISSING, filepath=filepath),
                self.i18n.get(GuiMessage.TITLE_ERROR),
                wx.ICON_ERROR,
            )
            return

        try:
            if platform.system() == "Darwin":  # macOS
                subprocess.call(["open", filepath])
            elif platform.system() == "Windows":
                os.startfile(filepath)
            else:  # Linux / BSD
                subprocess.call(["xdg-open", filepath])
        except FileNotFoundError:
            wx.MessageBox(
                self.i18n.get(GuiMessage.EDIT_NO_COMMAND, filepath=filepath),
                self.i18n.get(GuiMessage.TITLE_ERROR),
                wx.ICON_ERROR,
            )
        except PermissionError:
            wx.MessageBox(
                self.i18n.get(GuiMessage.EDIT_PERMISSION_DENIED, filepath=filepath),
                self.i18n.get(GuiMessage.TITLE_ERROR),
                wx.ICON_ERROR,
            )
        except OSError as e:
            wx.MessageBox(
                self.i18n.get(GuiMessage.EDIT_OS_ERROR, error=str(e), filepath=filepath),
                self.i18n.get(GuiMessage.TITLE_ERROR),
                wx.ICON_ERROR,
            )
        except Exception as e:  # noqa: BLE001 - last-resort user-facing report
            wx.MessageBox(
                self.i18n.get(
                    GuiMessage.EDIT_UNKNOWN_ERROR, error=str(e), filepath=filepath
                ),
                self.i18n.get(GuiMessage.TITLE_ERROR),
                wx.ICON_ERROR,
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

    # ── UI refresh ──────────────────────────────────────────────────────────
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
        monitor_rows = [
            (signal_name, True) for signal_name in monitored_signals
        ] + [
            (signal_name, False) for signal_name in non_monitored_signals
        ]
        monitor_rows.sort(key=lambda row: row[0])
        self.monitor_list_panel.populate_monitors(monitor_rows)

    # ── Menu handling ─────────────────────────────────────────────────────────
    def on_menu(self, event):
        """Handle a file-menu selection."""
        item_id = event.GetId()

        if item_id == wx.ID_EXIT:
            self.Close(True)

        elif item_id == wx.ID_ABOUT:
            wx.MessageBox(
                self.i18n.get(GuiMessage.ABOUT_TEXT),
                self.i18n.get(GuiMessage.ABOUT_TITLE),
                wx.ICON_INFORMATION | wx.OK,
            )

        elif item_id == wx.ID_EDIT:
            if self.current_file_path:
                self._open_in_default_editor(self.current_file_path)
                self.canvas.Refresh()
            else:
                wx.MessageBox(
                    self.i18n.get(GuiMessage.EDIT_NO_FILE),
                    self.i18n.get(GuiMessage.TITLE_ERROR),
                    wx.ICON_ERROR,
                )

        elif item_id == wx.ID_REFRESH:
            self._reload_if_changed()

    def _reload_if_changed(self):
        """Reload the circuit file, but only if it exists and has changed."""
        if not self.current_file_path:
            return

        if not os.path.exists(self.current_file_path):
            wx.MessageBox(
                self.i18n.get(GuiMessage.RELOAD_MISSING),
                self.i18n.get(GuiMessage.TITLE_ERROR),
                wx.ICON_ERROR,
            )
            return

        current_mtime = os.path.getmtime(self.current_file_path)
        if current_mtime == self.last_modified_time:
            wx.MessageBox(
                self.i18n.get(GuiMessage.RELOAD_UP_TO_DATE),
                self.i18n.get(GuiMessage.TITLE_INFO),
                wx.ICON_INFORMATION,
            )
            return

        self.reload_simulation()

    def on_reset_view(self, event):
        """Reset the canvas zoom and pan to defaults."""
        self.canvas.reset_view()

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

        # Drop all other characters; validation on Enter/focus-loss handles
        # empty text and clamps the final value to the allowed range.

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

    # ── Simulation control ────────────────────────────────────────────────────
    def _run_cycles(self, cycles: int) -> int:
        """Advance the network by up to ``cycles`` steps.

        Returns the number of cycles that completed successfully; the run stops
        early if the network fails to settle.
        """
        completed = 0
        for _ in range(cycles):
            if not self.network.execute_network():
                break
            self.monitors.record_signals()
            completed += 1
        return completed

    def _snapshot_switch_states(self) -> dict[int, int]:
        """Return the current ON/OFF state of every switch device."""
        switch_states: dict[int, int] = {}
        for device_id in self.devices.find_devices(self.devices.SWITCH):
            device = self.devices.get_device(device_id)
            if device is not None:
                switch_states[device_id] = device.switch_state
        return switch_states

    def _restore_switch_states(self, switch_states: dict[int, int]) -> None:
        """Restore switch states after a cold-started replay."""
        for device_id, switch_state in switch_states.items():
            self.devices.set_switch(device_id, switch_state)

    def _replay_current_trace_history(
        self, trace_top_anchor: float | None = None
    ) -> None:
        """Regenerate monitor traces for the currently completed cycle count.

        ``canvas.Refresh()`` only repaints already-recorded monitor values.  When
        a switch changes, or when a new monitor is enabled after a run, the
        recorded monitor history has to be rebuilt from a cold start so the
        traces match the current switch settings and monitor set.

        If ``trace_top_anchor`` is supplied, the canvas keeps the same visible
        top edge after the monitor count changes.  This prevents the trace area
        from jumping when a monitor is added below the existing ones.
        """
        cycles_to_replay = self.cycles_completed
        if cycles_to_replay <= 0:
            if trace_top_anchor is not None:
                self.canvas.restore_trace_top_anchor(trace_top_anchor)
            self.canvas.Refresh()
            return

        switch_states = self._snapshot_switch_states()
        self.monitors.reset_monitors()
        self.devices.cold_startup()
        self._restore_switch_states(switch_states)
        self.cycles_completed = self._run_cycles(cycles_to_replay)
        if trace_top_anchor is not None:
            self.canvas.restore_trace_top_anchor(trace_top_anchor)
        self.canvas.Refresh()

    def on_run_button(self, event):
        """GUI mirror of the console ``run`` command in userint.py."""
        cycles = self._get_cycle_count()

        self.cycles_completed = 0
        self.monitors.reset_monitors()
        self.devices.cold_startup()

        self.cycles_completed = self._run_cycles(cycles)
        self.canvas.Refresh()

    def on_continue_button(self, event):
        """GUI mirror of the console ``continue`` command in userint.py."""
        if self.cycles_completed == 0:
            wx.MessageBox(
                self.i18n.get(GuiMessage.NO_ACTIVE_SIM),
                self.i18n.get(GuiMessage.TITLE_ERROR),
                wx.OK | wx.ICON_ERROR,
            )
            return

        cycles = self._get_cycle_count()
        self.cycles_completed += self._run_cycles(cycles)
        self.canvas.Refresh()

    # ── Switch / monitor actions ───────────────────────────────────────────────
    def on_toggle_switch(self, switch_name: str, state: bool):
        """Apply a switch toggle from the SwitchPanel to the backend."""
        device_id, _ = self._parse_gui_signal(switch_name)
        if device_id is None:
            return

        level = self.devices.HIGH if state else self.devices.LOW
        self.devices.set_switch(device_id, level)
        self._replay_current_trace_history()

    def on_toggle_monitor(self, signal_name: str, state: bool):
        """Add or remove a monitor from the virtual MonitorPanel."""
        device_id, port_id = self._parse_gui_signal(signal_name)
        if device_id is None:
            wx.MessageBox(
                self.i18n.get(GuiMessage.INVALID_NAME),
                self.i18n.get(GuiMessage.TITLE_ERROR),
                wx.ICON_ERROR,
            )
            self._refresh_monitor_ui()
            return

        trace_top_anchor = self.canvas.capture_trace_top_anchor()

        if state:
            error_code = self.monitors.make_monitor(
                device_id, port_id, self.cycles_completed
            )
            if error_code != ErrorType.MONITORS_OK:
                # Re-sync the visible toggle state if the backend refused it.
                self._refresh_monitor_ui()
                self.canvas.Refresh()
                return

            self._replay_current_trace_history(trace_top_anchor=trace_top_anchor)
        else:
            if not self.monitors.remove_monitor(device_id, port_id):
                # Re-sync the visible toggle state if the backend refused it.
                self._refresh_monitor_ui()

            self.canvas.restore_trace_top_anchor(trace_top_anchor)
            self.canvas.Refresh()

    # ── Reload ──────────────────────────────────────────────────────────────────
    def reload_simulation(self):
        """Rebuild the simulation from the (modified) circuit file.

        On success the GUI swaps in the freshly built backend; on a parse
        failure the existing simulation is left untouched.
        """
        new_names = Names()
        new_errors = Errors()
        new_devices = Devices(new_names, new_errors)
        new_network = Network(new_names, new_devices, new_errors)
        new_monitors = Monitors(new_names, new_devices, new_network, new_errors)

        scanner = Scanner(self.current_file_path, new_names, new_errors)
        parser = Parser(
            new_names, new_devices, new_network, new_monitors, scanner, new_errors
        )

        if not parser.parse_network():
            error_message = new_errors.report_all_errors()
            wx.MessageBox(
                self.i18n.get(GuiMessage.MSG_RELOAD_ERROR_BOX, error=error_message),
                self.i18n.get(GuiMessage.TITLE_PARSE_ERROR),
                wx.ICON_ERROR,
            )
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

        self.cycles_completed = 0
        self.canvas.reset_view()
        self.last_modified_time = os.path.getmtime(self.current_file_path)

        self._refresh_monitor_ui()
        self._refresh_switch_ui()
        self.canvas.Refresh()

        wx.MessageBox(
            self.i18n.get(GuiMessage.MSG_RELOAD_SUCCESS_BOX),
            self.i18n.get(GuiMessage.TITLE_RELOAD_SUCCESS),
            wx.ICON_INFORMATION,
        )
