"""Flat button class. This is used for language/run/continue."""

from __future__ import annotations

import wx

from gui.theme import (
    COLOUR_ACCENT,
    COLOUR_BACKGROUND,
    COLOUR_BORDER,
    COLOUR_CARD,
    COLOUR_DANGER,
    COLOUR_SECONDARY_TEXT,
    gui_font,
    mix_colours,
    shift_colour,
)


class FlatButton(wx.Control):
    """A very simple flat button. It is just a button."""

    _RADIUS = 8

    def __init__(
        self,
        parent: wx.Window,
        label: str = "",
        kind: str = "primary",
        min_width: int = 0,
    ):
        """Initialise the button state and mouse bindings."""
        super().__init__(parent, style=wx.BORDER_NONE)
        self._label = label
        self._kind = kind
        self._min_width = min_width
        self._hover = False
        self._pressed = False

        self.SetFont(gui_font(bold=(kind == "primary")))
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.SetCursor(wx.Cursor(wx.CURSOR_HAND))

        # the button is mouse-only (no space/enter activation), so taking
        # keyboard focus gains nothing and loses a lot: on GTK a click moves
        # focus here, and if the button is then disabled (run/continue during
        # a simulation) focus drops to nothing, killing the frame's
        # EVT_CHAR_HOOK shortcuts (Esc to unpause the 3D camera, Enter to
        # continue) until the user clicks another focusable widget.
        self.SetCanFocus(False)

        self.Bind(wx.EVT_PAINT, self._on_paint)
        self.Bind(wx.EVT_ERASE_BACKGROUND, lambda _e: None)
        self.Bind(wx.EVT_LEFT_DOWN, self._on_down)
        self.Bind(wx.EVT_LEFT_UP, self._on_up)
        self.Bind(wx.EVT_ENTER_WINDOW, self._on_enter)
        self.Bind(wx.EVT_LEAVE_WINDOW, self._on_leave)
        self.Bind(wx.EVT_MOTION, self._on_motion)
        self.Bind(wx.EVT_MOUSE_CAPTURE_LOST, self._on_capture_lost)
        self.Bind(wx.EVT_SET_CURSOR, self._on_set_cursor)

    # -- sizing -------------------------------------------------------------
    def DoGetBestSize(self):
        """
        Return the best size for the current label.

        This is a default wx method, do not change.
        """
        dc = wx.ClientDC(self)
        dc.SetFont(self.GetFont())
        tw, th = dc.GetTextExtent(self._label or "Ag")
        width = max(tw + 28, self._min_width)
        return wx.Size(width, th + 18)

    def SetLabel(self, label):
        """
        Set the visible button label.

        This is a default wx method, do not change.
        """
        self._label = label
        self.InvalidateBestSize()
        self.Refresh(False)

    def GetLabel(self):
        """
        Return the current button label.

        This is a default wx method, do not change.
        """
        return self._label

    def Enable(self, enable=True):
        """
        Enable or disable the button and repaint it.

        This is a default wx method, do not change.
        """
        result = super().Enable(enable)
        self.Refresh()
        return result

    def _colours(self):
        """Return (fill, text, border-or-None) for the current state."""
        if not self.IsEnabled():
            return (
                mix_colours(COLOUR_BACKGROUND, COLOUR_CARD, 0.5),
                COLOUR_SECONDARY_TEXT,
                COLOUR_BORDER,
            )

        if self._kind == "primary":
            fill = COLOUR_ACCENT
            if self._pressed:
                fill = shift_colour(COLOUR_ACCENT, -36)
            elif self._hover:
                fill = shift_colour(COLOUR_ACCENT, -18)
            return fill, wx.Colour(255, 255, 255), None

        if self._kind == "danger":
            accent = COLOUR_DANGER
        else:  # secondary
            accent = COLOUR_ACCENT

        fill = COLOUR_CARD
        if self._pressed:
            fill = mix_colours(COLOUR_CARD, accent, 0.16)
        elif self._hover:
            fill = mix_colours(COLOUR_CARD, accent, 0.08)
        return fill, accent, mix_colours(accent, COLOUR_CARD, 0.55)

    def _on_paint(self, _event):
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(self.GetParent().GetBackgroundColour()))
        dc.Clear()

        gc = wx.GraphicsContext.Create(dc)
        if gc is None:
            return
        w, h = self.GetClientSize()
        fill, text_colour, border = self._colours()

        gc.SetBrush(wx.Brush(fill))
        gc.SetPen(wx.Pen(border, 1) if border else wx.Pen(fill, 1))
        gc.DrawRoundedRectangle(0.5, 0.5, w - 1, h - 1, self._RADIUS)

        gc.SetFont(self.GetFont(), text_colour)
        tw, th = gc.GetTextExtent(self._label)
        gc.DrawText(self._label, (w - tw) / 2, (h - th) / 2)

    def _inside(self, event) -> bool:
        return wx.Rect(self.GetSize()).Contains(event.GetPosition())

    def _on_down(self, _event):
        if not self.IsEnabled():
            return
        self._pressed = True
        if not self.HasCapture():
            self.CaptureMouse()
        self.Refresh()

    def _on_up(self, event):
        if self.HasCapture():
            self.ReleaseMouse()
        fire = self._pressed and self.IsEnabled() and self._inside(event)
        self._pressed = False
        self.Refresh()
        if fire:
            evt = wx.CommandEvent(wx.wxEVT_BUTTON, self.GetId())
            evt.SetEventObject(self)
            wx.PostEvent(self.GetEventHandler(), evt)

    def _on_enter(self, _event):
        self._hover = True
        self.Refresh()

    def _on_leave(self, _event):
        self._hover = False
        self.Refresh()

    def _on_motion(self, _event):
        if self._pressed:
            self.Refresh()

    def _on_capture_lost(self, _event):
        self._pressed = False
        self.Refresh()

    def _on_set_cursor(self, event):
        event.SetCursor(wx.Cursor(wx.CURSOR_HAND))
