"""One lighting frame, as pure functions: what color to send and how long to wait. No threads, no I/O."""
import colorsys
import math
from dataclasses import dataclass

from .model import Mode, dim, hsv

FRAME = 1 / 30
REFRESH = 5.0  # re-apply static modes: the firmware may take the keyboard back
RETRY_FIRST, RETRY_MAX = 0.5, 10.0
TRANSITION = 1.0  # seconds, see Transition in GLOSSARY.md


def advance_hue(hue, elapsed, cycle):
    """Aurora hue (degrees) after `elapsed` seconds at one full turn per `cycle` seconds."""
    return (hue + elapsed * 360 / cycle) % 360


def ease(t):
    """Ease-in-out: the share of a transition done at `t` (0..1) of its time."""
    return (1 - math.cos(math.pi * t)) / 2


def blend(start, end, t, end_hue=False):
    """The color `t` (0..1) of the way from `start` to `end`: hue the shortest way around
    the circle, saturation and value each on their own. A grey end takes the other's hue,
    and black also its saturation, so white or black to a color only fades.
    With `end_hue`, the hue is the end's all the way: only saturation and value move."""
    (h0, s0, v0), (h1, s1, v1) = (colorsys.rgb_to_hsv(*(c / 255 for c in rgb)) for rgb in (start, end))
    if v0 == 0:
        h0, s0 = h1, s1
    if v1 == 0:
        h1, s1 = h0, s0
    if s0 == 0:
        h0 = h1
    if s1 == 0:
        h1 = h0
    if end_hue:
        h0 = h1
    turn = (h1 - h0 + 0.5) % 1 - 0.5
    rgb = colorsys.hsv_to_rgb((h0 + turn * t) % 1, s0 + (s1 - s0) * t, v0 + (v1 - v0) * t)
    return tuple(round(c * 255) for c in rgb)


@dataclass(frozen=True)
class Transition:
    """A transition under way: from the color shown when it `began` (seconds) to a target.
    Colors are before brightness, so a brightness change applies on top without restarting it.
    The target is given at each frame, so it may move. Going `to_aurora`, the hue is the live
    Aurora hue all along, which starts at the hue shown (see entry_hue): only saturation and
    value move, so the hue keeps turning and never takes a short cut against the moving target."""
    start: tuple
    began: float
    to_aurora: bool = False

    def color(self, target, now):
        return blend(self.start, target, ease(min(1.0, (now - self.began) / TRANSITION)), self.to_aurora)

    def done(self, now):
        return now - self.began >= TRANSITION


def entry_hue(shown):
    """The hue (degrees) Aurora starts turning from when entered while `shown` is on the keyboard
    (before brightness), so it starts without a jump; None for black, grey or nothing shown yet."""
    if shown is None:
        return None
    hue, sat, value = colorsys.rgb_to_hsv(*(c / 255 for c in shown))
    return hue * 360 if sat and value else None


def _look(settings):
    return settings.mode, settings.solid if settings.mode == Mode.SOLID else None


def changes_look(old, new):
    """Whether going from settings `old` to `new` changes what the keyboard shows, brightness aside."""
    return _look(old) != _look(new)


def transition_after(current, old, new, wanted, shown, now):
    """The transition once the settings go from `old` to `new`; `current` is the one under way
    or None, `wanted` whether the change asks for one, `shown` the color shown (before brightness).
    A change that keeps the look, such as brightness, keeps `current`."""
    if not changes_look(old, new):
        return current
    return Transition(shown, now, new.mode == Mode.AURORA) if wanted else None


def target_color(settings, hue):
    """The color to show for `settings`, before brightness; `hue` is the current Aurora hue."""
    if settings.mode == Mode.AURORA:
        return hsv(hue)
    if settings.mode == Mode.OFF:
        return (0, 0, 0)
    return settings.solid


def color_for(settings, hue):
    """The color to send for `settings`, brightness applied; `hue` is the current Aurora hue."""
    return dim(target_color(settings, hue), settings.brightness)


def wait_after(mode, failures, transitioning=False):
    """Seconds until the next frame; `failures` counts consecutive failed writes."""
    if failures:
        return min(RETRY_MAX, RETRY_FIRST * 2 ** min(failures, 5))
    return FRAME if mode == Mode.AURORA or transitioning else REFRESH
