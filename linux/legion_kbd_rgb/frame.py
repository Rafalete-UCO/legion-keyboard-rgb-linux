"""One lighting frame, as pure functions: what color to send and how long to wait. No threads, no I/O."""
import threading
import time

from .model import Mode, dim, hsv

FRAME = 1 / 30
REFRESH = 5.0  # re-apply static modes: the firmware may take the keyboard back
RETRY_FIRST, RETRY_MAX = 0.5, 10.0


def advance_hue(hue, elapsed, cycle):
    """Aurora hue (degrees) after `elapsed` seconds at one full turn per `cycle` seconds."""
    return (hue + elapsed * 360 / cycle) % 360


def color_for(settings, hue):
    """The color to send for `settings`, brightness applied; `hue` is the current Aurora hue."""
    if settings.mode == Mode.AURORA:
        color = hsv(hue)
    elif settings.mode == Mode.OFF:
        color = (0, 0, 0)
    else:
        color = settings.solid
    return dim(color, settings.brightness)


def wait_after(mode, failures):
    """Seconds until the next frame; `failures` counts consecutive failed writes."""
    if failures:
        return min(RETRY_MAX, RETRY_FIRST * 2 ** min(failures, 5))
    return FRAME if mode == Mode.AURORA else REFRESH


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
