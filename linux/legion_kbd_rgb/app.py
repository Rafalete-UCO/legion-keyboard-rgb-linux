"""Composition root: creates the pieces of the daemon and connects them."""
import logging
import os
import signal
import socket
import sys

from PySide6.QtCore import QObject, QSocketNotifier, QTimer
from PySide6.QtWidgets import QApplication

from . import __version__
from .control_socket import ControlSocket
from .display import Display
from .hyprland import ShortcutKeeper
from .model import MODE_LABELS, Controller
from .osd import Osd
from .picker import Picker
from .scheme import CaelestiaSchemeSource, default_caelestia_file
from .scheme_watch import SchemeWatcher
from .store import FileSettingsStore, default_state_file
from .suspend import ResumeWatcher
from .tray import Tray
from .worker import LightingWorker

log = logging.getLogger(__name__)


class Daemon(QObject):
    def __init__(self, socket_path):
        super().__init__()
        self.worker = LightingWorker()
        scheme_file = default_caelestia_file()
        self.controller = controller = Controller(FileSettingsStore(default_state_file()), None,
                                                  scheme_source=CaelestiaSchemeSource(scheme_file))
        self.tray = Tray(controller, self)
        self.osd = Osd(self, self.worker.phase)
        self.picker = Picker(controller.preview_solid, controller.preview_brightness,
                             controller.accept_wheel, controller.cancel_wheel, self,
                             on_saturate=controller.preview_wallpaper_saturation)
        controller.view = Display(self.osd, self.picker, self.tray, self.worker, controller.tick, self)
        self.socket = ControlSocket(socket_path, controller,
                                    lambda: QTimer.singleShot(0, QApplication.quit), self)
        self._resume = ResumeWatcher(self.worker.reapply, self)
        self._scheme_watch = SchemeWatcher(scheme_file, self._scheme_changed, self)
        self.hotkey = ShortcutKeeper(controller.press, controller.release, self.osd.set_hold_hints, parent=self)
        self.hotkey.start()

        self.worker.start()
        controller.start()
        log.info("Started %s (mode %s)", __version__, MODE_LABELS[controller.settings.mode])

    def _scheme_changed(self):
        """The scheme file may have changed, appeared or gone away."""
        self.controller.scheme_changed()
        self.tray.refresh_scheme()


def _quit_on_signals(app):
    """Let SIGTERM/SIGINT wake the Qt loop, so the keyboard is always handed back."""
    reader, writer = socket.socketpair()
    reader.setblocking(False)
    writer.setblocking(False)
    signal.set_wakeup_fd(writer.fileno())
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: None)
    notifier = QSocketNotifier(reader.fileno(), QSocketNotifier.Type.Read, app)
    notifier.activated.connect(lambda *_: app.quit())
    return reader, writer, notifier


def run(socket_path):
    # A small 2D panel does not justify waking the GPU (the discrete one, on hybrid laptops).
    os.environ.setdefault("QT_QUICK_BACKEND", "software")
    # Nothing here uses a portal; Qt's own app-ID registration only logs a warning (already registered by systemd).
    os.environ.setdefault("QT_NO_XDG_DESKTOP_PORTAL", "1")
    app = QApplication(sys.argv[:1])
    app.setApplicationName("legion-kbd-rgb")
    app.setDesktopFileName("legion-kbd-rgb")
    app.setQuitOnLastWindowClosed(False)
    keep = _quit_on_signals(app)  # noqa: F841 - keeps the sockets alive
    daemon = Daemon(socket_path)
    code = app.exec()
    log.info("Exiting")
    daemon.hotkey.stop()
    daemon.socket.close()
    daemon.worker.stop()
    return code
