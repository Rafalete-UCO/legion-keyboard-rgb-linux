"""Modes, settings and the tap/hold logic. No Qt, no I/O: settings persist through a store."""
import colorsys
import enum
import logging
import time
from dataclasses import dataclass, fields, replace

log = logging.getLogger(__name__)

DEFAULT_SOLID = (0x58, 0x05, 0xFF)  # firmware default of the Legion 5 15AHP11
MIN_CYCLE, MAX_CYCLE, DEFAULT_CYCLE = 2, 20, 8  # Aurora: seconds per color cycle
MIN_BRIGHTNESS, MAX_BRIGHTNESS, BRIGHTNESS_STEP = 10, 100, 10  # percent
MIN_WALLPAPER_SATURATION, MAX_WALLPAPER_SATURATION = 0, 100  # percent

GREY_SATURATION = 0.05    # a role below this has no real hue: show white (ADR 0003)

HOLD_THRESHOLD = 0.4      # shorter press = tap (next mode)
SPEED_STEP = 0.35         # while holding in Aurora, move one step this often
MAX_HOLD = 30.0           # give up if the release never arrives


class Mode(enum.IntEnum):
    OFF = 0
    SOLID = 1
    AURORA = 2


# The one name of each mode, read by the tray, its tooltip and the OSD.
MODE_LABELS = {Mode.OFF: "Off", Mode.SOLID: "Solid", Mode.AURORA: "Aurora"}


class Role(str, enum.Enum):
    """A color of the wallpaper scheme, see GLOSSARY.md. Its value is its name in the CLI,
    state.json and Caelestia's scheme.json. Not StrEnum, which needs Python 3.11."""
    PRIMARY = "primary"
    SECONDARY = "secondary"
    TERTIARY = "tertiary"

    def __str__(self):
        return self.value


def parse_role(text):
    try:
        return Role(text)
    except (ValueError, TypeError):
        raise ValueError(f"unknown role {text!r}, expected one of {', '.join(Role)}") from None


def hsv(hue, sat=1.0):
    return tuple(int(c * 255) for c in colorsys.hsv_to_rgb(hue % 360 / 360, sat, 1))


def hue_sat_of(rgb):
    hue, sat, _ = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
    return hue * 360, sat


def hex_of(rgb):
    return "#%02X%02X%02X" % tuple(rgb)


def parse_hex(text):
    digits = text.removeprefix("#")
    if len(digits) != 6:
        raise ValueError("expected a color like #5805FF")
    return tuple(bytes.fromhex(digits))


def _clamp(value, low, high):
    return max(low, min(high, int(value)))


def clamp_brightness(percent):
    return _clamp(percent, MIN_BRIGHTNESS, MAX_BRIGHTNESS)


def clamp_wallpaper_saturation(percent):
    return _clamp(percent, MIN_WALLPAPER_SATURATION, MAX_WALLPAPER_SATURATION)


def dim(rgb, brightness):
    """Scale a color; a channel that is on never drops to zero, so dark colors keep their hue."""
    return tuple(max(1, round(c * brightness / 100)) if c else 0 for c in rgb)


def wallpaper_color(rgb, saturation=MAX_WALLPAPER_SATURATION):
    """The keyboard color for a role of the wallpaper scheme: its hue at the wallpaper
    saturation, in percent; the role's own saturation is ignored (ADR 0003)."""
    hue, sat = hue_sat_of(rgb)
    return (255, 255, 255) if sat < GREY_SATURATION else hsv(hue, saturation / 100)


def clamp_cycle(seconds):
    return _clamp(seconds, MIN_CYCLE, MAX_CYCLE)


@dataclass
class Settings:
    mode: Mode = Mode.AURORA
    solid: tuple = DEFAULT_SOLID
    cycle: int = DEFAULT_CYCLE
    brightness: int = MAX_BRIGHTNESS
    following: bool = False  # following the wallpaper: Solid takes its color from `role`
    role: Role = Role.PRIMARY
    wallpaper_saturation: int = MAX_WALLPAPER_SATURATION  # percent, see GLOSSARY.md


def mode_label(settings):
    """The mode's name, with " (wallpaper)" in Solid while following the wallpaper."""
    label = MODE_LABELS[settings.mode]
    return label + " (wallpaper)" if settings.mode == Mode.SOLID and settings.following else label


def followed_role(settings):
    """The role followed, or None when Solid is not following the wallpaper."""
    return settings.role if settings.following else None


class NoWallpaperScheme(Exception):
    pass


NEXT_DEBOUNCE = 0.8  # seconds


