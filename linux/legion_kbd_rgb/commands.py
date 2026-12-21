"""The one table of commands, shared by the CLI and the daemon's socket. Pure: no Qt."""
from dataclasses import dataclass

from .model import Mode, clamp_brightness, clamp_cycle, hex_of, parse_hex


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


def _seconds(text):
    try:
        return clamp_cycle(text)
    except ValueError as e:
        raise CommandError(f"bad number {text!r}") from e


def _brightness(text):
    """Return (relative, percent) from '60', '60%', '+10' or '-10'."""
    try:
        return text[0] in "+-", int(text.removesuffix("%"))
    except (ValueError, IndexError) as e:
        raise CommandError(f"bad brightness {text!r}") from e


# name -> converter for the optional argument (None: takes no argument)
_ARGUMENTS = {
    "next": None, "off": None, "pick": None, "status": None, "quit": None,
    "solid": _color, "aurora": _seconds, "brightness": _brightness,
}


def names():
    return list(_ARGUMENTS)


def is_valid(words):
    """True if these words (as typed after the program name) form a command."""
    try:
        parse(" ".join(words))
    except CommandError:
        return False
    return True


def parse(line):
    words = line.split()
    if not words:
        raise CommandError("empty command")
    name, args = words[0], words[1:]
    if name not in _ARGUMENTS:
        raise CommandError(f"unknown command {name}")
    convert = _ARGUMENTS[name]
    if len(args) > (convert is not None):
        raise CommandError(f"too many arguments for {name}")
    return Action(name, convert(args[0]) if args else None)


def apply(action, controller, quit=lambda: None):
    """Run an action on the controller. Returns a reply to print, or None."""
    c, s, arg = controller, controller.settings, action.arg
    match action.name:
        case "next":
            c.next()
        case "off":
            c.apply(Mode.OFF)
        case "solid":
            c.set_solid(arg or s.solid)
        case "pick":
            c.preview_solid(s.solid)
            c.view.open_picker(s)
        case "aurora":
            if arg is not None:
                s.cycle = arg
            c.apply(Mode.AURORA)
        case "brightness":
            if arg is None:
                return f"{s.brightness}%"
            relative, percent = arg
            c.set_brightness((s.brightness if relative else 0) + percent)
        case "status":
            return f"{s.mode.name.lower()} color={hex_of(s.solid)} cycle={s.cycle}s brightness={s.brightness}%"
        case "quit":
            quit()


def execute(line, controller, quit=lambda: None):
    return apply(parse(line), controller, quit)
