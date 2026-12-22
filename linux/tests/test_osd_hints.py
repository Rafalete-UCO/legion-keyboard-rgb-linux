import os
import unittest
from unittest import mock


def texts_drawn(painter):
    """Every string the panel painter draws, collected through the draw_text seam."""
    from PySide6.QtGui import QImage, QPainter
    drawn = []
    image = QImage(440, 242, QImage.Format.Format_ARGB32_Premultiplied)
    qp = QPainter(image)
    with mock.patch("legion_kbd_rgb.osd.draw_text", lambda p, x, y, text, *a, **k: drawn.append(text)):
        painter.draw(qp)
    qp.end()
    return drawn


class HoldHintsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def painter(self, mode, **kw):
        from legion_kbd_rgb.osd import PanelPainter
        return PanelPainter(mode, **kw)

    def test_hold_hints_are_shown_by_default(self):
        from legion_kbd_rgb.model import Mode
        self.assertIn("Hold", texts_drawn(self.painter(Mode.SOLID)))
        self.assertIn("to adjust the speed", texts_drawn(self.painter(Mode.AURORA)))

    def test_no_hold_hint_without_a_registered_shortcut(self):
        from legion_kbd_rgb.model import Mode
        for mode in (Mode.SOLID, Mode.AURORA):
            drawn = texts_drawn(self.painter(mode, hold_hints=False))
            self.assertNotIn("Hold", drawn)
            self.assertIn("Press", drawn)

    def test_without_the_hold_hint_the_panel_drops_its_empty_band(self):
        from legion_kbd_rgb.model import Mode
        self.assertEqual(self.painter(Mode.SOLID).height, 242)
        self.assertEqual(self.painter(Mode.SOLID, hold_hints=False).height, 212)
        self.assertEqual(self.painter(Mode.AURORA, adjusting=True, hold_hints=False).height, 242)  # "Release" stays
        self.assertEqual(self.painter(Mode.OFF, hold_hints=False).height, 138)

    def test_osd_follows_the_shortcut_state_on_the_next_show(self):
        from legion_kbd_rgb.model import Mode, Settings
        from legion_kbd_rgb.osd import Osd
        osd = Osd(layer_shell=True)
        shown = []
        osd._show = lambda painter: shown.append(texts_drawn(painter))
        s = Settings(mode=Mode.SOLID)
        osd.show_mode(s)
        osd.set_hold_hints(True)
        osd.show_mode(s)
        osd.set_hold_hints(False)
        osd.show_mode(s)
        self.assertEqual(["Hold" in t for t in shown], [False, True, False])


if __name__ == "__main__":
    unittest.main()
