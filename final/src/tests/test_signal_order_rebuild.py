"""Regression tests for the signal-order reconciliation on the 2D canvas.

``_rebuild_signal_order`` is re-run whenever the canvas is (re)initialised,
including on resize/show — so toggling to the 3D view and back fires it. It must
therefore preserve any lane reordering the user has done and keep editing the
same list object the 3D canvas shares, rather than rebuilding from scratch.

The method only touches a handful of attributes, so we bind it onto a light
stand-in instead of constructing a real wx/OpenGL canvas.
"""

import types

import pytest

from gui.canvas import MyGLCanvas


class _FakeMonitors:
    def __init__(self, keys):
        self.monitors_dictionary = dict.fromkeys(keys)


@pytest.fixture
def canvas_stub():
    """Return a minimal object carrying just what the rebuild path reads/writes."""
    stub = types.SimpleNamespace()
    stub.signal_order = []
    stub.monitors = _FakeMonitors([(1, None), (2, None), (3, None)])
    stub._colour_counter = 0
    stub._TRACE_COLOURS = [(0.0, 0.0, 0.0)] * 6
    stub.devices = types.SimpleNamespace(get_signal_name=lambda dev, _port: f"sig{dev}")
    stub.builder = types.SimpleNamespace(LABEL_AREA_WIDTH=100)
    stub._format_signal_label = lambda name, _width: (name, "small")
    stub.invalidate_trace_cache = lambda *_a, **_k: None
    stub.Refresh = lambda *_a, **_k: None

    # bind the real methods under test onto the stub
    stub._add_to_signal_order = MyGLCanvas._add_to_signal_order.__get__(stub)
    stub._rebuild_signal_order = MyGLCanvas._rebuild_signal_order.__get__(stub)
    return stub


def _ids(stub):
    return [item["dev_id"] for item in stub.signal_order]


def test_rebuild_preserves_user_reorder_and_list_identity(canvas_stub):
    """A resize/show-triggered rebuild must not undo a user's reorder."""
    canvas_stub._rebuild_signal_order()
    assert _ids(canvas_stub) == [1, 2, 3]

    shared = canvas_stub.signal_order  # the 3D canvas holds this same object
    # user drags dev 3 to the top
    canvas_stub.signal_order[:] = [
        canvas_stub.signal_order[2],
        canvas_stub.signal_order[0],
        canvas_stub.signal_order[1],
    ]

    # the kind of incidental rebuild that fires on toggling views / resizing
    canvas_stub._rebuild_signal_order()

    assert _ids(canvas_stub) == [3, 1, 2]
    assert canvas_stub.signal_order is shared


def test_rebuild_appends_new_and_drops_removed_keeping_order(canvas_stub):
    """New monitors append; removed ones drop; existing order is untouched."""
    canvas_stub._rebuild_signal_order()
    canvas_stub.signal_order[:] = [
        canvas_stub.signal_order[2],
        canvas_stub.signal_order[0],
        canvas_stub.signal_order[1],
    ]
    shared = canvas_stub.signal_order

    # a new monitor appears
    canvas_stub.monitors.monitors_dictionary[(4, None)] = None
    canvas_stub._rebuild_signal_order()
    assert _ids(canvas_stub) == [3, 1, 2, 4]

    # an existing monitor is removed from the backend
    del canvas_stub.monitors.monitors_dictionary[(1, None)]
    canvas_stub._rebuild_signal_order()
    assert _ids(canvas_stub) == [3, 2, 4]
    assert canvas_stub.signal_order is shared
