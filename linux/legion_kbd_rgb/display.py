"""The Controller's view (Display port): delegates to the OSD, the color wheel, the tray and the keyboard."""
from PySide6.QtCore import QTimer

from .model import followed_role


class Display:
    def __init__(self, osd, picker, tray, lighting, tick, parent=None):
        self.osd, self.picker, self.tray, self.lighting = osd, picker, tray, lighting
        self._ticker = QTimer(parent, interval=30)
        self._ticker.timeout.connect(tick)

    def render(self, s, *, transition):
        self.lighting.apply(s, transition=transition)
        self.tray.show(s)

    def show_mode(self, s):
        self.picker.close()
        self.osd.show_mode(s)

    def show_adjust(self, s):
        self.osd.show_adjust(s)

    def show_brightness(self, s):
        if self.picker.is_open():
            self.picker.show_brightness(s.brightness)
        else:
            self.osd.show_mode(s)

    def open_picker(self, s, swatches=None, hues=None):
        self.osd.hide()
        self.picker.open(s.solid, s.brightness, swatches, followed_role(s), s.wallpaper_saturation, hues)

    def show_swatches(self, swatches):
        self.picker.show_swatches(swatches)

    def show_wallpaper_saturation(self, s, swatches):
        self.picker.show_wallpaper_saturation(s.wallpaper_saturation, swatches)

    def set_ticking(self, on):
        self._ticker.start() if on else self._ticker.stop()
