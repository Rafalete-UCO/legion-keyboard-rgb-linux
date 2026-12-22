"""Scheme sources: where the Controller reads the wallpaper scheme.

A scheme source has `colors()`, which returns {role: (r, g, b)} for every role in ROLES,
or None when no wallpaper scheme is available.
"""


class MemorySchemeSource:
    """For tests: set `scheme` to a {role: rgb} dict, or to None for no scheme."""

    def __init__(self, scheme=None):
        self.scheme = scheme

    def colors(self):
        return dict(self.scheme) if self.scheme is not None else None
