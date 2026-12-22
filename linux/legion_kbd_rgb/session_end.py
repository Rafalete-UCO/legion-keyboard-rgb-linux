"""Hand the keyboard back after the daemon died without doing it itself (`legion-kbd-rgb hand-back`).

When the compositor goes away (logout, shutdown, crash), Qt's Wayland plugin ends the process with
_exit(-1): no Python code, atexit hook or finally block runs, and the keyboard keeps the last color.
So systemd runs this from outside, as the user unit's ExecStopPost, and tells it how the daemon
ended through $SERVICE_RESULT, $EXIT_CODE and $EXIT_STATUS."""
import logging

log = logging.getLogger(__name__)

WAYLAND_LOSS = "255"  # Qt's exit(-1)


def _reason(env):
    if env.get("EXIT_CODE") == "exited" and env.get("EXIT_STATUS") == WAYLAND_LOSS:
        return "the Wayland session went away"
    if "EXIT_CODE" not in env:
        return "it was asked to"
    return f"the daemon ended without doing it ({env.get('SERVICE_RESULT')}: {env['EXIT_CODE']} {env.get('EXIT_STATUS')})"


def after_stop(env, lamp):
    if env.get("EXIT_CODE") == "exited" and env.get("EXIT_STATUS") == "0":
        return  # a clean stop: the daemon has already handed the keyboard back
    reason = _reason(env)
    try:
        lamp.hand_back()
    except OSError as e:
        log.warning("Could not return the keyboard to the firmware after %s: %s", reason, e)
        return
    log.warning("Returned the keyboard to the firmware because %s", reason)
