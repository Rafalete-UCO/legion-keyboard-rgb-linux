import os
import unittest

from tests.fake_compositor import FakeCompositor


class LayerShellAvailableTest(unittest.TestCase):
    def check(self, interfaces):
        from legion_kbd_rgb.layershell import compositor_has_layer_shell
        compositor = FakeCompositor(interfaces=interfaces)
        self.addCleanup(compositor.close)
        return compositor_has_layer_shell(compositor.path)

    def test_compositor_with_layer_shell(self):
        self.assertTrue(self.check(["wl_compositor", "zwlr_layer_shell_v1"]))

    def test_compositor_without_layer_shell(self):  # GNOME
        self.assertFalse(self.check(["wl_compositor", "xdg_wm_base"]))

    def test_unreachable_compositor(self):
        from legion_kbd_rgb.layershell import compositor_has_layer_shell
        self.assertFalse(compositor_has_layer_shell("/nonexistent/wayland-0"))


class OsdWithoutLayerShellTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def show(self, layer_shell):
        from legion_kbd_rgb.model import Settings
        from legion_kbd_rgb.osd import Osd
        osd = Osd(layer_shell=layer_shell)
        osd.show_mode(Settings())
        visible = osd._window.isVisible()
        osd.hide()
        return visible

    def test_panel_is_never_shown_without_layer_shell(self):
        self.assertFalse(self.show(False))

    def test_panel_is_shown_with_layer_shell(self):
        self.assertTrue(self.show(True))
