"""Tray icon adapter: the menu, the mode and role check marks and the tooltip."""
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject
from PySide6.QtDBus import QDBusConnection, QDBusServiceWatcher
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from .model import DEFAULT_SOLID, MODE_LABELS, NoWallpaperScheme, Role, followed_role, mode_label

TRAY_SERVICE = "org.kde.StatusNotifierWatcher"
NO_SCHEME_TIP = "No wallpaper scheme found (Caelestia's scheme.json)"


def tooltip(settings):
    return f"LegionKbdRgb - {mode_label(settings)}"


@dataclass(frozen=True)
class TrayMenu:
    """The tray menu and the parts of it that change: the mode actions (by mode), the
    Follow wallpaper submenu and its role actions (by role)."""
    menu: QMenu
    mode_actions: dict
    wallpaper: QMenu
    role_actions: dict


def build_menu(controller, follow):
    """The tray menu. Mode actions are wired to `controller`, role actions to `follow(role)`."""
    menu = QMenu()
    menu.addAction("Next mode", controller.next)
    menu.addSeparator()
    mode_actions = {}
    for mode, label in MODE_LABELS.items():
        action = QAction(label, menu, checkable=True)
        action.triggered.connect(lambda _=False, m=mode: controller.apply(m, transition=True))
        menu.addAction(action)
        mode_actions[mode] = action
    wallpaper = menu.addMenu("Follow wallpaper")
    role_actions = {}
    for role in Role:
        action = QAction(role.capitalize(), wallpaper, checkable=True)
        action.triggered.connect(lambda _=False, r=role: follow(r))
        wallpaper.addAction(action)
        role_actions[role] = action
    menu.setToolTipsVisible(True)  # for the disabled submenu's explanation
    menu.addSeparator()
    menu.addAction("Brighter", lambda: controller.step_brightness(1))
    menu.addAction("Dimmer", lambda: controller.step_brightness(-1))
    menu.addSeparator()
    menu.addAction("Choose color...", controller.open_wheel)
    menu.addAction("Reset solid color to default", lambda: controller.set_solid(DEFAULT_SOLID))
    menu.addAction("Exit", QApplication.quit)
    return TrayMenu(menu, mode_actions, wallpaper, role_actions)


class Tray(QObject):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self._controller = controller
        self._menu = build_menu(controller, self._follow)
        self.refresh_scheme()
        self._icon = None
        # At login this can start before the desktop shell, and shells get restarted: (re)create
        # the icon whenever a tray host appears.
        bus = QDBusConnection.sessionBus()
        self._watcher = QDBusServiceWatcher(
            TRAY_SERVICE, bus, QDBusServiceWatcher.WatchModeFlag.WatchForRegistration, self)
        self._watcher.serviceRegistered.connect(lambda _: self._create())
        if bus.interface().isServiceRegistered(TRAY_SERVICE).value():
            self._create()

    def show(self, settings):
        for m, action in self._menu.mode_actions.items():
            action.setChecked(m == settings.mode)
        role = followed_role(settings)
        for r, action in self._menu.role_actions.items():
            action.setChecked(r == role)
        if self._icon:
            self._icon.setToolTip(tooltip(settings))

    def refresh_scheme(self):
        """Enable the Follow wallpaper submenu only while there is a wallpaper scheme."""
        available = self._controller.scheme_available()
        self._menu.wallpaper.setEnabled(available)
        self._menu.wallpaper.menuAction().setToolTip("" if available else NO_SCHEME_TIP)

    def _follow(self, role):
        try:
            self._controller.follow_wallpaper(role)
        except NoWallpaperScheme:  # it went away since the last refresh
            self.refresh_scheme()
            self.show(self._controller.settings)  # undo the check mark Qt just toggled

    def _create(self):
        if self._icon:
            self._icon.hide()
            self._icon.deleteLater()
        self._icon = QSystemTrayIcon(QIcon(str(Path(__file__).with_name("icon.png"))), self)
        self._icon.setContextMenu(self._menu.menu)
        self._icon.setToolTip(tooltip(self._controller.settings))
        self._icon.activated.connect(self._on_activated)
        self._icon.show()

    def _on_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self._controller.next()
