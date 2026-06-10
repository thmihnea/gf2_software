"""Trace geometry builder for waveform signals."""

from simulation.devices import Devices
from simulation.monitors import Monitors


class TraceGeometryBuilder:
    """Computes lane layout, signal polyline paths, and content extent.

    Caches built paths so that only visible parts of the waveform are
    recalculated when the view changes.
    """

    # Geometry constants (1 unit = 1 pixel at zoom 1).
    CYCLE_WIDTH: float = 28.0
    TRACE_HEIGHT: float = 30.0
    LANE_HEIGHT: float = 70.0
    LANE_PADDING: float = 20.0

    # the label column is sized at runtime to fit the longest monitor name
    # (see MyGLCanvas._update_label_layout); these bound how far it adapts.
    # names too wide even for the capped column fall back to the smaller
    # font and, as a last resort, an ellipsis.
    DEFAULT_LABEL_AREA_WIDTH: float = 126.0
    MAX_LABEL_AREA_WIDTH: float = 360.0

    def __init__(self) -> None:
        """Initialize trace builder without storing backend state."""
        # cache: (device_id, port_id) -> (first_value, last_value, n_total, paths)
        self._cache: dict[tuple[int, int | None], tuple[int, int, int, list]] = {}
        # current width of the name column; everything to its right shifts
        # with it, so changing it invalidates cached paths and cursors
        self.LABEL_AREA_WIDTH: float = self.DEFAULT_LABEL_AREA_WIDTH

    # Layout helpers

    def lane_y_for_index(self, display_index: int, _total_lanes: int) -> float:
        """Return the lane y-position for a top-to-bottom monitor ordering."""
        return -(display_index + 1) * self.LANE_HEIGHT

    # Path generation

    def build_trace_paths(
        self,
        devices: Devices,
        values,
        start_x: float,
        lane_y: float,
        cycle_w: float,
        pad: float,
        trace_h: float,
        start_index: int = 0,
    ):
        """Convert a slice of signal values into OpenGL polyline paths.

        A new path is started whenever a blank / unknown value is
        encountered.  Rising and falling edges are drawn as diagonal
        lines inside a single cycle column.
        """
        low_y = lane_y + pad
        high_y = low_y + trace_h

        paths: list[list[tuple[float, float]]] = []
        current_path: list[tuple[float, float]] = []
        prev_y: float | None = None

        blank = devices.BLANK
        high = devices.HIGH
        low = devices.LOW
        rising = devices.RISING
        falling = devices.FALLING

        for i, signal in enumerate(values):
            x = start_x + (start_index + i) * cycle_w
            x_next = x + cycle_w

            if signal in (blank, None):
                if current_path:
                    paths.append(current_path)
                    current_path = []
                prev_y = None
                continue

            if signal == high:
                y_start, y_end = high_y, high_y
            elif signal == low:
                y_start, y_end = low_y, low_y
            elif signal == rising:
                y_start, y_end = low_y, high_y
            elif signal == falling:
                y_start, y_end = high_y, low_y
            else:
                if current_path:
                    paths.append(current_path)
                    current_path = []
                prev_y = None
                continue

            if prev_y is not None and prev_y != y_start:
                current_path.append((x, prev_y))
                current_path.append((x, y_start))
            elif not current_path:
                current_path.append((x, y_start))

            if y_start != y_end:
                current_path.append((x, y_start))
                current_path.append((x, y_end))

            current_path.append((x_next, y_end))
            prev_y = y_end

        if current_path:
            paths.append(current_path)

        return paths

    # Visible-path cache

    def get_visible_paths(
        self,
        devices: Devices,
        device_id: int,
        port_id: int | None,
        values: list,
        start_x: float,
        lane_y: float,
        cycle_w: float,
        pad: float,
        trace_h: float,
        first_value: int,
        last_value: int,
        n_total: int,
    ) -> list:
        """Return cached or freshly built paths for the visible time window."""
        key = (device_id, port_id)
        cached = self._cache.get(key)

        if (
            cached is not None
            and cached[0] == first_value
            and cached[1] == last_value
            and cached[2] == n_total
        ):
            return cached[3]

        visible_values = values[first_value:last_value]
        paths = self.build_trace_paths(
            devices,
            visible_values,
            start_x,
            lane_y,
            cycle_w,
            pad,
            trace_h,
            start_index=first_value,
        )
        self._cache[key] = (first_value, last_value, n_total, paths)
        return paths

    def invalidate(self, device_id=None, port_id=None) -> None:
        """Drop cached paths; specify a lane to clear only that one."""
        if device_id is None:
            self._cache.clear()
        else:
            self._cache.pop((device_id, port_id), None)

    # Overall content size

    def compute_content_extent(
        self, signal_order: list[tuple[int, int | None]], monitors: Monitors
    ) -> tuple[float, float]:
        """Return the world-space (width, height) occupied by all traces."""
        if not signal_order:
            return 400.0, 0.0

        start_x = self.LABEL_AREA_WIDTH + 4.0
        max_cycles = max(
            (
                monitors.get_signal_length(item["dev_id"], item["port_id"])  # pyright: ignore[reportCallIssue, reportArgumentType]
                for item in signal_order
            ),
            default=0,
        )
        content_w = start_x + max(1, max_cycles) * self.CYCLE_WIDTH + 10.0
        content_h = len(signal_order) * self.LANE_HEIGHT
        return content_w, content_h

    # Hit testing for lanes

    def lane_at_world_y(self, world_y: float, total_lanes: int) -> int | None:
        """Return the display index of the lane containing world_y, or None."""
        if total_lanes <= 0:
            return None
        # First index is top lane, has largest y because of reverse ordering
        for idx in range(total_lanes):
            lane_y = self.lane_y_for_index(idx, total_lanes)
            if lane_y <= world_y < lane_y + self.LANE_HEIGHT:
                return idx
        return None
