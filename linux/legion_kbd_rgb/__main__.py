"""Command line. Commands only touch the socket, so they do not load Qt."""
import os
import socket
import sys

from . import commands

EX_CONFIG = 78  # the unit's RestartPreventExitStatus: a missing package will not fix itself by restarting

USAGE = """\
usage: legion-kbd-rgb COMMAND

  daemon            run the backlight service (normally started by systemd)
  next              switch to the next mode
  off               backlight off
  solid [#RRGGBB]   solid color, optionally setting it
  solid wallpaper [primary|secondary|tertiary]
                    solid color from a role of Caelestia's wallpaper scheme
                    (default: the last role chosen, at first primary)
  pick              open the color wheel
  aurora [SECONDS]  color cycle, optionally setting its length (2-20)
  brightness [N]    print the brightness, or set it: 60, +10 or -10 (10-100 %)
  wallpaper saturation [N]
                    print how close to white the wallpaper colors are, or set it:
                    60, +10 or -10 (0-100 %, default 100: the role's pure hue)
  status            print the current mode
  probe             describe the ITE controllers (read-only, needs no daemon)
  quit              stop the daemon
  hand-back         return the keyboard to the firmware if the daemon died
                    without doing it (run by systemd after the daemon stops)
"""


def socket_path():
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if not runtime:
        sys.exit("legion-kbd-rgb: XDG_RUNTIME_DIR is not set")
    return os.path.join(runtime, "legion-kbd-rgb.sock")


def send(line):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.settimeout(2)
        s.connect(socket_path())
        s.sendall(line.encode() + b"\n")
        with s.makefile() as reply:
            return reply.readline().strip()


def main():
    args = sys.argv[1:]
    if args in (["-h"], ["--help"]):
        print(USAGE, end="")
        return 0
    if args == ["daemon"]:
        try:
            send("status")
        except (FileNotFoundError, ConnectionRefusedError):
            pass
        else:
            print("legion-kbd-rgb: already running", file=sys.stderr)
            return 0
        import logging
        logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
        from .app import run
        from .qml_load import QmlLoadError
        try:
            return run(socket_path())
        except QmlLoadError as e:
            logging.error("%s", e)
            return EX_CONFIG
    if args == ["probe"]:
        from .probe import report
        print(report(), end="")
        return 0
    if args == ["hand-back"]:
        import logging
        logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
        from . import session_end
        from .lamp import Lamp
        session_end.after_stop(os.environ, Lamp())
        return 0
    if len(args) == 2 and args[0] == "render-osd":
        try:
            from dev.render_previews import render_previews
        except ImportError:
            print("legion-kbd-rgb: render-osd only works from a source checkout (run ./legion-kbd-rgb from linux/)",
                  file=sys.stderr)
            return 1
        render_previews(args[1])
        return 0
    try:
        commands.parse(" ".join(args))
    except commands.CommandError as e:
        print(f"legion-kbd-rgb: error: {e}\n", file=sys.stderr)
        print(USAGE, end="", file=sys.stderr)
        return 2
    try:
        reply = send(" ".join(args))
    except OSError as e:
        print(f"legion-kbd-rgb: daemon not reachable ({e})", file=sys.stderr)
        return 1
    if reply.startswith("error"):
        print(f"legion-kbd-rgb: {reply}", file=sys.stderr)
        return 1
    if reply != "ok":
        print(reply)
    return 0


if __name__ == "__main__":
    sys.exit(main())
