"""Perspective (3D) waveform canvas used by the main GUI.

This canvas renders exactly the same monitor traces as the flat 2D
:class:`gui.canvas.MyGLCanvas`, but extruded into three dimensions: every
monitored signal becomes a ribbon that runs along the X axis (time / cycles),
rises and falls in Y (logic level) and the lanes are stacked along the Z axis.

It deliberately shares the GUI's ``signal_order`` list so that the per‑signal
colours assigned in 2D (the "trace colouring trick") are reused unchanged here:
each ribbon, its floor and its label are tinted with the same colour the lane
has in the flat view.

The camera is an orbit camera: dragging rotates the scene about its centre,
Shift‑drag (or right‑drag) pans, and the scroll wheel zooms.  Movement is
accumulated into a rotation matrix so the controls stay intuitive from any
angle.

Classes
-------
MyGLCanvas3D - handles all 3D drawing operations and camera control.
"""

from __future__ import annotations

import math

import numpy as np
import wx
import wx.glcanvas as wxcanvas
from OpenGL import GL, GLU

from gui.font_renderer import FontRenderer
from gui.gui_messages import GuiTranslator
from gui.theme import CANVAS_BG_FLOAT
from simulation.devices import Devices
from simulation.monitors import Monitors


class MyGLCanvas3D(wxcanvas.GLCanvas):
    """Handle all 3D drawing operations and orbit-camera events.

    Parameters
    ----------
    parent: parent window.
    devices: instance of the devices.Devices() class.
    monitors: instance of the monitors.Monitors() class.
    i18n: translator used for on-canvas text.

    The canvas does not own the list of signals to draw; the GUI passes its
    ``signal_order`` in via :meth:`set_signal_order` so both the 2D and 3D
    canvases stay in lockstep and share signal colours.

    Public methods
    --------------
    set_signal_order(self, signal_order): Point at the GUI's shared lane list.
    set_backend(self, devices, monitors): Swap the simulation backend (reload).
    reset_view(self): Restore the default camera framing.
    render(self): Draw the visible monitor ribbons.
    on_paint(self, event): Handle paint events.
    on_size(self, event): Handle resize events.
    on_mouse(self, event): Handle orbit / pan / zoom events.
    """

    # --- World layout constants (1 unit == 1 cycle-ish in world space) -------
    _CYCLE_WIDTH: float = 8.0  # X span of one clock cycle
    _LEVEL_HEIGHT: float = 7.0  # Y rise between LOW and HIGH
    _RIBBON_DEPTH: float = 4.0  # Z thickness of a waveform ribbon
    _LANE_SPACING: float = 14.0  # Z distance between adjacent lanes
    _FLOOR_OVERHANG: float = 3.0  # how far the lane floor extends past edges

    # --- Camera constants ----------------------------------------------------
    _MIN_DISTANCE: float = 60.0
    _MAX_DISTANCE: float = 4000.0
    _DEFAULT_PITCH: float = 22.0  # degrees, looking slightly down
    _DEFAULT_YAW: float = -28.0  # degrees, three-quarter view
    _ZOOM_STEP: float = 1.12
    _PAN_SPEED: float = 1.4

    def __init__(
        self,
        parent: wx.Window,
        devices: Devices,
        monitors: Monitors,
        i18n: GuiTranslator,
    ):
        """Initialise canvas properties and the orbit camera."""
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
        self.i18n: GuiTranslator = i18n
        self.devices = devices
        self.monitors = monitors

        # OpenGL context / state.
        self.init = False
        self.context = wxcanvas.GLContext(self)
        self._gl_ready = False
        self.font_renderer: FontRenderer | None = None
        self._last_scale_factor = self.content_scale_factor

        # Shared lane list; the GUI assigns its own list here so colours match.
        self.signal_order: list[dict] = []

        # --- Orbit camera state ---------------------------------------------
        # We accumulate rotation into a matrix (like the legacy boilerplate)
        # so dragging always feels natural regardless of current orientation.
        self.scene_rotate = np.identity(4, "f")
        self._distance = 360.0  # distance from camera to scene centre
        self._pan_x = 0.0  # screen-space pan, world units
        self._pan_y = 0.0
        self._view_framed = False  # auto-frame once on first real paint

        # Mouse drag bookkeeping.
        self._last_mouse_x = 0
        self._last_mouse_y = 0
        self._dragging = False

        # Bind events.
        self.Bind(wx.EVT_PAINT, self.on_paint)
        self.Bind(wx.EVT_SIZE, self.on_size)
        self.Bind(wx.EVT_MOUSE_EVENTS, self.on_mouse)
        self.Bind(wx.EVT_MOUSE_CAPTURE_LOST, self._on_capture_lost)

        # Apply a pleasant default three-quarter orientation.
        self._set_default_orientation()

    # ── Public configuration ────────────────────────────────────────────────
    @property
    def content_scale_factor(self) -> float:
        """Multiplier from logical to physical pixels (1.0 on normal displays)."""
        return self.GetContentScaleFactor()

    def set_signal_order(self, signal_order: list[dict]) -> None:
        """Point the canvas at the GUI's shared lane list (same colours as 2D)."""
        self.signal_order = signal_order
        self._view_framed = False
        if self._gl_ready:
            self.Refresh(False)

    def set_backend(self, devices: Devices, monitors: Monitors) -> None:
        """Swap in a freshly built backend after a circuit reload."""
        self.devices = devices
        self.monitors = monitors
        self._view_framed = False
        if self._gl_ready:
            self.Refresh(False)

    def reset_view(self) -> None:
        """Restore the default camera framing and orientation."""
        self._set_default_orientation()
        self._pan_x = 0.0
        self._pan_y = 0.0
        self._view_framed = False
        self.Refresh(False)

    def invalidate_trace_cache(self, *_args, **_kwargs) -> None:
        """No path cache in 3D; accept the call so the GUI can stay uniform."""
        # The 3D canvas rebuilds geometry every frame, so nothing to clear.

    def scroll_to_end(self, *_args, **_kwargs) -> None:
        """No-op: the 3D camera always frames the whole scene."""

    # ── Camera helpers ───────────────────────────────────────────────────────
    def _set_default_orientation(self) -> None:
        """Reset the rotation matrix to the default three-quarter view."""
        self.scene_rotate = np.identity(4, "f")
        # Apply pitch (about X) then yaw (about Y) once, into the matrix.
        self._rotate_scene(self._DEFAULT_PITCH, 1.0, 0.0, 0.0)
        self._rotate_scene(self._DEFAULT_YAW, 0.0, 1.0, 0.0)

    def _rotate_scene(self, angle_deg: float, ax: float, ay: float, az: float) -> None:
        """Pre-multiply the accumulated rotation matrix by a new rotation.

        Uses an offscreen modelview multiply so the resulting matrix behaves
        the same way the legacy canvas accumulated drag rotations.
        """
        if angle_deg == 0.0:
            return
        self.SetCurrent(self.context)
        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glPushMatrix()
        GL.glLoadIdentity()
        GL.glRotatef(angle_deg, ax, ay, az)
        GL.glMultMatrixf(self.scene_rotate)
        self.scene_rotate = GL.glGetFloatv(GL.GL_MODELVIEW_MATRIX)
        GL.glPopMatrix()

    def _scene_centre_and_span(self) -> tuple[tuple[float, float, float], float]:
        """Return the world-space centre of the content and its bounding span."""
        n_lanes = max(1, len(self.signal_order))
        max_cycles = 1
        for trace in self.signal_order:
            length = self.monitors.get_signal_length(trace["dev_id"], trace["port_id"])
            if length > max_cycles:
                max_cycles = length

        total_x = max_cycles * self._CYCLE_WIDTH
        total_z = n_lanes * self._LANE_SPACING
        centre = (total_x * 0.5, self._LEVEL_HEIGHT * 0.5, total_z * 0.5)
        span = max(total_x, total_z, self._LEVEL_HEIGHT * 4.0)
        return centre, span

    def _auto_frame(self) -> None:
        """Pick a camera distance that fits the whole scene comfortably."""
        _, span = self._scene_centre_and_span()
        # Fit the span into the 45-degree field of view, with breathing room.
        self._distance = max(
            self._MIN_DISTANCE,
            min(self._MAX_DISTANCE, span * 1.25 + 80.0),
        )
        self._view_framed = True

    # ── GL setup ─────────────────────────────────────────────────────────────
    def init_gl(self) -> None:
        """Configure and initialise the OpenGL context for 3D rendering."""
        self.SetCurrent(self.context)
        size = self.GetClientSize()
        scale = self.content_scale_factor
        width = max(1, int(size.width * scale))
        height = max(1, int(size.height * scale))

        GL.glViewport(0, 0, width, height)

        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glLoadIdentity()
        aspect = width / float(height)
        GLU.gluPerspective(45.0, aspect, 1.0, 10000.0)
        GL.glMatrixMode(GL.GL_MODELVIEW)

        GL.glClearColor(*CANVAS_BG_FLOAT, 1.0)
        GL.glEnable(GL.GL_DEPTH_TEST)
        GL.glDepthFunc(GL.GL_LEQUAL)
        GL.glEnable(GL.GL_BLEND)
        GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)
        GL.glShadeModel(GL.GL_SMOOTH)

        # Simple two-light setup so the ribbons read as solid 3D shapes.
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
            self._last_scale_factor = self.content_scale_factor

        self.init = True

    def _ensure_font_for_scale(self) -> None:
        """Rebuild the font atlas if the display DPI changed."""
        if self.content_scale_factor != self._last_scale_factor:
            if self.font_renderer:
                self.font_renderer.destroy()
            self.font_renderer = FontRenderer(scale_factor=self.content_scale_factor)
            self._last_scale_factor = self.content_scale_factor

    # ── Rendering ────────────────────────────────────────────────────────────
    def render(self) -> None:
        """Draw every monitor ribbon under the current camera transform."""
        if not self._gl_ready:
            return
        self.SetCurrent(self.context)
        if not self.init:
            self.init_gl()
        if not self.init:
            return
        self._ensure_font_for_scale()

        if not self._view_framed:
            self._auto_frame()

        GL.glClear(GL.GL_COLOR_BUFFER_BIT | GL.GL_DEPTH_BUFFER_BIT)

        self._apply_camera()

        if self.signal_order:
            for idx, trace in enumerate(self.signal_order):
                self._draw_lane(idx, trace)

        GL.glFlush()
        self.SwapBuffers()

    def _apply_camera(self) -> None:
        """Set the modelview matrix from the orbit-camera state."""
        centre, _ = self._scene_centre_and_span()
        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glLoadIdentity()
        # Pull the camera back from the scene, then apply user pan.
        GL.glTranslatef(self._pan_x, self._pan_y, -self._distance)
        # Apply accumulated orbit rotation about the scene centre.
        GL.glMultMatrixf(self.scene_rotate)
        GL.glTranslatef(-centre[0], -centre[1], -centre[2])

    def _draw_lane(self, idx: int, trace: dict) -> None:
        """Draw one monitor lane: its floor, waveform ribbon and label."""
        colour = trace["color"]
        device_id = trace["dev_id"]
        port_id = trace["port_id"]
        values = self.monitors.get_signal_trace(device_id, port_id)
        n = len(values)

        z0 = idx * self._LANE_SPACING
        z_front = z0 - self._RIBBON_DEPTH * 0.5
        z_back = z0 + self._RIBBON_DEPTH * 0.5

        span_cycles = max(1, n)
        lane_len = span_cycles * self._CYCLE_WIDTH

        # Lane floor: a faint tinted slab grounding the ribbon.
        self._draw_floor(z0, lane_len, colour)
        self._draw_cycle_grid(z0, n, colour)

        if n:
            self._draw_ribbon(values, z_front, z_back, colour)

        # Billboard the signal name at the lane's start.
        name = trace.get("name") or self.devices.get_signal_name(device_id, port_id)
        if name and self.font_renderer is not None:
            self._draw_billboard_label(name, -6.0, self._LEVEL_HEIGHT + 6.0, z0, colour)

    def _draw_floor(
        self, z0: float, lane_len: float, colour: tuple[float, float, float]
    ) -> None:
        """Draw the faint tinted slab beneath a lane's waveform."""
        oh = self._FLOOR_OVERHANG
        half = self._LANE_SPACING * 0.42
        GL.glDisable(GL.GL_LIGHTING)
        GL.glColor4f(colour[0], colour[1], colour[2], 0.10)
        GL.glBegin(GL.GL_QUADS)
        GL.glVertex3f(-oh, -1.5, z0 - half)
        GL.glVertex3f(lane_len + oh, -1.5, z0 - half)
        GL.glVertex3f(lane_len + oh, -1.5, z0 + half)
        GL.glVertex3f(-oh, -1.5, z0 + half)
        GL.glEnd()
        # Outline the slab in the lane colour for a clean edge.
        GL.glColor4f(colour[0], colour[1], colour[2], 0.30)
        GL.glLineWidth(1.0)
        GL.glBegin(GL.GL_LINE_LOOP)
        GL.glVertex3f(-oh, -1.5, z0 - half)
        GL.glVertex3f(lane_len + oh, -1.5, z0 - half)
        GL.glVertex3f(lane_len + oh, -1.5, z0 + half)
        GL.glVertex3f(-oh, -1.5, z0 + half)
        GL.glEnd()
        GL.glEnable(GL.GL_LIGHTING)

    def _draw_cycle_grid(
        self, z0: float, n_cycles: int, colour: tuple[float, float, float]
    ) -> None:
        """Draw faint cycle dividers on the lane floor."""
        if n_cycles <= 0:
            return
        half = self._LANE_SPACING * 0.42
        GL.glDisable(GL.GL_LIGHTING)
        GL.glColor4f(colour[0], colour[1], colour[2], 0.16)
        GL.glLineWidth(1.0)
        GL.glBegin(GL.GL_LINES)
        for cycle in range(n_cycles + 1):
            x = cycle * self._CYCLE_WIDTH
            GL.glVertex3f(x, -1.45, z0 - half)
            GL.glVertex3f(x, -1.45, z0 + half)
        GL.glEnd()
        GL.glEnable(GL.GL_LIGHTING)

    def _level_y(self, signal: int) -> tuple[float, float] | None:
        """Return (y_start, y_end) for a signal value, or None if blank."""
        d = self.devices
        low_y = 0.0
        high_y = self._LEVEL_HEIGHT
        if signal == d.HIGH:
            return high_y, high_y
        if signal == d.LOW:
            return low_y, low_y
        if signal == d.RISING:
            return low_y, high_y
        if signal == d.FALLING:
            return high_y, low_y
        return None  # BLANK / unknown

    def _draw_ribbon(
        self,
        values: list[int],
        z_front: float,
        z_back: float,
        colour: tuple[float, float, float],
    ) -> None:
        """Extrude the HIGH/LOW/edge waveform into a solid 3D ribbon.

        The waveform's top edge is drawn as a quad strip with depth in Z so it
        reads as a solid coloured band, exactly tracking the same level/edge
        logic the 2D builder uses.
        """
        cw = self._CYCLE_WIDTH

        # Build the (x, y) polyline of the top edge, breaking on blanks.
        segments: list[list[tuple[float, float]]] = []
        current: list[tuple[float, float]] = []
        prev_y: float | None = None

        for i, signal in enumerate(values):
            levels = self._level_y(signal)
            x = i * cw
            x_next = x + cw
            if levels is None:
                if current:
                    segments.append(current)
                    current = []
                prev_y = None
                continue
            y_start, y_end = levels
            if prev_y is not None and prev_y != y_start:
                current.append((x, prev_y))
                current.append((x, y_start))
            elif not current:
                current.append((x, y_start))
            if y_start != y_end:
                current.append((x, y_start))
                current.append((x, y_end))
            current.append((x_next, y_end))
            prev_y = y_end
        if current:
            segments.append(current)

        bright = (
            min(1.0, colour[0] * 0.55 + 0.30),
            min(1.0, colour[1] * 0.55 + 0.30),
            min(1.0, colour[2] * 0.55 + 0.30),
        )

        # Solid ribbon: a quad strip following the top edge, given Z thickness.
        for seg in segments:
            if len(seg) < 2:
                continue
            GL.glColor4f(*colour, 1.0)
            GL.glBegin(GL.GL_QUAD_STRIP)
            for x, y in seg:
                GL.glNormal3f(0.0, 0.0, -1.0)
                GL.glVertex3f(x, y, z_front)
                GL.glVertex3f(x, y, z_back)
            GL.glEnd()

            # A brighter crest line on top makes the edge pop.
            GL.glDisable(GL.GL_LIGHTING)
            GL.glColor4f(*bright, 1.0)
            GL.glLineWidth(2.5)
            GL.glBegin(GL.GL_LINE_STRIP)
            for x, y in seg:
                GL.glVertex3f(x, y + 0.05, (z_front + z_back) * 0.5)
            GL.glEnd()
            GL.glEnable(GL.GL_LIGHTING)

    def _draw_billboard_label(
        self,
        text: str,
        x: float,
        y: float,
        z: float,
        colour: tuple[float, float, float],
    ) -> None:
        """Draw a screen-facing text label anchored at a world position.

        We strip the camera rotation so the text always faces the viewer, then
        reuse the shared :class:`FontRenderer` (the same one the 2D canvas uses)
        for crisp, DPI-aware glyphs.
        """
        if self.font_renderer is None:
            return

        GL.glPushMatrix()
        # Move to the anchor in world space (camera transform already applied).
        GL.glTranslatef(x, y, z)
        # Cancel the orbit rotation so the quad faces the camera.
        billboard = np.array(self.scene_rotate, dtype="f").reshape(4, 4)
        rot = np.identity(4, "f")
        rot[:3, :3] = billboard[:3, :3].T
        GL.glMultMatrixf(rot)
        # Scale the (pixel-sized) font into world units.
        label_scale = 0.18
        GL.glScalef(label_scale, label_scale, label_scale)

        GL.glDisable(GL.GL_LIGHTING)
        GL.glDisable(GL.GL_DEPTH_TEST)
        GL.glColor4f(*colour, 1.0)
        self.font_renderer.draw_text(text, 0.0, 0.0, "large")
        GL.glEnable(GL.GL_DEPTH_TEST)
        GL.glEnable(GL.GL_LIGHTING)
        GL.glPopMatrix()

    # ── wx event handlers ────────────────────────────────────────────────────
    def on_paint(self, _event) -> None:
        """Handle the paint event."""
        # Skip all OpenGL work while hidden (e.g. when the 2D view is active)
        # so only the visible canvas ever renders.
        if not self.IsShownOnScreen():
            return
        if not self._gl_ready:
            self._gl_ready = True
            self.init_gl()
        self.render()

    def on_size(self, event) -> None:
        """Handle the canvas resize event."""
        if not self._gl_ready:
            event.Skip()
            return
        self.SetCurrent(self.context)
        self.init_gl()
        self.Refresh(False)
        event.Skip()

    def on_mouse(self, event: wx.MouseEvent) -> None:
        """Orbit (drag), pan (Shift/right drag) and zoom (wheel)."""
        self.SetCurrent(self.context)

        if event.ButtonDown():
            self._last_mouse_x = event.GetX()
            self._last_mouse_y = event.GetY()
            self._dragging = True
            if not self.HasCapture():
                self.CaptureMouse()

        if event.ButtonUp():
            self._dragging = False
            if self.HasCapture():
                self.ReleaseMouse()

        if event.Dragging() and self._dragging:
            dx = event.GetX() - self._last_mouse_x
            dy = event.GetY() - self._last_mouse_y

            panning = (
                event.RightIsDown()
                or event.MiddleIsDown()
                or (event.LeftIsDown() and event.ShiftDown())
            )
            if panning:
                # Pan speed scales with distance so it feels consistent.
                factor = self._PAN_SPEED * self._distance / 600.0
                self._pan_x += dx * factor
                self._pan_y -= dy * factor
            elif event.LeftIsDown():
                # Orbit: vertical drag pitches, horizontal drag yaws.
                angle = math.sqrt(dx * dx + dy * dy)
                if angle > 0.0:
                    self._rotate_scene(angle, dy, dx, 0.0)

            self._last_mouse_x = event.GetX()
            self._last_mouse_y = event.GetY()
            self.Refresh(False)

        rotation = event.GetWheelRotation()
        delta = event.GetWheelDelta()
        if rotation != 0 and delta != 0:
            notches = rotation / delta
            self._distance /= self._ZOOM_STEP**notches
            self._distance = max(
                self._MIN_DISTANCE, min(self._MAX_DISTANCE, self._distance)
            )
            self.Refresh(False)

    def _on_capture_lost(self, _event) -> None:
        """Reset drag state if the OS revokes the mouse capture."""
        self._dragging = False
