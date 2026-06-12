"""Decorative pulse animation for waveform traces."""

from collections.abc import Callable

import wx


class PulseAnimator:
    """Manages the travelling glow effect over visible signal traces.

    Owns the animation timer, phase counter, and start/stop logic.
    """

    _TIMER_MS: int = 33
    _SPEED: float = 18.0
    _PHASE_MODULUS: float = 1_000_000.0

    def __init__(
        self,
        parent: wx.Window,
        request_refresh_cb: Callable[[], None] | None = None,
    ) -> None:
        """Initialise with the parent canvas and monitor data."""
        self._canvas = parent
        self._request_refresh = request_refresh_cb or (
            lambda: self._canvas.Refresh(False)
        )
        self._phase = 0.0
        self._timer = wx.Timer(parent)
        self._destroyed = False
        self._has_traces = False
        parent.Bind(wx.EVT_TIMER, self._on_timer, self._timer)
        parent.Bind(wx.EVT_SHOW, self._on_show)
        parent.Bind(wx.EVT_WINDOW_DESTROY, self._on_destroy)

    @property
    def phase(self) -> float:
        """Current pulse phase (in world-space units)."""
        return self._phase

    def sync(self, has_traces: bool) -> None:
        """Start or stop the timer depending on whether animation is needed."""
        if self._destroyed:
            return

        self._has_traces = has_traces
        should_run = self._has_traces and self._canvas.IsShown()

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
        if not self._canvas.IsShown() or not self._has_traces:
            self.sync(self._has_traces)
            return
        self._phase = (self._phase + self._SPEED) % self._PHASE_MODULUS
        self._request_refresh()

    def _on_show(self, event: wx.ShowEvent) -> None:
        if not self._destroyed:
            self.sync(self._has_traces)
        event.Skip()

    def _on_destroy(self, event: wx.WindowDestroyEvent) -> None:
        self._destroyed = True
        self.stop()
        # Unbind to avoid late events
        self._canvas.Unbind(wx.EVT_SHOW, handler=self._on_show)
        self._canvas.Unbind(wx.EVT_WINDOW_DESTROY, handler=self._on_destroy)
        event.Skip()
