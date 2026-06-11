"""Zoomable circuit schematic canvas for the GUI."""

from __future__ import annotations

from dataclasses import dataclass

import wx

from gui.theme import gui_font, mix_colours
from simulation.devices import Device, Devices
from simulation.network import Network


@dataclass(frozen=True)
class _Node:
    """Screen rectangle for a rendered device."""

    device_id: int
    x: float
    y: float
    w: float
    h: float


@dataclass(frozen=True)
class _Route:
    """Reserved drawing tracks for one connection."""

    kind: str
    lane: int
    source_lane: int
    dest_lane: int


class CircuitCanvas(wx.Panel):
    """Draw the whole parsed circuit as a pannable, zoomable schematic."""

    _MARGIN_X = 96
    _MARGIN_Y = 110
    _COLUMN_GAP = 360
    _ROW_GAP = 96
    _PORT_RADIUS = 4
    _BUBBLE_RADIUS = 7
    _ROUTE_LANE_HEIGHT = 24
    _WIRE_STUB = 54.0
    _WIRE_TRACK_STEP = 18.0
    _TOP_ROUTE_Y = 42.0

    _MIN_ZOOM = 0.35
    _MAX_ZOOM = 3.5
    _EDGE_MARGIN = 28.0
    _WHEEL_PAN_STEP = 24.0

    # Light "schematic paper" palette: the circuit is drawn on white.
    _BG = wx.Colour(255, 255, 255)
    _TEXT = wx.Colour(33, 37, 53)
    _SECONDARY_TEXT = wx.Colour(106, 112, 138)
    _FILL = wx.Colour(250, 250, 253)
    _CLOCK_FILL = wx.Colour(238, 240, 247)
    _BORDER = wx.Colour(120, 126, 152)
    _HIGH = wx.Colour(46, 178, 102)
    _LOW = wx.Colour(226, 76, 88)
    _EDGE = wx.Colour(222, 153, 30)
    _UNKNOWN = wx.Colour(150, 155, 175)
    _WIRE = wx.Colour(96, 102, 128)
    _WIRE_HALO = wx.Colour(255, 255, 255)
    _WIRE_DOT = wx.Colour(70, 76, 100)
    _GRID = wx.Colour(235, 237, 244)

    def __init__(self, parent: wx.Window, devices: Devices, network: Network):
        """Initialise the scrollable drawing surface."""
        super().__init__(
            parent,
            style=wx.BORDER_NONE | wx.FULL_REPAINT_ON_RESIZE,
        )

        self.devices = devices
        self.network = network
        self._nodes: dict[int, _Node] = {}
        self._device_layers: dict[int, int] = {}
        self._port_positions: dict[
            tuple[int, int | None, str], tuple[float, float]
        ] = {}
        self._connections: list[tuple[int, int | None, int, int]] = []
        self._routes: dict[tuple[int, int | None, int, int], _Route] = {}
        self._column_lefts: dict[int, float] = {}
        self._column_rights: dict[int, float] = {}
        self._column_gap = float(self._COLUMN_GAP)
        self._layout_bottom = 440.0
        self._virtual_width = 760
        self._virtual_height = 500

        self.pan_x = 0.0
        self.pan_y = 0.0
        self.zoom = 1.0
        self._last_mouse_x = 0
        self._last_mouse_y = 0
        self._is_panning = False
        self._gesture_last_scale = 1.0

        self.SetBackgroundColour(self._BG)
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)

        self.Bind(wx.EVT_PAINT, self._on_paint)
        self.Bind(wx.EVT_ERASE_BACKGROUND, lambda _event: None)
        self.Bind(wx.EVT_SIZE, self._on_size)
        self.Bind(wx.EVT_MOUSE_EVENTS, self._on_mouse)
        self.Bind(wx.EVT_MOUSE_CAPTURE_LOST, self._on_capture_lost)

        try:
            self.EnableTouchEvents(wx.TOUCH_ZOOM_GESTURE)
            self.Bind(wx.EVT_GESTURE_ZOOM, self._on_gesture_zoom)
        except (AttributeError, NotImplementedError):
            pass

        self.rebuild_layout()

    def set_backend(self, devices: Devices, network: Network) -> None:
        """Switch the canvas to a freshly parsed simulation backend."""
        self.devices = devices
        self.network = network
        self.rebuild_layout()

    def rebuild_layout(self) -> None:
        """Recompute device rectangles, port positions and canvas extent."""
        self._nodes.clear()
        self._port_positions.clear()
        self._connections.clear()
        self._routes.clear()
        self._column_lefts.clear()
        self._column_rights.clear()

        device_ids = self.devices.find_devices()
        if not device_ids:
            self._virtual_width = 760
            self._virtual_height = 500
            self._clamp_pan()
            self.Refresh(False)
            return

        layers = self._compute_layers(device_ids)
        self._device_layers = layers
        self._connections = self._collect_connections()
        top_route_count, _bottom_route_count, max_gap_tracks = (
            self._estimate_route_counts(self._connections, layers)
        )
        self._column_gap = float(
            max(
                self._COLUMN_GAP,
                190 + max_gap_tracks * self._WIRE_TRACK_STEP,
            )
        )
        top_padding = 54 + top_route_count * self._ROUTE_LANE_HEIGHT
        columns: dict[int, list[int]] = {}
        for device_id in device_ids:
            columns.setdefault(layers.get(device_id, 0), []).append(device_id)

        max_x = self._MARGIN_X
        max_y = self._MARGIN_Y
        ordered_columns = self._order_columns(columns, layers)
        for layer in sorted(ordered_columns):
            y_pos = float(self._MARGIN_Y + top_padding)
            x_pos = float(self._MARGIN_X + layer * self._column_gap)
            self._column_lefts[layer] = x_pos
            for device_id in ordered_columns[layer]:
                device = self.devices.get_device(device_id)
                if device is None:
                    continue
                width, height = self._device_size(device)
                node = _Node(device_id, x_pos, y_pos, width, height)
                self._nodes[device_id] = node
                y_pos += height + self._ROW_GAP
                max_x = max(max_x, x_pos + width)
                max_y = max(max_y, y_pos)
                self._column_rights[layer] = max(
                    self._column_rights.get(layer, x_pos),
                    x_pos + width,
                )

        self._layout_bottom = max_y
        self._refresh_port_positions()
        self._connections = sorted(self._connections, key=self._connection_sort_key)
        _top_route_count, bottom_route_count = self._assign_routes()
        route_max_x, route_max_y = self._route_extent()
        feedback_padding = 110 + bottom_route_count * self._ROUTE_LANE_HEIGHT
        self._virtual_width = int(max(max_x, route_max_x) + 120)
        self._virtual_height = int(max(max_y + feedback_padding, route_max_y + 90))
        self._clamp_pan()
        self.Refresh(False)

    def reset_view(self) -> None:
        """Scroll the schematic back to its top-left origin."""
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.zoom = 1.0
        self._clamp_pan()
        self.Refresh(False)

    def _compute_layers(self, device_ids: list[int]) -> dict[int, int]:
        """Place devices in topological columns, with D-types as state boundaries."""
        d = self.devices
        device_set = set(device_ids)
        successors: dict[int, list[int]] = {device_id: [] for device_id in device_ids}
        indegree: dict[int, int] = dict.fromkeys(device_ids, 0)
        layers: dict[int, int] = dict.fromkeys(device_ids, 0)

        for device_id in device_ids:
            device = d.get_device(device_id)
            if device is None:
                continue
            kind = device.device_kind
            if kind in (d.CLOCK, d.SWITCH):
                layers[device_id] = 0
            elif kind == d.D_TYPE:
                layers[device_id] = 1

            for source in device.inputs.values():
                if source is None:
                    continue
                source_device = source[0]
                source_id = source_device.device_id
                if source_id == device_id or source_id not in device_set:
                    continue
                if kind == d.D_TYPE:
                    continue
                successors[source_id].append(device_id)
                indegree[device_id] += 1

        ready = sorted(
            (device_id for device_id, degree in indegree.items() if degree == 0),
            key=self._device_sort_key,
        )
        visited: set[int] = set()
        while ready:
            device_id = ready.pop(0)
            if device_id in visited:
                continue
            visited.add(device_id)
            for dest_id in sorted(successors[device_id], key=self._device_sort_key):
                layers[dest_id] = max(layers[dest_id], layers[device_id] + 1)
                indegree[dest_id] -= 1
                if indegree[dest_id] == 0:
                    ready.append(dest_id)
                    ready.sort(key=self._device_sort_key)

        unresolved = [device_id for device_id in device_ids if device_id not in visited]
        for device_id in sorted(unresolved, key=self._device_sort_key):
            source_layers: list[int] = []
            device = d.get_device(device_id)
            if device is None:
                continue
            for source in device.inputs.values():
                if source is None:
                    continue
                source_id = source[0].device_id
                if source_id != device_id:
                    source_layers.append(layers.get(source_id, 0))
            if device.device_kind != d.D_TYPE:
                layers[device_id] = max(
                    layers[device_id],
                    max(source_layers, default=0),
                )

        return layers

    def _order_columns(
        self,
        columns: dict[int, list[int]],
        layers: dict[int, int],
    ) -> dict[int, list[int]]:
        """Order each column by predecessor barycentre to reduce wire crossings."""
        ordered_columns: dict[int, list[int]] = {}
        vertical_order: dict[int, float] = {}

        for layer in sorted(columns):
            rows = columns[layer]

            def row_key(
                device_id: int,
                layer: int = layer,
            ) -> tuple[float, tuple[int, str]]:
                source_orders: list[float] = []
                device = self.devices.get_device(device_id)
                if device is not None:
                    for source in device.inputs.values():
                        if source is None:
                            continue
                        source_id = source[0].device_id
                        if layers.get(source_id, 0) < layer:
                            source_orders.append(vertical_order.get(source_id, 0.0))

                if source_orders:
                    barycentre = sum(source_orders) / len(source_orders)
                else:
                    barycentre = float(len(vertical_order))
                return barycentre, self._device_sort_key(device_id)

            ordered = sorted(rows, key=row_key)
            ordered_columns[layer] = ordered
            for index, device_id in enumerate(ordered):
                vertical_order[device_id] = index + layer * 0.05

        return ordered_columns

    def _device_size(self, device: Device) -> tuple[float, float]:
        """Return a stable drawing size for a device kind."""
        kind = device.device_kind
        if kind in self.devices.gate_types:
            input_count = max(2, len(device.inputs))
            return 126.0, float(max(74, input_count * 24 + 32))
        if kind == self.devices.D_TYPE:
            return 148.0, 122.0
        if kind == self.devices.CLOCK:
            return 108.0, 58.0
        if kind == self.devices.SWITCH:
            return 88.0, 54.0
        return 118.0, 70.0

    def _device_sort_key(self, device_id: int) -> tuple[int, str]:
        """Sort devices in each column by rough kind and then name."""
        device = self.devices.get_device(device_id)
        if device is None:
            return (99, "")
        d = self.devices
        kind_order = {
            d.CLOCK: 0,
            d.SWITCH: 1,
            d.AND: 2,
            d.NAND: 3,
            d.OR: 4,
            d.NOR: 5,
            d.XOR: 6,
            d.D_TYPE: 7,
        }
        name = self.devices.names.get_name_string(device_id) or ""
        return (kind_order.get(device.device_kind, 50), name.lower())

    def _port_sort_key(self, port_id: int | None) -> tuple[int, int, str]:
        """Sort gate ports numerically when names follow I1, I2, etc."""
        if port_id is None:
            return (0, 0, "")
        name = self.devices.names.get_name_string(port_id) or ""
        if len(name) > 1 and name[0] == "I" and name[1:].isdigit():
            return (0, int(name[1:]), name)
        return (1, 0, name)

    def _ordered_inputs(self, device: Device) -> list[int]:
        """Return input port IDs in a drawing-friendly order."""
        if device.device_kind == self.devices.D_TYPE:
            preferred = [
                self.devices.SET_ID,
                self.devices.DATA_ID,
                self.devices.CLK_ID,
                self.devices.CLEAR_ID,
            ]
            ordered = [port_id for port_id in preferred if port_id in device.inputs]
            ordered.extend(
                sorted(
                    (port_id for port_id in device.inputs if port_id not in preferred),
                    key=self._port_sort_key,
                )
            )
            return ordered
        return sorted(device.inputs, key=self._port_sort_key)

    def _ordered_outputs(self, device: Device) -> list[int | None]:
        """Return output port IDs in a drawing-friendly order."""
        if device.device_kind == self.devices.D_TYPE:
            preferred = [self.devices.Q_ID, self.devices.QBAR_ID]
            ordered: list[int | None] = [
                port_id for port_id in preferred if port_id in device.outputs
            ]
            ordered.extend(
                sorted(
                    (port_id for port_id in device.outputs if port_id not in preferred),
                    key=self._port_sort_key,
                )
            )
            return ordered
        return sorted(device.outputs, key=self._port_sort_key)

    def _refresh_port_positions(self) -> None:
        """Cache all input and output port anchor positions."""
        self._port_positions.clear()
        for device_id, node in self._nodes.items():
            device = self.devices.get_device(device_id)
            if device is None:
                continue
            for index, input_id in enumerate(self._ordered_inputs(device)):
                y_pos = self._port_y(node, index, len(device.inputs))
                self._port_positions[(device_id, input_id, "in")] = (node.x, y_pos)

            output_x = node.x + node.w
            if device.device_kind in (self.devices.NAND, self.devices.NOR):
                output_x += self._BUBBLE_RADIUS * 2
            outputs = self._ordered_outputs(device)
            for index, output_id in enumerate(outputs):
                y_pos = self._port_y(node, index, len(outputs))
                self._port_positions[(device_id, output_id, "out")] = (
                    output_x,
                    y_pos,
                )

    def _port_y(self, node: _Node, index: int, total: int) -> float:
        """Return the vertical position for a port on a device edge."""
        if total <= 1:
            return node.y + node.h / 2
        return node.y + node.h * (index + 1) / (total + 1)

    def _collect_connections(self) -> list[tuple[int, int | None, int, int]]:
        """Flatten device input dictionaries into drawable wire endpoints."""
        connections: list[tuple[int, int | None, int, int]] = []
        for dest_device_id in self.devices.find_devices():
            dest_device = self.devices.get_device(dest_device_id)
            if dest_device is None:
                continue
            for dest_port_id, source in dest_device.inputs.items():
                if source is None:
                    continue
                source_device, source_port_id = source
                connections.append(
                    (
                        source_device.device_id,
                        source_port_id,
                        dest_device_id,
                        dest_port_id,
                    )
                )
        return connections

    def _estimate_route_counts(
        self,
        connections: list[tuple[int, int | None, int, int]],
        layers: dict[int, int],
    ) -> tuple[int, int, int]:
        """Estimate track counts before nodes are positioned."""
        top_count = 0
        bottom_count = 0
        gap_counts: dict[int, int] = {}

        for connection in connections:
            source_id, _source_port, dest_id, _dest_port = connection
            source_layer = layers.get(source_id, 0)
            dest_layer = layers.get(dest_id, 0)

            if dest_layer == source_layer + 1:
                gap_counts[source_layer] = gap_counts.get(source_layer, 0) + 1
            elif dest_layer > source_layer:
                top_count += 1
                gap_counts[source_layer] = gap_counts.get(source_layer, 0) + 1
                gap_counts[dest_layer - 1] = gap_counts.get(dest_layer - 1, 0) + 1
            else:
                bottom_count += 1

        return top_count, bottom_count, max(gap_counts.values(), default=0)

    def _connection_sort_key(
        self,
        connection: tuple[int, int | None, int, int],
    ) -> tuple[int, float, float, str]:
        """Sort connections in visual order for stable wire lane allocation."""
        source_id, _source_port, dest_id, dest_port = connection
        source_node = self._nodes.get(source_id)
        dest_node = self._nodes.get(dest_id)
        dest_name = self.devices.names.get_name_string(dest_port) or ""
        return (
            self._device_layers.get(source_id, 0),
            source_node.y if source_node else 0.0,
            dest_node.y if dest_node else 0.0,
            dest_name,
        )

    def _assign_routes(self) -> tuple[int, int]:
        """Reserve non-overlapping tracks for every connection."""
        self._routes.clear()
        gap_counts: dict[int, int] = {}
        top_count = 0
        bottom_count = 0

        for connection in self._connections:
            source_id, _source_port, dest_id, _dest_port = connection
            source_layer = self._device_layers.get(source_id, 0)
            dest_layer = self._device_layers.get(dest_id, 0)
            if dest_layer == source_layer + 1 and self._is_forward_connection(
                connection
            ):
                lane = gap_counts.get(source_layer, 0)
                gap_counts[source_layer] = lane + 1
                route = _Route("direct", lane, lane, lane)
            elif dest_layer > source_layer:
                source_lane = gap_counts.get(source_layer, 0)
                gap_counts[source_layer] = source_lane + 1
                dest_gap = dest_layer - 1
                dest_lane = gap_counts.get(dest_gap, 0)
                gap_counts[dest_gap] = dest_lane + 1
                route = _Route("top", top_count, source_lane, dest_lane)
                top_count += 1
            else:
                route = _Route("bottom", bottom_count, bottom_count, bottom_count)
                bottom_count += 1
            self._routes[connection] = route

        return top_count, bottom_count

    def _is_forward_connection(
        self,
        connection: tuple[int, int | None, int, int],
    ) -> bool:
        """Return whether a wire can use the normal left-to-right channel."""
        source_id, _source_port, dest_id, _dest_port = connection
        source_node = self._nodes.get(source_id)
        dest_node = self._nodes.get(dest_id)
        if source_node is None or dest_node is None:
            return False
        return dest_node.x > source_node.x + source_node.w + 90

    def _on_paint(self, _event: wx.PaintEvent) -> None:
        """Paint the complete schematic."""
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(self._BG))
        dc.Clear()

        gc = wx.GraphicsContext.Create(dc)
        if gc is None:
            return

        gc.Translate(self.pan_x, self.pan_y)
        gc.Scale(self.zoom, self.zoom)

        self._draw_grid(gc)
        self._draw_connections(gc)
        self._draw_devices(gc)

    def _on_size(self, event: wx.SizeEvent) -> None:
        """Clamp the camera when the panel size changes."""
        self._clamp_pan()
        self.Refresh(False)
        event.Skip()

    def _on_capture_lost(self, _event: wx.MouseCaptureLostEvent) -> None:
        """Reset panning if the OS revokes mouse capture."""
        self._is_panning = False

    def _on_mouse(self, event: wx.MouseEvent) -> None:
        """Drag to pan; wheel/two-finger scroll to pan; Ctrl+wheel to zoom."""
        mx = event.GetX()
        my = event.GetY()

        if event.ButtonDown():
            self._last_mouse_x = mx
            self._last_mouse_y = my
            self._is_panning = True
            if not self.HasCapture():
                self.CaptureMouse()

        if event.ButtonUp():
            self._is_panning = False
            if self.HasCapture():
                self.ReleaseMouse()
        elif event.Leaving() and not self._is_panning and self.HasCapture():
            self.ReleaseMouse()

        if event.Dragging() and self._is_panning:
            self._pan_to(
                self.pan_x + mx - self._last_mouse_x,
                self.pan_y + my - self._last_mouse_y,
            )
            self._last_mouse_x = mx
            self._last_mouse_y = my
            self.Refresh(False)
            return

        rotation = event.GetWheelRotation()
        delta = event.GetWheelDelta()
        if rotation != 0 and delta != 0:
            notches = rotation / delta
            if event.ControlDown():
                self._zoom_at(mx, my, 1.08**notches)
            else:
                step = notches * self._WHEEL_PAN_STEP
                horizontal = (
                    event.GetWheelAxis() == wx.MOUSE_WHEEL_HORIZONTAL
                    or event.ShiftDown()
                )
                if horizontal:
                    self._pan_to(self.pan_x - step, self.pan_y)
                else:
                    self._pan_to(self.pan_x, self.pan_y + step)
            self.Refresh(False)
            return

        event.Skip()

    def _on_gesture_zoom(self, event) -> None:
        """Two-finger pinch-zoom, anchored under the gesture centre."""
        if event.IsGestureStart():
            self._gesture_last_scale = 1.0

        cumulative = event.GetZoomFactor()
        factor = cumulative / self._gesture_last_scale
        self._gesture_last_scale = cumulative

        centre = event.GetPosition()
        self._zoom_at(centre.x, centre.y, factor)
        self.Refresh(False)

    def _pan_to(self, pan_x: float, pan_y: float) -> None:
        """Set the camera pan and clamp it to the schematic boundaries."""
        self.pan_x = pan_x
        self.pan_y = pan_y
        self._clamp_pan()

    def _zoom_at(self, screen_x: float, screen_y: float, factor: float) -> None:
        """Scale by ``factor`` while keeping the cursor's world point stable."""
        new_zoom = max(self._MIN_ZOOM, min(self._MAX_ZOOM, self.zoom * factor))
        if new_zoom == self.zoom:
            return

        world_x = (screen_x - self.pan_x) / self.zoom
        world_y = (screen_y - self.pan_y) / self.zoom
        self.zoom = new_zoom
        self.pan_x = screen_x - world_x * self.zoom
        self.pan_y = screen_y - world_y * self.zoom
        self._clamp_pan()

    def _clamp_pan(self) -> None:
        """Constrain panning so content keeps at least one edge in reach."""
        size = self.GetClientSize()
        width = max(1.0, float(size.width))
        height = max(1.0, float(size.height))
        margin = self._EDGE_MARGIN

        scaled_w = self._virtual_width * self.zoom
        scaled_h = self._virtual_height * self.zoom

        if scaled_w > width:
            self.pan_x = max(width - scaled_w - margin, min(margin, self.pan_x))
        else:
            self.pan_x = margin

        if scaled_h > height:
            self.pan_y = max(height - scaled_h - margin, min(margin, self.pan_y))
        else:
            self.pan_y = margin

    def _draw_grid(self, gc: wx.GraphicsContext) -> None:
        """Draw a subtle schematic-paper grid."""
        gc.SetPen(wx.Pen(self._GRID, 1))
        for x_pos in range(0, self._virtual_width + 1, 40):
            gc.StrokeLine(x_pos, 0, x_pos, self._virtual_height)
        for y_pos in range(0, self._virtual_height + 1, 40):
            gc.StrokeLine(0, y_pos, self._virtual_width, y_pos)

    def _draw_connections(self, gc: wx.GraphicsContext) -> None:
        """Draw all wires behind the devices."""
        for connection in self._connections:
            src_id, src_port, dest_id, dest_port = connection
            start = self._port_positions.get((src_id, src_port, "out"))
            end = self._port_positions.get((dest_id, dest_port, "in"))
            if start is None or end is None:
                continue
            points = self._wire_points(connection, start, end)

            gc.SetPen(wx.Pen(self._WIRE_HALO, 6))
            self._stroke_polyline(gc, points)
            gc.SetPen(wx.Pen(self._WIRE, 2))
            self._stroke_polyline(gc, points)

    def _wire_points(
        self,
        connection: tuple[int, int | None, int, int],
        start: tuple[float, float],
        end: tuple[float, float],
    ) -> list[tuple[float, float]]:
        """Build an orthogonal route between two port anchors."""
        start_x, start_y = start
        end_x, end_y = end
        source_id, _source_port, dest_id, _dest_port = connection
        source_layer = self._device_layers.get(source_id, 0)
        dest_layer = self._device_layers.get(dest_id, 0)
        route = self._routes.get(connection, _Route("bottom", 0, 0, 0))

        if route.kind == "direct":
            track_x = self._gap_track_x(source_layer, route.source_lane)
            return [
                (start_x, start_y),
                (track_x, start_y),
                (track_x, end_y),
                (end_x, end_y),
            ]

        if route.kind == "top":
            source_track_x = self._gap_track_x(source_layer, route.source_lane)
            dest_track_x = self._gap_track_x(dest_layer - 1, route.dest_lane)
            rail_y = self._TOP_ROUTE_Y + route.lane * self._ROUTE_LANE_HEIGHT
            return [
                (start_x, start_y),
                (source_track_x, start_y),
                (source_track_x, rail_y),
                (dest_track_x, rail_y),
                (dest_track_x, end_y),
                (end_x, end_y),
            ]

        rail_y = self._layout_bottom + 48.0 + route.lane * self._ROUTE_LANE_HEIGHT
        source_escape_x = self._right_track_x(source_layer, route.source_lane)
        dest_escape_x = self._left_track_x(dest_layer, route.dest_lane)
        return [
            (start_x, start_y),
            (source_escape_x, start_y),
            (source_escape_x, rail_y),
            (dest_escape_x, rail_y),
            (dest_escape_x, end_y),
            (end_x, end_y),
        ]

    def _gap_track_x(self, gap_layer: int, lane: int) -> float:
        """Return a unique vertical track in the gap after ``gap_layer``."""
        right_edge = self._column_rights.get(
            gap_layer,
            self._MARGIN_X + gap_layer * self._column_gap + 128.0,
        )
        return right_edge + self._WIRE_STUB + lane * self._WIRE_TRACK_STEP

    def _right_track_x(self, layer: int, lane: int) -> float:
        """Return a right-side escape track for bottom-routed wires."""
        right_edge = self._column_rights.get(
            layer,
            self._MARGIN_X + layer * self._column_gap + 128.0,
        )
        return right_edge + self._WIRE_STUB + lane * self._WIRE_TRACK_STEP

    def _left_track_x(self, layer: int, lane: int) -> float:
        """Return a left-side escape track for bottom-routed wires."""
        fallback = self._MARGIN_X + layer * self._column_gap
        left_edge = self._column_lefts.get(layer, fallback)
        return max(24.0, left_edge - self._WIRE_STUB - lane * self._WIRE_TRACK_STEP)

    def _route_extent(self) -> tuple[float, float]:
        """Return the bottom-right extent of routed wire paths."""
        max_x = 0.0
        max_y = 0.0
        for connection in self._connections:
            source_id, source_port, dest_id, dest_port = connection
            start = self._port_positions.get((source_id, source_port, "out"))
            end = self._port_positions.get((dest_id, dest_port, "in"))
            if start is None or end is None:
                continue
            for x_pos, y_pos in self._wire_points(connection, start, end):
                max_x = max(max_x, x_pos)
                max_y = max(max_y, y_pos)
        return max_x, max_y

    def _stroke_polyline(
        self,
        gc: wx.GraphicsContext,
        points: list[tuple[float, float]],
    ) -> None:
        """Stroke a path through a list of points."""
        if len(points) < 2:
            return
        path = gc.CreatePath()
        path.MoveToPoint(*points[0])
        for point in points[1:]:
            path.AddLineToPoint(*point)
        gc.StrokePath(path)

    def _signal_colour(self, device_id: int, port_id: int | None) -> wx.Colour:
        """Return a live signal colour for devices that explicitly show state."""
        device = self.devices.get_device(device_id)
        if device is None:
            return self._UNKNOWN
        signal = device.outputs.get(port_id)
        if signal == self.devices.HIGH:
            return self._HIGH
        if signal == self.devices.LOW:
            return self._LOW
        if signal in (self.devices.RISING, self.devices.FALLING):
            return self._EDGE
        return self._UNKNOWN

    def _draw_devices(self, gc: wx.GraphicsContext) -> None:
        """Draw each device symbol in front of the wires."""
        for device_id in sorted(
            self._nodes,
            key=lambda item: (self._nodes[item].x, self._nodes[item].y),
        ):
            device = self.devices.get_device(device_id)
            node = self._nodes[device_id]
            if device is None:
                continue
            kind = device.device_kind
            if kind in (self.devices.AND, self.devices.NAND):
                self._draw_and_gate(gc, node, inverted=(kind == self.devices.NAND))
            elif kind in (self.devices.OR, self.devices.NOR, self.devices.XOR):
                self._draw_or_gate(
                    gc,
                    node,
                    xor=(kind == self.devices.XOR),
                    inverted=(kind == self.devices.NOR),
                )
            elif kind == self.devices.D_TYPE:
                self._draw_dtype(gc, node, device)
            elif kind == self.devices.SWITCH:
                self._draw_switch(gc, node, device)
            elif kind == self.devices.CLOCK:
                self._draw_clock(gc, node, device)
            else:
                self._draw_box_device(gc, node, device)

            self._draw_device_name(gc, node)
            self._draw_ports(gc, node, device)

    def _symbol_pen(self) -> wx.Pen:
        """Return the common symbol outline pen."""
        return wx.Pen(self._TEXT, 2)

    def _text_extent(
        self,
        gc: wx.GraphicsContext,
        text: str,
    ) -> tuple[float, float]:
        """Return width and height for text measured by a graphics context."""
        extent = gc.GetTextExtent(text)
        return float(extent[0]), float(extent[1])

    def _draw_device_name(self, gc: wx.GraphicsContext, node: _Node) -> None:
        """Draw the device instance name above its symbol."""
        name = self.devices.names.get_name_string(node.device_id) or ""
        gc.SetFont(gui_font(delta=-1, bold=True), self._SECONDARY_TEXT)
        text_w, text_h = self._text_extent(gc, name)
        gc.DrawText(name, node.x + (node.w - text_w) / 2, node.y - text_h - 6)

    def _draw_and_gate(
        self,
        gc: wx.GraphicsContext,
        node: _Node,
        inverted: bool,
    ) -> None:
        """Draw an IEEE-style AND or NAND symbol."""
        x_pos, y_pos, width, height = node.x, node.y, node.w, node.h
        round_start = x_pos + width * 0.52
        mid_y = y_pos + height / 2

        path = gc.CreatePath()
        path.MoveToPoint(x_pos, y_pos)
        path.AddLineToPoint(round_start, y_pos)
        path.AddCurveToPoint(
            x_pos + width,
            y_pos,
            x_pos + width,
            y_pos + height,
            round_start,
            y_pos + height,
        )
        path.AddLineToPoint(x_pos, y_pos + height)
        path.AddLineToPoint(x_pos, y_pos)
        path.CloseSubpath()

        gc.SetBrush(wx.Brush(self._FILL))
        gc.SetPen(self._symbol_pen())
        gc.DrawPath(path)
        if inverted:
            self._draw_bubble(gc, x_pos + width + self._BUBBLE_RADIUS, mid_y)
        self._draw_gate_kind(gc, node, "NAND" if inverted else "AND")

    def _draw_or_gate(
        self,
        gc: wx.GraphicsContext,
        node: _Node,
        xor: bool,
        inverted: bool,
    ) -> None:
        """Draw an IEEE-style OR, NOR or XOR symbol."""
        x_pos, y_pos, width, height = node.x, node.y, node.w, node.h
        mid_y = y_pos + height / 2

        path = gc.CreatePath()
        path.MoveToPoint(x_pos + width * 0.18, y_pos + height)
        path.AddCurveToPoint(
            x_pos + width * 0.45,
            y_pos + height,
            x_pos + width * 0.82,
            y_pos + height * 0.82,
            x_pos + width,
            mid_y,
        )
        path.AddCurveToPoint(
            x_pos + width * 0.82,
            y_pos + height * 0.18,
            x_pos + width * 0.45,
            y_pos,
            x_pos + width * 0.18,
            y_pos,
        )
        path.AddCurveToPoint(
            x_pos + width * 0.36,
            y_pos + height * 0.28,
            x_pos + width * 0.36,
            y_pos + height * 0.72,
            x_pos + width * 0.18,
            y_pos + height,
        )
        path.CloseSubpath()

        gc.SetBrush(wx.Brush(self._FILL))
        gc.SetPen(self._symbol_pen())
        gc.DrawPath(path)

        if xor:
            xor_path = gc.CreatePath()
            xor_path.MoveToPoint(x_pos + width * 0.03, y_pos + height)
            xor_path.AddCurveToPoint(
                x_pos + width * 0.22,
                y_pos + height * 0.72,
                x_pos + width * 0.22,
                y_pos + height * 0.28,
                x_pos + width * 0.03,
                y_pos,
            )
            gc.StrokePath(xor_path)

        if inverted:
            self._draw_bubble(gc, x_pos + width + self._BUBBLE_RADIUS, mid_y)

        if xor:
            label = "XOR"
        elif inverted:
            label = "NOR"
        else:
            label = "OR"
        self._draw_gate_kind(gc, node, label)

    def _draw_gate_kind(self, gc: wx.GraphicsContext, node: _Node, label: str) -> None:
        """Draw a small gate kind label under the symbol."""
        gc.SetFont(gui_font(delta=-2), self._SECONDARY_TEXT)
        text_w, text_h = self._text_extent(gc, label)
        gc.DrawText(
            label,
            node.x + (node.w - text_w) / 2,
            node.y + node.h + text_h / 3,
        )

    def _draw_dtype(
        self,
        gc: wx.GraphicsContext,
        node: _Node,
        device: Device,
    ) -> None:
        """Draw a D-type as a rectangular block with all ports visible."""
        gc.SetBrush(wx.Brush(self._FILL))
        gc.SetPen(self._symbol_pen())
        gc.DrawRectangle(node.x, node.y, node.w, node.h)

        title = "D-TYPE"
        gc.SetFont(gui_font(delta=1, bold=True), self._TEXT)
        text_w, text_h = self._text_extent(gc, title)
        gc.DrawText(
            title,
            node.x + (node.w - text_w) / 2,
            node.y + (node.h - text_h) / 2,
        )

        self._draw_dtype_port_labels(gc, node, device)
        self._draw_clock_triangle(gc, node, device)

    def _draw_dtype_port_labels(
        self,
        gc: wx.GraphicsContext,
        node: _Node,
        device: Device,
    ) -> None:
        """Label every D-type input and output inside the box."""
        gc.SetFont(gui_font(delta=-2), self._SECONDARY_TEXT)
        for input_id in self._ordered_inputs(device):
            name = self.devices.names.get_name_string(input_id) or ""
            y_pos = self._port_positions[(node.device_id, input_id, "in")][1]
            gc.DrawText(name, node.x + 14, y_pos - 7)

        for output_id in self._ordered_outputs(device):
            name = self.devices.names.get_name_string(output_id) or ""
            y_pos = self._port_positions[(node.device_id, output_id, "out")][1]
            text_w, _text_h = self._text_extent(gc, name)
            gc.DrawText(name, node.x + node.w - text_w - 14, y_pos - 7)

    def _draw_clock_triangle(
        self,
        gc: wx.GraphicsContext,
        node: _Node,
        device: Device,
    ) -> None:
        """Draw the D-type clock triangle beside its CLK input."""
        if self.devices.CLK_ID not in device.inputs:
            return
        clk_y = self._port_positions[(node.device_id, self.devices.CLK_ID, "in")][1]
        path = gc.CreatePath()
        path.MoveToPoint(node.x, clk_y - 8)
        path.AddLineToPoint(node.x + 12, clk_y)
        path.AddLineToPoint(node.x, clk_y + 8)
        gc.SetPen(self._symbol_pen())
        gc.StrokePath(path)

    def _draw_switch(
        self,
        gc: wx.GraphicsContext,
        node: _Node,
        device: Device,
    ) -> None:
        """Draw a small state-coloured switch box."""
        signal = device.outputs.get(None)
        is_high = signal in (self.devices.HIGH, self.devices.RISING)
        fill = self._signal_colour(node.device_id, None)
        gc.SetBrush(wx.Brush(fill))
        gc.SetPen(wx.Pen(mix_colours(fill, self._TEXT, 0.38), 2))
        gc.DrawRectangle(node.x, node.y, node.w, node.h)

        label = "ON" if is_high else "OFF"
        gc.SetFont(gui_font(delta=-1, bold=True), wx.Colour(8, 10, 18))
        text_w, text_h = self._text_extent(gc, label)
        gc.DrawText(
            label,
            node.x + (node.w - text_w) / 2,
            node.y + (node.h - text_h) / 2,
        )

    def _draw_clock(
        self,
        gc: wx.GraphicsContext,
        node: _Node,
        device: Device,
    ) -> None:
        """Draw a clock as a simple labelled box."""
        gc.SetBrush(wx.Brush(self._CLOCK_FILL))
        gc.SetPen(self._symbol_pen())
        gc.DrawRectangle(node.x, node.y, node.w, node.h)

        label = "CLOCK"
        period = f"T={device.clock_half_period}" if device.clock_half_period else ""
        gc.SetFont(gui_font(delta=-1, bold=True), self._TEXT)
        text_w, text_h = self._text_extent(gc, label)
        gc.DrawText(
            label,
            node.x + (node.w - text_w) / 2,
            node.y + node.h / 2 - text_h,
        )
        if period:
            gc.SetFont(gui_font(delta=-2), self._SECONDARY_TEXT)
            period_w, period_h = self._text_extent(gc, period)
            gc.DrawText(
                period,
                node.x + (node.w - period_w) / 2,
                node.y + node.h / 2 + period_h / 4,
            )

    def _draw_box_device(
        self,
        gc: wx.GraphicsContext,
        node: _Node,
        device: Device,
    ) -> None:
        """Draw an unknown device as a neutral rectangular block."""
        gc.SetBrush(wx.Brush(self._FILL))
        gc.SetPen(wx.Pen(self._BORDER, 2))
        gc.DrawRectangle(node.x, node.y, node.w, node.h)

        kind = ""
        if device.device_kind is not None:
            kind = self.devices.names.get_name_string(device.device_kind) or ""
        gc.SetFont(gui_font(delta=-1, bold=True), self._TEXT)
        text_w, text_h = self._text_extent(gc, kind)
        gc.DrawText(
            kind,
            node.x + (node.w - text_w) / 2,
            node.y + (node.h - text_h) / 2,
        )

    def _draw_bubble(self, gc: wx.GraphicsContext, x_pos: float, y_pos: float) -> None:
        """Draw an inversion bubble."""
        radius = self._BUBBLE_RADIUS
        gc.SetBrush(wx.Brush(self._FILL))
        gc.SetPen(self._symbol_pen())
        gc.DrawEllipse(x_pos - radius, y_pos - radius, radius * 2, radius * 2)

    def _draw_ports(self, gc: wx.GraphicsContext, node: _Node, device: Device) -> None:
        """Draw input and output anchor dots for a device."""
        for input_id in self._ordered_inputs(device):
            x_pos, y_pos = self._port_positions[(node.device_id, input_id, "in")]
            self._draw_port_dot(gc, x_pos, y_pos, self._BG)

        for output_id in self._ordered_outputs(device):
            x_pos, y_pos = self._port_positions[(node.device_id, output_id, "out")]
            self._draw_port_dot(gc, x_pos, y_pos, self._WIRE_DOT)

    def _draw_port_dot(
        self,
        gc: wx.GraphicsContext,
        x_pos: float,
        y_pos: float,
        fill: wx.Colour,
    ) -> None:
        """Draw a single circular port marker."""
        radius = self._PORT_RADIUS
        gc.SetBrush(wx.Brush(fill))
        gc.SetPen(wx.Pen(self._TEXT, 1))
        gc.DrawEllipse(x_pos - radius, y_pos - radius, radius * 2, radius * 2)
