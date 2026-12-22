"""Press/release events for the hotkey through Hyprland's hyprland_global_shortcuts_v1 protocol.

Plain `release` binds are not enough: Hyprland skips them when Ctrl or Alt is let go before B.
Global shortcuts always get their release. This is a minimal Wayland client on its own connection.
"""
import logging
import threading

from PySide6.QtCore import QObject, QSocketNotifier, Qt, QTimer, Signal

from .wire import REGISTRY, Connection, string, uint

log = logging.getLogger(__name__)

APP_ID, SHORTCUT_ID = "legion-kbd-rgb", "toggle"
MANAGER = "hyprland_global_shortcuts_manager_v1"
MANAGER_OBJ, SHORTCUT = 4, 5  # object IDs after wire's display, registry and sync


class ProtocolMissing(OSError):
    """The compositor answered but does not offer the global shortcuts protocol: retrying is pointless."""


class GlobalShortcut:
    """One connection. Raises OSError if the compositor is unreachable (ProtocolMissing if it lacks the protocol)."""

    def __init__(self, on_press, on_release, path=None, timeout=2):
        self._callbacks = {0: on_press, 1: on_release}
        self._connection = Connection(path, timeout)
        try:
            self._register()
            self._connection.setblocking(False)
        except BaseException:
            self._connection.close()
            raise

    def fileno(self):
        return self._connection.fileno()

    def close(self):
        self._connection.close()

    def _register(self):
        name = self._connection.globals().get(MANAGER)
        if name is None:
            raise ProtocolMissing(f"the compositor does not offer {MANAGER}")
        self._connection.send(REGISTRY, 0, uint(name) + string(MANAGER) + uint(1, MANAGER_OBJ))
        self._connection.send(MANAGER_OBJ, 0, uint(SHORTCUT) + string(SHORTCUT_ID) + string(APP_ID)
                              + string("Keyboard backlight: tap for next mode, hold to adjust") + string("Ctrl+Alt+B"))

    def dispatch(self):
        """Call when the socket is readable."""
        try:
            for obj, opcode, _ in self._connection.receive():
                if obj == SHORTCUT and opcode in self._callbacks:
                    self._callbacks[opcode]()
        except BlockingIOError:
            pass


class ShortcutKeeper(QObject):
    """Keeps the shortcut registered: retries with growing waits, re-registers after a lost connection.

    Each attempt connects on a short-lived thread, so a stalled compositor never blocks the GUI.
    A failed attempt starts an outage, logged once as a warning; the retries that follow only at debug level.
    A lost connection alone is not one.
    `registered` tells whether the shortcut is live now; `on_change(registered)` fires when it flips.
    """

    _attempted = Signal(object, object)  # GlobalShortcut or None, OSError or None

    def __init__(self, on_press, on_release, on_change=None, parent=None, *,
                 path=None, timeout=2, backoff=(1, 2, 4, 8, 16, 30)):
        super().__init__(parent)
        self._args = (on_press, on_release)
        self._on_change = on_change
        self._path, self._timeout, self._backoff = path, timeout, backoff
        self._failures = 0
        self._warned = False  # the current outage is already in the journal
        self._stopped = self._connecting = False
        self._shortcut = self._notifier = None
        self.registered = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._attempt)
        self._attempted.connect(self._on_attempted, Qt.ConnectionType.QueuedConnection)

    def start(self):
        self._stopped = False
        self._attempt()

    def stop(self):
        self._stopped = True
        self._timer.stop()
        self._drop()

    def _set_registered(self, value):
        if value != self.registered:
            self.registered = value
            if self._on_change:
                self._on_change(value)

    def _drop(self):
        if self._notifier:
            self._notifier.setEnabled(False)
            self._notifier.deleteLater()
            self._notifier = None
        if self._shortcut:
            self._shortcut.close()
            self._shortcut = None
        self._set_registered(False)

    def _outage(self, message, *args):
        log.log(logging.DEBUG if self._warned else logging.WARNING, message, *args)
        self._warned = True

    def _retry_later(self):
        wait = self._backoff[min(self._failures, len(self._backoff) - 1)]
        self._failures += 1
        self._timer.start(round(wait * 1000))

    def _attempt(self):
        if self._connecting or self._shortcut:
            return
        self._connecting = True
        threading.Thread(target=self._connect, name="hotkey-connect", daemon=True).start()

    def _connect(self):
        try:
            shortcut = GlobalShortcut(*self._args, path=self._path, timeout=self._timeout)
        except OSError as e:
            self._attempted.emit(None, e)
        else:
            self._attempted.emit(shortcut, None)

    def _on_attempted(self, shortcut, error):
        self._connecting = False
        if self._stopped:
            if shortcut:
                shortcut.close()
            return
        if isinstance(error, ProtocolMissing):
            log.warning("No hold-to-adjust hotkey (%s); bind a key to `legion-kbd-rgb next` instead", error)
            return
        if error:
            self._outage("Hotkey not registered (%s); retrying", error)
            self._retry_later()
            return
        if self._warned:
            log.info("Hotkey registered again")
        self._failures, self._warned = 0, False
        self._shortcut = shortcut
        self._notifier = QSocketNotifier(shortcut.fileno(), QSocketNotifier.Type.Read, self)
        self._notifier.activated.connect(self._on_readable)
        self._set_registered(True)

    def _on_readable(self, *_):
        try:
            self._shortcut.dispatch()
        except OSError as e:
            # Also how a logout looks: it only becomes an outage if registering again fails.
            log.info("Hotkey connection lost (%s); registering again", e)
            self._drop()
            self._retry_later()
