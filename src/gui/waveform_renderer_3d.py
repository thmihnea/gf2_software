"""OpenGL renderer for the 3D waveform scene."""

from __future__ import annotations

import time
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from typing import Any

import numpy as np
from OpenGL import GL

from gui.camera_3d import FreeFlyCamera
from gui.font_renderer import FontRenderer
from gui.scene_3d import Scene3DLayout
from simulation.devices import Devices
from simulation.monitors import Monitors

Colour = tuple[float, float, float]
Polyline = list[tuple[float, float]]


@dataclass
class _LaneGeometry:
    """Cache one lane's static OpenGL geometry and pulse paths."""

    values_id: int
    cycle_count: int
    last_value: int | None
    display_index: int
    colour: Colour
    display_list: int
    segments: list[Polyline]
    segment_xs: list[list[float]]


class WaveformRenderer3D:
    """Draw monitor lanes, ribbons, labels, and travelling glow."""

    _PULSE_FADE_IN_S = 0.3

    # World units per font-logical pixel for billboarded labels.
    _LABEL_SCALE = 0.18

    # Upper bound on the world-units-per-logical-pixel scale for on-floor cycle
    # numbers; in practice the per-tile width clamp keeps them inside the tile.
    _CYCLE_NUMBER_SCALE = 0.6

    # Vertical position of cycle numbers within their tile, measured from the
    # tile's top (+Z) edge as a fraction of the tile depth: 0.0 hugs the top
    # edge, 0.5 centres them, 1.0 hugs the bottom edge.
    _CYCLE_NUMBER_TOP_INSET = 0.00

    def __init__(
        self,
        devices: Devices,
        monitors: Monitors,
        layout: Scene3DLayout,
    ) -> None:
        """Initialise renderer dependencies and animation state."""
        self.devices = devices
        self.monitors = monitors
        self.layout = layout
        self.font_renderer: FontRenderer | None = None
        self._pulse_alpha = 1.0
        self._pulse_fade_start: float | None = None
        self._lane_cache: dict[tuple[int, int | None], _LaneGeometry] = {}
        self._pending_list_deletes: set[int] = set()

        scale = layout.cycle_width / 28.0
        self._pulse_width = 170.0 * scale
        self._pulse_lane_offset = 31.0 * scale
        self._pulse_phase_scale = scale

    def set_backend(self, devices: Devices, monitors: Monitors) -> None:
        """Replace the simulator objects used to obtain waveform data."""
        self.invalidate()
        self.devices = devices
        self.monitors = monitors

    def set_font_renderer(self, font_renderer: FontRenderer | None) -> None:
        """Set the shared bitmap font renderer."""
        # Cycle numbers are baked into each lane's cached display list, so a new
        # font atlas (e.g. after a DPI change) must rebuild that geometry.
        if font_renderer is not self.font_renderer:
            self.invalidate()
        self.font_renderer = font_renderer

    def start_pulse_fade_in(self) -> None:
        """Restart the travelling glow's fade-in animation."""
        self._pulse_alpha = 0.0
        self._pulse_fade_start = time.perf_counter()

    def invalidate(
        self,
        device_id: int | None = None,
        port_id: int | None = None,
    ) -> None:
        """Invalidate cached static geometry for one lane or the whole scene."""
        if device_id is None:
            entries = self._lane_cache.values()
            self._pending_list_deletes.update(
                entry.display_list for entry in entries if entry.display_list
            )
            self._lane_cache.clear()
            return

        entry = self._lane_cache.pop((device_id, port_id), None)
        if entry is not None and entry.display_list:
            self._pending_list_deletes.add(entry.display_list)

    def dispose(self) -> None:
        """Delete all cached OpenGL display lists in the current context."""
        self.invalidate()
        self._delete_pending_lists()

    def draw(
        self,
        signal_order: list[dict[str, Any]],
        camera: FreeFlyCamera,
        pulse_phase: float,
        draw_pulse: bool,
        scale_factor: float,
    ) -> None:
        """Draw all waveform lanes for the current frame."""
        self._delete_pending_lists()
        self._advance_pulse_fade()
        scaled_phase = pulse_phase * self._pulse_phase_scale
        camera_basis = camera.basis()
        active_keys: set[tuple[int, int | None]] = set()
        for index, trace in enumerate(signal_order):
            active_keys.add((trace["dev_id"], trace["port_id"]))
            self._draw_lane(
                index,
                trace,
                camera_basis,
                draw_pulse,
                scaled_phase,
                scale_factor,
            )
        self._prune_lane_cache(active_keys)

    def _delete_pending_lists(self) -> None:
        """Delete display lists deferred until an OpenGL context is current."""
        for display_list in self._pending_list_deletes:
            GL.glDeleteLists(display_list, 1)
        self._pending_list_deletes.clear()

    def _prune_lane_cache(
        self,
        active_keys: set[tuple[int, int | None]],
    ) -> None:
        """Delete cached lanes that are no longer part of the scene."""
        stale_keys = self._lane_cache.keys() - active_keys
        for key in stale_keys:
            entry = self._lane_cache.pop(key)
            if entry.display_list:
                GL.glDeleteLists(entry.display_list, 1)

    def _advance_pulse_fade(self) -> None:
        """Advance the pulse fade-in animation."""
        if self._pulse_fade_start is None:
            return
        elapsed = time.perf_counter() - self._pulse_fade_start
        if elapsed < self._PULSE_FADE_IN_S:
            self._pulse_alpha = min(1.0, elapsed / self._PULSE_FADE_IN_S)
        else:
            self._pulse_alpha = 1.0
            self._pulse_fade_start = None

    def _draw_lane(
        self,
        index: int,
        trace: dict[str, Any],
        camera_basis: tuple[np.ndarray, np.ndarray, np.ndarray],
        draw_pulse: bool,
        pulse_phase: float,
        scale_factor: float,
    ) -> None:
        """Draw one lane's floor, ribbon, glow, and label."""
        colour = trace["color"]
        device_id = trace["dev_id"]
        port_id = trace["port_id"]
        values = self.monitors.get_signal_trace(device_id, port_id)
        cycle_count = len(values)
        layout = self.layout

        lane_z = index * layout.lane_spacing
        lane_length = max(1, cycle_count) * layout.cycle_width
        geometry = self._get_lane_geometry(
            index,
            device_id,
            port_id,
            values,
            colour,
            lane_z,
            lane_length,
        )

        if geometry.display_list:
            GL.glCallList(geometry.display_list)
        else:
            self._draw_static_lane(
                geometry.segments,
                lane_z,
                lane_length,
                cycle_count,
                colour,
            )

        if cycle_count and draw_pulse:
            self._draw_ribbon_pulse(
                geometry.segments,
                geometry.segment_xs,
                colour,
                lane_z,
                lane_length,
                index,
                pulse_phase,
                scale_factor,
            )

        name = trace.get("name") or self.devices.get_signal_name(device_id, port_id)
        if name and self.font_renderer is not None:
            kind = self._device_kind_name(device_id)
            self._draw_lane_header(
                name,
                kind,
                lane_z,
                colour,
                camera_basis,
            )

    def _get_lane_geometry(
        self,
        index: int,
        device_id: int,
        port_id: int | None,
        values: list[int],
        colour: Colour,
        lane_z: float,
        lane_length: float,
    ) -> _LaneGeometry:
        """Return cached geometry, rebuilding it when trace data changes."""
        key = (device_id, port_id)
        cycle_count = len(values)
        last_value = values[-1] if values else None
        cached = self._lane_cache.get(key)
        if (
            cached is not None
            and cached.values_id == id(values)
            and cached.cycle_count == cycle_count
            and cached.last_value == last_value
            and cached.display_index == index
            and cached.colour == colour
        ):
            return cached

        if cached is not None and cached.display_list:
            GL.glDeleteLists(cached.display_list, 1)

        segments = self._build_segments(values)
        segment_xs = [[point[0] for point in segment] for segment in segments]
        display_list = int(GL.glGenLists(1))
        if display_list:
            GL.glNewList(display_list, GL.GL_COMPILE)
            self._draw_static_lane(
                segments,
                lane_z,
                lane_length,
                cycle_count,
                colour,
            )
            GL.glEndList()

        geometry = _LaneGeometry(
            values_id=id(values),
            cycle_count=cycle_count,
            last_value=last_value,
            display_index=index,
            colour=colour,
            display_list=display_list,
            segments=segments,
            segment_xs=segment_xs,
        )
        self._lane_cache[key] = geometry
        return geometry

    def _draw_static_lane(
        self,
        segments: list[Polyline],
        lane_z: float,
        lane_length: float,
        cycle_count: int,
        colour: Colour,
    ) -> None:
        """Draw the static floor, grid, ribbon, and cycle numbers for one lane."""
        layout = self.layout
        self._draw_floor(lane_z, lane_length, colour)
        self._draw_cycle_grid(lane_z, cycle_count, colour)
        self._draw_cycle_numbers(lane_z, cycle_count, colour)
        if segments:
            z_front = lane_z - layout.ribbon_depth * 0.5
            z_back = lane_z + layout.ribbon_depth * 0.5
            self._draw_ribbon(segments, z_front, z_back, colour)

    def _draw_floor(
        self,
        lane_z: float,
        lane_length: float,
        colour: Colour,
    ) -> None:
        """Draw the faint slab beneath one lane."""
        overhang = self.layout.floor_overhang
        half_width = self.layout.lane_spacing * 0.42
        GL.glDisable(GL.GL_LIGHTING)
        GL.glColor4f(colour[0], colour[1], colour[2], 0.10)
        GL.glBegin(GL.GL_QUADS)
        GL.glVertex3f(-overhang, -1.5, lane_z - half_width)
        GL.glVertex3f(lane_length + overhang, -1.5, lane_z - half_width)
        GL.glVertex3f(lane_length + overhang, -1.5, lane_z + half_width)
        GL.glVertex3f(-overhang, -1.5, lane_z + half_width)
        GL.glEnd()

        GL.glColor4f(colour[0], colour[1], colour[2], 0.30)
        GL.glLineWidth(1.0)
        GL.glBegin(GL.GL_LINE_LOOP)
        GL.glVertex3f(-overhang, -1.5, lane_z - half_width)
        GL.glVertex3f(lane_length + overhang, -1.5, lane_z - half_width)
        GL.glVertex3f(lane_length + overhang, -1.5, lane_z + half_width)
        GL.glVertex3f(-overhang, -1.5, lane_z + half_width)
        GL.glEnd()
        GL.glEnable(GL.GL_LIGHTING)

    def _draw_cycle_grid(
        self,
        lane_z: float,
        cycle_count: int,
        colour: Colour,
    ) -> None:
        """Draw cycle dividers on a lane floor."""
        if cycle_count <= 0:
            return
        half_width = self.layout.lane_spacing * 0.42
        GL.glDisable(GL.GL_LIGHTING)
        GL.glColor4f(colour[0], colour[1], colour[2], 0.16)
        GL.glLineWidth(1.0)
        GL.glBegin(GL.GL_LINES)
        for cycle in range(cycle_count + 1):
            x = cycle * self.layout.cycle_width
            GL.glVertex3f(x, -1.45, lane_z - half_width)
            GL.glVertex3f(x, -1.45, lane_z + half_width)
        GL.glEnd()
        GL.glEnable(GL.GL_LIGHTING)

    def _level_y(self, signal: int) -> tuple[float, float] | None:
        """Return the start and end heights for a signal value."""
        low_y = 0.0
        high_y = self.layout.level_height
        if signal == self.devices.HIGH:
            return high_y, high_y
        if signal == self.devices.LOW:
            return low_y, low_y
        if signal == self.devices.RISING:
            return low_y, high_y
        if signal == self.devices.FALLING:
            return high_y, low_y
        return None

    def _draw_ribbon(
        self,
        segments: list[Polyline],
        z_front: float,
        z_back: float,
        colour: Colour,
    ) -> None:
        """Extrude a waveform polyline into a ribbon."""
        bright = (
            min(1.0, colour[0] * 0.55 + 0.30),
            min(1.0, colour[1] * 0.55 + 0.30),
            min(1.0, colour[2] * 0.55 + 0.30),
        )

        for segment in segments:
            if len(segment) < 2:
                continue
            GL.glColor4f(*colour, 1.0)
            GL.glBegin(GL.GL_QUAD_STRIP)
            for x, y in segment:
                GL.glNormal3f(0.0, 0.0, -1.0)
                GL.glVertex3f(x, y, z_front)
                GL.glVertex3f(x, y, z_back)
            GL.glEnd()

            GL.glDisable(GL.GL_LIGHTING)
            GL.glColor4f(*bright, 1.0)
            GL.glLineWidth(2.5)
            GL.glBegin(GL.GL_LINE_STRIP)
            for x, y in segment:
                GL.glVertex3f(x, y + 0.05, (z_front + z_back) * 0.5)
            GL.glEnd()
            GL.glEnable(GL.GL_LIGHTING)

    def _build_segments(self, values: list[int]) -> list[Polyline]:
        """Build waveform polylines, splitting them across blank values."""
        cycle_width = self.layout.cycle_width
        segments: list[Polyline] = []
        current: Polyline = []
        previous_y: float | None = None

        for index, signal in enumerate(values):
            levels = self._level_y(signal)
            x = index * cycle_width
            x_next = x + cycle_width
            if levels is None:
                if current:
                    segments.append(current)
                    current = []
                previous_y = None
                continue

            y_start, y_end = levels
            if previous_y is not None and previous_y != y_start:
                current.append((x, previous_y))
                current.append((x, y_start))
            elif not current:
                current.append((x, y_start))
            if y_start != y_end:
                current.append((x, y_start))
                current.append((x, y_end))
            current.append((x_next, y_end))
            previous_y = y_end

        if current:
            segments.append(current)
        return segments

    def _draw_ribbon_pulse(
        self,
        segments: list[Polyline],
        segment_xs: list[list[float]],
        colour: Colour,
        lane_z: float,
        lane_width: float,
        lane_index: int,
        pulse_phase: float,
        scale_factor: float,
    ) -> None:
        """Draw the travelling highlight over a ribbon."""
        if not segments or lane_width <= 0:
            return

        travel = lane_width + 2.0 * self._pulse_width
        offset = (pulse_phase + lane_index * self._pulse_lane_offset) % travel
        centre_x = -self._pulse_width + offset
        highlight = (
            min(1.0, colour[0] + 0.34),
            min(1.0, colour[1] + 0.34),
            min(1.0, colour[2] + 0.34),
        )

        GL.glDisable(GL.GL_LIGHTING)
        GL.glDepthMask(GL.GL_FALSE)
        for line_width, alpha_scale, width_scale in (
            (12.0, 0.46, 1.0),
            (5.8, 0.92, 0.55),
        ):
            GL.glLineWidth(line_width / scale_factor)
            active_width = self._pulse_width * width_scale
            min_x = centre_x - active_width
            max_x = centre_x + active_width
            for segment, x_values in zip(segments, segment_xs, strict=True):
                start = max(0, bisect_left(x_values, min_x) - 1)
                end = min(len(segment), bisect_right(x_values, max_x) + 1)
                if end - start < 2:
                    continue
                GL.glBegin(GL.GL_LINE_STRIP)
                for x, y in segment[start:end]:
                    distance = abs(x - centre_x)
                    strength = max(0.0, 1.0 - distance / active_width)
                    alpha = float(alpha_scale * strength * strength) * self._pulse_alpha
                    GL.glColor4f(*highlight, alpha)
                    GL.glVertex3f(x, y + 0.06, lane_z)
                GL.glEnd()
        GL.glDepthMask(GL.GL_TRUE)
        GL.glEnable(GL.GL_LIGHTING)

    def _device_kind_name(self, device_id: int) -> str:
        """Return the human-readable device-kind string, or an empty string."""
        device = self.devices.get_device(device_id)
        if device is None or device.device_kind is None:
            return ""
        return self.devices.names.get_name_string(device.device_kind) or ""

    def _draw_cycle_numbers(
        self,
        lane_z: float,
        cycle_count: int,
        colour: Colour,
    ) -> None:
        """Draw cycle numbers flat on the floor, centred in each tile."""
        if self.font_renderer is None or cycle_count <= 0:
            return

        cycle_width = self.layout.cycle_width
        # Glyph height for the atlas, approximated from a tall digit's width so
        # we can position the text block within the tile in the depth (Z) axis.
        line_h = self.font_renderer.measure_text_width("0", "large") * 1.4
        # Tile depth runs from lane_z - half_width to lane_z + half_width.
        half_width = self.layout.lane_spacing * 0.42
        top_edge_z = lane_z + half_width
        tile_depth = 2.0 * half_width
        # Keep numbers inside their tile in both axes.
        max_text_w = cycle_width * 0.8
        max_text_h = self.layout.lane_spacing * 0.15

        # Keep depth testing on so the numbers sit on the floor and are
        # occluded by lane geometry in front of them.
        GL.glDisable(GL.GL_LIGHTING)
        GL.glColor4f(*colour, 0.95)
        for cycle in range(cycle_count):
            label = str(cycle + 1)
            text_w = self.font_renderer.measure_text_width(label, "large")
            if text_w <= 0 or line_h <= 0:
                continue
            scale = min(
                self._CYCLE_NUMBER_SCALE,
                max_text_w / text_w,
                max_text_h / line_h,
            )
            scaled_w = text_w * scale
            centre_x = cycle * cycle_width + cycle_width * 0.5

            GL.glPushMatrix()
            # Lay the text flat just above the floor. Rotating -90 about X points
            # the glyphs' readable face up (so they are not mirrored from above);
            # local +X stays +X and local +Y maps to -Z. The text block spans
            # X in [tx, tx + scaled_w] and Z in [tz - scaled_h, tz], so its top
            # (the +Z end, tz) sits one inset below the tile's top edge.
            top_z = top_edge_z - self._CYCLE_NUMBER_TOP_INSET * tile_depth
            GL.glTranslatef(
                centre_x - scaled_w * 0.5,
                -1.43,
                top_z,
            )
            GL.glRotatef(-90.0, 1.0, 0.0, 0.0)
            self.font_renderer.draw_text(label, 0.0, 0.0, "large", scale)
            GL.glPopMatrix()
        GL.glEnable(GL.GL_LIGHTING)

    def _draw_lane_header(
        self,
        name: str,
        kind: str,
        lane_z: float,
        colour: Colour,
        camera_basis: tuple[np.ndarray, np.ndarray, np.ndarray],
    ) -> None:
        """Draw a screen-facing header with the centred name and gate-type card."""
        if self.font_renderer is None:
            return

        forward, right, up = camera_basis
        anchor = np.array([-6.0, self.layout.level_height + 6.0, lane_z], dtype="f")
        billboard = np.identity(4, dtype="f")
        billboard[0, :3] = right
        billboard[1, :3] = up
        billboard[2, :3] = -forward
        billboard[3, :3] = anchor

        # Local space is in font-logical pixels; glScalef converts it to world
        # units, so the on-screen width is name_width * scale. Only the name is
        # clamped so it never spills past its lane; the gate-type card keeps the
        # default scale regardless of how long the name is.
        max_world_width = self.layout.lane_spacing * 0.95
        name_width = self.font_renderer.measure_text_width(name, "large")
        name_scale = self._LABEL_SCALE
        if name_width > 0:
            name_scale = min(name_scale, max_world_width / name_width)
        line_h = self.font_renderer.measure_text_width("0", "large") * 2.0

        GL.glPushMatrix()
        GL.glMultMatrixf(billboard)
        GL.glDisable(GL.GL_LIGHTING)
        GL.glDisable(GL.GL_DEPTH_TEST)

        # Gate-type card below the name, always at the default label scale.
        if kind:
            GL.glPushMatrix()
            GL.glScalef(self._LABEL_SCALE, self._LABEL_SCALE, self._LABEL_SCALE)
            self._draw_kind_card(kind, colour, -line_h)
            GL.glPopMatrix()

        # Centred name, scaled down only when needed to fit the lane.
        GL.glPushMatrix()
        GL.glScalef(name_scale, name_scale, name_scale)
        GL.glColor4f(*colour, 1.0)
        self.font_renderer.draw_text(name, -name_width * 0.5, 0.0, "large")
        GL.glPopMatrix()

        GL.glEnable(GL.GL_DEPTH_TEST)
        GL.glEnable(GL.GL_LIGHTING)
        GL.glPopMatrix()

    def _draw_kind_card(
        self,
        kind: str,
        colour: Colour,
        baseline_y: float,
    ) -> None:
        """Draw the tinted device-kind chip used in the 2D label area."""
        if self.font_renderer is None:
            return

        text_w = self.font_renderer.measure_text_width(kind, "small")
        text_h = self.font_renderer.measure_text_width("0", "small") * 1.6
        pad_x = text_h * 0.6
        pad_y = text_h * 0.35
        half_w = text_w * 0.5 + pad_x
        top = baseline_y + text_h + pad_y
        bottom = baseline_y - pad_y

        # Tinted fill and border, mirroring the 2D lane label box.
        GL.glColor4f(colour[0], colour[1], colour[2], 0.18)
        GL.glBegin(GL.GL_QUADS)
        GL.glVertex2f(-half_w, bottom)
        GL.glVertex2f(half_w, bottom)
        GL.glVertex2f(half_w, top)
        GL.glVertex2f(-half_w, top)
        GL.glEnd()

        GL.glColor4f(colour[0], colour[1], colour[2], 0.55)
        GL.glLineWidth(1.5)
        GL.glBegin(GL.GL_LINE_LOOP)
        GL.glVertex2f(-half_w, bottom)
        GL.glVertex2f(half_w, bottom)
        GL.glVertex2f(half_w, top)
        GL.glVertex2f(-half_w, top)
        GL.glEnd()

        GL.glColor4f(*colour, 0.9)
        self.font_renderer.draw_text(kind, -text_w * 0.5, baseline_y, "small")
