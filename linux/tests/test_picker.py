import os
import unittest
from unittest import mock

PURE = {"primary": (255, 0, 0), "secondary": (0, 255, 0), "tertiary": (0, 0, 255)}
HALF = {"primary": (255, 127, 127), "secondary": (127, 255, 127), "tertiary": (127, 127, 255)}


def qt_app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtGui import QGuiApplication
    return QGuiApplication.instance() or QGuiApplication([])


def press(wheel, x, y):
    from PySide6.QtCore import QEvent, QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    at = QPointF(x, y)
    wheel.mousePressEvent(QMouseEvent(QEvent.Type.MouseButtonPress, at, at, Qt.MouseButton.LeftButton,
                                      Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
    wheel.mouseReleaseEvent(None)


class WheelTest(unittest.TestCase):
    def test_points_and_colors(self):
        from legion_kbd_rgb.picker import CENTER, WHEEL_R, color_at, point_of
        x, y = CENTER.x(), CENTER.y()
        self.assertEqual(color_at(x, y), (255, 255, 255))
        self.assertEqual(color_at(x + WHEEL_R * 3, y), (255, 0, 0))  # clamped to the edge
        for rgb in ((255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 128, 128)):
            at = point_of(rgb)
            for got, want in zip(color_at(at.x(), at.y()), rgb):
                self.assertAlmostEqual(got, want, delta=2)


class SliderTest(unittest.TestCase):
    def test_steps_and_ends(self):
        from legion_kbd_rgb.picker import SLIDER, brightness_at
        left, right = SLIDER.left(), SLIDER.right()
        self.assertEqual([brightness_at(x) for x in (left - 50, left, right - 1, right + 50)], [10, 10, 100, 100])
        self.assertEqual(brightness_at((left + right) / 2) % 5, 0)


class WallpaperSaturationSliderTest(unittest.TestCase):
    """The wallpaper saturation slider under the Wallpaper swatches."""

    @classmethod
    def setUpClass(cls):
        cls.app = qt_app()

    def wheel(self, swatches=PURE, saturation=100):
        from legion_kbd_rgb.picker import Wheel
        wheel = Wheel()
        wheel.show_swatches(swatches, PURE if swatches else None)
        wheel.show_wallpaper_saturation(saturation)
        self.reported = []
        wheel.wallpaper_saturation_changed.connect(self.reported.append)
        return wheel

    def test_steps_and_ends(self):
        from legion_kbd_rgb.picker import WALLPAPER_SATURATION_SLIDER, wallpaper_saturation_at
        left, right = WALLPAPER_SATURATION_SLIDER.left(), WALLPAPER_SATURATION_SLIDER.right()
        self.assertEqual([wallpaper_saturation_at(x) for x in (left - 50, left, right - 1, right + 50)],
                         [0, 0, 100, 100])
        self.assertEqual(wallpaper_saturation_at((left + right) / 2), 50)

    def test_clicking_it_reports_the_new_value(self):
        from legion_kbd_rgb.picker import WALLPAPER_SATURATION_SLIDER
        wheel = self.wheel()
        press(wheel, WALLPAPER_SATURATION_SLIDER.center().x(), WALLPAPER_SATURATION_SLIDER.center().y())
        self.assertEqual(self.reported, [50])
        self.assertEqual(wheel.wallpaper_saturation, 50)

    def test_there_is_none_without_a_scheme(self):
        from legion_kbd_rgb.picker import WALLPAPER_SATURATION_SLIDER
        wheel = self.wheel(swatches=None)
        press(wheel, WALLPAPER_SATURATION_SLIDER.center().x(), WALLPAPER_SATURATION_SLIDER.center().y())
        self.assertEqual(self.reported, [])

    def test_the_panel_grows_to_fit_it(self):
        from legion_kbd_rgb.picker import WALLPAPER_SATURATION_SLIDER, SIZE
        self.assertEqual(self.wheel(swatches=None).height(), SIZE[1])
        self.assertGreater(self.wheel().height(), WALLPAPER_SATURATION_SLIDER.bottom() + 60)

    def test_the_chosen_swatch_takes_its_new_color(self):
        from legion_kbd_rgb.model import Role
        from legion_kbd_rgb.picker import swatch_centers
        wheel = self.wheel()
        at = swatch_centers()[1]
        press(wheel, at.x(), at.y())
        wheel.show_swatches(HALF)
        self.assertEqual((wheel.rgb, wheel.role), ((127, 255, 127), Role.SECONDARY))

    def test_enter_hands_back_the_value_and_moving_it_reports_the_chosen_role(self):
        from legion_kbd_rgb.model import Role
        from legion_kbd_rgb.picker import WALLPAPER_SATURATION_SLIDER, Picker, Wheel, swatch_centers
        wheel = Wheel()
        window = mock.MagicMock()
        window.findChild.return_value = wheel
        window.isVisible.return_value = False
        moved, accepted = [], []
        with mock.patch("legion_kbd_rgb.picker.load_window", return_value=window):
            picker = Picker(lambda rgb: None, lambda p: None, lambda *a: moved.append(a),
                            lambda *a: accepted.append(a), lambda: None)
        picker.open((1, 2, 3), 70, PURE, None, 100, PURE)
        at = swatch_centers()[2]
        press(wheel, at.x(), at.y())
        press(wheel, WALLPAPER_SATURATION_SLIDER.center().x(), WALLPAPER_SATURATION_SLIDER.center().y())
        self.assertEqual(moved, [(50, Role.TERTIARY)])
        wheel.accept()
        self.assertEqual(accepted, [((0, 0, 255), 70, Role.TERTIARY, 50)])

    def test_the_command_moves_the_slider_and_the_chosen_swatch_and_enter_keeps_it(self):
        from legion_kbd_rgb.model import Role
        from legion_kbd_rgb.picker import Picker, Wheel, swatch_centers
        wheel = Wheel()
        window = mock.MagicMock()
        window.findChild.return_value = wheel
        window.isVisible.return_value = False
        picked, accepted = [], []
        with mock.patch("legion_kbd_rgb.picker.load_window", return_value=window):
            picker = Picker(picked.append, lambda p: None, lambda *a: None, lambda *a: accepted.append(a),
                            lambda: None)
        picker.open((1, 2, 3), 70, PURE, None, 100, PURE)
        at = swatch_centers()[2]
        press(wheel, at.x(), at.y())
        picker.show_wallpaper_saturation(50, HALF)
        self.assertEqual(wheel.wallpaper_saturation, 50)
        self.assertEqual(picked[-1], (127, 127, 255))
        wheel.accept()
        self.assertEqual(accepted, [((127, 127, 255), 70, Role.TERTIARY, 50)])


class HexEntryTest(unittest.TestCase):
    def test_typing(self):
        from legion_kbd_rgb.picker import HexEntry
        e = HexEntry()
        for c in "f\x1bz8 80":
            e.type(c)
        self.assertEqual((e.digits, e.color(), e.color(short=True)), ("F880", None, None))
        e.type("0"); e.type("a")
        self.assertEqual(e.color(), (0xF8, 0x80, 0x0A))
        e.type("1")  # starts a new code
        self.assertEqual(e.digits, "1")
        e.type("#"); self.assertEqual(e.digits, "")
        e.type("f80"); self.assertEqual(e.color(short=True), (255, 0x88, 0))
        e.type("  #12ab34\n"); self.assertEqual(e.color(), (0x12, 0xAB, 0x34))

    def test_backspace_edits_current_color(self):
        from legion_kbd_rgb.picker import HexEntry
        e = HexEntry()
        e.backspace((255, 0, 0)); e.type("8")
        self.assertEqual(e.color(), (255, 0, 8))


if __name__ == "__main__":
    unittest.main()
