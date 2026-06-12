"""Floating readout for measurement cursor positions."""

import wx


class CursorInfo:
    """A small popup showing cursor A, B, and Δ ((delta cycles))."""

    def __init__(self, parent: wx.Window, bg_colour: wx.Colour) -> None:
        """Initialize cursor window."""
        self._parent = parent
        self._bg_colour = bg_colour
        self._popup: wx.PopupWindow | None = None
        self._lbl_a: wx.StaticText | None = None
        self._lbl_b: wx.StaticText | None = None
        self._lbl_delta: wx.StaticText | None = None

        # Keep track of last values to avoid unnecessary updates
        self._last_text = ""

    def show(self, text_a: str, text_b: str, text_delta: str) -> None:
        """Display or update the cursor info popup."""
        frame = wx.GetTopLevelParent(self._parent)
        if isinstance(frame, wx.Frame) and not frame.IsActive():
            self.hide()
            return
        # Rebuild the popup if the text changed
        new_text = f"{text_a}|{text_b}|{text_delta}"
        if new_text == self._last_text:
            return
        self._last_text = new_text

        if self._popup is None:
            self._popup = wx.PopupWindow(self._parent)
            self._popup.SetBackgroundColour(self._bg_colour)
            self._popup.SetWindowStyle(wx.BORDER_SIMPLE)

            # Use a horizontal sizer for the three labels
            sizer = wx.BoxSizer(wx.HORIZONTAL)

            self._lbl_a = wx.StaticText(self._popup, label="")
            self._lbl_a.SetForegroundColour(wx.Colour(255, 255, 255))  # white
            self._lbl_b = wx.StaticText(self._popup, label="")
            self._lbl_b.SetForegroundColour(wx.Colour(255, 255, 0))  # yellow
            self._lbl_delta = wx.StaticText(self._popup, label="")
            self._lbl_delta.SetForegroundColour(wx.Colour(200, 200, 200))  # grey

            font = self._parent.GetFont()
            font.SetPointSize(font.GetPointSize() + 1)
            font.SetWeight(wx.FONTWEIGHT_BOLD)

            for lbl in (self._lbl_a, self._lbl_b, self._lbl_delta):
                lbl.SetFont(font)
                sizer.Add(lbl, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 10)

            self._popup.SetSizer(sizer)

        self._lbl_a.SetLabel(text_a)  # pyright: ignore[reportOptionalMemberAccess]
        self._lbl_b.SetLabel(text_b)  # pyright: ignore[reportOptionalMemberAccess]
        self._lbl_delta.SetLabel(text_delta)  # pyright: ignore[reportOptionalMemberAccess]

        # Hide empty labels
        self._lbl_a.Show(bool(text_a))  # pyright: ignore[reportOptionalMemberAccess]
        self._lbl_b.Show(bool(text_b))  # pyright: ignore[reportOptionalMemberAccess]
        self._lbl_delta.Show(bool(text_delta))  # pyright: ignore[reportOptionalMemberAccess]

        self._popup.Layout()
        self._popup.Fit()

        # Position at top‑right of the parent canvas, with a small margin
        parent_rect = self._parent.GetScreenRect()
        popup_size = self._popup.GetSize()
        x = parent_rect.x + parent_rect.width - popup_size.width - 10
        y = parent_rect.y + 10
        self._popup.SetPosition(wx.Point(x, y))
        self._popup.Show()

    def hide(self) -> None:
        """Hide the popup if it exists."""
        if self._popup is not None:
            self._popup.Hide()
        self._last_text = ""

    def reposition(self) -> None:
        """Move the popup to the top-right corner without re-laying out."""
        if self._popup is None:
            return
        parent_rect = self._parent.GetScreenRect()
        popup_size = self._popup.GetSize()
        x = parent_rect.x + parent_rect.width - popup_size.width - 10
        y = parent_rect.y + 10
        self._popup.SetPosition(wx.Point(x, y))
