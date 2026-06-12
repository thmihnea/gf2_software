"""Renderer that draws every waveform lane, grid, labels, and the travelling pulse."""

import time

from OpenGL import GL

from gui.font_renderer import FontRenderer
from gui.trace_geometry import TraceGeometryBuilder
from gui.viewport import ViewportController
from simulation.devices import Devices
from simulation.monitors import Monitors


class WaveformRenderer:
    """Issues OpenGL commands for the waveform display.

    Does not own any state about what to draw, it simply paints
    whatever the monitors, devices, viewport and geometry builder tell it.
    """

    # Colour palette cycled per signal.
    _TRACE_COLOURS: list[tuple[float, float, float]] = [
        (0.60, 0.40, 1.00),  # violet
        (0.25, 0.78, 0.95),  # cyan
        (0.36, 0.90, 0.68),  # mint
        (1.00, 0.58, 0.36),  # coral
        (0.96, 0.78, 0.32),  # amber
        (0.74, 0.55, 1.00),  # lavender
    ]
    _LANE_BG = (0.090, 0.095, 0.140)
    _DRAG_LANE_BG = (0.15, 0.16, 0.22)
    _GRID = (0.230, 0.245, 0.330)

    # Pulse glow geometry.
    _PULSE_WIDTH: float = 170.0

    # Seconds to fade in
    _PULSE_FADE_IN_S = 0.3

    # Hide cycles when zoomed out beyond this
    _MIN_ZOOM_FOR_CYCLES_TEXT = 0.5

    # Hide labels when zoomed out beyond this
    _MIN_ZOOM_FOR_LABEL_TEXT = 0.3

    def __init__(
        self,
        viewport: ViewportController,
        builder: TraceGeometryBuilder,
        font_renderer: FontRenderer,
        scale_factor: float = 1.0,
    ) -> None:
        """Initialise with backend data and helpers."""
        self.viewport = viewport
        self.builder = builder
        self.scale_factor = scale_factor
        self.font_renderer = font_renderer
        self._pulse_alpha = 1.0  # fully visible normally
        self._pulse_fade_start = None
        self._static_display_list = 0
        self._static_signature = None

    def invalidate_static_cache(self) -> None:
        """Mark the cached non-animated scene for rebuilding."""
        self._static_signature = None

    def dispose(self) -> None:
        """Delete cached OpenGL resources in the current context."""
        if self._static_display_list:
            GL.glDeleteLists(self._static_display_list, 1)
            self._static_display_list = 0
        self._static_signature = None

    # GL helpers

    def _gl_colour(self, r: float, g: float, b: float, a: float = 1.0) -> None:
        """Set the current OpenGL colour."""
        GL.glColor4f(r, g, b, a)

    def _fill_rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        colour: tuple[float, float, float],
        alpha: float = 1.0,
    ) -> None:
        """Draw a filled axis-aligned rectangle."""
        self._gl_colour(*colour, alpha)
        GL.glBegin(GL.GL_QUADS)
        GL.glVertex2f(x, y)
        GL.glVertex2f(x + w, y)
        GL.glVertex2f(x + w, y + h)
        GL.glVertex2f(x, y + h)
        GL.glEnd()

    def _stroke_rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        colour: tuple[float, float, float],
        alpha: float = 1.0,
        line_width: float = 1.0,
    ) -> None:
        """Draw the outline of an axis-aligned rectangle."""
        self._gl_colour(*colour, alpha)
        GL.glLineWidth(line_width / self.scale_factor)
        GL.glBegin(GL.GL_LINE_LOOP)
        GL.glVertex2f(x, y)
        GL.glVertex2f(x + w, y)
        GL.glVertex2f(x + w, y + h)
        GL.glVertex2f(x, y + h)
        GL.glEnd()

    # Drawing sub‑components

    def _draw_cycle_numbers(self, n_cycles: int, start_x: float, lane_y: float) -> None:
        """Paint cycle numbers inside the visible time window."""
        if n_cycles <= 0:
            return

        if self.viewport.zoom < self._MIN_ZOOM_FOR_CYCLES_TEXT:
            return

        left, right = self.viewport.visible_world_x_range()
        cw = self.builder.CYCLE_WIDTH
        first = max(0, int((left - start_x) // cw) - 1)
        last = min(n_cycles, int((right - start_x) // cw) + 2)

        screen_cw = cw * self.viewport.zoom
        stride = max(1, int(18 / max(1.0, screen_cw)))

        self._gl_colour(0.62, 0.66, 0.82, 0.85)
        baseline_y = lane_y + self.builder.LANE_HEIGHT - 17.0
        # Leave a small horizontal margin inside each cycle box.
        max_text_w = cw - 4.0
        for cycle in range(first, last):
            if cycle % stride != 0:
                continue
            label = str(cycle + 1)
            text_w = self.font_renderer.measure_text_width(label, "mono")
            # Shrink labels that would overflow their box (e.g. 4+ digits).
            scale = min(1.0, max_text_w / text_w) if text_w > 0 else 1.0
            scaled_w = text_w * scale
            # Centre the label horizontally within its cycle box.
            lx = start_x + cycle * cw + (cw - scaled_w) * 0.5
            self.font_renderer.draw_text(label, lx, baseline_y, "mono", scale)

    def _draw_trace_pulse(
        self,
        paths: list[list[tuple[float, float]]],
        colour: tuple[float, float, float],
        start_x: float,
        lane_w: float,
        idx: int,
        pulse_phase: float,
    ) -> None:
        """Draw the travelling glow over the given waveform paths."""
        if not paths or lane_w <= 0:
            return

        band_width = self._PULSE_WIDTH
        travel = lane_w + 2.0 * band_width
        centre_x = start_x - band_width + ((pulse_phase + idx * 31.0) % travel)

        highlight = (
            min(1.0, colour[0] + 0.34),
            min(1.0, colour[1] + 0.34),
            min(1.0, colour[2] + 0.34),
        )

        for line_width, alpha_scale, width_scale in (
            (12.0, 0.46, 1.0),
            (5.8, 0.92, 0.55),
        ):
            GL.glLineWidth(line_width / self.scale_factor)
            active_width = band_width * width_scale
            for path in paths:
                GL.glBegin(GL.GL_LINE_STRIP)
                for x_pos, y_pos in path:
                    dist = abs(x_pos - centre_x)
                    strength = max(0.0, 1.0 - dist / active_width)
                    a = float(alpha_scale * strength * strength)
                    a *= self._pulse_alpha
                    self._gl_colour(*highlight, a)
                    GL.glVertex2f(x_pos, y_pos)
                GL.glEnd()

    def _draw_lane(
        self,
        devices: Devices,
        monitors: Monitors,
        idx: int,
        total_lanes: int,
        trace_info: dict,
        pulse_phase: float,
        drag_index=None,
        draw_pulse: bool = True,
        left: float = 0.0,
        right: float = 0.0,
    ) -> None:
        """Draw a single monitor lane: background, grid, waveform and labels."""
        b = self.builder
        start_x = b.LABEL_AREA_WIDTH + 4.0
        lane_h = b.LANE_HEIGHT
        cycle_w = b.CYCLE_WIDTH
        pad = b.LANE_PADDING
        trace_h = b.TRACE_HEIGHT

        lane_y = b.lane_y_for_index(idx, total_lanes)
        low_y = lane_y + pad
        high_y = low_y + trace_h
        colour = self._TRACE_COLOURS[idx % len(self._TRACE_COLOURS)]

        device_id = trace_info["dev_id"]
        port_id = trace_info["port_id"]
        colour = trace_info["color"]
        values = monitors.get_signal_trace(device_id, port_id)
        n = len(values)
        lane_w = (n * cycle_w) if n else cycle_w * 2

        box_h = lane_h - 4.0

        # lane background and border - use drag highlight when appropriate
        bg_col = self._DRAG_LANE_BG if idx == drag_index else self._LANE_BG
        self._fill_rect(start_x, lane_y, lane_w, box_h, bg_col)
        label_alpha = 0.30 if idx == drag_index else 0.08
        self._fill_rect(
            6,
            lane_y + 2,
            b.LABEL_AREA_WIDTH - 6,
            lane_h - 8,
            colour,
            alpha=label_alpha,
        )
        self._stroke_rect(start_x, lane_y, lane_w, box_h, colour, alpha=0.25)

        # grid
        first_grid = max(0, int((left - start_x) // cycle_w) - 1)
        last_grid = min(n, int((right - start_x) // cycle_w) + 2)

        self._gl_colour(*self._GRID)
        GL.glLineWidth(1.0 / self.scale_factor)
        GL.glBegin(GL.GL_LINES)
        for j in range(first_grid, last_grid + 1):
            gx = start_x + j * cycle_w
            GL.glVertex2f(gx, lane_y + 2)
            GL.glVertex2f(gx, lane_y + lane_h - 6)
        GL.glEnd()

        # cycle numbers
        self._draw_cycle_numbers(n, start_x, lane_y)

        # high/low guides
        self._gl_colour(*colour, 0.18)  # pyright: ignore[reportCallIssue]
        GL.glLineWidth(1.0 / self.scale_factor)
        GL.glBegin(GL.GL_LINES)
        GL.glVertex2f(start_x, high_y)
        GL.glVertex2f(start_x + lane_w, high_y)
        GL.glVertex2f(start_x, low_y)
        GL.glVertex2f(start_x + lane_w, low_y)
        GL.glEnd()

        # waveform paths
        first_value = max(0, first_grid - 1)
        last_value = min(n, last_grid + 1)

        paths = b.get_visible_paths(
            devices,
            device_id,
            port_id,
            values,
            start_x,
            lane_y,
            cycle_w,
            pad,
            trace_h,
            first_value,
            last_value,
            n,
        )

        self._gl_colour(*colour)
        GL.glLineWidth(3.75 / self.scale_factor)
        for path in paths:
            GL.glBegin(GL.GL_LINE_STRIP)
            for x, y in path:
                GL.glVertex2f(x, y)
            GL.glEnd()

        if draw_pulse:
            self._draw_trace_pulse(paths, colour, start_x, lane_w, idx, pulse_phase)

        if self.viewport.zoom >= self._MIN_ZOOM_FOR_LABEL_TEXT:
            # Use pre‑computed display label and size
            display_name = trace_info.get("display_name", "")
            display_size = trace_info.get("display_size", "small")
            if display_name:
                self._gl_colour(*colour)
                self.font_renderer.draw_text(
                    display_name,
                    10,
                    lane_y + 30,
                    display_size,
                )

            device = devices.get_device(device_id)
            if device is not None and device.device_kind is not None:
                kind_str = devices.names.get_name_string(device.device_kind) or ""
                self._gl_colour(*colour, 0.6)  # pyright: ignore[reportCallIssue]
                self.font_renderer.draw_text(kind_str, 10, lane_y + 14, "small")

        # left accent bar
        self._gl_colour(*colour)
        GL.glLineWidth(4.0 / self.scale_factor)
        GL.glBegin(GL.GL_LINES)
        GL.glVertex2f(2, lane_y + 2)
        GL.glVertex2f(2, lane_y + lane_h - 6)
        GL.glEnd()

        # tinted label‑area background
        self._fill_rect(
            6,
            lane_y + 2,
            b.LABEL_AREA_WIDTH - 6,
            lane_h - 8,
            colour,
            alpha=0.08,
        )

    # Main drawing
    def _visible_lanes(self, signal_order: list[dict]):
        """Yield lanes that overlap the current vertical viewport."""
        total = len(signal_order)
        visible_bottom, visible_top = self.viewport.visible_world_y_range()
        for index, trace_info in enumerate(signal_order):
            lane_y = self.builder.lane_y_for_index(index, total)
            if (
                lane_y + self.builder.LANE_HEIGHT < visible_bottom
                or lane_y > visible_top
            ):
                continue
            yield index, trace_info

    def _static_scene_signature(
        self,
        signal_order: list[dict],
        devices: Devices,
        monitors: Monitors,
        drag_index: int | None,
    ) -> tuple:
        """Return the state that determines the non-animated scene."""
        traces = []
        for trace in signal_order:
            device_id = trace["dev_id"]
            port_id = trace["port_id"]
            values = monitors.get_signal_trace(device_id, port_id)
            traces.append(
                (
                    device_id,
                    port_id,
                    id(values),
                    len(values),
                    values[-1] if values else None,
                    tuple(trace["color"]),
                    trace.get("display_name", ""),
                    trace.get("display_size", "small"),
                )
            )
        return (
            id(devices),
            tuple(traces),
            self.viewport.pan_x,
            self.viewport.pan_y,
            self.viewport.zoom,
            self.viewport.visible_world_x_range(),
            self.viewport.visible_world_y_range(),
            drag_index,
            self.scale_factor,
            id(self.font_renderer),
        )

    def _draw_static_scene(
        self,
        signal_order: list[dict],
        devices: Devices,
        monitors: Monitors,
        drag_index: int | None,
        left: float,
        right: float,
    ) -> None:
        """Draw backgrounds, grids, waveforms, and labels."""
        total = len(signal_order)
        for index, trace_info in self._visible_lanes(signal_order):
            self._draw_lane(
                devices,
                monitors,
                index,
                total,
                trace_info,
                0.0,
                drag_index=drag_index,
                draw_pulse=False,
                left=left,
                right=right,
            )

    def _draw_dynamic_pulse(
        self,
        signal_order: list[dict],
        devices: Devices,
        monitors: Monitors,
        pulse_phase: float,
        left: float,
        right: float,
    ) -> None:
        """Draw only the travelling pulse over cached static geometry."""
        builder = self.builder
        total = len(signal_order)
        start_x = builder.LABEL_AREA_WIDTH + 4.0
        cycle_width = builder.CYCLE_WIDTH

        for index, trace_info in self._visible_lanes(signal_order):
            device_id = trace_info["dev_id"]
            port_id = trace_info["port_id"]
            values = monitors.get_signal_trace(device_id, port_id)
            cycle_count = len(values)
            lane_width = cycle_count * cycle_width if cycle_count else cycle_width * 2
            lane_y = builder.lane_y_for_index(index, total)
            first_grid = max(0, int((left - start_x) // cycle_width) - 1)
            last_grid = min(
                cycle_count,
                int((right - start_x) // cycle_width) + 2,
            )
            paths = builder.get_visible_paths(
                devices,
                device_id,
                port_id,
                values,
                start_x,
                lane_y,
                cycle_width,
                builder.LANE_PADDING,
                builder.TRACE_HEIGHT,
                max(0, first_grid - 1),
                min(cycle_count, last_grid + 1),
                cycle_count,
            )
            self._draw_trace_pulse(
                paths,
                trace_info["color"],
                start_x,
                lane_width,
                index,
                pulse_phase,
            )

    def draw(
        self,
        pulse_phase: float,
        signal_order: list[dict],
        devices: Devices,
        monitors: Monitors,
        drag_index: int | None = None,
        draw_pulse: bool = True,
        cursor_a: float | None = None,
        cursor_b: float | None = None,
    ) -> None:
        """Paint every monitor lane that overlaps the visible area."""
        if self._pulse_fade_start is not None:
            elapsed = time.perf_counter() - self._pulse_fade_start
            if elapsed < self._PULSE_FADE_IN_S:
                self._pulse_alpha = min(1.0, elapsed / self._PULSE_FADE_IN_S)
            else:
                self._pulse_alpha = 1.0
                self._pulse_fade_start = None

        if not signal_order:
            return
        keys = signal_order
        total = len(keys)

        left, right = self.viewport.visible_world_x_range()
        static_signature = self._static_scene_signature(
            keys,
            devices,
            monitors,
            drag_index,
        )
        if static_signature != self._static_signature:
            if self._static_display_list:
                GL.glDeleteLists(self._static_display_list, 1)
            self._static_display_list = int(GL.glGenLists(1))  # pyright: ignore[reportArgumentType]
            if self._static_display_list:
                GL.glNewList(self._static_display_list, GL.GL_COMPILE)
                self._draw_static_scene(
                    keys,
                    devices,
                    monitors,
                    drag_index,
                    left,
                    right,
                )
                GL.glEndList()
            self._static_signature = static_signature

        if self._static_display_list:
            GL.glCallList(self._static_display_list)
        else:
            self._draw_static_scene(
                keys,
                devices,
                monitors,
                drag_index,
                left,
                right,
            )

        if draw_pulse:
            self._draw_dynamic_pulse(
                keys,
                devices,
                monitors,
                pulse_phase,
                left,
                right,
            )

        # Draw measurement cursors only within the data region
        if cursor_a is not None or cursor_b is not None:
            # Determine the rightmost world X that has any signal data
            max_cycles = 0
            for trace in keys:
                length = monitors.get_signal_length(trace["dev_id"], trace["port_id"])
                if length > max_cycles:
                    max_cycles = length
            data_end_x = (
                self.builder.LABEL_AREA_WIDTH
                + 4.0
                + max_cycles * self.builder.CYCLE_WIDTH
            )

            if keys:
                lane_ys = [
                    self.builder.lane_y_for_index(i, total) for i in range(total)
                ]
                y_min = min(lane_ys)
                y_max = max(lane_ys) + self.builder.LANE_HEIGHT
            else:
                y_min, y_max = 0.0, 100.0

            GL.glLineWidth(1.5 / self.scale_factor)
            for cursor_x, colour in [
                (cursor_a, (1.0, 1.0, 1.0)),  # white
                (cursor_b, (1.0, 1.0, 0.0)),
            ]:  # yellow
                if cursor_x is not None and cursor_x <= data_end_x:
                    self._gl_colour(*colour, 0.9)
                    GL.glBegin(GL.GL_LINES)
                    GL.glVertex2f(cursor_x, y_min)
                    GL.glVertex2f(cursor_x, y_max)
                    GL.glEnd()

    # Pulse fade in
    def start_pulse_fade_in(self):
        """Begin the pulse glow fade-in animation (0.3 s)."""
        self._pulse_alpha = 0.0
        self._pulse_fade_start = time.perf_counter()
