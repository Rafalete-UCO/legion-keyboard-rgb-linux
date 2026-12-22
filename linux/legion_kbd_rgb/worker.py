"""Lighting adapter: a thread that owns the keyboard, so a slow or missing device never blocks the UI."""
import logging
import subprocess
import threading
import time
from dataclasses import replace

from .frame import FrameState, entry_hue, step, wait_after
from .phase import AuroraPhase
from .lamp import Lamp
from .model import Mode

log = logging.getLogger(__name__)


def system_is_stopping(run=subprocess.run):
    """True while the system manager is going down for reboot or poweroff.

    `systemctl is-system-running` prints "stopping" for exactly that, whoever started it, and works
    from a user service; /run/systemd/shutdown only exists for scheduled shutdowns."""
    try:
        out = run(["systemctl", "is-system-running"], capture_output=True, text=True, timeout=2).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return out.strip() == "stopping"


class LightingWorker:
    def __init__(self, lamp=None, phase=None, shutting_down=system_is_stopping, clock=time.monotonic):
        self._shutting_down = shutting_down
        self._clock = clock
        self._lamp = lamp or Lamp()
        self.phase = phase or AuroraPhase()
        self._cond = threading.Condition()
        self._state = FrameState()
        self._dirty = True
        self._claim = False
        self._stopping = False
        self._thread = threading.Thread(target=self._run, name="lighting", daemon=True)

    def start(self):
        self._thread.start()

    def apply(self, settings, *, transition):
        """Show `settings`; with `transition`, a new color gets there gradually (see Transition in
        GLOSSARY.md). A change that keeps the look, such as brightness, leaves a transition going."""
        with self._cond:
            old = self._state
            now, hue = self._clock(), self.phase.advance(old.settings.cycle)
            # Fn+Space can give the keyboard back to the firmware; changing mode reclaims it.
            self._claim |= settings.mode != old.settings.mode
            if settings.mode == Mode.AURORA and old.settings.mode != Mode.AURORA:
                # Here, not in the lighting thread, so the OSD shown next already has the new phase.
                entry = entry_hue(old.color(hue, now))
                if entry is not None:
                    self.phase.start_at(entry)
            self._state = old.change(replace(settings), hue, now, transition=transition)
            self._dirty = True
            self._cond.notify()

    def reapply(self):
        """Send the colors again now, e.g. after resume."""
        with self._cond:
            self._claim = True
            self._dirty = True
            self._cond.notify()

    def stop(self):
        with self._cond:
            self._stopping = True
            self._cond.notify()
        self._thread.join(3)

    def _run(self):
        failures = 0
        while True:
            with self._cond:
                if self._stopping:
                    break
                state = self._state
                self._dirty = False
                claim, self._claim = self._claim, False
            if claim:
                self._lamp.claim()
            color, transitioning = step(state, self.phase.advance(state.settings.cycle), self._clock())
            try:
                self._lamp.set_color(color)
                if failures:
                    log.info("Keyboard available again")
                failures = 0
            except OSError as e:
                if not failures:
                    log.warning("Keyboard not available (%s); retrying", e)
                failures += 1
            wait = wait_after(state.settings.mode, failures, transitioning)
            with self._cond:
                # While the device is missing, new requests must not defeat the backoff for long.
                self._cond.wait_for(lambda: self._stopping or (self._dirty and not failures), wait)
        try:
            self._lamp.release_to_firmware()
        except OSError as e:
            if self._shutting_down():
                # The firmware socket is already closed; legion-kbd-rgb-firmware-shutdown.service does it.
                log.info("System is shutting down: the shutdown unit will hand the keyboard back (%s)", e)
            else:
                log.warning("Could not hand the keyboard back to the firmware: %s", e)
        self._lamp.close()
