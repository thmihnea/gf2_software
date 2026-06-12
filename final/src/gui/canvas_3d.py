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

    # the timer ticks faster than the display so a new frame can start the
    # moment the previous one finishes; _TARGET_FRAME_SECONDS gates how often
    # we actually render. a 16ms timer used to beat against the vsync-blocked
    # SwapBuffers on GTK (GLib schedules the next fire only after the handler
    # returns), halving the frame rate to an uneven ~30fps — the lag/jitter.
    _FRAME_TIMER_MS = 4
    _TARGET_FRAME_SECONDS = 0.0145

    # how long look/movement input may stay idle before the frame loop goes
    # dormant (a motion event, key press, or zoom restarts it). the grace
    # period avoids stop/warp churn during slow, deliberate looking.
    _IDLE_STOP_SECONDS = 0.25

    # how often the held-key set is re-synchronised against the physical
    # keyboard state. wx.GetKeyState is a synchronous X server round-trip per
    # key on GTK, so healing every tick (6 keys x 60Hz) visibly cost us frame
    # time; healing a stuck key within a quarter second is just as good.
    _KEY_SYNC_SECONDS = 0.25

    # this is by how much the zoom is amplified when someone
    # zooms in
    _ZOOM_FACTOR_STEP = 1.08

    # minimum distance (in client pixels) the cursor may get to a window edge
    # during free-look before we warp it back to centre. the effective margin
    # grows to a quarter of the window's smaller dimension (see _near_edge) so
    # bigger windows leave more headroom for fast flicks between checks.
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

        # Last polled pointer position (canvas-local). Look deltas are measured
        # between successive polls of the live cursor position, never from
        # motion-event coordinates: event coordinates are stale by however long
        # they queued, so measuring against them raced with pointer warps and
        # produced the phantom deltas / jitter seen on GTK. A position query is
        # answered by the display server after any warp already issued on the
        # same connection, so polled deltas are race-free by construction.
        self._last_pointer: tuple[int, int] | None = None

        # set when a warp has been issued but not yet observed by a poll; the
        # next poll then re-anchors instead of producing a delta, so a warp can
        # never read as camera motion (even if the platform ignored the warp)
        self._awaiting_warp = False

        # instead of updating every time we get dx = 1
        # or dy = 1, accumulate deltas and apply a global
        # move at some point
        self._pending_look = [0.0, 0.0]

        # when the current run of idle (no look/move/zoom) input started; the
        # frame loop stops itself once this exceeds _IDLE_STOP_SECONDS
        self._idle_since: float | None = None

        # when the held-key set was last healed against the physical keyboard
        self._last_key_sync = 0.0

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
        self.Bind(wx.EVT_MOUSE_CAPTURE_LOST, self._on_capture_lost)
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
        # clicking the canvas always reclaims keyboard focus, so Esc keeps
        # working even when another widget (or no widget at all, after a
        # focused control was disabled on GTK) holds the focus
        if event.LeftDown() and wx.Window.FindFocus() is not self:
            self.SetFocus()

        if event.Entering() and not self._paused:
            if wx.Window.FindFocus() is not self:
                self.SetFocus()
            # pin the cursor at the centre and keep events flowing to us even
            # if it momentarily crosses the window edge; the frame loop polls
            # the live position for look deltas from here on
            self._capture_pointer()
            self._warp_to_centre()
            self._start_frame_loop()

        if (event.Moving() or event.Dragging()) and not self._paused:
            position = (event.GetX(), event.GetY())
            # the event's coordinates are only a hint: deltas come from polling
            # the live cursor position in the frame loop, which cannot race
            # with warps the way stale queued event coordinates did on GTK. an
            # event exactly at the centre is almost certainly the echo of our
            # own warp, so it neither restarts the loop nor needs an edge
            # check; anything else wakes the loop, and if it strayed near an
            # edge we take a fresh authoritative poll and re-pin it right away
            # (sub-frame reaction, so fast flicks cannot outrun the recentre).
            if position != self._centre_point():
                if self._near_edge(position):
                    self._poll_look_delta()
                self._start_frame_loop()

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
        """Ask the windowing system to move the cursor back to the centre.

        The warp lands asynchronously, so ``_awaiting_warp`` makes the next
        poll re-anchor on whatever position it reads instead of producing a
        delta. That keeps a warp from ever being read as camera motion, and it
        stays correct even on platforms that ignore warps outright.
        """
        centre = self._centre_point()
        self._awaiting_warp = True
        self.WarpPointer(centre[0], centre[1])

    def _near_edge(self, position: tuple[int, int]) -> bool:
        """Return whether a client-space position has strayed near an edge.

        The margin scales with the window (a quarter of the smaller dimension,
        at least ``_EDGE_MARGIN``, capped at a third so tiny windows keep a
        usable safe zone): the cursor would have to cross it within a single
        mouse event interval to escape, which even violent flicks cannot do.
        """
        size = self.GetClientSize()
        smaller = min(size.width, size.height)
        margin = min(max(self._EDGE_MARGIN, smaller // 4), smaller // 3)
        return (
            position[0] < margin
            or position[1] < margin
            or position[0] > size.width - margin
            or position[1] > size.height - margin
        )

    def _poll_look_delta(self) -> tuple[int, int]:
        """Fold cursor motion since the last poll into the pending look.

        Reads the live pointer position rather than event coordinates: the
        query is answered by the display server after any warp already issued
        on this connection, so the measured delta can never contain a warp
        jump or a stale queued position — the race that caused the phantom
        look kicks on GTK. Re-pins the cursor when it has strayed near an
        edge. Returns the polled client-space position.
        """
        local = self.ScreenToClient(wx.GetMousePosition())
        position = (local.x, local.y)
        if self._awaiting_warp or self._last_pointer is None:
            # first reading after a warp (or with no anchor): re-anchor only
            self._awaiting_warp = False
        else:
            self._pending_look[0] += position[0] - self._last_pointer[0]
            self._pending_look[1] += position[1] - self._last_pointer[1]
        self._last_pointer = position
        if self._near_edge(position):
            self._warp_to_centre()
        return position

    def _capture_pointer(self) -> None:
        """Hide the cursor and route all mouse events to the canvas.

        Hiding and capturing always travel together: every way of (re)entering
        free-look (unpause, mouse re-entry, focus regained after Alt-Tab) must
        leave only the crosshair visible. The cursor is set before the capture
        so the GTK grab inherits the blank cursor.
        """
        self.SetCursor(self._blank_cursor)
        if not self.HasCapture():
            self.CaptureMouse()

    def _release_pointer(self) -> None:
        """Show the cursor and give the mouse back to the rest of the GUI."""
        self.SetCursor(wx.NullCursor)
        if self.HasCapture():
            self.ReleaseMouse()

    def _set_paused(self, paused: bool) -> None:
        """Apply a new cursor-capture pause state."""
        if paused == self._paused:
            return
        self._paused = paused
        if paused:
            self._release_pointer()
            self._keys_down.clear()
            self._pending_look[0] = 0.0
            self._pending_look[1] = 0.0
            self._last_pointer = None
            self._stop_frame_loop()
        else:
            if wx.Window.FindFocus() is not self:
                self.SetFocus()
            self._capture_pointer()
            self._warp_to_centre()
            self._start_frame_loop()
        self.Refresh(False)

    def _on_destroy(self, event: wx.WindowDestroyEvent) -> None:
        """Stop the frame loop when the canvas is destroyed."""
        # make sure we only destroy a non-hidden canvas!
        if event.GetEventObject() is self:
            self._release_pointer()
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
            # None lets the first tick render immediately (with dt = 0), so a
            # restart from idle responds within one timer interval
            self._last_frame_time = None
            self._idle_since = None
            self._frame_timer.Start(self._FRAME_TIMER_MS)

    def _stop_frame_loop(self) -> None:
        """Stop continuous movement and rendering."""
        if self._frame_timer.IsRunning():
            self._frame_timer.Stop()
        self._last_frame_time = None
        self._idle_since = None

    def _on_show_for_frames(self, event: wx.ShowEvent) -> None:
        """Start or stop frame updates as the canvas is shown or hidden."""
        self._release_pointer()
        self._stop_frame_loop()
        self._keys_down.clear()
        self._pending_look[0] = 0.0
        self._pending_look[1] = 0.0
        self._last_pointer = None
        self._paused = True
        self.Refresh(False)
        event.Skip()

    def _on_frame_tick(self, _event: wx.TimerEvent) -> None:
        """Poll input, apply it, and paint at a steady display-rate cadence."""
        if self._paused:
            self._stop_frame_loop()
            return

        # the timer ticks faster than the display; only proceed once a frame's
        # worth of time has passed since the last one. this is what keeps the
        # cadence even when SwapBuffers blocks on vsync (GTK), instead of the
        # timer interval and the blocked swap adding up to ~30fps.
        now = time.perf_counter()
        if (
            self._last_frame_time is not None
            and now - self._last_frame_time < self._TARGET_FRAME_SECONDS
        ):
            return
        dt = 0.0 if self._last_frame_time is None else now - self._last_frame_time
        self._last_frame_time = now

        # self-heal stuck movement keys, but only a few times a second:
        # wx.GetKeyState is a server round-trip per key on GTK
        if now - self._last_key_sync >= self._KEY_SYNC_SECONDS:
            self._sync_held_keys()
            self._last_key_sync = now

        # one authoritative cursor poll per frame gives the look delta and
        # re-pins the cursor if it neared an edge
        position = self._poll_look_delta()
        has_look = self._pending_look[0] or self._pending_look[1]
        moved = bool(self._keys_down)

        if not has_look and not moved and not self._needs_render:
            # nothing happening: after a short grace period, pin the (hidden)
            # cursor back at the centre and go dormant to stay idle-cheap. a
            # motion event, key press, or zoom restarts the loop.
            if self._idle_since is None:
                self._idle_since = now
            elif now - self._idle_since >= self._IDLE_STOP_SECONDS:
                if position != self._centre_point() and not self._awaiting_warp:
                    self._warp_to_centre()
                self._stop_frame_loop()
            return
        self._idle_since = None

        if has_look:
            self.camera.look(self._pending_look[0], self._pending_look[1])
            self._pending_look[0] = 0.0
            self._pending_look[1] = 0.0

        if moved:
            self._apply_movement(min(dt, 0.1))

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
        """Release a held movement key.

        The frame loop is left running: it notices the now-idle input on its
        next tick and stops itself after the idle grace period, so a look
        delta arriving alongside the key release is never dropped.
        """
        key = self._movement_key_code(event)
        if key in self._keys_down:
            self._keys_down.discard(key)
        else:
            event.Skip()

    def _on_set_focus(self, event: wx.FocusEvent) -> None:
        """Re-acquire free-look when keyboard focus returns (e.g. Alt-Tab)."""
        # defer until the focus transition settles: grabbing the pointer while
        # the window manager is still mid-switch can fail silently
        wx.CallAfter(self._reacquire_free_look)
        event.Skip()

    def _reacquire_free_look(self) -> None:
        """Restore capture, pinning, and held keys after a focus gain.

        Losing focus (Alt-Tab, another app's popup) releases the mouse capture
        and clears transient input, but nothing used to re-acquire them on the
        way back: the cursor was left uncaptured and unpinned, and look
        tracking misbehaved (XWayland in particular only honours pointer warps
        reliably while the window holds a grab or pointer focus). Re-enter the
        captured state exactly as unpausing does, restoring the invariant
        unpaused + focused => captured + centred.
        """
        if not self or self._paused or wx.Window.FindFocus() is not self:
            return
        self._pending_look[0] = 0.0
        self._pending_look[1] = 0.0
        self._last_pointer = None
        self._sync_held_keys()
        self._capture_pointer()
        self._warp_to_centre()
        self._start_frame_loop()

    def _on_kill_focus(self, event: wx.FocusEvent) -> None:
        """Clear transient input without changing the user's pause state."""
        self._release_pointer()
        self._stop_frame_loop()
        self._keys_down.clear()
        self._pending_look[0] = 0.0
        self._pending_look[1] = 0.0
        self._last_pointer = None
        event.Skip()

    def _on_capture_lost(self, _event: wx.MouseCaptureLostEvent) -> None:
        """Reset transient input when the system revokes our mouse capture."""
        # capture is already gone, so ReleaseMouse must not be called here;
        # just make the cursor visible again
        self.SetCursor(wx.NullCursor)
        self._stop_frame_loop()
        self._keys_down.clear()
        self._pending_look[0] = 0.0
        self._pending_look[1] = 0.0
        self._last_pointer = None
