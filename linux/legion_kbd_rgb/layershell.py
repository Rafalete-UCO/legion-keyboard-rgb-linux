"""Does the compositor offer layer-shell? Without it (GNOME) windows are plain, focus-stealing toplevels."""
from .wire import Connection

INTERFACE = "zwlr_layer_shell_v1"


def compositor_has_layer_shell(path=None):
    """Ask the compositor for its globals on a throwaway connection; False if it cannot be reached."""
    try:
        with Connection(path) as connection:
            return INTERFACE in connection.globals()
    except OSError:
        return False
