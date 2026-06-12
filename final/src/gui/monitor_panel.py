"""Monitors panel."""

from __future__ import annotations

from gui.gui_messages import GuiMessage, GuiTranslator
from gui.switch_panel import SwitchPanel


class MonitorPanel(SwitchPanel):
    """Monitors panel. This inherits switch panel behaviour."""

    def __init__(self, parent, toggle_callback, i18n: GuiTranslator):
        """Initialise the monitor list."""
        super().__init__(parent, toggle_callback=toggle_callback, i18n=i18n)
        self._empty_message = i18n.get(GuiMessage.EMPTY_MONITORS)

    def refresh_messages(self) -> None:
        """Refresh text that comes from the locale file."""
        self._empty_message = self.i18n.get(GuiMessage.EMPTY_MONITORS)
        self.Refresh(False)

    def populate_monitors(self, monitor_signals: list[tuple[str, bool]]):
        """Replace the backing data with ``(signal_name, monitored)`` rows."""
        self.populate_switches(monitor_signals)
