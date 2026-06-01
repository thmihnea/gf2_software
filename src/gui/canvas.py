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
        self.SetCurrent(self.context)

        # build viewport controls
        self.viewport = ViewportController(
            get_content_extent_cb=self._content_extent,
            request_refresh_cb=lambda: self.Refresh(False),
            get_canvas_size_cb=lambda: (
                self.GetClientSize().width,
                self.GetClientSize().height,
            ),
        )

        self.builder = TraceGeometryBuilder(devices, monitors)
        self.font_renderer = None
        self._last_scale_factor = self.content_scale_factor
        self.renderer = WaveformRenderer(
            devices,
            monitors,
            self.viewport,
            self.builder,
            font_renderer=self.font_renderer,
            scale_factor=self.content_scale_factor,
        )
        self.animator = PulseAnimator(self, monitors)
        self.tooltip = HoverTooltip(self)
        self.lane_reorderer = LaneReorderer(
            builder=self.builder,
            viewport=self.viewport,
            get_signal_order_cb=self._get_signal_order,
            set_signal_order_cb=self._set_signal_order,
            request_refresh_cb=lambda: self.Refresh(False),
            get_canvas_height_cb=lambda: self.GetClientSize().height,
        )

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
            drag_index=self.lane_reorderer.drag_index,
        )
        # swap back buffer to screen.
        self.SwapBuffers()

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
            self.animator.sync()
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
        return self.builder.compute_content_extent()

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

        device_id, port_id = keys[idx]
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
        self.signal_order = list(self.monitors.monitors_dictionary.keys())
        self.invalidate_trace_cache()

    def _add_to_signal_order(self, device_id: int, port_id: int | None) -> None:
        """Append a newly added monitor to the display order."""
        key = (device_id, port_id)
        if key not in self.signal_order:
            self.signal_order.append(key)
            self.invalidate_trace_cache()
            self.Refresh(False)

    def _remove_from_signal_order(self, device_id: int, port_id: int | None) -> None:
        """Remove a monitor from the display order."""
        key = (device_id, port_id)
        if key in self.signal_order:
            self.signal_order.remove(key)
            self.invalidate_trace_cache()
            self.Refresh(False)
