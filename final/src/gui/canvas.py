"""OpenGL waveform canvas used by the main GUI."""

import wx
import wx.glcanvas as wxcanvas
from OpenGL import GL

from gui.cursor_info import CursorInfo
from gui.font_renderer import FontRenderer
from gui.gui_messages import GuiMessage, GuiTranslator
from gui.hover_tooltip import HoverTooltip
from gui.lane_reorderer import LaneReorderer
from gui.pulse_animator import PulseAnimator
from gui.theme import CANVAS_BG_FLOAT, COLOUR_LOG_BACKGROUND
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
            font_renderer=self.font_renderer,  # pyright: ignore[reportArgumentType]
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
        # In focus flag
        self._app_is_active = True
        # Cursor info popup
        self.cursor_a: float | None = None
        self.cursor_b: float | None = None
        self._cursor_info = CursorInfo(self, COLOUR_LOG_BACKGROUND)
        self._drag_cursor: str | None = None  # 'A', 'B', or None
        self._cursor_hit_threshold = 7.0  # screen pixels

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

        # fingerprint of the last label-layout pass (names + font scale) so
        # render() only re-measures when something actually changed
        self._label_layout_key: tuple | None = None

        # binds events
        self.Bind(wx.EVT_PAINT, self.on_paint)
        self.Bind(wx.EVT_SIZE, self.on_size)
        self.Bind(wx.EVT_MOUSE_EVENTS, self.on_mouse)
        self.Bind(wx.EVT_MOUSE_CAPTURE_LOST, self._on_capture_lost)
        self.Bind(wx.EVT_MOTION, self.on_motion)
        self.Bind(wx.EVT_LEAVE_WINDOW, self._on_leave)
        self.Bind(wx.EVT_KILL_FOCUS, lambda _e: self.tooltip.hide())
        self.Bind(wx.EVT_SIZE, self._on_resize_for_popup)
        self.Bind(wx.EVT_WINDOW_DESTROY, self._on_destroy)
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
        GL.glClearColor(*CANVAS_BG_FLOAT, 1.0)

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
        self._rebuild_signal_order()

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

        # adapt the label column to the current monitor names before drawing
        self._update_label_layout()

        # clear old frame and set up camera transform
        GL.glClear(GL.GL_COLOR_BUFFER_BIT)
        self.viewport.apply_transform()
        self.renderer.draw(
            self.animator.phase,
            signal_order=self.signal_order,  # pyright: ignore[reportArgumentType]
            devices=self.devices,
            monitors=self.monitors,
            drag_index=self.lane_reorderer.drag_index,
            draw_pulse=not self._sim_running,
            cursor_a=self.cursor_a,
            cursor_b=self.cursor_b,
        )
        # swap back buffer to screen.
        self.SwapBuffers()
        if not self._app_is_active:
            self._cursor_info.hide()
            self.tooltip.hide()
            self._last_mouse_screen = None
            return
        # Update cursor info popup
        start_x = self.builder.LABEL_AREA_WIDTH + 4.0
        cycle_w = self.builder.CYCLE_WIDTH

        text_a = ""
        text_b = ""
        text_delta = ""

        if self.cursor_a is not None:
            cycle_a = int(round((self.cursor_a - start_x) / cycle_w)) + 1
            text_a = self.i18n.get(GuiMessage.CURSOR_A_LABEL, cycle=cycle_a)

        if self.cursor_b is not None:
            cycle_b = int(round((self.cursor_b - start_x) / cycle_w)) + 1
            text_b = self.i18n.get(GuiMessage.CURSOR_B_LABEL, cycle=cycle_b)
            if self.cursor_a is not None:
                cycle_a = int(round((self.cursor_a - start_x) / cycle_w)) + 1
                delta = abs(cycle_b - cycle_a)
                text_delta = self.i18n.get(GuiMessage.CURSOR_DELTA_LABEL, delta=delta)

        if text_a or text_b:
            self._cursor_info.show(text_a, text_b, text_delta)
        else:
            self._cursor_info.hide()

        # update tooltip position
        self._update_tooltip_from_last_position()

    def invalidate_trace_cache(self, device_id=None, port_id=None):
        """Clear cached trace paths. Pass device_id+port_id to clear one lane."""
        self.builder.invalidate(device_id, port_id)
        self.renderer.invalidate_static_cache()

    def _on_destroy(self, event: wx.WindowDestroyEvent) -> None:
        """Release cached OpenGL resources when the canvas is destroyed."""
        # SetCurrent asserts on a hidden GL canvas (e.g. the 2D view is hidden
        # while the 3D view is active). When hidden we cannot make the context
        # current, but it is being torn down anyway so the driver frees it.
        if event.GetEventObject() is self and self._gl_ready and self.IsShownOnScreen():
            self.SetCurrent(self.context)
            self.renderer.dispose()
            if self.font_renderer is not None:
                self.font_renderer.destroy()
        event.Skip()

    def _on_capture_lost(self, _event):
        """Reset pan state when the OS revokes mouse capture."""
        self.viewport.cancel_pan()

    def on_paint(self, _event):
        """Handle the paint event."""
        # Skip all OpenGL work while hidden (e.g. when the 3D view is active)
        # so only the visible canvas ever renders.
        if not self.IsShownOnScreen():
            return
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
        # The hidden canvas (e.g. the 2D view while the 3D view is active) still
        # receives resize events, but SetCurrent asserts on a hidden GL canvas
        # and the GL work would be wasted. Defer it until the canvas is shown.
        if not self.IsShownOnScreen():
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
            self.cursor_a = None
            self.cursor_b = None
            self._drag_cursor = None
            self.Refresh(False)
            return

        if event.LeftDown():
            if event.ControlDown():
                self._place_cursor_at(event.GetX(), event.GetY(), "A")
                return
            if event.ShiftDown():
                self._place_cursor_at(event.GetX(), event.GetY(), "B")
                return
            # Check if we are on a cursor, drag if so
            hit = self._find_cursor_at(event.GetX(), event.GetY())
            if hit is not None:
                self._drag_cursor = hit
                return
            # Try to start a lane drag; if it succeeds, skip panning.
            if self.lane_reorderer.on_left_down(event.GetX(), event.GetY()):
                return
            # Otherwise, let the viewport start a pan.
            self._viewport_handle_mouse(event)
            return

        if event.Dragging() and self.lane_reorderer.drag_index is not None:
            self.lane_reorderer.on_motion(event.GetX(), event.GetY())
            return

        if event.Dragging() and self._drag_cursor is not None:
            self._update_drag_cursor(event.GetX(), event.GetY())
            return

        if event.LeftUp():
            if self._drag_cursor is not None:
                self._drag_cursor = None
                self.Refresh(False)
                return
            if self.lane_reorderer.on_left_up(event.GetX(), event.GetY()):
                return
            self._viewport_handle_mouse(event)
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
        device_id = trace_info["dev_id"]  # pyright: ignore[reportArgumentType, reportCallIssue]
        port_id = trace_info["port_id"]  # pyright: ignore[reportCallIssue, reportArgumentType]

        value, cycle = self._signal_value_at(device_id, port_id, world_x)
        signal_name = self.devices.get_signal_name(device_id, port_id)
        if value is None or signal_name is None:
            self.tooltip.hide()
            event.Skip()
            return

        cycle_str = self.i18n.get(GuiMessage.TOOLTIP_CYCLE, cycle=cycle + 1)
        value_str = self.i18n.get(GuiMessage.TOOLTIP_VALUE, value=value)
        tip_text = f"{signal_name}\n{cycle_str}\n{value_str}"
        self.tooltip.show(event.GetPosition(), tip_text)
        event.Skip()

    def _on_leave(self, event: wx.MouseEvent):
        """Hide the tooltip when the mouse leaves the canvas."""
        self.tooltip.hide()
        self._last_mouse_screen = None
        event.Skip()

    def hide_floating_overlays(self) -> None:
        """Hide the cursor popup and hover tooltip."""
        self._cursor_info.hide()
        self.tooltip.hide()

    def _get_signal_order(self):
        return self.signal_order

    def _set_signal_order(self, new_order):
        # mutate the list to share the ordering
        self.signal_order[:] = new_order
        self.invalidate_trace_cache()
        self.Refresh(False)

    def clear_signal_order(self) -> None:
        """Throw away all lanes and their state (order, colours).

        Used on reload so the rebuilt circuit starts from a clean slate
        instead of inheriting the previous session's lane reordering. The
        list is cleared in place because the 3D canvas shares this same
        list object; rebinding it here would desync the two views.
        """
        self.signal_order[:] = []
        self._colour_counter = 0
        self.invalidate_trace_cache()

    def _rebuild_signal_order(self) -> None:
        """Reconcile the signal order with the current monitors, in place.

        This used to throw the list away and rebuild it from the monitors
        dictionary every call, which silently discarded any lane reordering the
        user had done — and ``on_size`` re-runs it on every resize/show, so just
        toggling to the 3D view and back wiped the order. Instead we keep the
        existing lanes in their current (possibly reordered) positions, drop any
        whose monitor has gone away, and append only genuinely new monitors.

        The list is edited in place because the 3D canvas shares this same list
        object; rebinding it here would desync the two views.
        """
        current_monitors = set(self.monitors.monitors_dictionary.keys())

        # keep existing lanes in their current order, minus any whose monitor
        # has been removed from the backend
        kept = [
            item
            for item in self.signal_order
            if (item["dev_id"], item["port_id"]) in current_monitors  # pyright: ignore[reportCallIssue, reportArgumentType]
        ]
        self.signal_order[:] = kept

        # append monitors we are not already showing, in dictionary order
        for dev_id, port_id in list(self.monitors.monitors_dictionary.keys()):
            self._add_to_signal_order(dev_id, port_id)

        self.invalidate_trace_cache()

    def _add_to_signal_order(self, device_id: int, port_id: int | None) -> None:
        """Append a newly added monitor to the display order."""
        if any(
            item["dev_id"] == device_id and item["port_id"] == port_id  # pyright: ignore[reportCallIssue, reportArgumentType]
            for item in self.signal_order
        ):
            return

        name = self.devices.get_signal_name(device_id, port_id)
        if name is None:
            # Skip monitors whose device/port no longer resolves to a name.
            return
        color = self._TRACE_COLOURS[self._colour_counter % len(self._TRACE_COLOURS)]
        self._colour_counter += 1
        max_label_w = self.builder.LABEL_AREA_WIDTH - 16
        display_name, display_size = self._format_signal_label(name, max_label_w)

        self.signal_order.append(
            {  # pyright: ignore[reportArgumentType]
                "dev_id": device_id,
                "port_id": port_id,
                "name": name,
                "color": color,
                "display_name": display_name,
                "display_size": display_size,
            }
        )

        self.invalidate_trace_cache()
        self.Refresh(False)

    def _remove_from_signal_order(self, device_id: int, port_id: int | None) -> None:
        """Remove a monitor from the display order."""
        self.signal_order = [
            item
            for item in self.signal_order
            if not (item["dev_id"] == device_id and item["port_id"] == port_id)  # pyright: ignore[reportCallIssue, reportArgumentType]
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
                dev_id = trace["dev_id"]  # pyright: ignore[reportCallIssue, reportArgumentType]
                port_id = trace["port_id"]  # pyright: ignore[reportCallIssue, reportArgumentType]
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
        device_id = trace_info["dev_id"]  # pyright: ignore[reportCallIssue, reportArgumentType]
        port_id = trace_info["port_id"]  # pyright: ignore[reportCallIssue, reportArgumentType]

        value, cycle = self._signal_value_at(device_id, port_id, world_x)
        signal_name = self.devices.get_signal_name(device_id, port_id)
        if value is None or signal_name is None:
            self.tooltip.hide()
            return

        cycle_str = self.i18n.get(GuiMessage.TOOLTIP_CYCLE, cycle=cycle + 1)
        value_str = self.i18n.get(GuiMessage.TOOLTIP_VALUE, value=value)
        tip_text = f"{signal_name}\n{cycle_str}\n{value_str}"
        # Update text
        self.tooltip.show(self._last_mouse_screen, tip_text)

    def scroll_to_end(self):
        """Pan horizontally so the rightmost edge of the content is visible."""
        if not self.signal_order:
            return
        content_w, _ = self._content_extent()
        canvas_w = self.GetClientSize().width
        margin = ViewportController.EDGE_MARGIN
        zoom = self.viewport.zoom
        desired_pan_x = canvas_w - zoom * (content_w + margin)
        self.viewport.pan_x = desired_pan_x
        self.viewport.clamp()

    def _place_cursor_at(self, screen_x: int, screen_y: int, which: str) -> None:
        """Snap cursor 'A' or 'B' to the nearest cycle at screen position."""
        canvas_h = self.GetClientSize().height
        world_x, _ = self.viewport.world_from_screen(screen_x, canvas_h - screen_y)

        start_x = self.builder.LABEL_AREA_WIDTH + 4.0
        cycle_w = self.builder.CYCLE_WIDTH

        # Only place cursor if we have trace data
        max_cycles = 0
        for trace in self.signal_order:
            length = self.monitors.get_signal_length(trace["dev_id"], trace["port_id"])  # pyright: ignore[reportCallIssue, reportArgumentType]
            if length > max_cycles:
                max_cycles = length

        if max_cycles > 0 and world_x >= start_x:
            raw_cycle = (world_x - start_x) / cycle_w
            cycle = max(0, min(max_cycles - 1, int(round(raw_cycle))))
            snapped_x = start_x + cycle * cycle_w
            if which == "A":
                self.cursor_a = snapped_x
            else:
                self.cursor_b = snapped_x
            self.Refresh(False)

    def set_app_active(self, active: bool):
        """Update focus state and hide overlays when losing focus."""
        self._app_is_active = active
        if not active:
            self.tooltip.hide()
            self._cursor_info.hide()
            self._last_mouse_screen = None
        self.Refresh(False)

    def _on_resize_for_popup(self, event):
        """Force the cursor popup to reposition when the canvas resizes."""
        event.Skip()
        if self.cursor_a is not None or self.cursor_b is not None:
            self._cursor_info.reposition()

    def _find_cursor_at(self, screen_x: int, screen_y: int) -> str | None:
        """Return 'A' or 'B' if the screen point is close to a cursor, else None."""
        canvas_h = self.GetClientSize().height
        world_x, _ = self.viewport.world_from_screen(screen_x, canvas_h - screen_y)

        # Convert threshold from screen pixels to world units
        threshold_world = self._cursor_hit_threshold / self.viewport.zoom

        for cursor_name, cursor_x in [("A", self.cursor_a), ("B", self.cursor_b)]:
            if cursor_x is not None and abs(world_x - cursor_x) <= threshold_world:
                return cursor_name
        return None

    def _update_drag_cursor(self, screen_x: int, screen_y: int) -> None:
        """Move the currently dragged cursor to the snapped cycle position."""
        if self._drag_cursor is not None:
            self._place_cursor_at(screen_x, screen_y, self._drag_cursor)

    def _format_signal_label(self, full_name: str, max_width: float) -> tuple[str, str]:
        """Return (display_string, size_tag) that fits within max_width."""
        if self.font_renderer is None:
            return full_name, "large"
        if self.font_renderer._measure_text_width(full_name, "large") <= max_width:
            return full_name, "large"
        if self.font_renderer._measure_text_width(full_name, "small") <= max_width:
            return full_name, "small"
        truncated = self.font_renderer.truncate_text_to_width(
            full_name,
            max_width,
            "small",
        )
        return truncated, "small"

    def _update_label_layout(self) -> None:
        """Size the label column to fit the longest monitor name.

        The column used to be a fixed 126 world units, so even moderately
        long names were cut to '...'. Instead, grow (or shrink) it to the
        widest full name plus padding, capped at ``MAX_LABEL_AREA_WIDTH``;
        only names that still cannot fit at the cap fall back to the small
        font and, as a last resort, an ellipsis. Re-measuring also re-formats
        every label, which fixes lanes added before the font renderer
        existed and previously kept their unmeasured labels forever.
        """
        if self.font_renderer is None:
            return
        names = [item["name"] for item in self.signal_order]  # pyright: ignore[reportCallIssue, reportArgumentType]
        key = (tuple(names), self._last_scale_factor)
        if key == self._label_layout_key:
            return
        self._label_layout_key = key

        widest = max(
            (self.font_renderer.measure_text_width(name, "large") for name in names),
            default=0.0,
        )
        builder = self.builder
        # labels draw at x=10 with a 6-unit gap to the column edge (the
        # existing "- 16" formatting margin), plus a little slack
        new_width = min(
            max(builder.DEFAULT_LABEL_AREA_WIDTH, widest + 18.0),
            builder.MAX_LABEL_AREA_WIDTH,
        )
        if new_width != builder.LABEL_AREA_WIDTH:
            # traces, cached paths, and cycle cursors are all anchored at the
            # column's right edge, so move the cursors with it and rebuild
            delta = new_width - builder.LABEL_AREA_WIDTH
            builder.LABEL_AREA_WIDTH = new_width
            if self.cursor_a is not None:
                self.cursor_a += delta
            if self.cursor_b is not None:
                self.cursor_b += delta
            self.invalidate_trace_cache()
            self.viewport.clamp()

        max_label_w = builder.LABEL_AREA_WIDTH - 16
        for item in self.signal_order:
            name = item["name"]  # pyright: ignore[reportCallIssue, reportArgumentType]
            display_name, display_size = self._format_signal_label(name, max_label_w)
            item["display_name"] = display_name  # pyright: ignore[reportCallIssue, reportArgumentType]
            item["display_size"] = display_size  # pyright: ignore[reportCallIssue, reportArgumentType]
