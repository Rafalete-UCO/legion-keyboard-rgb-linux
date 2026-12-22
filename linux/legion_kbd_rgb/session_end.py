"""Hand the keyboard back after the daemon died without doing it itself (`legion-kbd-rgb hand-back`).

When the compositor goes away (logout, shutdown, crash), Qt's Wayland plugin ends the process with
_exit(-1): no Python code, atexit hook or finally block runs, and the keyboard keeps the last color.
So systemd runs this from outside, as the user unit's ExecStopPost, and tells it how the daemon
ended through $SERVICE_RESULT, $EXIT_CODE and $EXIT_STATUS."""
import logging

from .worker import system_is_stopping

log = logging.getLogger(__name__)

WAYLAND_LOSS = "255"  # Qt's exit(-1)
# The daemon's EX_CONFIG: it failed loading its QML windows, which happens in Daemon.__init__ before the
# lighting worker starts, so it never wrote to the keyboard and there is nothing to hand back.
NEVER_STARTED = "78"


def _reason(env):
    if env.get("EXIT_CODE") == "exited" and env.get("EXIT_STATUS") == WAYLAND_LOSS:
        return "the Wayland session went away"
    if "EXIT_CODE" not in env:
        return "it was asked to"
    return f"the daemon ended without doing it ({env.get('SERVICE_RESULT')}: {env['EXIT_CODE']} {env.get('EXIT_STATUS')})"


def after_stop(env, lamp, shutting_down=system_is_stopping):
    if env.get("EXIT_CODE") == "exited" and env.get("EXIT_STATUS") == "0":
        return  # a clean stop: the daemon has already handed the keyboard back
    if env.get("EXIT_CODE") == "exited" and env.get("EXIT_STATUS") == NEVER_STARTED:
        return  # the daemon already logged why it could not start; a second warning would be noise
    reason = _reason(env)
    try:
        lamp.hand_back()
    except OSError as e:
        if shutting_down():
            # The firmware socket is already closed; legion-kbd-rgb-firmware-shutdown.service does it.
            log.info("System is shutting down: the shutdown unit will hand the keyboard back (%s)", e)
        else:
            log.warning("Could not return the keyboard to the firmware after %s: %s", reason, e)
        return
    # A lost Wayland session is how every logout ends; only a daemon that died otherwise is worth a warning.
    crashed = "EXIT_CODE" in env and not (env["EXIT_CODE"] == "exited" and env.get("EXIT_STATUS") == WAYLAND_LOSS)
    log.log(logging.WARNING if crashed else logging.INFO, "Returned the keyboard to the firmware because %s", reason)
