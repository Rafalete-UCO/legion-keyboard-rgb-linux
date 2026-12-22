"""Scheme sources: where the Controller reads the wallpaper scheme.

A scheme source has `colors()`, which returns {role: (r, g, b)} for every role in ROLES,
or None when no wallpaper scheme is available.
"""
import json
import os
from pathlib import Path

from .model import ROLES, parse_hex


def default_caelestia_file():
    base = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state"
    return Path(base) / "caelestia/scheme.json"


class CaelestiaSchemeSource:
    """Caelestia's scheme.json, read again on every call. A missing or corrupt file,
    or one without every role, is no scheme."""

    def __init__(self, path):
        self.path = path

    def colors(self):
        try:
            colours = json.loads(self.path.read_text())["colours"]
            return {role: parse_hex(colours[role]) for role in ROLES}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return None


class MemorySchemeSource:
    """For tests: set `scheme` to a {role: rgb} dict, or to None for no scheme."""

    def __init__(self, scheme=None):
        self.scheme = scheme

    def colors(self):
        return dict(self.scheme) if self.scheme is not None else None
