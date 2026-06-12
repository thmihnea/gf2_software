"""Shared dimensions and tunables for the 3D waveform scene."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Scene3DLayout:
    """Describe the world-space dimensions and styling of the 3D canvas.

    These values are the single place to tweak the look of the 3D view: the
    geometry of lanes and ribbons, the thickness of the waveform trace, and the
    sizing/placement of the billboarded labels and on-floor cycle numbers.
    """

    # Core scene geometry (world units).
    cycle_width: float = 8.0
    level_height: float = 7.0
    ribbon_depth: float = 4.0
    lane_spacing: float = 14.0
    floor_overhang: float = 3.0

    # camera bounds
    # take the trace location and then add this
    # value on top of it so we don't allow the user
    # to just fly off to infinity.
    camera_bounds_limit: float = 100.0

    # Half-width of a lane's floor slab (and its cycle tiles) as a fraction of
    # the lane spacing; controls how wide each lane reads in the depth (Z) axis.
    lane_half_width_ratio: float = 0.42

    # Thickness of the solid waveform trace drawn on top of each ribbon, in
    # world units. Increase for a chunkier trace, decrease for a thinner one.
    trace_thickness: float = 1

    # World units per font-logical pixel for the billboarded lane labels.
    label_scale: float = 0.18

    # Upper bound on the world-units-per-logical-pixel scale for on-floor cycle
    # numbers; the per-tile clamps usually keep them smaller than this.
    cycle_number_scale: float = 0.6

    # Largest fraction of a tile the cycle number may occupy, per axis.
    cycle_number_tile_width: float = 0.8
    cycle_number_tile_depth: float = 0.18

    # Vertical position of cycle numbers within their tile, measured from the
    # tile's top (+Z) edge as a fraction of the tile depth: 0.0 hugs the top
    # edge, 0.5 centres them, 1.0 hugs the bottom edge.
    cycle_number_top_inset: float = 0.0


DEFAULT_SCENE_3D_LAYOUT = Scene3DLayout()
