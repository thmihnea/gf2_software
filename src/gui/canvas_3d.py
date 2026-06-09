"""3D canvas used by the main GUI.

This creates a different canvas object that then
gets placed inside of the gui.py file.
It features Minecraft-like movement and it builds up
from the provided GUI file.
"""

from __future__ import annotations

import time

import numpy as np
import wx
import wx.glcanvas as wxcanvas
from OpenGL import GL

from gui.camera_3d import FreeFlyCamera
from gui.crosshair_overlay_3d import CrosshairOverlay3D
from gui.font_renderer import FontRenderer
from gui.gui_messages import GuiMessage, GuiTranslator
from gui.pause_overlay_3d import PauseOverlay3D
from gui.scene_3d import DEFAULT_SCENE_3D_LAYOUT
from gui.theme import CANVAS_BG_FLOAT
from gui.trace_pointer_overlay_3d import TracePointerOverlay3D
from gui.waveform_renderer_3d import WaveformRenderer3D
from simulation.devices import Devices
from simulation.monitors import Monitors


class MyGLCanvas3D(wxcanvas.GLCanvas):
    """Coordinate the 3D waveform view and its wx events."""

    # frame timer controls the fps
    # currently set to 60 fps
    _FRAME_TIMER_MS = 16

    # this is by how much the zoom is amplified when someone
    # zooms in
    _ZOOM_FACTOR_STEP = 1.08

    # how close (in client pixels) the cursor may get to a window edge during
    # free-look before we warp it back to centre. large enough that we rarely
    # warp mid-look (keeping motion smooth on GTK) but well clear of the edge so
    # the pointer never escapes the window.
    _EDGE_MARGIN = 80

    # keys to move
    _MOVE_KEYS = {
        ord("W"),
        ord("A"),
        ord("S"),
        ord("D"),
        wx.WXK_SPACE,
        wx.WXK_SHIFT,
    }

    def __init__(
        self,
        parent: wx.Window,
        devices: Devices,
        monitors: Monitors,
        i18n: GuiTranslator,
    ) -> None:
        """Initialise the OpenGL canvas and its components."""
        super().__init__(
            parent,
            -1,
            attribList=[
                wxcanvas.WX_GL_RGBA,
                wxcanvas.WX_GL_DOUBLEBUFFER,
                wxcanvas.WX_GL_DEPTH_SIZE,
                24,
                0,
            ],
        )
        # setup internationalisation and backend
        self.i18n = i18n
        self.devices = devices
        self.monitors = monitors

        # flag as not initialised yet, gather
        # context and font rendered
        self.init = False
        self.context = wxcanvas.GLContext(self)
        self._gl_ready = False
        self.font_renderer: FontRenderer | None = None
        # scale factor is display DPI scale
        self._last_scale_factor = self.content_scale_factor

        # retrieves the default scene layout (these are just params)
        # creates the camera, waveform rendered, the overlay
        # card when the user presses ESC and the signal order list
        self.layout = DEFAULT_SCENE_3D_LAYOUT
        self.camera = FreeFlyCamera(self.layout)
        self.scene_renderer = WaveformRenderer3D(devices, monitors, self.layout)
        self.pause_overlay = PauseOverlay3D()
        self.signal_order: list[dict] = []

        # this is for gesture zoom (macbook trackpad)
        self._gesture_last_scale = 1.0

        # if the cnavas is currently paused
        # (ESC was pressed)
        self._paused = False
        self._blank_cursor = wx.Cursor(wx.CURSOR_BLANK)

        # pressed keys
        self._keys_down: set[int] = set()

        # Last pointer position (canvas-local) used to measure look deltas as
        # the difference between consecutive motion events, rather than from the
        # centre. This is what keeps mouse-look smooth on GTK: we no longer warp
        # on every motion event (which raced with the per-tick recentre and
        # produced phantom deltas / jitter); the tick alone pins the cursor and
        # resets this anchor, so each real motion contributes one clean delta.
        self._last_pointer: tuple[int, int] | None = None

        # instead of updating every time we get dx = 1
        # or dy = 1, accumulate deltas and apply a global
        # move at some point
        self._pending_look = [0.0, 0.0]

        # set when something other than look/movement changed the view (a zoom)
        # so the next frame tick repaints; routing zoom through the loop instead
        # of calling Refresh directly keeps frame pacing even and the zoom fluid.
        self._needs_render = False

        # timer for FPS updates
        self._frame_timer = wx.Timer(self)
        self._last_frame_time: float | None = None
        self.Bind(wx.EVT_TIMER, self._on_frame_tick, self._frame_timer)
        self.Bind(wx.EVT_SHOW, self._on_show_for_frames)

        # if the simulation is running
        self._sim_running = False

        # bind events to our functions
        self.Bind(wx.EVT_PAINT, self.on_paint)
        self.Bind(wx.EVT_SIZE, self.on_size)
        self.Bind(wx.EVT_MOUSE_EVENTS, self.on_mouse)
        self.Bind(wx.EVT_KEY_DOWN, self._on_key_down)
        self.Bind(wx.EVT_KEY_UP, self._on_key_up)
        self.Bind(wx.EVT_SET_FOCUS, self._on_set_focus)
        self.Bind(wx.EVT_KILL_FOCUS, self._on_kill_focus)
        self.Bind(wx.EVT_WINDOW_DESTROY, self._on_destroy)

        # if we have a trackpad, enable these
        try:
            self.EnableTouchEvents(wx.TOUCH_ZOOM_GESTURE)
            self.Bind(wx.EVT_GESTURE_ZOOM, self.on_gesture_zoom)
        except (AttributeError, NotImplementedError):
            pass

    @property
    def content_scale_factor(self) -> float:
        """Return the logical-to-physical pixel multiplier."""
        return self.GetContentScaleFactor()

    def set_signal_order(self, signal_order: list[dict]) -> None:
        """Use the GUI's shared, ordered signal list."""
        # if the provided order doesnt match, invalidate
        if signal_order is not self.signal_order:
            self.scene_renderer.invalidate()
        # then reset
        self.signal_order = signal_order
        if self._gl_ready:
            self.Refresh(False)

    def set_backend(self, devices: Devices, monitors: Monitors) -> None:
        """Replace the simulator backend after a circuit reload."""
        self.devices = devices
        self.monitors = monitors
        self.scene_renderer.set_backend(devices, monitors)
        if self._gl_ready:
            self.Refresh(False)

    def set_simulation_running(self, running: bool) -> None:
        """Track simulation state (kept for API parity with the 2D canvas)."""
        self._sim_running = running

    def start_pulse_fade_in(self) -> None:
        """Perform nothing but we use it on both canvases."""

    def reset_view(self) -> None:
        """Restore the default camera position, direction, and zoom."""
        self.camera.reset()
        self.Refresh(False)

    def invalidate_trace_cache(
        self,
        device_id: int | None = None,
        port_id: int | None = None,
    ) -> None:
        """Invalidate cached static geometry for one lane or the whole scene."""
        self.scene_renderer.invalidate(device_id, port_id)

    def scroll_to_end(self, *_args, **_kwargs) -> None:
        """Accept the 2D canvas scroll hook; the 3D camera is user-controlled."""

    def init_gl(self) -> None:
        """Configure the OpenGL context and renderer resources."""
        self.SetCurrent(self.context)
        width, height = self._physical_size()
        GL.glViewport(0, 0, width, height)
        self.camera.apply(width, height)

        GL.glClearColor(*CANVAS_BG_FLOAT, 1.0)
        GL.glEnable(GL.GL_DEPTH_TEST)
        GL.glDepthFunc(GL.GL_LEQUAL)
        GL.glEnable(GL.GL_BLEND)
        GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)
        GL.glShadeModel(GL.GL_SMOOTH)

        GL.glEnable(GL.GL_LIGHTING)
        GL.glEnable(GL.GL_LIGHT0)
        GL.glEnable(GL.GL_LIGHT1)
        GL.glEnable(GL.GL_COLOR_MATERIAL)
        GL.glColorMaterial(GL.GL_FRONT_AND_BACK, GL.GL_AMBIENT_AND_DIFFUSE)
        GL.glLightModelfv(GL.GL_LIGHT_MODEL_AMBIENT, [0.35, 0.35, 0.42, 1.0])
        GL.glLightfv(GL.GL_LIGHT0, GL.GL_DIFFUSE, [0.85, 0.85, 0.95, 1.0])
        GL.glLightfv(GL.GL_LIGHT0, GL.GL_POSITION, [0.4, 1.0, 0.8, 0.0])
        GL.glLightfv(GL.GL_LIGHT1, GL.GL_DIFFUSE, [0.35, 0.35, 0.45, 1.0])
        GL.glLightfv(GL.GL_LIGHT1, GL.GL_POSITION, [-0.6, 0.4, -0.5, 0.0])
        GL.glEnable(GL.GL_NORMALIZE)

        if self.font_renderer is None:
            self.font_renderer = FontRenderer(scale_factor=self.content_scale_factor)
            self.scene_renderer.set_font_renderer(self.font_renderer)
            self._last_scale_factor = self.content_scale_factor

        self.init = True

    def render(self) -> None:
        """Render the current 3D scene and optional pause overlay."""
        if not self._gl_ready:
            return
        self.SetCurrent(self.context)
        if not self.init:
            self.init_gl()
        if not self.init:
            return
        self._ensure_font_for_scale()

        GL.glClear(GL.GL_COLOR_BUFFER_BIT | GL.GL_DEPTH_BUFFER_BIT)  # pyright: ignore[reportOperatorIssue]
        width, height = self._physical_size()
        self.camera.apply(width, height)

        # draw the signals
        trace_bounds = self.scene_renderer.draw(
            signal_order=self.signal_order,
            camera=self.camera,
        )

        # confine the camera to the traces' extent (plus a margin) so the user
        # cannot fly off to infinity once they leave the scene behind
        self._update_camera_bounds(trace_bounds)

        # if not paused, draw the crosshair
        if not self._paused:
            size = self.GetClientSize()
            CrosshairOverlay3D.draw(size.width, size.height)
            TracePointerOverlay3D.draw(
                size.width,
                size.height,
                self.camera,
                trace_bounds,
            )

        # if paused, draw the overlay card
        if self._paused:
            size = self.GetClientSize()
            self.pause_overlay.draw(
                size.width,
                size.height,
                self.font_renderer,
                self.i18n.get(GuiMessage.PAUSE_3D_TITLE),
                self.i18n.get(GuiMessage.PAUSE_3D_HINT),
            )

        GL.glFlush()
        self.SwapBuffers()

    def on_paint(self, _event) -> None:
        """Handle a canvas paint event."""
        if not self.IsShownOnScreen():
            self._stop_frame_loop()
            return
        if not self._gl_ready:
            self._gl_ready = True
            self.init_gl()
        self.render()

    def on_size(self, event: wx.SizeEvent) -> None:
        """Update only the GL viewport after a canvas resize.

        The persistent GL state (lighting, blend, depth) does not change with
        size, so re-running the full ``init_gl`` on every resize event is what
        made shrinking the window stutter. Only the viewport needs updating; the
        camera projection is reapplied each frame in ``render``. ``Refresh``
        coalesces the repaints wx dispatches during a drag.
        """
        if not self._gl_ready:
            event.Skip()
            return
        if not self.IsShownOnScreen():
            # dont resize if not shown
            event.Skip()
            return
        self.SetCurrent(self.context)
        width, height = self._physical_size()
        GL.glViewport(0, 0, width, height)
        self.Refresh(False)
        event.Skip()

    def on_mouse(self, event: wx.MouseEvent) -> None:
        """Handle mouse-look and Ctrl+scroll zoom."""
        if event.Entering() and not self._paused:
            if wx.Window.FindFocus() is not self:
                self.SetFocus()
            # anchor look-tracking at the centre and pin the cursor there; the
            # frame loop keeps it pinned from here on
            self._warp_to_centre()
            self._last_pointer = self._centre_point()
            self._start_frame_loop()

        if (event.Moving() or event.Dragging()) and not self._paused:
            position = (event.GetX(), event.GetY())
            # measure the look delta against the previous pointer position, not
            # the centre. we deliberately do NOT warp here: warping on every
            # motion event raced with the per-tick recentre and leaked phantom
            # deltas on GTK. accumulate the delta and let the tick pin the cursor
            # once per frame, which also keeps the cursor close enough to centre
            # that the synthetic warp-motion event is a negligible delta.
            if self._last_pointer is not None:
                dx = position[0] - self._last_pointer[0]
                dy = position[1] - self._last_pointer[1]
                if dx or dy:
                    self._pending_look[0] += dx
                    self._pending_look[1] += dy
                    self._start_frame_loop()
            self._last_pointer = position

        rotation = event.GetWheelRotation()
        delta = event.GetWheelDelta()
        if rotation != 0 and delta != 0 and event.ControlDown():
            self.camera.zoom(self._ZOOM_FACTOR_STEP ** (rotation / delta))
            self._request_zoom_render()

    def on_gesture_zoom(self, event: wx.GestureEvent) -> None:
        """Handle a trackpad pinch gesture."""
        if self._paused:
            return
        if event.IsGestureStart():
            self._gesture_last_scale = 1.0
        cumulative = event.GetZoomFactor()  # pyright: ignore[reportAttributeAccessIssue]
        factor = cumulative / self._gesture_last_scale
        self._gesture_last_scale = cumulative
        self.camera.zoom(factor)
        self._request_zoom_render()

    def toggle_pause(self) -> None:
        """Toggle between free-cursor and captured-camera modes."""
        self._set_paused(not self._paused)

    def _physical_size(self) -> tuple[int, int]:
        """Return the canvas dimensions in physical pixels."""
        size = self.GetClientSize()
        scale = self.content_scale_factor
        return (
            max(1, int(size.width * scale)),
            max(1, int(size.height * scale)),
        )

    def _ensure_font_for_scale(self) -> None:
        """Rebuild the font atlas when the display scale changes."""
        if self.content_scale_factor == self._last_scale_factor:
            return
        if self.font_renderer is not None:
            self.font_renderer.destroy()
        self.font_renderer = FontRenderer(scale_factor=self.content_scale_factor)
        self.scene_renderer.set_font_renderer(self.font_renderer)
        self._last_scale_factor = self.content_scale_factor

    def _centre_point(self) -> tuple[int, int]:
        """Return the canvas-local centre point."""
        size = self.GetClientSize()
        return size.width // 2, size.height // 2

    def _request_zoom_render(self) -> None:
        """Schedule a repaint after a zoom, keeping movement responsive.

        While unpaused we route the repaint through the frame loop (set a dirty
        flag and make sure the loop is running) so zoom shares the steady 60fps
        pacing of mouse-look instead of firing its own ad-hoc ``Refresh`` that
        competes with the timer — the cause of the choppy zoom on GTK. While
        paused the loop is stopped, so fall back to a direct refresh.
        """
        self._resume_held_movement()
        if self._paused:
            self.Refresh(False)
            return
        self._needs_render = True
        self._start_frame_loop()

    def _warp_to_centre(self) -> None:
        """Move the cursor back to the mouse-look anchor."""
        centre = self._centre_point()
        # reset the look anchor to the centre so the synthetic motion event this
        # warp produces measures as a zero delta (no phantom look kick on GTK)
        self._last_pointer = centre
        self.WarpPointer(centre[0], centre[1])

    def _recentre_pointer(self) -> None:
        """Recentre the cursor only when it nears a window edge.

        Constantly warping to the exact centre every frame is what made
        mouse-look choppy on GTK: each ``WarpPointer`` is an X round-trip plus a
        synthetic motion event, so doing it 60x/s fought the user's own motion.
        Instead we let the cursor roam freely (clean per-event deltas) and only
        warp it back when it gets within ``_EDGE_MARGIN`` of an edge, i.e. when
        it is actually at risk of leaving the window. During normal looking this
        almost never fires, so the motion stays smooth.
        """
        size = self.GetClientSize()
        local = self.ScreenToClient(wx.GetMousePosition())
        margin = self._EDGE_MARGIN
        if (
            local.x < margin
            or local.y < margin
            or local.x > size.width - margin
            or local.y > size.height - margin
        ):
            self._warp_to_centre()

    def _set_paused(self, paused: bool) -> None:
        """Apply a new cursor-capture pause state."""
        if paused == self._paused:
            return
        self._paused = paused
        if paused:
            self.SetCursor(wx.NullCursor)
            self._keys_down.clear()
            self._pending_look[0] = 0.0
            self._pending_look[1] = 0.0
            self._last_pointer = None
            self._stop_frame_loop()
        else:
            self.SetCursor(self._blank_cursor)
            if wx.Window.FindFocus() is not self:
                self.SetFocus()
            self._warp_to_centre()
            # keep the frame loop alive while unpaused so the per-tick pointer
            # recentre runs even when the user is only looking around (no keys
            # held), which is when the cursor is most likely to escape.
            self._start_frame_loop()
        self.Refresh(False)

    def _on_destroy(self, event: wx.WindowDestroyEvent) -> None:
        """Stop the frame loop when the canvas is destroyed."""
        # make sure we only destroy a non-hidden canvas!
        if event.GetEventObject() is self:
            self._stop_frame_loop()
            if self._gl_ready and self.IsShownOnScreen():
                self.SetCurrent(self.context)
                self.scene_renderer.dispose()
                if self.font_renderer is not None:
                    self.font_renderer.destroy()
        event.Skip()

    def _start_frame_loop(self) -> None:
        """Start continuous movement and rendering."""
        if not self._frame_timer.IsRunning():
            self._last_frame_time = time.perf_counter()
            self._frame_timer.Start(self._FRAME_TIMER_MS)

    def _stop_frame_loop(self) -> None:
        """Stop continuous movement and rendering."""
        if self._frame_timer.IsRunning():
            self._frame_timer.Stop()
        self._last_frame_time = None

    def _on_show_for_frames(self, event: wx.ShowEvent) -> None:
        """Start or stop frame updates as the canvas is shown or hidden."""
        self._stop_frame_loop()
        self._keys_down.clear()
        self._pending_look[0] = 0.0
        self._pending_look[1] = 0.0
        self._last_pointer = None
        self._paused = True
        self.SetCursor(wx.NullCursor)
        self.Refresh(False)
        event.Skip()

    def _on_frame_tick(self, _event: wx.TimerEvent) -> None:
        """Apply accumulated look/movement input and paint one frame."""
        # this it to self heal keys so that we
        # dont have valid pushed down keys
        self._sync_held_keys()
        if self._paused:
            self._stop_frame_loop()
            return

        has_look = self._pending_look[0] or self._pending_look[1]
        moved = bool(self._keys_down)
        # nothing happening: stop the loop to stay idle-cheap. a new motion,
        # key, or zoom restarts it via _start_frame_loop / _request_zoom_render.
        if not has_look and not moved and not self._needs_render:
            self._stop_frame_loop()
            return

        now = time.perf_counter()
        dt = now - self._last_frame_time if self._last_frame_time is not None else 0.0
        self._last_frame_time = now

        # apply the look accumulated from motion events since the last tick,
        # then recentre the cursor only if it neared an edge. doing the look in
        # one batch per frame (rather than re-rendering per motion event) is
        # what makes it smooth on GTK.
        if has_look:
            self.camera.look(self._pending_look[0], self._pending_look[1])
            self._pending_look[0] = 0.0
            self._pending_look[1] = 0.0
        self._recentre_pointer()

        if moved:
            self._apply_movement(max(0.0, min(dt, 0.1)))

        self._needs_render = False
        self.render()

    def _sync_held_keys(self) -> None:
        """Synchronise movement state with the keys physically held."""
        self._keys_down = {key for key in self._MOVE_KEYS if wx.GetKeyState(key)}

    def _resume_held_movement(self) -> None:
        """Resume movement if a zoom or focus event swallowed key events."""
        if self._paused:
            return
        self._sync_held_keys()
        if self._keys_down:
            self._start_frame_loop()

    def _apply_movement(self, dt: float) -> None:
        """Move the camera from the currently held keys."""
        if not self._keys_down:
            return
        # this guards if W,S are pressed at the same time,
        # D,A at the same time, and SPACE,SHIFT at the same time.
        # we basically apply movement in the direction of their delta.
        # this is to guard against bugs
        self.camera.move(
            forward_amount=float(
                (ord("W") in self._keys_down) - (ord("S") in self._keys_down)
            ),
            right_amount=float(
                (ord("D") in self._keys_down) - (ord("A") in self._keys_down)
            ),
            up_amount=float(
                (wx.WXK_SPACE in self._keys_down) - (wx.WXK_SHIFT in self._keys_down)
            ),
            dt=dt,
        )

    def _update_camera_bounds(
        self,
        trace_bounds: list[tuple[np.ndarray, np.ndarray]],
    ) -> None:
        """Confine the camera to the combined extent of all drawn traces.

        Each entry in ``trace_bounds`` is a lane's ``(min_corner, max_corner)``
        in world space; we take the overall min/max across every lane and hand
        that box to the camera, which pads it by its own limit. An empty scene
        passes ``None``, which the camera turns into a default cube around the
        spawn point so the camera is still confined.
        """
        if not trace_bounds:
            self.camera.set_bounds(None, None)
            return
        # get aabb min corner and max corner and cofine it to that
        min_corner = np.min([lo for lo, _ in trace_bounds], axis=0)
        max_corner = np.max([hi for _, hi in trace_bounds], axis=0)
        self.camera.set_bounds(min_corner, max_corner)

    @staticmethod
    def _movement_key_code(event: wx.KeyEvent) -> int:
        """Return a canonical key code even when Ctrl produces a control byte."""
        key = event.GetKeyCode()
        # if we have ctrl + letter, add @ which is 64 ascii
        # to get the actual key value
        # otherwise just return the key
        if event.ControlDown() and 1 <= key <= 26:
            return key + ord("@")
        return key

    def _on_key_down(self, event: wx.KeyEvent) -> None:
        """Record a held movement key, or toggle pause on Esc."""
        key = self._movement_key_code(event)
        # Handle Esc here as well as in the frame's EVT_CHAR_HOOK. On GTK the
        # frame-level char hook is unreliable while this GL canvas holds the
        # keyboard focus (the reported symptom: Esc only dismisses the pause
        # card after clicking the log panel to move focus off the canvas).
        # Toggling directly from the canvas makes Esc work without that detour.
        if key == wx.WXK_ESCAPE:
            self.toggle_pause()
            return
        if key in self._MOVE_KEYS and not self._paused:
            self._keys_down.add(key)
            self._start_frame_loop()
        else:
            event.Skip()

    def _on_key_up(self, event: wx.KeyEvent) -> None:
        """Release a held movement key."""
        key = self._movement_key_code(event)
        if key in self._keys_down:
            self._keys_down.discard(key)
            # only stop if there is also no pending mouse-look to flush, so a
            # look delta accumulated just before this key-up still gets applied
            # on the next tick (mirrors the guard in _on_frame_tick).
            has_look = self._pending_look[0] or self._pending_look[1]
            if not self._keys_down and not has_look:
                self._stop_frame_loop()
        else:
            event.Skip()

    def _on_set_focus(self, event: wx.FocusEvent) -> None:
        """Resume physically held movement keys when focus returns."""
        self._resume_held_movement()
        event.Skip()

    def _on_kill_focus(self, event: wx.FocusEvent) -> None:
        """Clear transient input without changing the user's pause state."""
        self._stop_frame_loop()
        self._keys_down.clear()
        self._pending_look[0] = 0.0
        self._pending_look[1] = 0.0
        self._last_pointer = None
        self.SetCursor(wx.NullCursor)
        event.Skip()
