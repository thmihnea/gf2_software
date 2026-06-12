"""Terminal-style event log panel."""

from __future__ import annotations

import platform
import time

import wx
import wx.richtext as wxrichtext
from wx.core import Size

from gui.gui_messages import GuiMessage, GuiTranslator
from gui.theme import (
    COLOUR_LOG_BACKGROUND,
    COLOUR_LOG_ERROR,
    COLOUR_LOG_INFO,
    COLOUR_LOG_OK,
    COLOUR_LOG_WARN,
    COLOUR_SECONDARY_TEXT,
)


class LogPanel(wx.Panel):
    """Log panel to see the events."""

    _MAX_LINES = 5000

    _LEVEL_COLOURS: dict[str, wx.Colour] = {
        "info": COLOUR_LOG_INFO,
        "ok": COLOUR_LOG_OK,
        "warn": COLOUR_LOG_WARN,
        "error": COLOUR_LOG_ERROR,
    }
    _LEVEL_PREFIX_MESSAGES: dict[str, GuiMessage] = {
        "info": GuiMessage.LOG_PREFIX_INFO,
        "ok": GuiMessage.LOG_PREFIX_OK,
        "warn": GuiMessage.LOG_PREFIX_WARNING,
        "error": GuiMessage.LOG_PREFIX_ERROR,
    }

    def __init__(self, parent: wx.Window, i18n: GuiTranslator):
        """Initialise the read-only rich text log."""
        super().__init__(parent)

        # set up internationalisation (i18n),
        # bg colour, ready and the line queue.
        # we use a line queue to not push a line
        # to the terminal before it rendered. odd wx
        # behaviour tbh
        self.i18n = i18n
        self.SetBackgroundColour(COLOUR_LOG_BACKGROUND)
        self._ready = False
        self._pending_lines: list[tuple[str, str]] = []
        self._max_lines = self._MAX_LINES
        # Guards against queuing one deferred scroll-fix per resize event.
        self._resize_refresh_pending = False
        # use rich text ctrl for coloured segments. this
        # creates the log text box
        self.output = wxrichtext.RichTextCtrl(
            self,
            wx.ID_ANY,
            "",
            style=wx.VSCROLL | wx.HSCROLL | wx.NO_BORDER | wx.WANTS_CHARS,
        )

        # dont allow user edits, and then set colours
        self.output.SetEditable(False)
        self.output.SetBackgroundColour(COLOUR_LOG_BACKGROUND)
        self.output.Bind(wx.EVT_SYS_COLOUR_CHANGED, self._on_sys_colour_changed)
        self.output.Bind(wx.EVT_SIZE, self._on_output_size)
        self.output.SetForegroundColour(COLOUR_LOG_INFO)
        self.output.SetMinSize(Size(-1, 96))

        # font create
        self._font = wx.Font(
            13,
            wx.FONTFAMILY_TELETYPE,
            wx.FONTSTYLE_NORMAL,
            wx.FONTWEIGHT_NORMAL,
        )

        # take the cool looking font on
        # macOS/Linux/Windows.
        if platform.system() == "Darwin":
            self._font.SetFaceName("Menlo")
        elif platform.system() == "Windows":
            self._font.SetFaceName("Consolas")
        else:
            self._font.SetFaceName("DejaVu Sans Mono")

        self.output.SetFont(self._font)
        style = wxrichtext.RichTextAttr()
        style.SetTextColour(COLOUR_LOG_INFO)
        style.SetBackgroundColour(COLOUR_LOG_BACKGROUND)
        style.SetFont(self._font)
        self.output.SetBasicStyle(style)
        self.output.SetDefaultStyle(
            wx.TextAttr(COLOUR_LOG_INFO, COLOUR_LOG_BACKGROUND, self._font)
        )

        # wrapper around the text log. the idea is we want
        # LogPanel -> outer padding (2px) -> border padding (1px),
        # then display the text.
        border = wx.BoxSizer(wx.VERTICAL)
        border.Add(self.output, 1, wx.EXPAND | wx.ALL, 1)

        outer = wx.BoxSizer(wx.VERTICAL)
        outer.Add(border, 1, wx.EXPAND | wx.ALL, 2)
        self.SetSizer(outer)

        # this is the queue from before. defer the
        # first console writes only until AFTER we have
        # created the object.
        wx.CallAfter(self._mark_ready)

    def _on_sys_colour_changed(self, event) -> None:
        """Re-assert dark background after the system colour scheme changes."""
        self.output.SetBackgroundColour(COLOUR_LOG_BACKGROUND)
        self.output.Refresh()
        event.Skip()

    def _on_output_size(self, event) -> None:
        """Re-pin the log to its end after a resize settles.

        Growing the viewport while scrolled to the bottom makes earlier lines
        drift into view, so re-scroll to the end. This must be cheap: a window
        drag fires many resize events, and forcing a full RichTextCtrl relayout
        and synchronous repaint per event froze the UI when the log was large.
        The work is coalesced into a single deferred call.
        """
        event.Skip()
        if self._resize_refresh_pending:
            return
        self._resize_refresh_pending = True
        # Defer until wx has applied the new size so the scroll maths is correct.
        wx.CallAfter(self._refresh_after_resize)

    def _refresh_after_resize(self) -> None:
        """Re-scroll to the end once, coalesced across a burst of resizes."""
        self._resize_refresh_pending = False
        if not self.output:
            return
        # RichTextCtrl relayouts itself on its own paint, so only correct the
        # scroll position here; a heavy LayoutContent/Update per resize is what
        # caused the freeze.
        self._scroll_to_end()

    def _mark_ready(self) -> None:
        """Flush any messages queued during frame construction."""
        # set self to ready. if no pending
        # lines in the queue to print, just abort.
        self._ready = True
        if not self._pending_lines:
            return

        # return all pending lines as a copy
        # and clear the internal list.
        pending = self._pending_lines[:]
        self._pending_lines.clear()

        # print
        for message, level in pending:
            self._append_now(message, level)

    def append(self, message: str, level: str = "info") -> None:
        """Append a line with its timestamp."""
        if not self._ready:
            self._pending_lines.append((message, level))
            return
        self._append_now(message, level)

    def _write_segment(self, text: str, colour: wx.Colour) -> None:
        """Write one coloured text segment with a forced dark background."""
        self.output.SetDefaultStyle(
            wx.TextAttr(colour, COLOUR_LOG_BACKGROUND, self._font)
        )
        self.output.WriteText(text)

    def _append_now(self, message: str, level: str = "info") -> None:
        """Append immediately to the line queue."""
        level = level if level in self._LEVEL_COLOURS else "info"
        timestamp = time.strftime("%H:%M:%S")

        prefix = self.i18n.get(self._LEVEL_PREFIX_MESSAGES[level])
        colour = self._LEVEL_COLOURS[level]

        clean_message = (
            str(message).replace("\r\n", "\n").replace("\r", "\n").rstrip("\n")
        )
        logical_lines = clean_message.split("\n") or [""]

        self.output.Freeze()
        try:
            self.output.SetEditable(True)
            self._enforce_max_lines()
            self.output.SetInsertionPointEnd()

            for line_number, line in enumerate(logical_lines):
                if line_number == 0:
                    self._write_segment(f"[{timestamp}] ", COLOUR_SECONDARY_TEXT)
                    self._write_segment(prefix, colour)
                    self._write_segment("│ ", COLOUR_SECONDARY_TEXT)
                else:
                    self._write_segment(" " * 17, COLOUR_SECONDARY_TEXT)
                    self._write_segment("│ ", COLOUR_SECONDARY_TEXT)
                self._write_segment(line, COLOUR_LOG_INFO)
                self._write_segment("\n", COLOUR_LOG_INFO)

            self.output.SetEditable(False)
        finally:
            self.output.Thaw()
            wx.CallAfter(self._scroll_to_end)

    def _enforce_max_lines(self) -> None:
        """Trim the oldest lines if the line count exceeds the limit."""
        current = self.output.GetNumberOfLines()
        if current <= self._max_lines:
            return
        # Remove a smallchunk so we don't trim on every single append
        trim_lines = current - self._max_lines + max(1, self._max_lines // 10)
        pos = self.output.XYToPosition(0, trim_lines)
        if pos > 0:
            self.output.Remove(0, pos)

    def clear(self) -> None:
        """Remove all log entries."""
        self.output.Clear()

    def set_max_lines(self, max_lines: int) -> None:
        """Change the ring buffer size."""
        self._max_lines = max(100, max_lines)
        self._enforce_max_lines()

    def _scroll_to_end(self) -> None:
        """Ensure the log is scrolled to the very last character."""
        if not self.output:
            return
        self.output.SetInsertionPointEnd()
        self.output.ShowPosition(self.output.GetLastPosition())
