import unittest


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
