"""The Aurora hue as shared, thread-safe state. The pure math lives in frame.py."""
import threading
import time

from .frame import advance_hue


class AuroraPhase:
    """The Aurora hue, shared by the keyboard and the OSD so both show the same color."""

    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._lock = threading.Lock()
        self._hue = 0.0
        self._last = clock()

    def advance(self, cycle):
        """Move to now at the given speed and return the hue (degrees)."""
        with self._lock:
            now = self._clock()
            self._hue = advance_hue(self._hue, now - self._last, cycle)
            self._last = now
            return self._hue

    def start_at(self, hue):
        """Go on turning from `hue` (degrees) from now on."""
        with self._lock:
            self._hue = hue % 360
            self._last = self._clock()
