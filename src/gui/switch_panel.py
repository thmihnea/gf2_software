"""Virtual switch list panel."""

from __future__ import annotations

import wx

from gui.gui_messages import GuiTranslator, GuiMessage
from gui.toggle_button import ToggleButton
from gui.theme import (
    COLOUR_ACCENT,
    COLOUR_BORDER,
    COLOUR_CARD,
    COLOUR_CARD_HOVER,
    COLOUR_SECONDARY_TEXT,
    COLOUR_TEXT,
    COLOUR_OFF_STATE,
    shift_colour,
)


class SwitchPanel(wx.ScrolledWindow):
    """Fast, virtual switch list.

    The previous implementation created three child windows per switch
    (``StaticText``, ``StaticText`` and ``ToggleButton``) inside a
    ``ScrolledPanel``. That makes scrolling expensive because wx has to move
    and repaint every child window. This version keeps the same public
    ``populate_switches`` API, but draws only the visible rows in one window and
    uses hit-testing to toggle switches.
    """

    _ROW_H = 40
    _PAD_X = 10
    _TOP_PAD = 8
    _BOTTOM_PAD = 4
    _TOGGLE_W = ToggleButton._W
    _TOGGLE_H = ToggleButton._H
    _TOGGLE_MARGIN = ToggleButton._MARGIN
    _WHEEL_STEP = 44
    _SCROLL_EASE = 0.46
    _SCROLL_EPS = 0.4

    def __init__(self, parent, toggle_callback, i18n: GuiTranslator):
        """Initialise the virtual switch list."""
        super().__init__(parent, style=wx.VSCROLL | wx.BORDER_NONE)
        self.toggle_callback = toggle_callback
        self.i18n = i18n

        self._all_switches: list[list[str | bool]] = []
        self._switches: list[list[str | bool]] = []
        self._filter_text = ""
        self._empty_message = self.i18n.get(GuiMessage.EMPTY_SWITCHES)
        self._hover_index: int | None = None
        self._hover_on_toggle = False
        self._target_scroll_y = 0.0
        self._scroll_timer = wx.Timer(self)

        self.SetBackgroundColour(COLOUR_CARD)
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.SetScrollRate(0, 1)  # pixel scrolling rather than coarse row jumps.

        self.Bind(wx.EVT_PAINT, self._on_paint)
        self.Bind(wx.EVT_ERASE_BACKGROUND, lambda _e: None)
        self.Bind(wx.EVT_SIZE, self._on_size)
        self.Bind(wx.EVT_LEFT_UP, self._on_left_up)
        self.Bind(wx.EVT_MOTION, self._on_motion)
        self.Bind(wx.EVT_LEAVE_WINDOW, self._on_leave)
        self.Bind(wx.EVT_MOUSEWHEEL, self._on_mousewheel)
        self.Bind(wx.EVT_TIMER, self._on_scroll_timer, self._scroll_timer)
        self.Bind(wx.EVT_WINDOW_DESTROY, self._on_destroy)

    def refresh_messages(self) -> None:
        """Refresh text that comes from the locale file."""
        self._empty_message = self.i18n.get(GuiMessage.EMPTY_SWITCHES)
        self.Refresh(False)

    def populate_switches(self, active_switches: list[tuple[str, bool]]):
        """Replace the backing data without rebuilding child widgets."""
        _, scroll_y = self.GetViewStart()
        self._all_switches = [[name, bool(state)] for name, state in active_switches]
        self._apply_filter(reset_scroll=False)

        max_scroll = self._max_scroll_y()
        self._target_scroll_y = min(scroll_y, max_scroll)
        self.Scroll(0, int(self._target_scroll_y))
        self.Refresh(False)

    def set_filter(self, query: str) -> None:
        """Filter rows live using a case-insensitive substring match."""
        normalised = query.strip().lower()
        if normalised == self._filter_text:
            return
        self._filter_text = normalised
        self._apply_filter(reset_scroll=True)

    def _apply_filter(self, reset_scroll: bool) -> None:
        """Rebuild the visible row view from the full backing list."""
        if self._filter_text:
            self._switches = [
                [name, state]
                for name, state in self._all_switches
                if self._filter_text in str(name).lower()
            ]
        else:
            self._switches = [row.copy() for row in self._all_switches]

        self._hover_index = None
        self._hover_on_toggle = False
        self._update_virtual_size()
        if reset_scroll:
            self._target_scroll_y = 0.0
            self.Scroll(0, 0)
        else:
            _, scroll_y = self.GetViewStart()
            self._target_scroll_y = min(scroll_y, self._max_scroll_y())
            self.Scroll(0, int(self._target_scroll_y))
        self.Refresh(False)

    def _set_backing_state(self, row_name: str, new_state: bool) -> None:
        """Update both the filtered row and the full backing row immediately."""
        for row in self._all_switches:
            if str(row[0]) == row_name:
                row[1] = new_state
                break

    # ── Layout / scrolling -------------------------------------------------
    def _content_height(self) -> int:
        """Return the virtual content height in pixels."""
        if not self._switches:
            return 0
        return self._TOP_PAD + len(self._switches) * self._ROW_H + self._BOTTOM_PAD

    def _max_scroll_y(self) -> int:
        """Return the largest valid vertical scroll position in pixels."""
        return max(0, self._content_height() - self.GetClientSize().height)

    def _update_virtual_size(self) -> None:
        """Keep the virtual canvas just tall enough for all rows."""
        client = self.GetClientSize()
        virtual_h = max(client.height, self._content_height())
        self.SetVirtualSize((max(1, client.width), max(1, virtual_h)))

    def _on_size(self, event):
        self._update_virtual_size()
        self.Refresh(False)
        event.Skip()

    def _scroll_to_y(self, y_pos: float, immediate: bool = False) -> None:
        """Set a target pixel scroll offset and optionally snap to it."""
        self._target_scroll_y = max(0.0, min(float(self._max_scroll_y()), float(y_pos)))
        if immediate:
            self.Scroll(0, int(round(self._target_scroll_y)))
            self.Refresh(False)
        elif not self._scroll_timer.IsRunning():
            self._scroll_timer.Start(12)

    def _scroll_by(self, delta_y: float) -> None:
        """Scroll immediately by a row-sized pixel delta."""
        self._scroll_to_y(self._target_scroll_y + delta_y, immediate=True)

    def _on_scroll_timer(self, _event) -> None:
        """Ease the native scrolled-window position towards its target."""
        _, current_y = self.GetViewStart()
        diff = self._target_scroll_y - current_y
        if abs(diff) <= self._SCROLL_EPS:
            self.Scroll(0, int(round(self._target_scroll_y)))
            self._scroll_timer.Stop()
            self.Refresh(False)
            return

        self.Scroll(0, int(round(current_y + diff * self._SCROLL_EASE)))
        self.Refresh(False)

    def _on_destroy(self, event):
        """Stop the scroll animation timer when the list is destroyed."""
        if event.GetEventObject() is self and self._scroll_timer.IsRunning():
            self._scroll_timer.Stop()
        event.Skip()

    def _on_mousewheel(self, event):
        """Use small pixel deltas so trackpads/wheels feel less jumpy."""
        if not self.IsEnabled():
            event.Skip()
            return

        rotation = event.GetWheelRotation()
        delta = event.GetWheelDelta()
        if rotation == 0 or delta == 0:
            event.Skip()
            return

        # Leave horizontal wheel events to wx in case the platform emits them.
        if (
            hasattr(event, "GetWheelAxis")
            and event.GetWheelAxis() == wx.MOUSE_WHEEL_HORIZONTAL
        ):
            event.Skip()
            return

        notches = rotation / delta
        self._scroll_by(-notches * self._WHEEL_STEP)

    # ── Hit testing --------------------------------------------------------
    def _row_at_window_pos(self, x: int, y: int) -> int | None:
        """Return the row index under the given window coordinates."""
        _, logical_y = self.CalcUnscrolledPosition(x, y)
        logical_y -= self._TOP_PAD
        if logical_y < 0:
            return None
        index = logical_y // self._ROW_H
        if 0 <= index < len(self._switches):
            return int(index)
        return None

    def _toggle_rect(self, index: int) -> wx.Rect:
        """Return the logical-coordinate rectangle of a row's pill toggle."""
        width = self.GetClientSize().width
        x = max(self._PAD_X, width - self._PAD_X - self._TOGGLE_W)
        y = self._TOP_PAD + index * self._ROW_H + (self._ROW_H - self._TOGGLE_H) // 2
        return wx.Rect(x, y, self._TOGGLE_W, self._TOGGLE_H)

    def _event_hits_toggle(self, event, index: int) -> bool:
        x, y = self.CalcUnscrolledPosition(event.GetX(), event.GetY())
        return self._toggle_rect(index).Contains(int(x), int(y))

    def _on_left_up(self, event):
        if not self.IsEnabled():
            event.Skip()
            return

        index = self._row_at_window_pos(event.GetX(), event.GetY())
        if index is None:
            return

        # Make the whole row clickable, while preserving toggle hit-testing for
        # cursor feedback. This matches the feel of web settings panels.
        switch_name, current_state = self._switches[index]
        switch_name = str(switch_name)
        new_state = not bool(current_state)
        self._switches[index][1] = new_state
        self._set_backing_state(switch_name, new_state)
        self._refresh_row(index)
        self.toggle_callback(switch_name, new_state)

    def _on_motion(self, event):
        if not self.IsEnabled():
            event.Skip()
            return

        index = self._row_at_window_pos(event.GetX(), event.GetY())
        on_toggle = bool(index is not None and self._event_hits_toggle(event, index))

        if index != self._hover_index or on_toggle != self._hover_on_toggle:
            old_index = self._hover_index
            self._hover_index = index
            self._hover_on_toggle = on_toggle
            cursor = wx.CURSOR_HAND if index is not None else wx.CURSOR_ARROW
            self.SetCursor(wx.Cursor(cursor))
            self._refresh_row(old_index)
            self._refresh_row(index)

    def _on_leave(self, _event):
        if self._hover_index is not None:
            old_index = self._hover_index
            self._hover_index = None
            self._hover_on_toggle = False
            self.SetCursor(wx.Cursor(wx.CURSOR_ARROW))
            self._refresh_row(old_index)

    def _refresh_row(self, index: int | None) -> None:
        """Refresh one visible row instead of repainting the whole virtual list."""
        if index is None or not (0 <= index < len(self._switches)):
            return
        _, window_y = self.CalcScrolledPosition(
            0,
            self._TOP_PAD + index * self._ROW_H,
        )
        rect = wx.Rect(0, int(window_y), self.GetClientSize().width, self._ROW_H)
        self.RefreshRect(rect, False)

    # ── Painting -----------------------------------------------------------
    def _visible_rows(self) -> tuple[int, int]:
        """Return the half-open range of rows that intersects the viewport."""
        _, top = self.GetViewStart()
        height = self.GetClientSize().height
        first = max(0, (top - self._TOP_PAD) // self._ROW_H)
        last = min(
            len(self._switches),
            (top + height - self._TOP_PAD) // self._ROW_H + 2,
        )
        return int(first), int(last)

    def _draw_pill(self, dc: wx.DC, rect: wx.Rect, is_on: bool, hovered: bool):
        """Draw a pill toggle matching the old ``ToggleButton`` visual style."""
        gc = wx.GraphicsContext.Create(dc)
        if gc is None:
            return

        track = COLOUR_ACCENT if is_on else COLOUR_OFF_STATE
        if hovered:
            track = shift_colour(track, -12)

        gc.SetPen(wx.TRANSPARENT_PEN)
        gc.SetBrush(wx.Brush(track))
        gc.DrawRoundedRectangle(
            rect.x + 0.5,
            rect.y + 0.5,
            rect.width - 1,
            rect.height - 1,
            (rect.height - 1) / 2,
        )

        diameter = rect.height - 2 * self._TOGGLE_MARGIN
        knob_x = (
            rect.x + rect.width - self._TOGGLE_MARGIN - diameter
            if is_on
            else rect.x + self._TOGGLE_MARGIN
        )
        knob_y = rect.y + self._TOGGLE_MARGIN

        gc.SetPen(wx.Pen(wx.Colour(0, 0, 0, 30), 1))
        gc.SetBrush(wx.Brush(wx.Colour(255, 255, 255)))
        gc.DrawEllipse(knob_x, knob_y, diameter, diameter)

    def _on_paint(self, _event):
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(COLOUR_CARD))
        dc.Clear()
        self.PrepareDC(dc)

        width = self.GetClientSize().width
        height = self.GetClientSize().height
        font = self.GetFont()
        dc.SetFont(font)

        if not self._switches:
            message = (
                self.i18n.get(GuiMessage.EMPTY_FILTERED, query=self._filter_text)
                if self._filter_text
                else self._empty_message
            )
            dc.SetTextForeground(COLOUR_SECONDARY_TEXT)
            dc.DrawLabel(
                message,
                wx.Rect(self._PAD_X, 0, max(1, width - 2 * self._PAD_X), height),
                wx.ALIGN_CENTER,
            )
            return

        first, last = self._visible_rows()
        for index in range(first, last):
            switch_name, current_state = self._switches[index]
            is_on = bool(current_state)
            row_y = self._TOP_PAD + index * self._ROW_H
            row_rect = wx.Rect(0, row_y, width, self._ROW_H)
            hovered = index == self._hover_index

            if hovered:
                dc.SetPen(wx.TRANSPARENT_PEN)
                dc.SetBrush(wx.Brush(COLOUR_CARD_HOVER))
                dc.DrawRectangle(row_rect)

            if index > 0:
                dc.SetPen(wx.Pen(COLOUR_BORDER, 1))
                dc.DrawLine(self._PAD_X, row_y, width - self._PAD_X, row_y)

            toggle_rect = self._toggle_rect(index)
            caption = self.i18n.get(
                GuiMessage.STATE_ON if is_on else GuiMessage.STATE_OFF
            )
            dc.SetTextForeground(COLOUR_ACCENT if is_on else COLOUR_SECONDARY_TEXT)
            caption_w, caption_h = dc.GetTextExtent(caption)
            caption_x = toggle_rect.x - caption_w - 10
            caption_y = row_y + (self._ROW_H - caption_h) // 2
            dc.DrawText(caption, caption_x, caption_y)

            label_rect = wx.Rect(
                self._PAD_X,
                row_y,
                max(1, caption_x - self._PAD_X - 8),
                self._ROW_H,
            )
            dc.SetTextForeground(COLOUR_TEXT)
            dc.DrawLabel(
                str(switch_name),
                label_rect,
                wx.ALIGN_LEFT | wx.ALIGN_CENTER_VERTICAL,
            )

            self._draw_pill(
                dc,
                toggle_rect,
                is_on,
                hovered and self._hover_on_toggle,
            )
