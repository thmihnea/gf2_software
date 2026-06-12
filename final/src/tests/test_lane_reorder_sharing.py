"""Regression tests for lane reordering staying in sync across 2D/3D views.

The 2D and 3D canvases deliberately share one ``signal_order`` *list object*.
Reordering must edit that list in place; rebinding it to a fresh list would
leave the 3D canvas pointing at the stale pre-reorder order until something
re-shared it (the original bug: reorder in 2D, the 3D view lagged behind).
"""

from unittest.mock import MagicMock

from gui.lane_reorderer import LaneReorderer


def _make_reorderer(order: list[dict]):
    """Build a LaneReorderer over ``order`` with the canvas wiring mocked out.

    ``_set_signal_order`` on the real canvas edits the list in place, so the
    callback here mirrors that (``order[:] = new``) — that is the behaviour
    under test.
    """
    builder = MagicMock()
    builder.LABEL_AREA_WIDTH = 100.0
    # the cursor row maps straight to the lane index we ask for; world_y is just
    # the screen row passed through by the viewport mock below
    builder.lane_at_world_y.side_effect = lambda world_y, _total: int(world_y)

    viewport = MagicMock()
    # click/drag land inside the label area (world_x = 0) at the row we asked
    # for: world_from_screen(x, y) is fed canvas_h (0) minus screen_y, so undo
    # that here and hand back the original row as world_y
    viewport.world_from_screen.side_effect = lambda _x, y: (0.0, float(-y))

    return LaneReorderer(
        builder=builder,
        viewport=viewport,
        get_signal_order_cb=lambda: order,
        set_signal_order_cb=lambda new: order.__setitem__(slice(None), new),
        request_refresh_cb=lambda: None,
        get_canvas_height_cb=lambda: 0,
    )


def test_reorder_keeps_the_same_list_object():
    """Dragging a lane must mutate the shared list, not replace it."""
    shared = [{"dev_id": i} for i in range(4)]
    shared_view = shared  # a second reference, e.g. the 3D canvas
    reorderer = _make_reorderer(shared)

    # drag lane 0 down to row 2
    assert reorderer.on_left_down(screen_x=0, screen_y=0)
    reorderer.on_motion(_screen_x=0, screen_y=2)
    reorderer.on_left_up(0, 0)

    # the list was reordered...
    assert [item["dev_id"] for item in shared] == [1, 2, 0, 3]
    # ...and both references still point at the one shared object
    assert shared_view is shared
    assert [item["dev_id"] for item in shared_view] == [1, 2, 0, 3]
