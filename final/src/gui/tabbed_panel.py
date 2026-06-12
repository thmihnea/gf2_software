"""A dark-theme tab bar that switches between two content panels."""

import wx

from gui.flat_button import FlatButton
from gui.theme import COLOUR_BACKGROUND, COLOUR_BORDER, COLOUR_CARD


class RoundedPanel(wx.Panel):
    """A panel that draws a rounded rectangle matching the Card style."""

    _RADIUS = 12

    def __init__(self, parent):
        """Initialize with parent and background settings."""
        super().__init__(parent)
        self.SetBackgroundColour(COLOUR_CARD)
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.Bind(wx.EVT_PAINT, self._on_paint)

    def _on_paint(self, _event):
        dc = wx.AutoBufferedPaintDC(self)
        # Fill the outer corners with the parent's background colour
        dc.SetBackground(wx.Brush(COLOUR_BACKGROUND))
        dc.Clear()
        gc = wx.GraphicsContext.Create(dc)
        if gc is None:
            return
        w, h = self.GetClientSize()
        gc.SetBrush(wx.Brush(COLOUR_CARD))
        gc.SetPen(wx.Pen(COLOUR_BORDER, 1))
        gc.DrawRoundedRectangle(0.5, 0.5, w - 1, h - 1, self._RADIUS)


class TabbedPanel:
    """Two-tab container with custom styled buttons.

    Parameters
    ----------
    parent : wx.Window
        The parent window for the whole tabbed area.
    label1 : str
        Label for the first tab.
    label2 : str
        Label for the second tab.
    """

    # gap between the switch/monitors buttons
    _TAB_TOP_GAP = 4

    def __init__(self, parent: wx.Window, label1: str, label2: str) -> None:
        """Initialise the tab bar, content area, and button bindings."""
        # Outer panel that holds everything
        self.panel = wx.Panel(parent)
        self.panel.SetBackgroundColour(COLOUR_BACKGROUND)

        # Tab buttons
        self._btn1 = FlatButton(self.panel, label1, kind="primary")
        self._btn2 = FlatButton(self.panel, label2, kind="secondary")

        self.content = RoundedPanel(self.panel)
        self.content.SetBackgroundColour(COLOUR_CARD)
        self._content_sizer = wx.BoxSizer(wx.VERTICAL)
        self.content.SetSizer(self._content_sizer)

        # Tabs on top, content fills the rest
        tab_sizer = wx.BoxSizer(wx.HORIZONTAL)
        tab_sizer.Add(self._btn1, 1, wx.EXPAND)
        tab_sizer.Add(self._btn2, 1, wx.EXPAND)

        main_sizer = wx.BoxSizer(wx.VERTICAL)
        main_sizer.AddSpacer(self._TAB_TOP_GAP)
        main_sizer.Add(tab_sizer, 0, wx.EXPAND)
        main_sizer.AddSpacer(self._TAB_TOP_GAP)
        main_sizer.Add(self.content, 1, wx.EXPAND)
        self.panel.SetSizer(main_sizer)

        self._pages = [None, None]
        self._active_index = -1

        # React to button clicks
        self._btn1.Bind(wx.EVT_BUTTON, lambda _event: self._on_tab_click(0))
        self._btn2.Bind(wx.EVT_BUTTON, lambda _event: self._on_tab_click(1))

    def set_page(self, index: int, page: wx.Panel) -> None:
        """Store a panel for the given tab index (0 or 1).

        If the page is for the currently active tab, it is immediately shown.
        """
        self._pages[index] = page  # pyright: ignore[reportCallIssue, reportArgumentType]

    def _on_tab_click(self, index: int) -> None:
        """Switch the visible page and update the button styles."""
        if index == self._active_index:
            return

        # Deactivate old button
        old_btn = self._btn1 if self._active_index == 0 else self._btn2
        old_btn._kind = "secondary"
        old_btn.Refresh()

        # Activate new button
        new_btn = self._btn1 if index == 0 else self._btn2
        new_btn._kind = "primary"
        new_btn.Refresh()

        # Hide old page, show new page
        old_page = self._pages[self._active_index]
        if old_page:
            self._content_sizer.Detach(old_page)
            old_page.Hide()
        new_page = self._pages[index]
        if new_page:
            new_page.Reparent(self.content)
            self._content_sizer.Add(new_page, 1, wx.EXPAND)
            new_page.Show()

        self._active_index = index
        self.content.Layout()

    def set_tab_labels(self, label1: str, label2: str) -> None:
        """Update the text of both tab buttons."""
        self._btn1.SetLabel(label1)
        self._btn2.SetLabel(label2)
