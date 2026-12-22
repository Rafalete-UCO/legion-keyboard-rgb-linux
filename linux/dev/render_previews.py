"""Development aid: write the UI to PNG files (the README images) without showing a window."""
import os
import sys


def render_previews(prefix):
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QT_QPA_PLATFORMTHEME"] = ""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtWidgets import QApplication

    from legion_kbd_rgb.model import DEFAULT_SOLID, Controller, Mode, Role, wallpaper_color
    from legion_kbd_rgb.osd import W, PanelPainter
    from legion_kbd_rgb.picker import SIZE, draw_wheel_panel, panel_height
    from legion_kbd_rgb.store import MemorySettingsStore
    from legion_kbd_rgb.tray import build_menu

    app = QApplication(sys.argv[:1])
    orange = (0xFF, 0x88, 0x00)
    violet = (0x48, 0x00, 0xFF)
    swatches = {Role.PRIMARY: violet, Role.SECONDARY: (0xFF, 0x00, 0xB0), Role.TERTIARY: (0xFF, 0x3C, 0x00)}
    pastel = {role: wallpaper_color(rgb, 50) for role, rgb in swatches.items()}
    wheel_size = (SIZE[0], panel_height(swatches))

    def wheel(rgb, digits=None, **kwargs):
        kwargs.setdefault("swatches", swatches)
        return wheel_size, lambda p: draw_wheel_panel(p, rgb, digits, hues=swatches, **kwargs)

    def osd(*args, **kwargs):
        painter = PanelPainter(*args, **kwargs)
        return (W, painter.height), painter.draw

    previews = {
        "off": osd(Mode.OFF, DEFAULT_SOLID),
        "solid": osd(Mode.SOLID, DEFAULT_SOLID),
        "aurora": osd(Mode.AURORA, DEFAULT_SOLID),
        "aurora-adjust": osd(Mode.AURORA, DEFAULT_SOLID, 5, adjusting=True),
        "solid-no-hold": osd(Mode.SOLID, DEFAULT_SOLID, hold_hints=False),
        "aurora-no-hold": osd(Mode.AURORA, DEFAULT_SOLID, hold_hints=False),
        "wheel": wheel(DEFAULT_SOLID),
        "dimmed": osd(Mode.SOLID, orange, brightness=40),
        "wheel-brightness": wheel(orange, brightness=40),
        "wheel-saturation": wheel(pastel[Role.PRIMARY], swatches=pastel, role=Role.PRIMARY, wallpaper_saturation=50),
        "wheel-typing": wheel(DEFAULT_SOLID, "FF8"),
        "wheel-typed": wheel(orange, "FF8800"),
    }
    for name, ((w, h), draw) in previews.items():
        image = QImage(w * 2, h * 2, QImage.Format.Format_ARGB32_Premultiplied)
        image.setDevicePixelRatio(2)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        draw(painter)
        painter.end()
        image.save(f"{prefix}-{name}.png")

    app.setStyle("Fusion")
    tray_menu = build_menu(Controller(MemorySettingsStore(), None), lambda role: None)
    tray_menu.mode_actions[Mode.SOLID].setChecked(True)
    menu = tray_menu.menu
    menu.ensurePolished()
    menu.resize(menu.sizeHint())
    image = QImage(menu.size() * 2, QImage.Format.Format_ARGB32_Premultiplied)
    image.setDevicePixelRatio(2)
    image.fill(Qt.GlobalColor.transparent)
    menu.render(image)
    image.save(f"{prefix}-tray-menu.png")
