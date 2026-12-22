"""Settings stores: where the Controller keeps settings between runs."""
import json
import logging
import os
from dataclasses import replace
from pathlib import Path

from .model import MAX_BRIGHTNESS, Mode, Role, Settings, clamp_brightness, clamp_cycle, hex_of, parse_hex, parse_role

log = logging.getLogger(__name__)


def default_state_file():
    base = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state"
    return Path(base) / "legion-kbd-rgb/state.json"


class FileSettingsStore:
    """JSON file, written atomically. Unreadable or corrupt files give the defaults;
    an unknown role alone becomes the first role."""

    def __init__(self, path):
        self.path = path

    def load(self):
        try:
            data = json.loads(self.path.read_text())
            try:
                role = parse_role(data.get("role", Role.PRIMARY))
            except ValueError as e:
                log.warning("%s in %s; using %s", e, self.path, Role.PRIMARY)
                role = Role.PRIMARY
            return Settings(Mode(data["mode"]), parse_hex(data["solid"]), clamp_cycle(data["cycle"]),
                            clamp_brightness(data.get("brightness", MAX_BRIGHTNESS)),
                            bool(data.get("following", False)), role)
        except FileNotFoundError:
            return Settings()
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            log.warning("Ignoring unreadable state %s: %s", self.path, e)
            return Settings()

    def save(self, settings):
        data = {"mode": int(settings.mode), "solid": hex_of(settings.solid), "cycle": settings.cycle,
                "brightness": settings.brightness, "following": settings.following, "role": settings.role}
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data) + "\n")
            tmp.replace(self.path)
        except OSError as e:
            log.warning("Could not save state: %s", e)


class MemorySettingsStore:
    """For tests: `saved` is the last saved copy, `saves` counts the saves."""

    def __init__(self, settings=None):
        self.saved = settings if settings is not None else Settings()
        self.saves = 0

    def load(self):
        return replace(self.saved)

    def save(self, settings):
        self.saved = replace(settings)
        self.saves += 1
