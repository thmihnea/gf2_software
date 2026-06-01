"""Camera / viewport controller for the waveform canvas."""

from __future__ import annotations

import wx


class ViewportController:
    """Manages pan, zoom, and world screen coordinate transforms.

    Does not depend on OpenGL or the monitor data.  All content-size
    information is obtained via an injected callback.
    """

    # View constants
    _MIN_ZOOM: float = 0.25
    _MAX_ZOOM: float = 8.0
    _EDGE_MARGIN: float = 24.0
    _WHEEL_PAN_STEP: float = 22.0

    def __init__(
        self,
        get_content_extent_cb,  # () -> (float, float)  (world_w, world_h)
        request_refresh_cb,  # () -> None  (canvas.Refresh)
        get_canvas_size_cb,  # () -> (int, int)  (width, height)
    ) -> None:
        """Initialize viewport properties."""
        self._get_content_extent = get_content_extent_cb
        self._request_refresh = request_refresh_cb
        self._get_canvas_size = get_canvas_size_cb

        # Camera state.
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.zoom = 1.0

        # Panning state.
        self._last_mouse_x = 0.0
        self._last_mouse_y = 0.0
        self._is_panning = False
        self._gesture_last_scale = 1.0

    # Coordinate Quries

    def visible_world_x_range(self) -> tuple[float, float]:
        """Return the world-space x-interval visible on screen."""
        w, _ = self._get_canvas_size()
        left = (0.0 - self.pan_x) / self.zoom
        right = (float(w) - self.pan_x) / self.zoom
        return left, right

    def visible_world_y_range(self) -> tuple[float, float]:
        """Return the world-space y-interval visible on screen."""
        _, h = self._get_canvas_size()
        bottom = (0.0 - self.pan_y) / self.zoom
        top = (float(h) - self.pan_y) / self.zoom
        return bottom, top

    def world_from_screen(
        self, screen_x: float, screen_y: float
    ) -> tuple[float, float]:
        """Convert a canvas pixel coordinate to world space."""
        wx = (screen_x - self.pan_x) / self.zoom
        wy = (screen_y - self.pan_y) / self.zoom
        return wx, wy

    # Viewport Manipulation

    def pan_to(self, pan_x: float, pan_y: float) -> None:
        """Set the pan position and clamp it immediately."""
        self.pan_x = pan_x
        self.pan_y = pan_y
        self.clamp()

    def zoom_at(self, screen_x: float, screen_y: float, factor: float) -> None:
        """Zoom by ``factor``, keeping the world point under the cursor fixed."""
        new_zoom = max(self._MIN_ZOOM, min(self._MAX_ZOOM, self.zoom * factor))
        if new_zoom == self.zoom:
            return

        # World point under cursor before zoom
        world_x, world_y = self.world_from_screen(screen_x, screen_y)
        self.zoom = new_zoom
        # Adjust pan so the same world point stays under the cursor
        self.pan_x = screen_x - world_x * self.zoom
        self.pan_y = screen_y - world_y * self.zoom
        self.clamp()

    def reset(self) -> None:
        """Restore the default view (pan 0, zoom 1)."""
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.zoom = 1.0
        self.clamp()

    def apply_transform(self) -> None:
        """Apply the current pan/zoom to the OpenGL modelview matrix.

        Call this inside the GL context before drawing.
        """
        import OpenGL.GL as GL

        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glLoadIdentity()
        GL.glTranslatef(self.pan_x, self.pan_y, 0.0)
        GL.glScalef(self.zoom, self.zoom, 1.0)

    # Anchor helpers (used when monitors change)

    def capture_trace_top_anchor(self) -> float:
        """Return the screen y-position of the trace-content top edge."""
        _, screen_h = self._get_canvas_size()
        content_w, content_h = self._get_content_extent()
        if content_h == 0:
            return float(screen_h - self._EDGE_MARGIN)
        return self.pan_y + content_h * self.zoom

    def restore_trace_top_anchor(self, anchor_screen_y: float) -> None:
        """Adjust pan_y so top of content returns to same screen position."""
        _, content_h = self._get_content_extent()
        self.pan_y = anchor_screen_y - content_h * self.zoom
        self.clamp()

    # Pan clamping

    def clamp(self) -> None:
        """Constrain pan so the content never disappears beyond margins."""
        screen_w, screen_h = self._get_canvas_size()
        content_w, content_h = self._get_content_extent()
        margin = self._EDGE_MARGIN

        scaled_w = content_w * self.zoom
        scaled_h = content_h * self.zoom

        # Horizontal
        if scaled_w > screen_w:
            self.pan_x = max(
                screen_w - scaled_w - margin,
                min(margin, self.pan_x),
            )
        else:
            self.pan_x = margin

        # Vertical
        if scaled_h > screen_h:
            self.pan_y = max(
                screen_h - scaled_h - margin,
                min(margin, self.pan_y),
            )
        else:
            # Keep content top‑aligned when it fits
            self.pan_y = screen_h - scaled_h - margin

    # Input handlers

    def handle_mouse(self, event: wx.MouseEvent, canvas_height: int) -> bool:
        """Process a mouse event; return True if a redraw is needed."""
        redraw = False
        # wx y=0 at top, OpenGL y=0 at bottom
        mx = event.GetX()
        my = canvas_height - event.GetY()

        if event.ButtonDown():
            self._last_mouse_x = mx
            self._last_mouse_y = my
            self._is_panning = True

        elif event.ButtonUp():
            self._is_panning = False

        elif event.Leaving() and not self._is_panning:
            pass

        if event.Dragging() and self._is_panning:
            self.pan_to(
                self.pan_x + mx - self._last_mouse_x,
                self.pan_y + my - self._last_mouse_y,
            )
            self._last_mouse_x = mx
            self._last_mouse_y = my
            return True

        rotation = event.GetWheelRotation()
        delta = event.GetWheelDelta()
        if rotation != 0 and delta != 0:
            notches = rotation / delta
            if event.ControlDown():
                self.zoom_at(mx, my, 1.08**notches)
            else:
                step = notches * self._WHEEL_PAN_STEP
                horizontal = (
                    event.GetWheelAxis() == wx.MOUSE_WHEEL_HORIZONTAL
                    or event.ShiftDown()
                )
                if horizontal:
                    self.pan_to(self.pan_x - step, self.pan_y)
                else:
                    # wx and OpenGL y directions are opposite
                    self.pan_to(self.pan_x, self.pan_y - step)
            redraw = True

        return redraw

    def handle_gesture_zoom(self, event: wx.GestureEvent, canvas_height: int) -> bool:
        """Process a pinch-zoom gesture; return True if a redraw is needed."""
        if event.IsGestureStart():
            self._gesture_last_scale = 1.0

        cumulative = event.GetZoomFactor()
        factor = cumulative / self._gesture_last_scale
        self._gesture_last_scale = cumulative

        pos = event.GetPosition()
        self.zoom_at(pos.x, canvas_height - pos.y, factor)
        return True

    def cancel_pan(self) -> None:
        """Reset panning state (e.g. when mouse capture is lost)."""
        self._is_panning = False
