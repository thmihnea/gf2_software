"""Toggle button control (ON/OFF)."""

from __future__ import annotations

import wx

from gui.theme import COLOUR_ACCENT, COLOUR_OFF_STATE, shift_colour


class ToggleButton(wx.Control):
    """
    Toggle button class to be used in other components.

    This is a toggle button that looks similar to
    what we have on an iPhone/in more modern web-dev
    environments.
    """

    # width, height, margin
    # margin is the space between the knob and the
    # edge
    _W, _H, _MARGIN = 48, 28, 4

    def __init__(self, parent: wx.Window, value: bool = False):
        """Initialise the toggle value and mouse bindings."""
        super().__init__(parent, style=wx.BORDER_NONE)
        # use values true/false for on/off.
        # hover tracks if the mouse is over the
        # button.
        self._value: bool = bool(value)
        self._hover: bool = False

        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.SetCursor(wx.Cursor(wx.CURSOR_HAND))

        # bind on paint in case of EVT_PAINT (redraw).
        # no-op for erasing, not required.
        # left up means user click.
        # enter window means mouse is hovering over.
        # leave window means mouse stopped hovering
        self.Bind(wx.EVT_PAINT, self._on_paint)
        self.Bind(wx.EVT_ERASE_BACKGROUND, lambda _e: None)
        self.Bind(wx.EVT_LEFT_UP, self._on_up)
        self.Bind(wx.EVT_ENTER_WINDOW, self._on_enter)
        self.Bind(wx.EVT_LEAVE_WINDOW, self._on_leave)

    def DoGetBestSize(self):
        """
        Return the fixed toggle size.

        This is a default wx method. Do not
        modify it!
        """
        return wx.Size(self._W, self._H)

    def GetValue(self):
        """
        Return whether the toggle is on.

        This is a default wx method. Do not
        modify it!
        """
        return self._value

    def SetValue(self, value):
        """
        Set whether the toggle is on and repaint it.

        This is a default wx method. Do not
        modify it!
        """
        self._value = bool(value)
        self.Refresh()

    def _on_paint(self, _event: wx.PaintEvent):
        """Call on a paint event (redraw)."""
        # buffer to not start instantly. do it
        # in bg and then show to user.
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(self.GetParent().GetBackgroundColour()))
        dc.Clear()

        # create the graphicx context and render.
        gc = wx.GraphicsContext.Create(dc)
        if gc is None:
            return
        w, h = self.GetClientSize()

        track = COLOUR_ACCENT if self._value else COLOUR_OFF_STATE
        if self._hover:
            track = shift_colour(track, -12)
        gc.SetPen(wx.TRANSPARENT_PEN)
        gc.SetBrush(wx.Brush(track))
        gc.DrawRoundedRectangle(0.5, 0.5, w - 1, h - 1, (h - 1) / 2)

        diameter = h - 2 * self._MARGIN
        knob_x = (w - self._MARGIN - diameter) if self._value else self._MARGIN
        gc.SetPen(wx.Pen(wx.Colour(0, 0, 0, 30), 1))
        gc.SetBrush(wx.Brush(wx.Colour(255, 255, 255)))
        gc.DrawEllipse(knob_x, self._MARGIN, diameter, diameter)

    def _on_up(self, _event: wx.MouseEvent):
        """Call on user click."""
        self._value = not self._value
        self.Refresh()
        evt = wx.CommandEvent(wx.wxEVT_TOGGLEBUTTON, self.GetId())
        evt.SetInt(int(self._value))
        evt.SetEventObject(self)
        wx.PostEvent(self.GetEventHandler(), evt)

    def _on_enter(self, _event: wx.MouseEvent):
        """Call on user hover."""
        self._hover = True
        self.Refresh()

    def _on_leave(self, _event: wx.MouseEvent):
        """Call when user does not hover anymore."""
        self._hover = False
        self.Refresh()
