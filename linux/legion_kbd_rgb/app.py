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
from .hyprland import GlobalShortcut
from .model import MODE_LABELS, Controller
from .osd import Osd
from .picker import Picker
from . import session_end
from .store import FileSettingsStore, default_state_file
from .suspend import ResumeWatcher
from .tray import Tray
from .worker import LightingWorker

log = logging.getLogger(__name__)


class Daemon(QObject):
    def __init__(self, socket_path):
        super().__init__()
        self.worker = LightingWorker()
        self.controller = controller = Controller(FileSettingsStore(default_state_file()), None)
        self.tray = Tray(controller, self)
        self.osd = Osd(self, self.worker.phase)
        self.picker = Picker(controller.preview_solid, controller.preview_brightness,
                             controller.accept_wheel, controller.cancel_wheel, self)
        controller.view = Display(self.osd, self.picker, self.tray, self.worker, controller.tick, self)
        self.socket = ControlSocket(socket_path, controller,
                                    lambda: QTimer.singleShot(0, QApplication.quit), self)
        self._resume = ResumeWatcher(self.worker.reapply, self)
        self._register_hotkey()

        self.worker.start()
        controller.apply(show=False)
        log.info("Started %s (mode %s)", __version__, MODE_LABELS[controller.settings.mode])

    def _register_hotkey(self):
        try:
            self._hotkey = GlobalShortcut(self.controller.press, self.controller.release)
        except OSError as e:
            log.warning("No hold-to-adjust hotkey (%s); bind a key to `legion-kbd-rgb next` instead", e)
            return
        self._hotkey_notifier = QSocketNotifier(self._hotkey.fileno(), QSocketNotifier.Type.Read, self)
        self._hotkey_notifier.activated.connect(self._on_hotkey)

    def _on_hotkey(self, *_):
        try:
            self._hotkey.dispatch()
        except OSError as e:
            log.warning("Hotkey connection lost: %s", e)
            self._hotkey_notifier.setEnabled(False)
            self._hotkey.close()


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
    app = QApplication(sys.argv[:1])
    app.setApplicationName("legion-kbd-rgb")
    app.setDesktopFileName("legion-kbd-rgb")
    app.setQuitOnLastWindowClosed(False)
    keep = _quit_on_signals(app)  # noqa: F841 - keeps the sockets alive
    daemon = Daemon(socket_path)
    session_end.install(daemon.worker)
    code = app.exec()
    log.info("Exiting")
    daemon.socket.close()
    daemon.worker.stop()
    logging.shutdown()
    os._exit(code)  # see session_end.install
