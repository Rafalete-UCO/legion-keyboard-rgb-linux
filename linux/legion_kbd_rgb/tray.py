"""Tray icon adapter: the menu, the mode check marks and the tooltip."""
from pathlib import Path

from PySide6.QtCore import QObject
from PySide6.QtDBus import QDBusConnection, QDBusServiceWatcher
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from .model import DEFAULT_SOLID, MODE_LABELS

TRAY_SERVICE = "org.kde.StatusNotifierWatcher"


def tooltip(mode):
    return f"LegionKbdRgb - {MODE_LABELS[mode]}"


def build_menu(controller):
    """The tray menu and its mode actions (by mode), wired to `controller`."""
    menu = QMenu()
    menu.addAction("Next mode", controller.next)
    menu.addSeparator()
    mode_actions = {}
    for mode, label in MODE_LABELS.items():
        action = QAction(label, menu, checkable=True)
        action.triggered.connect(lambda _=False, m=mode: controller.apply(m))
        menu.addAction(action)
        mode_actions[mode] = action
    menu.addSeparator()
    menu.addAction("Brighter", lambda: controller.step_brightness(1))
    menu.addAction("Dimmer", lambda: controller.step_brightness(-1))
    menu.addSeparator()
    menu.addAction("Choose color...", controller.open_wheel)
    menu.addAction("Reset solid color to default", lambda: controller.set_solid(DEFAULT_SOLID))
    menu.addAction("Exit", QApplication.quit)
    return menu, mode_actions


class Tray(QObject):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self._controller = controller
        self._menu, self._mode_actions = build_menu(controller)
        self._icon = None
        # At login this can start before the desktop shell, and shells get restarted: (re)create
        # the icon whenever a tray host appears.
        bus = QDBusConnection.sessionBus()
        self._watcher = QDBusServiceWatcher(
            TRAY_SERVICE, bus, QDBusServiceWatcher.WatchModeFlag.WatchForRegistration, self)
        self._watcher.serviceRegistered.connect(lambda _: self._create())
        if bus.interface().isServiceRegistered(TRAY_SERVICE).value():
            self._create()

    def show_mode(self, mode):
        for m, action in self._mode_actions.items():
            action.setChecked(m == mode)
        if self._icon:
            self._icon.setToolTip(tooltip(mode))

    def _create(self):
        if self._icon:
            self._icon.hide()
            self._icon.deleteLater()
        self._icon = QSystemTrayIcon(QIcon(str(Path(__file__).with_name("icon.png"))), self)
        self._icon.setContextMenu(self._menu)
        self._icon.setToolTip(tooltip(self._controller.settings.mode))
        self._icon.activated.connect(self._on_activated)
        self._icon.show()

    def _on_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self._controller.next()
