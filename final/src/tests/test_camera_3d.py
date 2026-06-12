"""Tests for the extracted 3D free-fly camera."""

import numpy as np
import pytest

from gui.camera_3d import FreeFlyCamera
from gui.scene_3d import DEFAULT_SCENE_3D_LAYOUT


@pytest.fixture
def camera():
    """Return a camera using the default waveform scene layout."""
    return FreeFlyCamera(DEFAULT_SCENE_3D_LAYOUT)


def test_camera_basis_is_orthonormal(camera):
    """Camera basis vectors should remain perpendicular unit vectors."""
    forward, right, up = camera.basis()

    assert np.linalg.norm(forward) == pytest.approx(1.0)
    assert np.linalg.norm(right) == pytest.approx(1.0)
    assert np.linalg.norm(up) == pytest.approx(1.0)
    assert np.dot(forward, right) == pytest.approx(0.0, abs=1e-6)
    assert np.dot(forward, up) == pytest.approx(0.0, abs=1e-6)
    assert np.dot(right, up) == pytest.approx(0.0, abs=1e-6)


def test_camera_look_clamps_pitch(camera):
    """Mouse-look should never rotate the camera beyond vertical."""
    camera.look(0.0, -10000.0)
    assert camera.pitch == 89.0

    camera.look(0.0, 20000.0)
    assert camera.pitch == -89.0


def test_camera_zoom_clamps_field_of_view(camera):
    """Zoom should remain within the configured field-of-view limits."""
    camera.zoom(1000.0)
    assert camera.fov == camera._MIN_FOV

    camera.zoom(0.0001)
    assert camera.fov == camera._MAX_FOV


def test_camera_movement_is_horizontal_and_normalised(camera):
    """Forward movement should stay level and use a fixed movement speed."""
    start = camera.eye.copy()
    camera.move(forward_amount=1.0, right_amount=0.0, up_amount=0.0, dt=0.5)
    movement = camera.eye - start

    assert movement[1] == pytest.approx(0.0)
    assert np.linalg.norm(movement) == pytest.approx(camera._MOVE_SPEED * 0.5)


def test_camera_movement_is_confined_to_padded_bounds(camera):
    """With bounds set, the eye cannot fly beyond the trace box plus the limit."""
    min_corner = np.array([0.0, 0.0, 0.0])
    max_corner = np.array([10.0, 10.0, 10.0])
    camera.set_bounds(min_corner, max_corner)
    limit = camera._layout.camera_bounds_limit

    # fly hard towards +X/+Y for a long time
    for _ in range(1000):
        camera.move(forward_amount=0.0, right_amount=1.0, up_amount=1.0, dt=0.1)

    assert camera.eye[0] <= max_corner[0] + limit + 1e-3
    assert camera.eye[1] <= max_corner[1] + limit + 1e-3
    assert camera.eye[2] <= max_corner[2] + limit + 1e-3
    assert camera.eye[0] >= min_corner[0] - limit - 1e-3
    assert camera.eye[1] >= min_corner[1] - limit - 1e-3
    assert camera.eye[2] >= min_corner[2] - limit - 1e-3


def test_camera_default_bounds_are_a_cube_around_spawn(camera):
    """With no traces, the eye is confined to a LIMIT-sided cube about spawn."""
    camera.set_bounds(None, None)
    limit = camera._layout.camera_bounds_limit
    spawn = camera._spawn_eye()
    half = limit * 0.5

    # fly hard in every direction in turn; the eye must stay within the cube
    for forward, right, up in (
        (1.0, 1.0, 1.0),
        (-1.0, -1.0, -1.0),
    ):
        for _ in range(1000):
            camera.move(forward, right, up, dt=0.1)
        assert np.all(camera.eye <= spawn + half + 1e-3)
        assert np.all(camera.eye >= spawn - half - 1e-3)


def test_camera_reset_restores_initial_state(camera):
    """Reset should restore position, direction, and zoom."""
    initial_eye = camera.eye.copy()
    initial_yaw = camera.yaw
    initial_pitch = camera.pitch

    camera.look(100.0, 100.0)
    camera.zoom(2.0)
    camera.move(1.0, 1.0, 1.0, 0.5)
    camera.reset()

    assert camera.eye == pytest.approx(initial_eye)
    assert camera.yaw == pytest.approx(initial_yaw)
    assert camera.pitch == pytest.approx(initial_pitch)
    assert camera.fov == 45.0
