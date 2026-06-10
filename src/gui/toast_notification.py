"""Transient fading banner for important notices."""

from __future__ import annotations

import time
from collections.abc import Callable

import wx

from gui.theme import (
    COLOUR_DANGER,
    COLOUR_LOG_BACKGROUND,
    gui_font,
    mix_colours,
)


class ToastNotification(wx.EvtHandler):
    """A self-dismissing banner shown over the top of the main window.

    The banner stays fully opaque for a hold period and then fades out
    where the platform supports per-window transparency; elsewhere it
    simply disappears once the fade would have finished. It is purely
    informational: it never takes focus and swallows every mouse event,
    so neither clicking nor Esc can dismiss it — only the fade does.
    """

    _HOLD_SECONDS = 3.5
    _FADE_SECONDS = 0.9
    _TICK_MS = 30
    _TOP_MARGIN = 14

    def __init__(
        self,
        frame: wx.Frame,
        get_anchor_cb: Callable[[], wx.Window] | None = None,
    ) -> None:
        """Create a (hidden) banner attached to the main frame.

        ``get_anchor_cb`` returns the window to centre the banner over (the
        active 2D or 3D canvas); without it the banner spans the frame.
        """
        super().__init__()
        self._frame = frame
        self._get_anchor_cb = get_anchor_cb
        self._popup: wx.PopupWindow | None = None
        self._label: wx.StaticText | None = None
        self._shown_at = 0.0
        # the toast object owns the timer (not the popup) so a tick can
        # never fire into a destroyed window
        self._timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self._on_tick, self._timer)

    def show_error(self, text: str) -> None:
        """Display the banner with the given text in the error palette."""
        popup = self._ensure_popup()
        self._label.SetLabel(text)  # pyright: ignore[reportOptionalMemberAccess]
        popup.Layout()
        popup.Fit()
        self._reposition()
        if popup.CanSetTransparent():
            popup.SetTransparent(255)
        popup.Show()
        # showing again while visible restarts the hold and the fade
        self._shown_at = time.monotonic()
        self._timer.Start(self._TICK_MS)

    def _ensure_popup(self) -> wx.PopupWindow:
        """Create the popup and its label on first use."""
        if self._popup is not None and self._popup:
            return self._popup

        popup = wx.PopupWindow(self._frame)
        popup.SetWindowStyle(wx.BORDER_SIMPLE)
        popup.SetBackgroundColour(
            mix_colours(COLOUR_LOG_BACKGROUND, COLOUR_DANGER, 0.30)
        )

        label = wx.StaticText(popup, label="")
        label.SetForegroundColour(wx.Colour(255, 233, 235))
        label.SetFont(gui_font(bold=True))

        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(label, 0, wx.ALL, 12)
        popup.SetSizer(sizer)

        # swallow every mouse event so a click can neither dismiss nor
        # interact with the banner; it never takes focus either, so Esc
        # cannot reach it - the fade timer alone removes it
        popup.Bind(wx.EVT_MOUSE_EVENTS, lambda _e: None)
        label.Bind(wx.EVT_MOUSE_EVENTS, lambda _e: None)

        self._popup = popup
        self._label = label
        return popup

    def _reposition(self) -> None:
        """Centre the banner along the top edge of the anchor window.

        The anchor is the active canvas (2D or 3D), so the banner sits at
        the top of whichever view the user is looking at; without an anchor
        it spans the top of the frame's client area instead.
        """
        if self._popup is None:
            return
        anchor = self._get_anchor_cb() if self._get_anchor_cb is not None else None
        if anchor is not None and anchor:
            rect = anchor.GetScreenRect()
            origin = rect.GetTopLeft()
            width = rect.width
        else:
            origin = self._frame.ClientToScreen(wx.Point(0, 0))
            width = self._frame.GetClientSize().width
        size = self._popup.GetSize()
        x = origin.x + (width - size.width) // 2
        self._popup.SetPosition(wx.Point(x, origin.y + self._TOP_MARGIN))

    def _on_tick(self, _event: wx.TimerEvent) -> None:
        """Hold, then fade the banner out and hide it."""
        popup = self._popup
        if popup is None or not popup:
            self._timer.Stop()
            return

        elapsed = time.monotonic() - self._shown_at
        if elapsed <= self._HOLD_SECONDS:
            return

        fade_fraction = (elapsed - self._HOLD_SECONDS) / self._FADE_SECONDS
        if fade_fraction >= 1.0:
            self._timer.Stop()
            popup.Hide()
            if popup.CanSetTransparent():
                popup.SetTransparent(255)
            return
        if popup.CanSetTransparent():
            popup.SetTransparent(max(0, int(255 * (1.0 - fade_fraction))))
