"""Screen-space direction pointer for off-camera 3D traces."""

from __future__ import annotations

import math

import numpy as np
from OpenGL import GL

from gui.camera_3d import FreeFlyCamera

# so we dont have to redefine 10000 times
Bounds3D = tuple[np.ndarray, np.ndarray]


class TracePointerOverlay3D:
    """Point toward waveform traces when none intersect the camera view."""

    _MARGIN = 28.0
    _ARROW_LENGTH = 14.0
    _ARROW_HALF_WIDTH = 6.0
    _NEAR = 1.0
    _FAR = 20000.0

    @classmethod
    def draw(
        cls,
        width: int,
        height: int,
        camera: FreeFlyCamera,
        trace_bounds: list[Bounds3D],
    ) -> None:
        """Draw a small edge pointer when every trace is off-camera."""
        geometry = cls.pointer_geometry(width, height, camera, trace_bounds)
        if geometry is None:
            return

        tip, left, right = geometry
        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glPushMatrix()
        GL.glLoadIdentity()
        GL.glOrtho(0, max(1, width), max(1, height), 0, -1, 1)
        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glPushMatrix()
        GL.glLoadIdentity()
        GL.glDisable(GL.GL_DEPTH_TEST)
        GL.glDisable(GL.GL_LIGHTING)

        GL.glColor4f(0.72, 0.55, 1.0, 0.9)
        GL.glBegin(GL.GL_TRIANGLES)
        GL.glVertex2f(*tip)
        GL.glVertex2f(*left)
        GL.glVertex2f(*right)
        GL.glEnd()

        GL.glEnable(GL.GL_DEPTH_TEST)
        GL.glEnable(GL.GL_LIGHTING)
        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glPopMatrix()
        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glPopMatrix()

    @classmethod
    def pointer_geometry(
        cls,
        width: int,
        height: int,
        camera: FreeFlyCamera,
        trace_bounds: list[Bounds3D],
    ) -> (
        tuple[
            tuple[float, float],
            tuple[float, float],
            tuple[float, float],
        ]
        | None
    ):
        """Return triangle vertices, or ``None`` when a trace is visible."""
        if not trace_bounds:
            return None

        width = max(1, width)
        height = max(1, height)
        aspect = width / float(height)
        if any(
            cls._bounds_intersect_view(bounds, camera, aspect)
            for bounds in trace_bounds
        ):
            return None

        lower = np.min([bounds[0] for bounds in trace_bounds], axis=0)
        upper = np.max([bounds[1] for bounds in trace_bounds], axis=0)
        target = (lower + upper) * 0.5
        direction = cls._screen_direction(target, camera)

        half_width = max(1.0, width * 0.5 - cls._MARGIN)
        half_height = max(1.0, height * 0.5 - cls._MARGIN)
        scale = min(
            half_width / max(abs(direction[0]), 1e-6),
            half_height / max(abs(direction[1]), 1e-6),
        )
        centre = np.array([width * 0.5, height * 0.5], dtype=float)
        tip = centre + direction * scale
        base = tip - direction * cls._ARROW_LENGTH
        perpendicular = np.array([-direction[1], direction[0]])
        left = base + perpendicular * cls._ARROW_HALF_WIDTH
        right = base - perpendicular * cls._ARROW_HALF_WIDTH
        return tuple(tip), tuple(left), tuple(right)

    @classmethod
    def _bounds_intersect_view(
        cls,
        bounds: Bounds3D,
        camera: FreeFlyCamera,
        aspect: float,
    ) -> bool:
        """Test intersection for an AABB."""
        # taken from the link below
        # https://cgvr.cs.uni-bremen.de/teaching/cg_literatur/lighthouse3d_view_frustum_culling/index.html
        lower, upper = bounds
        corners = np.array(
            [
                [x, y, z]
                for x in (lower[0], upper[0])
                for y in (lower[1], upper[1])
                for z in (lower[2], upper[2])
            ],
            dtype=float,
        )
        forward, right, up = camera.basis()
        relative = corners - camera.eye
        camera_x = relative @ right
        camera_y = relative @ up
        camera_z = relative @ forward
        tan_y = math.tan(math.radians(camera.fov) * 0.5)
        tan_x = tan_y * aspect

        outside = (
            np.all(camera_z < cls._NEAR)
            or np.all(camera_z > cls._FAR)
            or np.all(camera_x < -camera_z * tan_x)
            or np.all(camera_x > camera_z * tan_x)
            or np.all(camera_y < -camera_z * tan_y)
            or np.all(camera_y > camera_z * tan_y)
        )
        return not outside

    @staticmethod
    def _screen_direction(target: np.ndarray, camera: FreeFlyCamera) -> np.ndarray:
        """Return a unit screen-space direction from the centre to a target."""
        forward, right, up = camera.basis()
        relative = target - camera.eye
        direction = np.array(
            [
                float(np.dot(relative, right)),
                float(-np.dot(relative, up)),
            ],
            dtype=float,
        )
        norm = float(np.linalg.norm(direction))
        if norm < 1e-6:
            # A target directly behind the camera has two equally short routes.
            return np.array([1.0, 0.0])
        return direction / norm  # pyright: ignore[reportOperatorIssue]
