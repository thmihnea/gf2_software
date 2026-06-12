"""Floating tooltip for signal inspection on the waveform canvas."""

import wx
from wx.core import Size


class HoverTooltip:
    """A lightweight popup that displays signal name, time, and value."""

    def __init__(self, parent: wx.Window) -> None:
        """Initialize tooltip."""
        self._parent = parent
        self._popup: wx.PopupWindow | None = None
        self._label: wx.StaticText | None = None
        self._last_text = ""
        self._last_position: tuple[int, int] | None = None

    def show(self, screen_pos: wx.Point, text: str) -> None:
        """Display the tooltip near the given screen position."""
        position = (screen_pos.x, screen_pos.y)
        if (
            self._popup is not None
            and self._popup.IsShown()
            and text == self._last_text
            and position == self._last_position
        ):
            return

        if self._popup is None:
            self._popup = wx.PopupWindow(self._parent)
            self._label = wx.StaticText(self._popup, label="")
            self._popup.SetBackgroundColour(wx.Colour(30, 30, 30))
            self._label.SetForegroundColour(wx.WHITE)
            # Give the label a small internal margin
            self._popup.SetSize(wx.Size(0, 0))

        self._label.SetLabel(text)  # pyright: ignore[reportOptionalMemberAccess]
        label_size = self._label.GetBestSize() + wx.Size(12, 12)  # pyright: ignore[reportOperatorIssue, reportOptionalMemberAccess]
        self._popup.SetSize(label_size)

        # Position above the cursor, offset right and up
        canvas_screen = self._parent.ClientToScreen(wx.Point(0, 0))
        tip_pos = canvas_screen + screen_pos + wx.Point(16, -label_size.height - 8)  # pyright: ignore[reportOperatorIssue]
        # Keep it within the display bounds
        display = wx.Display.GetFromPoint(tip_pos)
        if display != wx.NOT_FOUND:
            disp_rect = wx.Display(display).GetGeometry()
            tip_pos.x = max(
                disp_rect.x,
                min(tip_pos.x, disp_rect.x + disp_rect.width - label_size.width),
            )
            tip_pos.y = max(
                disp_rect.y,
                min(tip_pos.y, disp_rect.y + disp_rect.height - label_size.height),
            )
        self._popup.Position(tip_pos, Size(0, 0))
        self._popup.Show()
        self._last_text = text
        self._last_position = position

    def hide(self) -> None:
        """Hide the tooltip if it is visible."""
        if self._popup is not None and self._popup.IsShown():
            self._popup.Hide()
        self._last_text = ""
        self._last_position = None
