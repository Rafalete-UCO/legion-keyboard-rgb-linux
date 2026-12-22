"""The one table of commands, shared by the CLI and the daemon's socket. Pure: no Qt."""
from dataclasses import dataclass

from .model import Mode, NoWallpaperScheme, Role, clamp_cycle, hex_of, parse_hex, parse_role


class CommandError(ValueError):
    pass


@dataclass(frozen=True)
class Action:
    name: str
    arg: object = None


def _color(text):
    try:
        return parse_hex(text)
    except (ValueError, TypeError) as e:
        raise CommandError(f"bad color {text!r}") from e


@dataclass(frozen=True)
class FollowWallpaper:
    role: Role = None  # None: the last role chosen


def _solid(*args):
    """Nothing, '#RRGGBB', 'wallpaper' or 'wallpaper ROLE'. Checks its own number of arguments,
    which depends on the first one."""
    match args:
        case ():
            return None
        case ("wallpaper",):
            return FollowWallpaper()
        case ("wallpaper", role):
            try:
                return FollowWallpaper(parse_role(role))
            except ValueError as e:
                raise CommandError(str(e)) from None
        case (color,):
            return _color(color)
    raise CommandError("too many arguments for solid")


def _seconds(text):
    try:
        return clamp_cycle(text)
    except ValueError as e:
        raise CommandError(f"bad number {text!r}") from e


def _percent(text, what):
    """Return (relative, percent) from '60', '60%', '+10' or '-10'."""
    try:
        return text[0] in "+-", int(text.removesuffix("%"))
    except (ValueError, IndexError) as e:
        raise CommandError(f"bad {what} {text!r}") from e


def _brightness(text):
    return _percent(text, "brightness")


@dataclass(frozen=True)
class WallpaperSaturation:
    change: tuple = None  # (relative, percent), or None to print it


def _wallpaper(*args):
    """'saturation' or 'saturation N'."""
    match args:
        case ("saturation",):
            return WallpaperSaturation()
        case ("saturation", value):
            return WallpaperSaturation(_percent(value, "wallpaper saturation"))
        case ("saturation", *_):
            raise CommandError("too many arguments for wallpaper saturation")
    raise CommandError("expected wallpaper saturation [N]")


# name -> (converter for the optional arguments, most arguments); (None, 0): takes no argument;
# most None: the converter checks the number itself, and is called even without arguments
_ARGUMENTS = {
    "next": (None, 0), "off": (None, 0), "pick": (None, 0), "status": (None, 0), "quit": (None, 0),
    "solid": (_solid, None), "aurora": (_seconds, 1), "brightness": (_brightness, 1),
    "wallpaper": (_wallpaper, None),
}


def names():
    return list(_ARGUMENTS)


def parse(line):
    words = line.split()
    if not words:
        raise CommandError("empty command")
    name, args = words[0], words[1:]
    if name not in _ARGUMENTS:
        raise CommandError(f"unknown command {name}")
    convert, most = _ARGUMENTS[name]
    if most is not None and len(args) > most:
        raise CommandError(f"too many arguments for {name}")
    if most is None or args:
        return Action(name, convert(*args))
    return Action(name)


def _print_or_set_percent(current, change, set_it):
    """Answer `current` as "NN%" when `change` is None; else call set_it with `change`, (relative, percent),
    applied to it."""
    if change is None:
        return f"{current}%"
    relative, percent = change
    set_it((current if relative else 0) + percent)


def run(action, controller, quit=lambda: None):
    """Run an action on the controller. Returns a reply to print, or None."""
    c, s, arg = controller, controller.settings, action.arg
    match action.name:
        case "next":
            c.next()
        case "off":
            c.apply(Mode.OFF, transition=True)
        case "solid" if isinstance(arg, FollowWallpaper):
            try:
                c.follow_wallpaper(arg.role)
            except NoWallpaperScheme:
                raise CommandError("no wallpaper scheme found") from None
        case "solid" if arg is None:
            c.apply(Mode.SOLID, transition=True)  # not a color chosen by hand: following the wallpaper goes on
        case "solid":
            c.set_solid(arg)
        case "pick":
            c.open_wheel()
        case "aurora":
            if arg is None:
                c.apply(Mode.AURORA, transition=True)
            else:
                c.set_cycle(arg)
        case "brightness":
            return _print_or_set_percent(s.brightness, arg, c.set_brightness)
        case "wallpaper":
            return _print_or_set_percent(s.wallpaper_saturation, arg.change, c.set_wallpaper_saturation)
        case "status":
            following = f" wallpaper={s.role}" if s.following else ""
            return f"{s.mode.name.lower()} color={hex_of(s.solid)} cycle={s.cycle}s brightness={s.brightness}%{following}"
        case "quit":
            quit()


def execute(line, controller, quit=lambda: None):
    return run(parse(line), controller, quit)
