"""One lighting frame, as pure functions: what color to send and how long to wait. No threads, no I/O."""
import colorsys
import math
from dataclasses import dataclass, field

from .model import Mode, Settings, dim, hsv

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
    The target is given at each frame, so it may move. With `end_hue` (going to Aurora), the hue
    is the target's, the live Aurora hue, all along; that starts at the hue shown (see entry_hue),
    so only saturation and value move and the hue never takes a short cut against the moving target."""
    start: tuple
    began: float
    end_hue: bool = False

    def color(self, target, now):
        return blend(self.start, target, ease(min(1.0, (now - self.began) / TRANSITION)), self.end_hue)

    def done(self, now):
        return now - self.began >= TRANSITION


def entry_hue(shown):
    """The hue (degrees) Aurora starts turning from when entered while `shown` is on the keyboard
    (before brightness), so it starts without a jump; None for black or grey."""
    hue, sat, value = colorsys.rgb_to_hsv(*(c / 255 for c in shown))
    return hue * 360 if sat and value else None


def _look(settings):
    return settings.mode, settings.solid if settings.mode == Mode.SOLID else None


def changes_look(old, new):
    """Whether going from settings `old` to `new` changes what the keyboard shows, brightness aside."""
    return _look(old) != _look(new)


def target_color(settings, hue):
    """The color to show for `settings`, before brightness; `hue` is the current Aurora hue."""
    if settings.mode == Mode.AURORA:
        return hsv(hue)
    if settings.mode == Mode.OFF:
        return (0, 0, 0)
    return settings.solid


@dataclass(frozen=True)
class FrameState:
    """What the keyboard is asked to show: the settings last requested and the transition, if any,
    that takes it there. `hue` below is always the current Aurora hue."""
    settings: Settings = field(default_factory=lambda: Settings(Mode.OFF))
    transition: Transition = None

    def transitioning(self, now):
        return self.transition is not None and not self.transition.done(now)

    def color(self, hue, now):
        """The color shown at `now`, before brightness."""
        target = target_color(self.settings, hue)
        return self.transition.color(target, now) if self.transitioning(now) else target

    def change(self, settings, hue, now, *, transition):
        """The state once `settings` are requested at `now`. A change of look, with `transition`,
        starts one from the color shown at that moment; without, it shows at once. A change that
        keeps the look, such as brightness, keeps the transition under way."""
        if not changes_look(self.settings, settings):
            return FrameState(settings, self.transition if self.transitioning(now) else None)
        if not transition:
            return FrameState(settings)
        return FrameState(settings, Transition(self.color(hue, now), now, settings.mode == Mode.AURORA))


def step(state, hue, now):
    """One frame of `state` at `now`: the color to send, brightness applied, and whether
    a transition is still under way."""
    return dim(state.color(hue, now), state.settings.brightness), state.transitioning(now)


def wait_after(mode, failures, transitioning=False):
    """Seconds until the next frame; `failures` counts consecutive failed writes."""
    if failures:
        return min(RETRY_MAX, RETRY_FIRST * 2 ** min(failures, 5))
    return FRAME if mode == Mode.AURORA or transitioning else REFRESH
