"""OpenGL waveform canvas used by the main GUI."""

import wx
import wx.glcanvas as wxcanvas
from OpenGL import GL, GLUT

from gui.gui_messages import GuiTranslator
from gui.trace_geometry import TraceGeometryBuilder
from gui.viewport import ViewportController
from gui.waveform_renderer import WaveformRenderer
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

    # animate pulse
    _PULSE_TIMER_MS: int = 33
    _PULSE_SPEED: float = 18.0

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
        self.renderer = WaveformRenderer(devices, monitors, self.viewport, self.builder)

        # pulse is just the little moving glow along traces.
        self._pulse_phase = 0.0
        self._pulse_timer = wx.Timer(self)

        # binds events as per usual
        self.Bind(wx.EVT_PAINT, self.on_paint)
        self.Bind(wx.EVT_SIZE, self.on_size)
        self.Bind(wx.EVT_MOUSE_EVENTS, self.on_mouse)
        self.Bind(wx.EVT_MOUSE_CAPTURE_LOST, self._on_capture_lost)
        self.Bind(wx.EVT_TIMER, self._on_pulse_timer, self._pulse_timer)
        self.Bind(wx.EVT_WINDOW_DESTROY, self._on_destroy)
        self.Bind(wx.EVT_SHOW, self._on_show)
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
        self.SetCurrent(self.context)
        GL.glDrawBuffer(GL.GL_BACK)

        # clear colour is the canvas background. viewport matches wx size.
        w = max(1, size.width)
        h = max(1, size.height)
        GL.glClearColor(*self.renderer.CANVAS_BG, 1.0)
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
        self.viewport.apply_transform()
        self.renderer.draw(self._pulse_phase)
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

    def _on_show(self, event) -> None:
        """Sync pulse timer when visibility changes."""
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
        self.builder.invalidate(device_id, port_id)

    def _on_destroy(self, event):
        """Stop the decorative pulse timer when the canvas is destroyed."""
        # timers can fire after controls die, so stop it here
        if event.GetEventObject() is self and self._pulse_timer.IsRunning():
            self._pulse_timer.Stop()
        event.Skip()

    def _on_capture_lost(self, _event):
        """Reset pan state when the OS revokes mouse capture."""
        self.viewport.cancel_pan()

    def on_paint(self, _event):
        """Handle the paint event."""
        if not self._gl_ready:
            self._gl_ready = True
            self.init_gl()
            self.viewport.clamp()
            self._sync_pulse_timer()
        self.render()

    def on_size(self, event):
        """Handle the canvas resize event."""
        if not self._gl_ready:
            event.Skip()
            return
        self.SetCurrent(self.context)
        self.init_gl()
        self.viewport.clamp()
        self.Refresh(False)
        event.Skip()

    def on_mouse(self, event):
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
