"""login1 adapter: calls `on_resume` when the machine wakes from sleep."""
import logging

from PySide6.QtCore import SLOT, QObject, Slot
from PySide6.QtDBus import QDBusConnection

log = logging.getLogger(__name__)


class ResumeWatcher(QObject):
    def __init__(self, on_resume, parent=None):
        super().__init__(parent)
        self._on_resume = on_resume
        QDBusConnection.systemBus().connect(
            "org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.login1.Manager",
            "PrepareForSleep", self, SLOT("on_prepare_for_sleep(bool)"))

    @Slot(bool)
    def on_prepare_for_sleep(self, sleeping):
        if not sleeping:
            log.info("Resumed from sleep")
            self._on_resume()
