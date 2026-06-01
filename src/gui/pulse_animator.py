"""Decorative pulse animation for waveform traces."""

import wx

from simulation.monitors import Monitors


class PulseAnimator:
    """Manages the travelling glow effect over visible signal traces.

    Owns the animation timer, phase counter, and start/stop logic.
    """

    _TIMER_MS: int = 33
    _SPEED: float = 18.0
    _PHASE_MODULUS: float = 1_000_000.0

    def __init__(self, parent: wx.Window, monitors: Monitors) -> None:
        """Initialise with the parent canvas and monitor data."""
        self._canvas = parent
        self._monitors = monitors
        self._phase = 0.0
        self._timer = wx.Timer(parent)
        self._destroyed = False
        self._timer.Bind(wx.EVT_TIMER, self._on_timer)
        parent.Bind(wx.EVT_SHOW, self._on_show)
        parent.Bind(wx.EVT_WINDOW_DESTROY, self._on_destroy)

    @property
    def phase(self) -> float:
        """Current pulse phase (in world-space units)."""
        return self._phase

    def sync(self) -> None:
        """Start or stop the timer depending on whether animation is needed."""
        if self._destroyed:
            return

        should_run = bool(self._monitors.monitors_dictionary) and self._canvas.IsShown()
        if should_run and not self._timer.IsRunning():
            self._timer.Start(self._TIMER_MS)
        elif not should_run and self._timer.IsRunning():
            self._timer.Stop()

    def stop(self) -> None:
        """Guarantee the timer is stopped (used during destruction)."""
        if self._timer.IsRunning():
            self._timer.Stop()

    # Event handlers

    def _on_timer(self, _event: wx.TimerEvent) -> None:
        if self._destroyed:
            return
        if not self._canvas.IsShownOnScreen() or not self._monitors.monitors_dictionary:
            self.sync()
            return
        self._phase = (self._phase + self._SPEED) % self._PHASE_MODULUS
        self._canvas.Refresh(False)

    def _on_show(self, event: wx.ShowEvent) -> None:
        if not self._destroyed:
            self.sync()
        event.Skip()

    def _on_destroy(self, event: wx.WindowDestroyEvent) -> None:
        self._destroyed = True
        self.stop()
        # Unbind to avoid late events
        self._canvas.Unbind(wx.EVT_SHOW, handler=self._on_show)
        self._canvas.Unbind(wx.EVT_WINDOW_DESTROY, handler=self._on_destroy)
        event.Skip()