class Controller:
    """Turns hotkey press/release into mode changes and adjustments.

    Tap: next mode. Hold: open the color wheel in Solid, step the speed in Aurora.
    `view` receives render(settings, transition=), show_mode(settings), show_adjust(settings),
    show_brightness(settings), open_picker(settings, swatches, hues), show_swatches(swatches),
    show_wallpaper_saturation(settings, swatches) and set_ticking(bool);
    while ticking, tick() must be called about every 30 ms. `swatches` are {role: keyboard color} of the wallpaper
    scheme at the wallpaper saturation and `hues` the same at 100 %, or None without a scheme.
    render's `transition` tells a change of the keyboard's color, which moves there gradually,
    from restoring it or a preview, shown at once (see Transition in GLOSSARY.md).
    `scheme_source` is a scheme source (see scheme.py), or None when there is none.
    """

    def __init__(self, store, view, clock=time.monotonic, scheme_source=None):
        self.store = store
        self.scheme_source = scheme_source
        self.settings = store.load()
        self.view = view
        self.clock = clock
        self.adjusting = False
        self._pressed_at = None
        self._last_step = 0.0
        self._last_next = float("-inf")
        self._before_wheel = None

    def apply(self, mode=None, *, show=True, transition):
        if mode is not None:
            self.settings.mode = Mode(mode)
            self._before_wheel = None  # the mode changed some other way: nothing to cancel back to
        self.view.render(self.settings, transition=transition)
        if show:
            self.view.show_mode(self.settings)
        self.store.save(self.settings)

    def preview_solid(self, rgb):
        """Show a color on the keyboard without saving it yet."""
        self.settings.mode, self.settings.solid = Mode.SOLID, tuple(rgb)
        self.view.render(self.settings, transition=False)

    def preview_brightness(self, percent):
        self.settings.brightness = clamp_brightness(percent)
        self.view.render(self.settings, transition=False)

    def preview_wallpaper_saturation(self, percent, role=None):
        """The wheel's wallpaper saturation slider moved: offer the swatches at it and, when the swatch of `role`
        is chosen, show that role on the keyboard. Saves nothing yet."""
        self.settings.wallpaper_saturation = clamp_wallpaper_saturation(percent)
        swatches = self._swatches()
        self.view.show_swatches(swatches)
        if role is not None and swatches is not None:
            self.preview_solid(swatches[role])

    def set_brightness(self, percent):
        """Show and save the brightness; while the color wheel is open its slider moves to it."""
        self.preview_brightness(percent)
        if self._before_wheel is not None:  # Esc must keep it too
            self._before_wheel.brightness = self.settings.brightness
        self.view.show_brightness(self.settings)
        self.store.save(self.settings)

    def set_wallpaper_saturation(self, percent):
        """While Solid follows the wallpaper, move to the role at the new saturation without the OSD.
        Otherwise only save it, for the next time Solid follows the wallpaper.
        While the color wheel is open, its slider and swatches move to it instead."""
        s = self.settings
        s.wallpaper_saturation = clamp_wallpaper_saturation(percent)
        if self._before_wheel is not None:  # Esc must keep it too
            self._before_wheel.wallpaper_saturation = s.wallpaper_saturation
            self.view.show_wallpaper_saturation(s, self._swatches())
        elif self._take_wallpaper_color() and s.mode == Mode.SOLID:
            self.view.render(s, transition=True)
        self.store.save(s)

    def step_brightness(self, direction):
        self.set_brightness(self.settings.brightness + direction * BRIGHTNESS_STEP)

    def set_cycle(self, seconds):
        """Set the Aurora speed and switch to Aurora."""
        self.settings.cycle = clamp_cycle(seconds)
        self.apply(Mode.AURORA, transition=True)

    def set_solid(self, rgb):
        """A color chosen by hand: Solid with `rgb`, no longer following the wallpaper."""
        self.settings.solid, self.settings.following = tuple(rgb), False
        self.apply(Mode.SOLID, transition=True)

    def follow_wallpaper(self, role=None):
        """Switch to Solid following the wallpaper, with `role` or the last one chosen.
        Raises NoWallpaperScheme, changing nothing, when there is no wallpaper scheme."""
        role = role or self.settings.role
        color = self._wallpaper_color(role)
        if color is None:
            raise NoWallpaperScheme
        s = self.settings
        s.following, s.role, s.solid = True, role, color
        self.apply(Mode.SOLID, transition=True)

    def scheme_changed(self):
        """The wallpaper scheme may have changed: while following, take the new color
        without the OSD. Outside Solid the mode stays; the color waits for the next Solid.
        With no scheme, the last good color stays and following goes on.
        Ignored while the color wheel is open, so its preview stays."""
        s = self.settings
        if self._before_wheel is not None or not self._take_wallpaper_color():
            return
        if s.mode == Mode.SOLID:
            self.view.render(s, transition=True)
        self.store.save(s)

    def start(self):
        """Show the saved settings without the OSD. While following, take the wallpaper's
        current color first: it may have changed while the daemon was not running."""
        self._take_wallpaper_color()
        self.apply(show=False, transition=False)

    def _take_wallpaper_color(self):
        """While following, set solid to the followed role's color. Returns whether it changed."""
        s = self.settings
        if not s.following:
            return False
        color = self._wallpaper_color(s.role)
        if color is None:
            log.warning("No wallpaper scheme found; keeping the last color")
            return False
        if color == s.solid:  # the watcher also fires for other files and repeated rewrites
            return False
        s.solid = color
        return True

    def scheme_available(self):
        return self._scheme_colors() is not None

    def _wallpaper_color(self, role):
        """The keyboard color for `role` of the current wallpaper scheme, or None without one."""
        scheme = self._scheme_colors()
        return wallpaper_color(scheme[role], self.settings.wallpaper_saturation) if scheme is not None else None

    def _scheme_colors(self):
        return self.scheme_source.colors() if self.scheme_source is not None else None

    def open_wheel(self):
        """Remember the current look, preview the solid color and open the color wheel."""
        s = self.settings
        if self._before_wheel is None:  # already open: keep the look from before the first open
            self._before_wheel = replace(s)
        self.preview_solid(s.solid)
        self.view.open_picker(s, self._swatches(), self._swatches(MAX_WALLPAPER_SATURATION))

    def _swatches(self, saturation=None):
        """{role: keyboard color} of the current wallpaper scheme for the wheel, at the wallpaper saturation
        or `saturation`, or None without a scheme."""
        scheme = self._scheme_colors()
        saturation = self.settings.wallpaper_saturation if saturation is None else saturation
        return {role: wallpaper_color(scheme[role], saturation) for role in Role} if scheme is not None else None

    def accept_wheel(self, rgb, brightness, role=None, wallpaper_saturation=None):
        """Keep the wheel's color by hand, or follow `role` when a wallpaper swatch was chosen.
        A swatch whose scheme has gone since keeps its color by hand. The wallpaper saturation is kept either way."""
        self._before_wheel = None
        if wallpaper_saturation is not None:
            self.settings.wallpaper_saturation = clamp_wallpaper_saturation(wallpaper_saturation)
        self.preview_brightness(brightness)
        if role is not None:
            try:
                return self.follow_wallpaper(role)
            except NoWallpaperScheme:
                pass
        self.set_solid(rgb)

    def cancel_wheel(self):
        """Put back the settings the wheel was opened with (mode, color, brightness, wallpaper following and
        wallpaper saturation); saves nothing, unless the wallpaper scheme changed meanwhile: then its new color is
        taken now."""
        if self._before_wheel is None:
            return
        s = self.settings
        for field in fields(s):  # in place: others hold on to self.settings
            setattr(s, field.name, getattr(self._before_wheel, field.name))
        self._before_wheel = None
        self.view.render(s, transition=True)
        self.scheme_changed()  # ignored while the wheel was open

    def next(self):
        """Next mode, for `next` commands from any source. Ignored when it comes less than
        NEXT_DEBOUNCE after the previous one, so a held, auto-repeating shortcut changes the mode once."""
        now = self.clock()
        repeated = now - self._last_next < NEXT_DEBOUNCE
        self._last_next = now  # ignored ones count too: the burst goes on until it pauses
        if not repeated:
            self._advance()

    def _advance(self):
        self.apply((self.settings.mode + 1) % 3, transition=True)

    def press(self):
        if self._pressed_at is not None:
            return
        if self.settings.mode == Mode.OFF:  # nothing to adjust: switch at once
            self._advance()
            return
        self._pressed_at = self.clock()
        self.view.set_ticking(True)

    def release(self):
        if self._pressed_at is None:
            return
        self._pressed_at = None
        self.view.set_ticking(False)
        if self.adjusting:
            self.adjusting = False
            self.apply(transition=True)
        else:
            self._advance()

    def tick(self):
        if self._pressed_at is None:
            return
        now = self.clock()
        if not self.adjusting:
            if now - self._pressed_at < HOLD_THRESHOLD:
                return
            if self.settings.mode == Mode.SOLID:
                self._pressed_at = None  # the wheel stays open; the release means nothing
                self.view.set_ticking(False)
                self.open_wheel()
                return
            self.adjusting = True
            self._last_step = float("-inf")  # first speed step happens immediately
        if now - self._pressed_at > MAX_HOLD:
            log.warning("No key release received after %d s; keeping the current value", MAX_HOLD)
            self.release()
            return
        s = self.settings
        if now - self._last_step < SPEED_STEP:
            return
        self._last_step = now
        s.cycle = MAX_CYCLE if s.cycle <= MIN_CYCLE else s.cycle - 1
        self.view.render(s, transition=False)
        self.view.show_adjust(s)
