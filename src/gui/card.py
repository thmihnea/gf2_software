"""
Rounded card container.

This module is one of the pieces that make up
our GUI. Its aim is to simply instantiate a card. It
is the basic section container. Monitors, switches, etc.
all use the basic card to contain their functionality.
"""

from __future__ import annotations

import wx

from gui.theme import COLOUR_BORDER, COLOUR_CARD, COLOUR_TEXT, gui_font


class Card(wx.Panel):
    """The basic card class."""

    _PAD: int = 14  # 14 pixels between header and child
    _RADIUS: int = 12  # 12px, this means how rounded the corners are

    def __init__(self, parent: wx.Window, title: str):
        """Initialise the card header and content sizer."""
        # standard wx init with super?
        super().__init__(parent)

        # retrieve the colour of the parent's background
        self._frame_bg_colour: wx.Colour = parent.GetBackgroundColour()

        # self-explanatory, just set bg colour, style, and bind
        # everything. EVT_PAINT is what fires when the card must be
        # redrawn. EVT_ERASE_BACKGROUND is called before painting.
        # we bind it to a noop.
        self.SetBackgroundColour(COLOUR_CARD)
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.Bind(wx.EVT_PAINT, self._on_paint)
        self.Bind(wx.EVT_ERASE_BACKGROUND, lambda _e: None)

        # set the header colours and fonts
        self.header: wx.StaticText = wx.StaticText(self, label=title)
        self.header.SetForegroundColour(COLOUR_TEXT)
        self.header.SetBackgroundColour(COLOUR_CARD)
        self.header.SetFont(gui_font(delta=1, bold=True))

        # empty sizer. the gui later adds the content.
        self.content: wx.BoxSizer = wx.BoxSizer(wx.VERTICAL)

        # this contains the title header
        # and the content area.
        inner = wx.BoxSizer(wx.VERTICAL)
        inner.Add(self.header, 0, wx.EXPAND | wx.BOTTOM, 10)
        inner.Add(self.content, 1, wx.EXPAND)

        # pad around the card on the outer area.
        outer = wx.BoxSizer(wx.VERTICAL)
        outer.Add(inner, 1, wx.EXPAND | wx.ALL, self._PAD)
        self.SetSizer(outer)

    def _on_paint(self, _event: wx.PaintEvent):
        """
        Fallback before a redraw event.

        This is our fallback that gets called whenever
        wx decides to redraw the card.
        """
        # create the "drawing context". we use buffer to
        # draw off-screen first, then show the result.
        # this is for anti-flickering.
        dc: wx.AutoBufferedPaintDC = wx.AutoBufferedPaintDC(self)

        # set bg with the parent colour
        dc.SetBackground(wx.Brush(self._frame_bg_colour))
        dc.Clear()  # paint rounded-corner gaps in the window colour

        # we use this to draw smoother edges.
        gc: wx.GraphicsContext = wx.GraphicsContext.Create(dc)
        if gc is None:
            return

        # width, height of the card.
        # using these, we can draw the rounded-edge
        # rectangle handled in gc.
        w, h = self.GetClientSize()
        gc.SetBrush(wx.Brush(COLOUR_CARD))
        gc.SetPen(wx.Pen(COLOUR_BORDER, 1))
        gc.DrawRoundedRectangle(0.5, 0.5, w - 1, h - 1, self._RADIUS)
