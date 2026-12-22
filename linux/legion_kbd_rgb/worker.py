"""Lighting adapter: a thread that owns the keyboard, so a slow or missing device never blocks the UI."""
import logging
import subprocess
import threading
from dataclasses import replace

from .frame import color_for, wait_after
from .phase import AuroraPhase
from .lamp import Lamp
from .model import Mode, Settings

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
    def __init__(self, lamp=None, phase=None, shutting_down=system_is_stopping):
        self._shutting_down = shutting_down
        self._lamp = lamp or Lamp()
        self.phase = phase or AuroraPhase()
        self._cond = threading.Condition()
        self._settings = Settings(Mode.OFF)
        self._dirty = True
        self._claim = False
        self._stopping = False
        self._thread = threading.Thread(target=self._run, name="lighting", daemon=True)

    def start(self):
        self._thread.start()

    def apply(self, settings):
        with self._cond:
            # Fn+Space can give the keyboard back to the firmware; changing mode reclaims it.
            self._claim |= settings.mode != self._settings.mode
            self._settings = replace(settings)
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
                settings = self._settings
                self._dirty = False
                claim, self._claim = self._claim, False
            if claim:
                self._lamp.claim()
            hue = self.phase.advance(settings.cycle)
            try:
                self._lamp.set_color(color_for(settings, hue))
                if failures:
                    log.info("Keyboard available again")
                failures = 0
            except OSError as e:
                if not failures:
                    log.warning("Keyboard not available (%s); retrying", e)
                failures += 1
            wait = wait_after(settings.mode, failures)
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
