"""OpenGL waveform canvas used by the main GUI."""

from __future__ import annotations

import wx
import wx.glcanvas as wxcanvas
from OpenGL import GL, GLUT

from gui.gui_messages import GuiTranslator
from simulation.devices import Devices
from simulation.monitors import Monitors

# glut complains if we init it loads of times, so remember if we did it
_GLUT_INITIALISED = False


def _ensure_glut_initialised() -> None:
    """Make GLUT a global variable and ensure it is initialised."""
    global _GLUT_INITIALISED
    if _GLUT_INITIALISED:
        return
    GLUT.glutInit()
    _GLUT_INITIALISED = True


class MyGLCanvas(wxcanvas.GLCanvas):
    """Handle all drawing operations and canvas events.

    Parameters
    ----------
    parent: parent window.
    devices: instance of the devices.Devices() class.
    monitors: instance of the monitors.Monitors() class.
    i18n: translator used for on-canvas text.

    Methods
    -------
    init_gl(self): Configure the OpenGL context.

    render(self): Draw the visible monitor traces.

    reset_view(self): Restore the default pan and zoom.

    capture_trace_top_anchor(self): Capture the trace area's top screen y-value

    restore_trace_top_anchor(self, anchor_screen_y): Restore the captured anchor.

    render_text(self, text, x_pos, y_pos): Draw small bitmap text.

    render_text_large(self, text, x_pos, y_pos): Draw large bitmap text.

    on_paint(self, event): Handle paint events.

    on_size(self, event): Handle resize events.

    on_mouse(self, event): Handle mouse drag, scroll, and zoom events.

    on_gesture_zoom(self, event): Handle trackpad pinch zoom.
    """

    # various constants used.
    _CYCLE_WIDTH: float = 28.0
    _TRACE_HEIGHT: float = 30.0
    _LANE_HEIGHT: float = 70.0
    _LANE_PADDING: float = 20.0
    _LABEL_AREA_WIDTH: float = 126.0
    _FIRST_LANE_Y: float = 30.0

    # camera-related constants.
    _MIN_ZOOM: float = 0.25
    _MAX_ZOOM: float = 8.0
    _EDGE_MARGIN: float = 24.0
    _WHEEL_PAN_STEP: float = 22.0

    # colour palette. we cycle through them MODULO size
    # for each signal. so _TRACE_COLOURS[index % len(...)].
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

    # animate pulse
    _PULSE_TIMER_MS: int = 33
    _PULSE_SPEED: float = 18.0
    _PULSE_WIDTH: float = 170.0

    def __init__(
        self,
        parent: wx.Window,
        devices: Devices,
        monitors: Monitors,
        i18n: GuiTranslator,
    ):
        """Initialise canvas properties and the view transform."""
        # make a wx opengl canvas with double buffering so drawing does not flicker.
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
        # keep the simulator objects so the canvas can ask for traces and names.
        self.i18n: GuiTranslator = i18n
        self.devices = devices
        self.monitors = monitors

        # opengl needs its own context, this is basically the drawing state.
        _ensure_glut_initialised()
        self.init = False
        self.context = wxcanvas.GLContext(self)

        # pan_x pan_y represent camera offset.
        # i.e. -> how far the drawing shifts.
        # zoom is just zooming in out
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.zoom = 1.0

        # mouse state for dragging the view around.
        self._last_mouse_x = 0
        self._last_mouse_y = 0
        self._is_panning = False
        self._gesture_last_scale = 1.0

        # pulse is just the little moving glow along traces.
        self._pulse_phase = 0.0
        self._pulse_timer = wx.Timer(self)

        # cache: (device_id, port_id) -> (first_value, last_value, n_total, paths)
        self._trace_path_cache: dict[
            tuple[int, int | None], tuple[int, int, int, list]
        ] = {}

        # binds events as per usual
        self.Bind(wx.EVT_PAINT, self.on_paint)
        self.Bind(wx.EVT_SIZE, self.on_size)
        self.Bind(wx.EVT_MOUSE_EVENTS, self.on_mouse)
        self.Bind(wx.EVT_MOUSE_CAPTURE_LOST, self._on_capture_lost)
        self.Bind(wx.EVT_TIMER, self._on_pulse_timer, self._pulse_timer)
        self.Bind(wx.EVT_WINDOW_DESTROY, self._on_destroy)
        self.Bind(wx.EVT_SHOW, self._on_show)
        self._gl_ready = False
        wx.CallAfter(self._on_gl_ready)

        try:
            # trackpads can send pinch zoom. not every platform supports it.
            self.EnableTouchEvents(wx.TOUCH_ZOOM_GESTURE)
            self.Bind(wx.EVT_GESTURE_ZOOM, self.on_gesture_zoom)
        except (AttributeError, NotImplementedError):
            pass

    def init_gl(self):
        """Configure and initialise the OpenGL context."""
        if not self._gl_ready:
            return
        size = self.GetClientSize()
        self.SetCurrent(self.context)
        GL.glDrawBuffer(GL.GL_BACK)

        # clear colour is the canvas background. viewport matches wx size.
        w = max(1, size.width)
        h = max(1, size.height)
        GL.glClearColor(*self._CANVAS_BG, 1.0)
        GL.glViewport(0, 0, w, h)

        # make opengl coordinates match screen pixels. bottom-left origin though.
        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glLoadIdentity()
        GL.glOrtho(0, w, 0, h, -1, 1)
        GL.glMatrixMode(GL.GL_MODELVIEW)

        # alpha blending lets the glow/grid/background be translucent.
        GL.glEnable(GL.GL_BLEND)
        GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)

        # line smoothing was laggy before, so keep basic line rendering.
        GL.glDisable(GL.GL_LINE_SMOOTH)
        self.init = True

    def _gl_colour(self, r: float, g: float, b: float, a: float = 1.0) -> None:
        # helper to retrieve an opengl colour.
        # a is alpha
        GL.glColor4f(r, g, b, a)

    def _fill_rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        colour: tuple[float, float, float],
        alpha=1.0,
    ):
        """Draw a filled axis-aligned rectangle."""
        # draw rectangle as 4 corners. old opengl but simple and fine here.
        self._gl_colour(*colour, alpha)
        GL.glBegin(GL.GL_QUADS)
        GL.glVertex2f(x, y)
        GL.glVertex2f(x + w, y)
        GL.glVertex2f(x + w, y + h)
        GL.glVertex2f(x, y + h)
        GL.glEnd()

    def _stroke_rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        colour: tuple[float, float, float],
        alpha=1.0,
        line_width=1.0,
    ):
        """Draw the outline of an axis-aligned rectangle."""
        # same idea as fill rect, but line loop means just the outline.
        self._gl_colour(*colour, alpha)
        GL.glLineWidth(line_width)
        GL.glBegin(GL.GL_LINE_LOOP)
        GL.glVertex2f(x, y)
        GL.glVertex2f(x + w, y)
        GL.glVertex2f(x + w, y + h)
        GL.glVertex2f(x, y + h)
        GL.glEnd()

    def _build_trace_paths(
        self, values, start_x, lane_y, cycle_w, pad, trace_h, start_index: int = 0
    ):
        """
        Convert signal values into OpenGL polyline paths.

        Each path is a contiguous run of defined samples; blank or unknown
        samples break the line into separate paths.
        """
        # low and high are actual y positions for the square wave.
        low_y = lane_y + pad
        high_y = low_y + trace_h

        # paths are separate so blank values can create gaps in the waveform.
        paths: list[list[tuple[float, float]]] = []
        current_path: list[tuple[float, float]] = []
        prev_y: float | None = None

        # backend stores signals as constants, so grab them once for speed/readability.
        blank = self.monitors.devices.BLANK
        high = self.monitors.devices.HIGH
        low = self.monitors.devices.LOW
        rising = self.monitors.devices.RISING
        falling = self.monitors.devices.FALLING

        for i, signal in enumerate(values):
            x = start_x + (start_index + i) * cycle_w
            x_next = x + cycle_w

            # blank means dont draw through this cycle.
            if signal in (blank, None):
                if current_path:
                    paths.append(current_path)
                    current_path = []
                prev_y = None
                continue

            # convert simulator value into start/end y positions.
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

            # if the previous cycle ended elsewhere, add a vertical transition.
            if prev_y is not None and prev_y != y_start:
                current_path.append((x, prev_y))
                current_path.append((x, y_start))
            elif not current_path:
                current_path.append((x, y_start))

            # rising/falling signals move inside the cycle itself.
            if y_start != y_end:
                current_path.append((x, y_start))
                current_path.append((x, y_end))

            # always draw across to the end of the cycle.
            current_path.append((x_next, y_end))
            prev_y = y_end

        # save the final run if it did not end with a blank.
        if current_path:
            paths.append(current_path)

        return paths

    def _lane_y_for_index(self, display_index: int, total_lanes: int) -> float:
        """Return the lane y-position for a top-to-bottom monitor ordering."""
        # opengl y grows upwards, so reverse the display index for top-first rows.
        return (
            self._FIRST_LANE_Y + (total_lanes - 1 - display_index) * self._LANE_HEIGHT
        )

    def _visible_world_x_range(self) -> tuple[float, float]:
        """Return the visible world-space x range under the current pan/zoom."""
        # convert screen x edges back to waveform/world coordinates.
        size = self.GetClientSize()
        left = (0.0 - self.pan_x) / self.zoom
        right = (float(size.width) - self.pan_x) / self.zoom
        return left, right

    def _visible_world_y_range(self) -> tuple[float, float]:
        """Return the visible world-space y range under the current pan/zoom."""
        # same as x range but vertically.
        size = self.GetClientSize()
        bottom = (0.0 - self.pan_y) / self.zoom
        top = (float(size.height) - self.pan_y) / self.zoom
        return bottom, top

    def _draw_cycle_numbers(self, n_cycles: int, start_x: float, lane_y: float) -> None:
        """Draw cycle numbers above the visible grid cells for timing context."""
        if n_cycles <= 0:
            return

        # only label cycles that can actually be seen.
        visible_left, visible_right = self._visible_world_x_range()
        first = max(0, int((visible_left - start_x) // self._CYCLE_WIDTH) - 1)
        last = min(
            n_cycles,
            int((visible_right - start_x) // self._CYCLE_WIDTH) + 2,
        )

        screen_cycle_w = self._CYCLE_WIDTH * self.zoom
        # when zoomed way out, skip labels so they dont become a big text blob.
        stride = max(1, int(18 / max(1.0, screen_cycle_w)))

        self._gl_colour(0.62, 0.66, 0.82, 0.85)
        for cycle in range(first, last):
            if cycle % stride != 0:
                continue
            label = str(cycle + 1)
            label_x = start_x + cycle * self._CYCLE_WIDTH + 6.0
            self.render_text(label, label_x, lane_y + self._LANE_HEIGHT - 17.0)

    def _draw_trace_pulse(
        self,
        paths: list[list[tuple[float, float]]],
        colour,
        start_x: float,
        lane_w: float,
        idx: int,
    ) -> None:
        """Draw the original travelling glow over visible waveform paths."""
        if not paths or lane_w <= 0:
            return

        # centre_x is the moving middle of the glow band.
        band_width = self._PULSE_WIDTH
        travel = lane_w + 2.0 * band_width
        centre_x = start_x - band_width + ((self._pulse_phase + idx * 31.0) % travel)

        # brighten the trace colour a bit for the glow.
        highlight = (
            min(1.0, colour[0] + 0.34),
            min(1.0, colour[1] + 0.34),
            min(1.0, colour[2] + 0.34),
        )

        for line_width, alpha_scale, width_scale in (
            (12.0, 0.46, 1.0),
            (5.8, 0.92, 0.55),
        ):
            # draw two passes: fat faint glow, then thinner stronger glow.
            GL.glLineWidth(line_width)
            active_width = band_width * width_scale
            for path in paths:
                GL.glBegin(GL.GL_LINE_STRIP)
                for x_pos, y_pos in path:
                    dist = abs(x_pos - centre_x)
                    strength = max(0.0, 1.0 - dist / active_width)
                    GL.glColor4f(*highlight, alpha_scale * strength * strength)
                    GL.glVertex2f(x_pos, y_pos)
                GL.glEnd()

    def _draw_lane(
        self, idx: int, total_lanes: int, device_id: int, port_id: int | None
    ) -> None:
        """Draw a single monitor lane: background, grid, waveform and labels."""
        # all lane geometry starts from these constants.
        start_x = self._LABEL_AREA_WIDTH + 4.0
        lane_h = self._LANE_HEIGHT
        cycle_w = self._CYCLE_WIDTH
        pad = self._LANE_PADDING
        trace_h = self._TRACE_HEIGHT

        lane_y = self._lane_y_for_index(idx, total_lanes)
        low_y = lane_y + pad
        high_y = low_y + trace_h
        colour = self._TRACE_COLOURS[idx % len(self._TRACE_COLOURS)]

        # values are the recorded signal history for this monitor.
        values = self.monitors.get_signal_trace(device_id, port_id)
        n = len(values)
        lane_w = (n * cycle_w) if n else cycle_w * 2
        box_h = lane_h - 4.0

        # lane background and border.
        self._fill_rect(start_x, lane_y, lane_w, box_h, self._LANE_BG)
        self._stroke_rect(start_x, lane_y, lane_w, box_h, colour, alpha=0.25)

        # only draw grid lines that are on screen, otherwise big sims get slow.
        visible_left, visible_right = self._visible_world_x_range()
        first_grid = max(0, int((visible_left - start_x) // cycle_w) - 1)
        last_grid = min(n, int((visible_right - start_x) // cycle_w) + 2)

        self._gl_colour(*self._GRID)
        GL.glLineWidth(1.0)
        GL.glBegin(GL.GL_LINES)
        for j in range(first_grid, last_grid + 1):
            gx = start_x + j * cycle_w
            GL.glVertex2f(gx, lane_y + 2)
            GL.glVertex2f(gx, lane_y + lane_h - 6)
        GL.glEnd()

        # cycle count labels.
        self._draw_cycle_numbers(n, start_x, lane_y)

        # high / low baseline guides
        self._gl_colour(*colour, 0.18)
        GL.glLineWidth(1.0)
        GL.glBegin(GL.GL_LINES)
        GL.glVertex2f(start_x, high_y)
        GL.glVertex2f(start_x + lane_w, high_y)
        GL.glVertex2f(start_x, low_y)
        GL.glVertex2f(start_x + lane_w, low_y)
        GL.glEnd()

        # build only visible waveform values, with a bit extra for edges
        first_value = max(0, first_grid - 1)
        last_value = min(n, last_grid + 1)
        cache_key = (device_id, port_id)
        cached = self._trace_path_cache.get(cache_key)
        if (
            cached is None
            or cached[0] != first_value
            or cached[1] != last_value
            or cached[2] != n
        ):
            visible_values = values[first_value:last_value]
            paths = self._build_trace_paths(
                visible_values,
                start_x,
                lane_y,
                cycle_w,
                pad,
                trace_h,
                start_index=first_value,
            )
            self._trace_path_cache[cache_key] = (first_value, last_value, n, paths)
        else:
            paths = cached[3]

        self._gl_colour(*colour)
        GL.glLineWidth(3.75)
        # draw every visible waveform path.
        for path in paths:
            GL.glBegin(GL.GL_LINE_STRIP)
            for x, y in path:
                GL.glVertex2f(x, y)
            GL.glEnd()

        self._draw_trace_pulse(paths, colour, start_x, lane_w, idx)

        # signal name large, device kind small, both in world space
        signal_name = self.devices.get_signal_name(device_id, port_id) or ""
        self._gl_colour(*colour)
        self.render_text_large(signal_name, 10, lane_y + 30)

        device = self.devices.get_device(device_id)
        if device is not None and device.device_kind is not None:
            kind_str = self.devices.names.get_name_string(device.device_kind) or ""
            self._gl_colour(*colour, 0.6)
            self.render_text(kind_str, 10, lane_y + 14)

        # coloured left-edge bar.
        self._gl_colour(*colour)
        GL.glLineWidth(4.0)
        GL.glBegin(GL.GL_LINES)
        GL.glVertex2f(2, lane_y + 2)
        GL.glVertex2f(2, lane_y + lane_h - 6)
        GL.glEnd()

        # tinted label-area background.
        self._fill_rect(
            6, lane_y + 2, self._LABEL_AREA_WIDTH - 6, lane_h - 8, colour, alpha=0.08
        )

    def _apply_view_transform(self) -> None:
        """Apply pan and zoom to the modelview matrix for the current frame."""
        # reset transform each frame, then apply current camera movement.
        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glLoadIdentity()
        GL.glTranslatef(self.pan_x, self.pan_y, 0.0)
        GL.glScalef(self.zoom, self.zoom, 1.0)

    def render(self):
        """Draw every visible trace lane under the current view transform."""
        if not self._gl_ready:
            return
        self.SetCurrent(self.context)
        if not self.init:
            self.init_gl()
        if not self.init:
            return

        # clear old frame and set up camera transform
        GL.glClear(GL.GL_COLOR_BUFFER_BIT)
        self._apply_view_transform()

        # draw only monitor lanes that intersect the visible y range!
        monitors = self.monitors.monitors_dictionary
        self._sync_pulse_timer()
        if monitors:
            monitor_keys = list(monitors.keys())
            total_lanes = len(monitor_keys)
            visible_bottom, visible_top = self._visible_world_y_range()
            for idx, (device_id, port_id) in enumerate(monitor_keys):
                lane_y = self._lane_y_for_index(idx, total_lanes)
                if lane_y + self._LANE_HEIGHT < visible_bottom or lane_y > visible_top:
                    continue
                self._draw_lane(idx, total_lanes, device_id, port_id)

        GL.glLineWidth(1.0)
        # swap back buffer to screen.
        self.SwapBuffers()

    def _sync_pulse_timer(self) -> None:
        """Run the decorative pulse timer only while there are traces to animate."""
        # no monitors means no glow to animate, so stop wasting timer events.
        should_run = (
            self._gl_ready
            and bool(self.monitors.monitors_dictionary)
            and self.IsShown()
        )
        if should_run and not self._pulse_timer.IsRunning():
            self._pulse_timer.Start(self._PULSE_TIMER_MS)
        elif not should_run and self._pulse_timer.IsRunning():
            self._pulse_timer.Stop()

    def _on_gl_ready(self) -> None:
        """Initialise GL after the event loop is running and X11 window is mapped."""
        self._gl_ready = True
        self.init_gl()
        self._sync_pulse_timer()
        self.Refresh(False)

    def _on_show(self, event) -> None:
        """Start the pulse timer once the window is actually realized."""
        if event.IsShown() and self._gl_ready:
            self._sync_pulse_timer()
        event.Skip()

    def _on_pulse_timer(self, _event) -> None:
        """Advance the trace highlight without changing simulation state."""
        # if hidden or empty, stop timer instead of repainting for nothing.
        if (
            not self._gl_ready
            or not self.IsShownOnScreen()
            or not self.monitors.monitors_dictionary
        ):
            self._sync_pulse_timer()
            return

        # move the glow forward and ask wx for another paint
        self._pulse_phase = (self._pulse_phase + self._PULSE_SPEED) % 1_000_000.0
        self.Refresh(False)

    def invalidate_trace_cache(self, device_id=None, port_id=None):
        """Clear cached trace paths. Pass device_id+port_id to clear one lane."""
        if device_id is None:
            self._trace_path_cache.clear()
        else:
            self._trace_path_cache.pop((device_id, port_id), None)

    def _on_destroy(self, event):
        """Stop the decorative pulse timer when the canvas is destroyed."""
        # timers can fire after controls die, so stop it here
        if event.GetEventObject() is self and self._pulse_timer.IsRunning():
            self._pulse_timer.Stop()
        event.Skip()

    def _on_capture_lost(self, _event):
        """Reset pan state when the OS revokes mouse capture."""
        self._is_panning = False

    def on_paint(self, _event):
        """Handle the paint event."""
        if not self._gl_ready:
            return
        try:
            self.SetCurrent(self.context)
            if not self.init:
                self.init_gl()
            self.render()
        except Exception:
            pass

    def on_size(self, event):
        """Handle the canvas resize event."""
        if not self._gl_ready:
            event.Skip()
            return
        try:
            self.SetCurrent(self.context)
            self.init_gl()
            self._clamp_pan()
            self.Refresh(False)
        except Exception:
            pass
        event.Skip()

    def _pan_to(self, pan_x: float, pan_y: float) -> None:
        """Set the pan position immediately, clamped to content bounds."""
        # set requested pan, then clamp it so user cant lose the traces forever.
        self.pan_x = pan_x
        self.pan_y = pan_y
        self._clamp_pan()

    def on_mouse(self, event):
        """Drag to pan; wheel/two-finger scroll to pan; Ctrl+wheel to zoom."""
        # wx mouse y starts at top, opengl y starts at bottom.
        size = self.GetClientSize()
        mx = event.GetX()
        my = size.height - event.GetY()  # flip to OpenGL (bottom-left origin)

        # mouse down starts a drag-pan.
        if event.ButtonDown():
            self._last_mouse_x = mx
            self._last_mouse_y = my
            self._is_panning = True
            if not self.HasCapture():
                self.CaptureMouse()

        # releasing ends drag-pan; leaving only resets if not actively capturing.
        if event.ButtonUp():
            self._is_panning = False
            if self.HasCapture():
                self.ReleaseMouse()
        elif event.Leaving() and not self._is_panning:
            if self.HasCapture():
                self.ReleaseMouse()

        # dragging shifts the camera by the mouse delta.
        if event.Dragging() and self._is_panning:
            self._pan_to(
                self.pan_x + mx - self._last_mouse_x,
                self.pan_y + my - self._last_mouse_y,
            )
            self._last_mouse_x = mx
            self._last_mouse_y = my
            self.Refresh(False)
            return

        # wheel can be vertical pan, horizontal pan, or ctrl-zoom.
        rotation = event.GetWheelRotation()
        delta = event.GetWheelDelta()
        if rotation != 0 and delta != 0:
            notches = rotation / delta
            if event.ControlDown():
                # ctrl + wheel = zoom, like browser.
                self._zoom_at(mx, my, 1.08**notches)
            else:
                # plain wheel / two-finger scroll = direct pan.
                step = notches * self._WHEEL_PAN_STEP
                horizontal = (
                    event.GetWheelAxis() == wx.MOUSE_WHEEL_HORIZONTAL
                    or event.ShiftDown()
                )
                if horizontal:
                    self._pan_to(self.pan_x - step, self.pan_y)
                else:
                    # wx and opengl y directions disagree, so invert the pan
                    self._pan_to(self.pan_x, self.pan_y - step)
            self.Refresh(False)
            return

        event.Skip()

    def on_gesture_zoom(self, event):
        """Two-finger pinch-zoom, anchored under the gesture centre."""
        # pinch events give cumulative zoom, so track previous value
        if event.IsGestureStart():
            self._gesture_last_scale = 1.0

        cumulative = event.GetZoomFactor()
        factor = cumulative / self._gesture_last_scale
        self._gesture_last_scale = cumulative

        size = self.GetClientSize()
        centre = event.GetPosition()
        # keep the gesture centre fixed while zooming.
        self._zoom_at(centre.x, size.height - centre.y, factor)
        self.Refresh(False)

    def _content_extent(self) -> tuple[float, float]:
        """Return the world-space (width, height) of all rendered traces."""
        monitors = self.monitors.monitors_dictionary
        if not monitors:
            # fake small content size so view maths still has something to use.
            return 400.0, 200.0

        # width depends on longest trace, height depends on monitor count.
        start_x = self._LABEL_AREA_WIDTH + 4.0
        max_cycles = max(
            (self.monitors.get_signal_length(d, p) for d, p in monitors),
            default=0,
        )
        content_w = start_x + max(1, max_cycles) * self._CYCLE_WIDTH + 10.0
        content_h = self._FIRST_LANE_Y + len(monitors) * self._LANE_HEIGHT
        return content_w, content_h

    def _clamp_pan(self) -> None:
        """Constrain panning the way a browser constrains a scrolled page."""
        # compare screen size with zoomed content size.
        size = self.GetClientSize()
        content_w, content_h = self._content_extent()
        margin = self._EDGE_MARGIN

        scaled_w = content_w * self.zoom
        scaled_h = content_h * self.zoom

        if scaled_w > size.width:
            # content wider than canvas, allow scrolling but keep margins.
            self.pan_x = max(size.width - scaled_w - margin, min(margin, self.pan_x))
        else:
            # content fits, pin it near the left.
            self.pan_x = margin

        if scaled_h > size.height:
            # content taller than canvas, allow vertical scrolling.
            self.pan_y = max(size.height - scaled_h - margin, min(margin, self.pan_y))
        else:
            # small trace sets stay top-aligned so the page does not look empty.
            self.pan_y = size.height - scaled_h - margin

    def capture_trace_top_anchor(self) -> float:
        """Return the current screen y-position of the trace-content top edge."""
        # used before monitor changes so the visible top does not jump.
        size = self.GetClientSize()
        if not self.monitors.monitors_dictionary:
            return float(size.height - self._EDGE_MARGIN)

        _, content_h = self._content_extent()
        return self.pan_y + content_h * self.zoom

    def restore_trace_top_anchor(self, anchor_screen_y: float) -> None:
        """Restore the trace-content top edge after monitors are added/removed."""
        # after content height changes, move pan_y to keep same top position.
        _, content_h = self._content_extent()
        self.pan_y = anchor_screen_y - content_h * self.zoom
        self._clamp_pan()

    def _zoom_at(self, screen_x: float, screen_y: float, factor: float) -> None:
        """Scale by ``factor`` while keeping the world point under the cursor fixed."""
        # clamp zoom so user cant zoom into nonsense
        new_zoom = max(self._MIN_ZOOM, min(self._MAX_ZOOM, self.zoom * factor))
        if new_zoom == self.zoom:
            return

        # find world point under cursor before zoom
        world_x = (screen_x - self.pan_x) / self.zoom
        world_y = (screen_y - self.pan_y) / self.zoom
        self.zoom = new_zoom

        # move pan so the same world point stays under cursor after zoom.
        self.pan_x = screen_x - world_x * self.zoom
        self.pan_y = screen_y - world_y * self.zoom
        self._clamp_pan()

    def reset_view(self):
        """Restore the default pan and zoom."""
        # reset camera, then clamp to current content.
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.zoom = 1.0
        self._clamp_pan()
        self.Refresh(False)

    def render_text(self, text: str, x_pos: float, y_pos: float):
        """Draw text at (x_pos, y_pos) using the small 12px bitmap font."""
        # glut gives us quick built-in bitmap text for cycle labels etc.
        GL.glRasterPos2f(x_pos, y_pos)
        for character in text:
            if character == "\n":
                # manually move down on newline.
                y_pos -= 20
                GL.glRasterPos2f(x_pos, y_pos)
            else:
                GLUT.glutBitmapCharacter(GLUT.GLUT_BITMAP_HELVETICA_12, ord(character))  # pyright: ignore[reportAttributeAccessIssue]

    def render_text_large(self, text: str, x_pos: float, y_pos: float):
        """Draw text at (x_pos, y_pos) using the large 18px bitmap font."""
        # same as small text, just a bigger glut font for signal names.
        GL.glRasterPos2f(x_pos, y_pos)
        for character in text:
            if character == "\n":
                # large text needs a bigger line step
                y_pos -= 24
                GL.glRasterPos2f(x_pos, y_pos)
            else:
                GLUT.glutBitmapCharacter(GLUT.GLUT_BITMAP_HELVETICA_18, ord(character))  # pyright: ignore[reportAttributeAccessIssue]
