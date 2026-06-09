"""
This file implements a camera.

The camera may be controlled just like in Minecraft. In fact,
this is where the inspiration is taken from. This choice
was taken because if we go for the orbit type of camera,
then it becomes very difficult to use at extremely
large trace sizes, which this avoids.
"""

from __future__ import annotations

import math

import numpy as np
from OpenGL import GL

from gui.scene_3d import Scene3DLayout


class FreeFlyCamera:
    """Manage camera position, orientation, zoom, and movement."""

    # defaults for the camera. may be
    # changed easily whenever required.
    # min pitch and max pitch control
    # how far up and down we can look
    _MIN_PITCH = -89.0
    _MAX_PITCH = 89.0

    # default field of view.
    _DEFAULT_FOV = 45.0

    # min and max fov.
    _MIN_FOV = 30.0
    _MAX_FOV = 100.0

    # how fast camera looks around when someone moves mouse,
    # and also how much someone can move by default when
    # lying.
    _LOOK_SPEED = 0.15
    _MOVE_SPEED = 100.0

    def __init__(self, layout: Scene3DLayout) -> None:
        """Initialise a camera using the scene's dimensions."""
        self._layout = layout
        # eye is the camera position
        self._eye = np.zeros(3, dtype="f")

        # yaw represents horizonta angle left-right
        self._yaw = 0.0

        # pitch is vertical angle up-down
        self._pitch = 0.0

        # field of view
        self._fov = self._DEFAULT_FOV

        # axis-aligned box the eye is confined to, as (min_corner, max_corner)
        # world-space points. stays None until the scene reports its trace
        # bounds, so an unconfigured camera flies freely.
        self._bounds: tuple[np.ndarray, np.ndarray] | None = None
        self.reset()

    @property
    def eye(self) -> np.ndarray:
        """Return the camera eye position."""
        return self._eye

    @property
    def yaw(self) -> float:
        """Return the horizontal look angle in degrees."""
        return self._yaw

    @property
    def pitch(self) -> float:
        """Return the vertical look angle in degrees."""
        return self._pitch

    @property
    def fov(self) -> float:
        """Return the vertical field of view in degrees."""
        return self._fov

    def _spawn_eye(self) -> np.ndarray:
        """Return the default spawn position, chosen to frame the scene nicely."""
        layout = self._layout
        return np.array(
            [
                -6.0 * layout.cycle_width,
                5.0 * layout.level_height,
                -3.0 * layout.lane_spacing,
            ],
            dtype="f",
        )

    def reset(self) -> None:
        """Restore the default position, direction, and field of view."""
        layout = self._layout

        # set the FOV to the default
        self._fov = self._DEFAULT_FOV

        # this is the default position of the camera,
        # coordinates are just chosen to give a decent
        # enough start
        self._eye = self._spawn_eye()

        # where should the camera look at by default
        target = np.array(
            [
                10.0 * layout.cycle_width,
                layout.level_height * 0.5,
                1.5 * layout.lane_spacing,
            ],
            dtype="f",
        )
        self._aim_at(target)

    def set_bounds(
        self,
        min_corner: np.ndarray | None,
        max_corner: np.ndarray | None,
    ) -> None:
        """Confine the eye to the traces' bounding box grown by ``LIMIT``.

        ``min_corner``/``max_corner`` are the world-space extent of all traces.
        We pad them by ``camera_bounds_limit`` on every side so the user keeps a
        margin around the scene but cannot fly off to infinity. Passing ``None``
        (no traces loaded) falls back to a ``LIMIT``-sided cube centred on the
        spawn position, so the camera is still confined to a sensible region.
        """
        limit = self._layout.camera_bounds_limit
        if min_corner is None or max_corner is None:
            # no traces: a cube of side LIMIT centred where we spawn
            centre = self._spawn_eye()
            half = limit * 0.5
            self._bounds = (centre - half, centre + half)
            self._clamp_eye()
            return
        self._bounds = (
            np.asarray(min_corner, dtype="f") - limit,
            np.asarray(max_corner, dtype="f") + limit,
        )
        self._clamp_eye()

    def basis(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Return the forward, right, and up unit vectors."""
        # this is something i had to fight last year at Apple a lot
        # when handling raytracing
        # you need three vectors to describe a scene: basically
        # forward that is where you look at, world_up which points upwards from your
        # eye, and then right which points to the right.
        # taken from:
        # https://gamedev.stackexchange.com/questions/190054/how-to-calculate-the-forward-up-right-vectors-using-the-rotation-angles
        yaw = math.radians(self._yaw)
        pitch = math.radians(self._pitch)
        cos_pitch = math.cos(pitch)

        # compute forward and normalise
        forward = np.array(
            [
                cos_pitch * math.cos(yaw),
                math.sin(pitch),
                cos_pitch * math.sin(yaw),
            ],
            dtype="f",
        )
        forward /= max(1e-6, np.linalg.norm(forward))

        # this uses the convention that 'y' means up, which
        # is equivalent to opengl
        world_up = np.array([0.0, 1.0, 0.0], dtype="f")

        # now right and normalise
        right = np.cross(forward, world_up)
        right /= max(1e-6, np.linalg.norm(right))

        # the camera up is right CROSS PRODUCT forward
        # (this obviously makes sense, its perpendicular to their plane)
        up = np.cross(right, forward)
        return forward, right, up

    def look(self, dx_pixels: float, dy_pixels: float) -> None:
        """Rotate the camera from a mouse movement in pixels."""
        self._yaw = (self._yaw + dx_pixels * self._LOOK_SPEED) % 360.0
        self._pitch -= dy_pixels * self._LOOK_SPEED
        self._pitch = max(self._MIN_PITCH, min(self._MAX_PITCH, self._pitch))

    def zoom(self, factor: float) -> None:
        """Change field of view, where a factor above one zooms in."""
        if factor <= 0.0:
            return
        self._fov = max(self._MIN_FOV, min(self._MAX_FOV, self._fov / factor))

    def move(
        self,
        forward_amount: float,
        right_amount: float,
        up_amount: float,
        dt: float,
    ) -> None:
        """Move in the requested directions for one time step."""
        if dt <= 0.0:
            return

        forward, right, _ = self.basis()
        flat_forward = np.array([forward[0], 0.0, forward[2]], dtype="f")
        forward_norm = np.linalg.norm(flat_forward)
        flat_forward = flat_forward / forward_norm if forward_norm > 1e-6 else forward
        flat_right = np.array([right[0], 0.0, right[2]], dtype="f")
        right_norm = np.linalg.norm(flat_right)
        flat_right = flat_right / right_norm if right_norm > 1e-6 else right
        world_up = np.array([0.0, 1.0, 0.0], dtype="f")

        movement = (
            flat_forward * forward_amount
            + flat_right * right_amount
            + world_up * up_amount
        )
        movement_norm = np.linalg.norm(movement)
        if movement_norm > 1e-6:
            distance = self._MOVE_SPEED * dt
            self._eye = self._eye + (movement / movement_norm) * distance
            self._clamp_eye()

    def apply(self, width: int, height: int) -> None:
        """Apply the perspective projection and view transform to OpenGL."""
        safe_width = max(1, width)
        safe_height = max(1, height)
        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glLoadIdentity()
        self._set_perspective(
            self._fov,
            safe_width / float(safe_height),
            1.0,
            20000.0,
        )

        forward, right, up = self.basis()
        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glLoadIdentity()
        self._look_at(forward, right, up)

    def _set_perspective(
        self, fov_y: float, aspect: float, near: float, far: float
    ) -> None:
        """Set a perspective projection without depending on GLU.

        Equivalent to ``gluPerspective`` but built from the core
        ``glFrustum`` so it works even when libGLU is unavailable.
        """
        top = near * math.tan(math.radians(fov_y) * 0.5)
        right = top * aspect
        GL.glFrustum(-right, right, -top, top, near, far)

    def _look_at(self, forward: np.ndarray, right: np.ndarray, up: np.ndarray) -> None:
        """Apply view transform."""
        # this is taken from the scratchpixel
        # website
        view = np.array(
            [
                [right[0], up[0], -forward[0], 0.0],
                [right[1], up[1], -forward[1], 0.0],
                [right[2], up[2], -forward[2], 0.0],
                [0.0, 0.0, 0.0, 1.0],
            ],
            dtype="f",
        )
        GL.glMultMatrixf(view)
        GL.glTranslatef(
            float(-self._eye[0]),
            float(-self._eye[1]),
            float(-self._eye[2]),
        )

    def _aim_at(self, target: np.ndarray) -> None:
        """Set yaw and pitch to face a world-space target."""
        direction = np.asarray(target, dtype="f") - self._eye
        norm = float(np.linalg.norm(direction))
        if norm < 1e-6:
            return
        direction /= norm
        self._yaw = math.degrees(math.atan2(direction[2], direction[0]))
        self._pitch = math.degrees(math.asin(max(-1.0, min(1.0, direction[1]))))
        self._pitch = max(self._MIN_PITCH, min(self._MAX_PITCH, self._pitch))

    def _clamp_eye(self) -> None:
        """Keep the eye inside the configured flight box, if one is set."""
        if self._bounds is None:
            return
        min_corner, max_corner = self._bounds
        self._eye = np.clip(self._eye, min_corner, max_corner).astype("f")
