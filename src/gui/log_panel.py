"""Terminal-style event log panel."""

from __future__ import annotations

import platform
import time

import wx
import wx.richtext as wxrichtext

from gui.gui_messages import GuiMessage, GuiTranslator
from gui.theme import (
    COLOUR_CARD,
    COLOUR_LOG_BACKGROUND,
    COLOUR_LOG_ERROR,
    COLOUR_LOG_INFO,
    COLOUR_LOG_OK,
    COLOUR_LOG_WARN,
    COLOUR_SECONDARY_TEXT,
)


class LogPanel(wx.Panel):
    """Log panel to see the events."""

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
        self.SetBackgroundColour(COLOUR_CARD)
        self._ready = False
        self._pending_lines: list[tuple[str, str]] = []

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
        self.output.SetForegroundColour(COLOUR_LOG_INFO)
        self.output.SetMinSize((-1, 96))

        # font create
        self._font = wx.Font(
            9,
            wx.FONTFAMILY_TELETYPE,
            wx.FONTSTYLE_NORMAL,
            wx.FONTWEIGHT_NORMAL,
        )

        # take the cool looking font on
        # macOS/Linux/Window.
        if platform.system() == "Darwin":
            self._font.SetFaceName("Menlo")
        elif platform.system() == "Windows":
            self._font.SetFaceName("Consolas")
        else:
            self._font.SetFaceName("DejaVu Sans Mono")

        # set the font and style for log
        self.output.SetFont(self._font)
        self._set_default_style(COLOUR_LOG_INFO)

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

    def _set_default_style(self, colour: wx.Colour) -> None:
        """Set the default text style."""
        try:
            style = wxrichtext.RichTextAttr()
            style.SetTextColour(colour)
            style.SetBackgroundColour(COLOUR_LOG_BACKGROUND)
            style.SetFont(self._font)
            self.output.SetBasicStyle(style)
            self.output.SetDefaultStyle(
                wx.TextAttr(colour, COLOUR_LOG_BACKGROUND, self._font)
            )
        except Exception:
            self.output.SetDefaultStyle(
                wx.TextAttr(colour, COLOUR_LOG_BACKGROUND, self._font)
            )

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
        """Write one coloured text segment."""
        try:
            self.output.BeginTextColour(colour)
            self.output.WriteText(text)
            self.output.EndTextColour()
        except Exception:
            self.output.SetDefaultStyle(
                wx.TextAttr(colour, COLOUR_LOG_BACKGROUND, self._font)
            )
            self.output.WriteText(text)

    def _append_now(self, message: str, level: str = "info") -> None:
        """Append immediately to the line queue."""
        level = level if level in self._LEVEL_COLOURS else "info"
        # hours, minutes , seconds
        timestamp = time.strftime("%H:%M:%S")

        # get the severity prefix and colours
        prefix = self.i18n.get(self._LEVEL_PREFIX_MESSAGES[level])
        colour = self._LEVEL_COLOURS[level]

        clean_message = (
            str(message).replace("\r\n", "\n").replace("\r", "\n").rstrip("\n")
        )
        logical_lines = clean_message.split("\n") or [""]

        self.output.Freeze()
        try:
            self.output.SetEditable(True)
            self.output.SetInsertionPointEnd()
            self.output.EndAllStyles()

            for line_number, line in enumerate(logical_lines):
                if line_number == 0:
                    self._write_segment(f"[{timestamp}] ", COLOUR_SECONDARY_TEXT)
                    self._write_segment(prefix, colour)
                    self._write_segment("│ ", COLOUR_SECONDARY_TEXT)
                else:
                    self._write_segment(" " * 17, COLOUR_SECONDARY_TEXT)
                    self._write_segment("│ ", COLOUR_SECONDARY_TEXT)
                self._write_segment(line, COLOUR_LOG_INFO)
                try:
                    self.output.Newline()
                except Exception:
                    self.output.WriteText("\n")

            self.output.SetEditable(False)
            self.output.ShowPosition(self.output.GetLastPosition())
        finally:
            self.output.Thaw()
