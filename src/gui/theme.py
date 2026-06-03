"""This is just a helper module that holds colours and styles."""

from __future__ import annotations

import wx

CANVAS_BG_FLOAT = (0.045, 0.047, 0.072)  # for glClearColor
CANVAS_BG_COLOUR = wx.Colour(11, 12, 18)  # for wx widgets
COLOUR_BACKGROUND = wx.Colour(17, 18, 29)  # window background
COLOUR_CARD = wx.Colour(29, 31, 48)  # card surface
COLOUR_CARD_HOVER = wx.Colour(39, 42, 63)  # row hover surface
COLOUR_INPUT = wx.Colour(42, 44, 65)  # text/combo input surface
COLOUR_BORDER = wx.Colour(70, 73, 103)  # hairline borders
COLOUR_TEXT = wx.Colour(235, 238, 248)  # primary text
COLOUR_SECONDARY_TEXT = wx.Colour(154, 160, 186)  # secondary text
COLOUR_ACCENT = wx.Colour(151, 101, 255)  # violet accent
COLOUR_DANGER = wx.Colour(255, 112, 116)  # destructive accent
COLOUR_OFF_STATE = wx.Colour(76, 81, 108)  # pill toggle, off state
COLOUR_LOG_BACKGROUND = wx.Colour(8, 10, 18)  # terminal log background
COLOUR_LOG_BORDER = wx.Colour(72, 76, 112)  # terminal log border
COLOUR_LOG_INFO = wx.Colour(179, 188, 226)  # neutral log line
COLOUR_LOG_OK = wx.Colour(103, 232, 157)  # success log line
COLOUR_LOG_WARN = wx.Colour(251, 191, 96)  # warning log line
COLOUR_LOG_ERROR = wx.Colour(255, 116, 132)  # error log line


def gui_font(delta: int = 0, bold: bool = False) -> wx.Font:
    """
    Create a font object to be used by wx.

    The way this works is that it retrieves the
    system's default font and then beautifies it a bit.
    """
    # get default font by copying. we therefore
    # don't accidentally modify the basic font!
    font = wx.Font(wx.SystemSettings.GetFont(wx.SYS_DEFAULT_GUI_FONT))

    # delta controls the size of this font relative
    # to the original font.
    if delta:
        font.SetPointSize(max(6, font.GetPointSize() + delta))

    # self-explanatory, if bold set bold.
    if bold:
        font.SetWeight(wx.FONTWEIGHT_BOLD)

    # return the font then
    return font


def shift_colour(colour: wx.Colour, amount: int) -> wx.Colour:
    """Brighten (amount > 0) or darken (amount < 0) a colour."""

    def clamp(value: int) -> int:
        # the new amount becomes value + amount.
        # we use min(255, value + amount) to safe-guard
        # against value big.
        # we then pick max(0, prev) to safeguard
        # against going < 0. just a clamp
        return max(0, min(255, int(value + amount)))

    return wx.Colour(clamp(colour.Red()), clamp(colour.Green()), clamp(colour.Blue()))


def mix_colours(a: wx.Colour, b: wx.Colour, t: float) -> wx.Colour:
    """Linearly interpolate between two colours (t in [0, 1])."""

    def lerp(x_value: int, y_value: int) -> int:
        return int(round(x_value * (1 - t) + y_value * t))

    return wx.Colour(
        lerp(a.Red(), b.Red()), lerp(a.Green(), b.Green()), lerp(a.Blue(), b.Blue())
    )


def style_native_input(control: wx.Window) -> None:
    """Give native wx controls explicit dark-theme colours."""
    control.SetForegroundColour(COLOUR_TEXT)
    control.SetBackgroundColour(COLOUR_INPUT)
    control.SetFont(gui_font())
