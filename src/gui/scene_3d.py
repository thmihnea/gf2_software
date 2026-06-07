"""Shared dimensions for the 3D waveform scene."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Scene3DLayout:
    """Describe the world-space dimensions used by the 3D canvas."""

    cycle_width: float = 8.0
    level_height: float = 7.0
    ribbon_depth: float = 4.0
    lane_spacing: float = 14.0
    floor_overhang: float = 3.0


DEFAULT_SCENE_3D_LAYOUT = Scene3DLayout()
