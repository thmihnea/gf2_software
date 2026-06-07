"""Tests for static waveform render caches."""

from unittest.mock import Mock

from gui.scene_3d import DEFAULT_SCENE_3D_LAYOUT
from gui.waveform_renderer import WaveformRenderer
from gui.waveform_renderer_3d import WaveformRenderer3D


class _Viewport:
    pan_x = 0.0
    pan_y = 0.0
    zoom = 1.0

    @staticmethod
    def visible_world_x_range():
        return 0.0, 500.0

    @staticmethod
    def visible_world_y_range():
        return -500.0, 0.0


class _Builder:
    LANE_HEIGHT = 70.0

    @staticmethod
    def lane_y_for_index(index, _total):
        return -(index + 1) * 70.0


class _Devices:
    LOW = 0
    HIGH = 1
    RISING = 2
    FALLING = 3
    BLANK = 4

    @staticmethod
    def get_signal_name(_device_id, _port_id):
        return "signal"


class _Monitors:
    def __init__(self):
        self.values = [0, 1, 2, 3]

    def get_signal_trace(self, _device_id, _port_id):
        return self.values

    def get_signal_length(self, _device_id, _port_id):
        return len(self.values)


def _mock_display_lists(monkeypatch, module):
    """Replace display-list OpenGL calls and return their mocks."""
    calls = {
        "new": Mock(),
        "end": Mock(),
        "call": Mock(),
        "delete": Mock(),
    }
    monkeypatch.setattr(module.GL, "glGenLists", Mock(return_value=7))
    monkeypatch.setattr(module.GL, "glNewList", calls["new"])
    monkeypatch.setattr(module.GL, "glEndList", calls["end"])
    monkeypatch.setattr(module.GL, "glCallList", calls["call"])
    monkeypatch.setattr(module.GL, "glDeleteLists", calls["delete"])
    return calls


def test_2d_static_scene_is_reused_until_trace_changes(monkeypatch):
    """The 2D static layer should compile once for identical frames."""
    import gui.waveform_renderer as renderer_module

    calls = _mock_display_lists(monkeypatch, renderer_module)
    monitors = _Monitors()
    devices = _Devices()
    renderer = WaveformRenderer(_Viewport(), _Builder(), Mock())
    draw_static = Mock()
    monkeypatch.setattr(renderer, "_draw_static_scene", draw_static)

    signal_order = [
        {
            "dev_id": 1,
            "port_id": None,
            "color": (1.0, 0.0, 0.0),
            "display_name": "signal",
            "display_size": "small",
        }
    ]

    renderer.draw(0.0, signal_order, devices, monitors, draw_pulse=False)
    renderer.draw(1.0, signal_order, devices, monitors, draw_pulse=False)

    assert draw_static.call_count == 1
    assert calls["call"].call_count == 2

    monitors.values.append(1)
    renderer.draw(2.0, signal_order, devices, monitors, draw_pulse=False)

    assert draw_static.call_count == 2
    calls["delete"].assert_called_once_with(7, 1)


def test_3d_lane_geometry_is_reused_until_trace_changes(monkeypatch):
    """The 3D lane should reuse compiled geometry between frames."""
    import gui.waveform_renderer_3d as renderer_module

    calls = _mock_display_lists(monkeypatch, renderer_module)
    monitors = _Monitors()
    renderer = WaveformRenderer3D(
        _Devices(),
        monitors,
        DEFAULT_SCENE_3D_LAYOUT,
    )
    draw_static = Mock()
    monkeypatch.setattr(renderer, "_draw_static_lane", draw_static)
    camera = Mock()
    camera.basis.return_value = (
        renderer_module.np.array([1.0, 0.0, 0.0], dtype="f"),
        renderer_module.np.array([0.0, 0.0, 1.0], dtype="f"),
        renderer_module.np.array([0.0, 1.0, 0.0], dtype="f"),
    )
    signal_order = [
        {
            "dev_id": 1,
            "port_id": None,
            "color": (1.0, 0.0, 0.0),
            "name": "signal",
        }
    ]

    renderer.draw(signal_order, camera, 0.0, False, 1.0)
    renderer.draw(signal_order, camera, 1.0, False, 1.0)

    assert draw_static.call_count == 1
    assert calls["call"].call_count == 2

    monitors.values.append(1)
    renderer.draw(signal_order, camera, 2.0, False, 1.0)

    assert draw_static.call_count == 2
    calls["delete"].assert_called_once_with(7, 1)
