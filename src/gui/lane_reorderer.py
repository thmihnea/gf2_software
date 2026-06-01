"""Drag-and-drop reordering of waveform signal lanes."""

from gui.trace_geometry import TraceGeometryBuilder
from gui.viewport import ViewportController


class LaneReorderer:
    """Manages the drag state for rearranging monitor lanes."""

    def __init__(
        self,
        builder: TraceGeometryBuilder,
        viewport: ViewportController,
        get_signal_order_cb,
        set_signal_order_cb,
        request_refresh_cb,
        get_canvas_height_cb,
    ) -> None:
        """Initialize with information about order and canvas."""
        self._builder = builder
        self._viewport = viewport
        self._get_order = get_signal_order_cb
        self._set_order = set_signal_order_cb
        self._request_refresh = request_refresh_cb
        self._get_canvas_height = get_canvas_height_cb

        self.drag_index: int | None = None  # currently dragged lane index

    def on_left_down(self, screen_x: int, screen_y: int) -> bool:
        """Begin dragging if the click is inside the label area."""
        order = self._get_order()
        total = len(order)
        if total == 0:
            return False

        canvas_h = self._get_canvas_height()
        world_x, world_y = self._viewport.world_from_screen(
            screen_x, canvas_h - screen_y
        )
        idx = self._builder.lane_at_world_y(world_y, total)
        if idx is not None and world_x <= self._builder.LABEL_AREA_WIDTH:
            self.drag_index = idx
            self._request_refresh()
            return True
        return False

    def on_motion(self, _screen_x: int, screen_y: int) -> bool:
        """Move the dragged lane to the current cursor row."""
        if self.drag_index is None:
            return False

        order = self._get_order()
        total = len(order)
        if total <= 1:
            return True

        canvas_h = self._get_canvas_height()
        world_y = self._screen_to_world_y(screen_y, canvas_h)
        target = self._builder.lane_at_world_y(world_y, total)

        if target is not None and target != self.drag_index:
            # Swap the dragged item to the target position
            new_order = list(order)
            item = new_order.pop(self.drag_index)
            new_order.insert(target, item)
            self._set_order(new_order)
            # The drag index now points to the new position
            self.drag_index = target
            self._request_refresh()
        return True

    def on_left_up(self, _screen_x: int, _screen_y: int) -> bool:
        """End the current drag operation."""
        if self.drag_index is not None:
            self.drag_index = None
            self._request_refresh()
            return True
        return False

    def _screen_to_world_y(self, screen_y: int, canvas_h: int) -> float:
        """Convert wx screen y (top=0) to world y (bottom=0)."""
        _, world_y = self._viewport.world_from_screen(0, canvas_h - screen_y)
        return world_y
