"""OpenGL waveform canvas used by the main GUI."""

import wx
import wx.glcanvas as wxcanvas
from OpenGL import GL

from gui.font_renderer import FontRenderer
from gui.gui_messages import GuiTranslator
from gui.hover_tooltip import HoverTooltip
from gui.lane_reorderer import LaneReorderer
from gui.pulse_animator import PulseAnimator
from gui.trace_geometry import TraceGeometryBuilder
from gui.viewport import ViewportController
from gui.waveform_renderer import WaveformRenderer
from simulation.devices import Devices
from simulation.monitors import Monitors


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
        self.init = False
        self.context = wxcanvas.GLContext(self)

        # build controls for modules
        self.viewport = ViewportController(
            get_content_extent_cb=self._content_extent,
            request_refresh_cb=lambda: self.Refresh(False),
            get_canvas_size_cb=lambda: (
                self.GetClientSize().width,
                self.GetClientSize().height,
            ),
        )

        self.builder = TraceGeometryBuilder()
        self.font_renderer = None
        self._last_scale_factor = self.content_scale_factor
        self.renderer = WaveformRenderer(
            self.viewport,
            self.builder,
            font_renderer=self.font_renderer,
            scale_factor=self.content_scale_factor,
        )
        self.animator = PulseAnimator(self)
        self.tooltip = HoverTooltip(self)
        self.lane_reorderer = LaneReorderer(
            builder=self.builder,
            viewport=self.viewport,
            get_signal_order_cb=self._get_signal_order,
            set_signal_order_cb=self._set_signal_order,
            request_refresh_cb=lambda: self.Refresh(False),
            get_canvas_height_cb=lambda: self.GetClientSize().height,
        )

        # get mouse position on screen
        self._last_mouse_screen: wx.Point | None = None
        # Sim running flag
        self._sim_running = False

        # Measurement cursors
        self.cursor_a: float | None = None
        self.cursor_b: float | None = None

        # Cursor info labels
        self._lbl_a = wx.StaticText(self, label="")
        self._lbl_a.SetForegroundColour(wx.Colour(255, 255, 255))  # White
        self._lbl_b = wx.StaticText(self, label="")
        self._lbl_b.SetForegroundColour(wx.Colour(255, 255, 0))  # Yellow
        self._lbl_delta = wx.StaticText(self, label="")
        self._lbl_delta.SetForegroundColour(wx.Colour(200, 200, 200))  # Gray

        for lbl in (self._lbl_a, self._lbl_b, self._lbl_delta):
            lbl.SetBackgroundColour(wx.Colour(0, 0, 0, 0))
            font = self.GetFont()
            font.SetPointSize(font.GetPointSize() + 1)
            font.SetWeight(wx.FONTWEIGHT_BOLD)
            lbl.SetFont(font)

        # colour palette for signals
        self._TRACE_COLOURS = [
            (0.60, 0.40, 1.00),  # violet
            (0.25, 0.78, 0.95),  # cyan
            (0.36, 0.90, 0.68),  # mint
            (1.00, 0.58, 0.36),  # coral
            (0.96, 0.78, 0.32),  # amber
            (0.74, 0.55, 1.00),  # lavender
        ]
        self._colour_counter = 0

        # build ordered signals
        self.signal_order: list[tuple[int, int | None]] = []
        self._rebuild_signal_order()

        # binds events
        self.Bind(wx.EVT_PAINT, self.on_paint)
        self.Bind(wx.EVT_SIZE, self.on_size)
        self.Bind(wx.EVT_MOUSE_EVENTS, self.on_mouse)
        self.Bind(wx.EVT_MOUSE_CAPTURE_LOST, self._on_capture_lost)
        self.Bind(wx.EVT_MOTION, self.on_motion)
        self.Bind(wx.EVT_LEAVE_WINDOW, self._on_leave)
        self._gl_ready = False

        try:
            # trackpads can send pinch zoom. not every platform supports it.
            self.EnableTouchEvents(wx.TOUCH_ZOOM_GESTURE)
            self.Bind(wx.EVT_GESTURE_ZOOM, self.on_gesture_zoom)
        except (AttributeError, NotImplementedError):
            pass

    def init_gl(self):
        """Configure and initialise the OpenGL context."""
        self.SetCurrent(self.context)
        size = self.GetClientSize()
        scale = self.content_scale_factor

        GL.glDrawBuffer(GL.GL_BACK)

        # Use physical pixels
        w = max(1, int(size.width * scale))
        h = max(1, int(size.height * scale))
        GL.glViewport(0, 0, w, h)

        # clear colour is the canvas background. viewport matches wx size.
        GL.glClearColor(*self.renderer.CANVAS_BG, 1.0)

        # make opengl coordinates match screen pixels. bottom-left origin though.
        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glLoadIdentity()
        GL.glOrtho(0, size.width, 0, size.height, -1, 1)
        GL.glMatrixMode(GL.GL_MODELVIEW)

        # alpha blending lets the glow/grid/background be translucent.
        GL.glEnable(GL.GL_BLEND)
        GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)

        # line smoothing was laggy before, so keep basic line rendering.
        GL.glDisable(GL.GL_LINE_SMOOTH)
        self.init = True
        # Create the font renderer once when we know the context is fully ready.
        if self.font_renderer is None:
            self.font_renderer = FontRenderer(scale_factor=self.content_scale_factor)
            self.renderer.font_renderer = self.font_renderer
            self._last_scale_factor = self.content_scale_factor

    @property
    def content_scale_factor(self) -> float:
        """Multiplier from logical to physical pixels (1.0 on normal displays)."""
        return self.GetContentScaleFactor()

    def render(self):
        """Draw every visible trace lane under the current view transform."""
        if not self._gl_ready:
            return
        self.SetCurrent(self.context)
        if not self.init:
            self.init_gl()
        if not self.init:
            return

        self.renderer.scale_factor = self.content_scale_factor
        if self.content_scale_factor != self._last_scale_factor:
            if self.font_renderer:
                self.font_renderer.destroy()
            self.font_renderer = FontRenderer(scale_factor=self.content_scale_factor)
            self.renderer.font_renderer = self.font_renderer
            self._last_scale_factor = self.content_scale_factor

        # clear old frame and set up camera transform
        GL.glClear(GL.GL_COLOR_BUFFER_BIT)
        self.viewport.apply_transform()
        self.renderer.draw(
            self.animator.phase,
            signal_order=self.signal_order,
            devices=self.devices,
            monitors=self.monitors,
            drag_index=self.lane_reorderer.drag_index,
            draw_pulse=not self._sim_running,
            cursor_a=self.cursor_a,
            cursor_b=self.cursor_b,
        )
        # swap back buffer to screen.
        self.SwapBuffers()

        # Compute and show cursor info with colour
        start_x = self.builder.LABEL_AREA_WIDTH + 4.0
        cycle_w = self.builder.CYCLE_WIDTH

        if self.cursor_a is not None:
            cycle_a = int(round((self.cursor_a - start_x) / cycle_w)) + 1
            self._lbl_a.SetLabel(f"A:{cycle_a}")
        else:
            self._lbl_a.SetLabel("")

        if self.cursor_b is not None:
            cycle_b = int(round((self.cursor_b - start_x) / cycle_w)) + 1
            self._lbl_b.SetLabel(f"B:{cycle_b}")
            if self.cursor_a is not None:
                cycle_a = int(round((self.cursor_a - start_x) / cycle_w)) + 1
                delta = abs(cycle_b - cycle_a)
            else:
                delta = 0
            self._lbl_delta.SetLabel(f"Δ{delta}" if self.cursor_a is not None else "")
        else:
            self._lbl_b.SetLabel("")
            self._lbl_delta.SetLabel("")

        # Position labels at top‑right, tight together
        margin = 10
        x = self.GetClientSize().width - margin
        y = margin

        for lbl in (self._lbl_delta, self._lbl_b, self._lbl_a):
            if lbl.GetLabel():
                size = lbl.GetBestSize()
                x -= size.width
                lbl.SetPosition(wx.Point(x, y))
                lbl.Show()
                x -= 6
            else:
                lbl.Hide()

        # update tooltip position
        self._update_tooltip_from_last_position()

    def invalidate_trace_cache(self, device_id=None, port_id=None):
        """Clear cached trace paths. Pass device_id+port_id to clear one lane."""
        self.builder.invalidate(device_id, port_id)

    def _on_capture_lost(self, _event):
        """Reset pan state when the OS revokes mouse capture."""
        self.viewport.cancel_pan()

    def on_paint(self, _event):
        """Handle the paint event."""
        if not self._gl_ready:
            self._gl_ready = True
            self.init_gl()
            self.viewport.clamp()
            has_traces = len(self.signal_order) > 0
            self.animator.sync(has_traces)
        self.render()

    def on_size(self, event):
        """Handle the canvas resize event."""
        if not self._gl_ready:
            event.Skip()
            return
        self.SetCurrent(self.context)
        self.init_gl()
        self.renderer.scale_factor = self.content_scale_factor
        if self.content_scale_factor != self._last_scale_factor:
            if self.font_renderer:
                self.font_renderer.destroy()
            self.font_renderer = FontRenderer(scale_factor=self.content_scale_factor)
            self.renderer.font_renderer = self.font_renderer
            self._last_scale_factor = self.content_scale_factor
        self.viewport.clamp()
        self.Refresh(False)
        event.Skip()

    def on_mouse(self, event):
        """Drag to reorder lanes (left button), or pan/zoom (other buttons / wheel)."""
        if event.RightDown():
            self._handle_right_click(event)
            return

        if event.LeftDown():
            # Try to start a lane drag; if it succeeds, skip panning.
            if self.lane_reorderer.on_left_down(event.GetX(), event.GetY()):
                return
            # Otherwise, let the viewport start a pan.
            self._viewport_handle_mouse(event)
            return

        if event.LeftUp():
            if self.lane_reorderer.on_left_up(event.GetX(), event.GetY()):
                return
            self._viewport_handle_mouse(event)
            return

        if event.Dragging() and self.lane_reorderer.drag_index is not None:
            self.lane_reorderer.on_motion(event.GetX(), event.GetY())
            return

        self._viewport_handle_mouse(event)

    def _viewport_handle_mouse(self, event):
        """Drag to pan; wheel/two-finger scroll to pan; Ctrl+wheel to zoom."""
        canvas_h = self.GetClientSize().height
        if self.viewport.handle_mouse(event, canvas_h):
            self.Refresh(False)
        if not event.Dragging():
            event.Skip()

    def on_gesture_zoom(self, event):
        """Two-finger pinch-zoom, anchored under the gesture centre."""
        canvas_h = self.GetClientSize().height
        if self.viewport.handle_gesture_zoom(event, canvas_h):
            self.Refresh(False)

    def _content_extent(self) -> tuple[float, float]:
        """Return the world-space (width, height) of all rendered traces."""
        return self.builder.compute_content_extent(self.signal_order, self.monitors)

    def reset_view(self):
        """Restore the default pan and zoom."""
        self.viewport.reset()
        self.Refresh(False)

    def capture_trace_top_anchor(self) -> float:
        """Return the current screen y-position of the trace-content top edge."""
        return self.viewport.capture_trace_top_anchor()

    def restore_trace_top_anchor(self, anchor_screen_y: float) -> None:
        """Restore the trace-content top edge after monitors are added/removed."""
        self.viewport.restore_trace_top_anchor(anchor_screen_y)
        self.Refresh(False)

    def _signal_value_at(self, device_id: int, port_id: int | None, world_x: float):
        """Return (logic_value, cycle_index) at world_x, or (None, -1)."""
        values = self.monitors.get_signal_trace(device_id, port_id)
        if not values:
            return None, -1
        start_x = self.builder.LABEL_AREA_WIDTH + 4.0
        cycle = int((world_x - start_x) // self.builder.CYCLE_WIDTH)
        if 0 <= cycle < len(values):
            return values[cycle], cycle
        return None, -1

    def on_motion(self, event: wx.MouseEvent):
        """Show a tooltip with signal info when hovering over a trace."""
        self._last_mouse_screen = event.GetPosition()
        if not self._gl_ready or not self.monitors.monitors_dictionary:
            self.tooltip.hide()
            event.Skip()
            return

        canvas_h = self.GetClientSize().height
        world_x, world_y = self.viewport.world_from_screen(
            event.GetX(), canvas_h - event.GetY()
        )

        keys = self.signal_order
        total = len(keys)
        idx = self.builder.lane_at_world_y(world_y, total)

        if idx is None:
            self.tooltip.hide()
            event.Skip()
            return

        trace_info = keys[idx]
        device_id = trace_info["dev_id"]
        port_id = trace_info["port_id"]

        value, cycle = self._signal_value_at(device_id, port_id, world_x)
        if value is None:
            self.tooltip.hide()
            event.Skip()
            return

        signal_name = self.devices.get_signal_name(device_id, port_id) or "?"
        tip_text = f"{signal_name}\nCycle {cycle + 1}\nValue: {value}"
        self.tooltip.show(event.GetPosition(), tip_text)
        event.Skip()

    def _on_leave(self, event: wx.MouseEvent):
        """Hide the tooltip when the mouse leaves the canvas."""
        self.tooltip.hide()
        event.Skip()

    def _get_signal_order(self):
        return self.signal_order

    def _set_signal_order(self, new_order):
        self.signal_order = new_order
        self.invalidate_trace_cache()
        self.Refresh(False)

    def _rebuild_signal_order(self) -> None:
        """One-time build of the signal order from the monitors dictionary."""
        old_order = list(self.signal_order)

        self.signal_order = []
        self._colour_counter = 0

        for old_trace in old_order:
            dev_id = old_trace["dev_id"]
            port_id = old_trace["port_id"]

            # Check if this device still exists in the newly parsed text file
            if self.devices.get_device(dev_id) is not None:
                self.monitors.make_monitor(dev_id, port_id)

                self.signal_order.append(old_trace)
                self._colour_counter += 1

        # Add new monitors defined in text file
        for dev_id, port_id in list(self.monitors.monitors_dictionary.keys()):
            if not any(
                item["dev_id"] == dev_id and item["port_id"] == port_id
                for item in self.signal_order
            ):
                self._add_to_signal_order(dev_id, port_id)

        self.invalidate_trace_cache()

    def _add_to_signal_order(self, device_id: int, port_id: int | None) -> None:
        """Append a newly added monitor to the display order."""
        if any(
            item["dev_id"] == device_id and item["port_id"] == port_id
            for item in self.signal_order
        ):
            return

        name = self.devices.get_signal_name(device_id, port_id) or "?"
        color = self._TRACE_COLOURS[self._colour_counter % len(self._TRACE_COLOURS)]
        self._colour_counter += 1

        self.signal_order.append(
            {"dev_id": device_id, "port_id": port_id, "name": name, "color": color}
        )

        self.invalidate_trace_cache()
        self.Refresh(False)

    def _remove_from_signal_order(self, device_id: int, port_id: int | None) -> None:
        """Remove a monitor from the display order."""
        self.signal_order = [
            item
            for item in self.signal_order
            if not (item["dev_id"] == device_id and item["port_id"] == port_id)
        ]
        self.invalidate_trace_cache()
        self.Refresh(False)

    def set_simulation_running(self, running: bool):
        """Set the simulation state to be running and snapshot lanes."""
        self._sim_running = running
        if running:
            # snapshot the current lane width (in world pixels) for every monitor
            self._frozen_lane_widths = {}
            for trace in self.signal_order:
                dev_id = trace["dev_id"]
                port_id = trace["port_id"]
                values = self.monitors.get_signal_trace(dev_id, port_id)
                n = len(values)
                lane_w = (
                    (n * self.builder.CYCLE_WIDTH)
                    if n
                    else self.builder.CYCLE_WIDTH * 2
                )
                self._frozen_lane_widths[(dev_id, port_id)] = lane_w
        else:
            self._frozen_lane_widths = None

    def _update_tooltip_from_last_position(self):
        """Re-evaluate the tooltip after the viewport has changed."""
        if self._last_mouse_screen is None:
            return
        canvas_h = self.GetClientSize().height
        # Convert the stored screen position to world coordinates
        world_x, world_y = self.viewport.world_from_screen(
            self._last_mouse_screen.x, canvas_h - self._last_mouse_screen.y
        )

        keys = self.signal_order
        total = len(keys)
        idx = self.builder.lane_at_world_y(world_y, total)

        if idx is None:
            self.tooltip.hide()
            return

        trace_info = keys[idx]
        device_id = trace_info["dev_id"]
        port_id = trace_info["port_id"]

        value, cycle = self._signal_value_at(device_id, port_id, world_x)
        if value is None:
            self.tooltip.hide()
            return

        signal_name = self.devices.get_signal_name(device_id, port_id) or "?"
        tip_text = f"{signal_name}\nCycle {cycle + 1}\nValue: {value}"
        # Update text
        self.tooltip.show(self._last_mouse_screen, tip_text)

    def scroll_to_end(self):
        """Pan horizontally so the rightmost edge of the content is visible."""
        if not self.signal_order:
            return
        content_w, _ = self._content_extent()
        canvas_w = self.GetClientSize().width
        margin = ViewportController._EDGE_MARGIN
        zoom = self.viewport.zoom
        desired_pan_x = canvas_w - zoom * (content_w + margin)
        self.viewport.pan_x = desired_pan_x
        self.viewport.clamp()

    def _handle_right_click(self, event):
        """Place or clear measurement cursors with right-click."""
        if not self._gl_ready:
            return

        canvas_h = self.GetClientSize().height
        # Convert screen position to world
        world_x, world_y = self.viewport.world_from_screen(
            event.GetX(), canvas_h - event.GetY()
        )

        # Snap world_x to the nearest cycle boundary
        start_x = self.builder.LABEL_AREA_WIDTH + 4.0
        cycle_w = self.builder.CYCLE_WIDTH
        # Clamp to valid cycle range (currently allows placing beyond data)
        if world_x >= start_x:
            cycle = int(round((world_x - start_x) / cycle_w))
            snapped_x = start_x + cycle * cycle_w
        else:
            # No cursor placed
            return

        # First right-click places A, second places B, third clears both.
        if self.cursor_a is None:
            self.cursor_a = snapped_x
        elif self.cursor_b is None:
            self.cursor_b = snapped_x
        else:
            self.cursor_a = None
            self.cursor_b = None

        self.Refresh(False)
