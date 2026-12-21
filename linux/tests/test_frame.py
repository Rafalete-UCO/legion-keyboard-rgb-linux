import unittest

from legion_kbd_rgb.frame import AuroraPhase, advance_hue, color_for, wait_after
from legion_kbd_rgb.model import Mode, Settings, hsv


class FakeClock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


class ColorTests(unittest.TestCase):
    def test_aurora_hue_advances_by_speed(self):
        self.assertEqual(advance_hue(0.0, 2.0, 8), 90.0)  # a quarter of the cycle

    def test_aurora_hue_wraps(self):
        self.assertAlmostEqual(advance_hue(350.0, 1.0, 10), 26.0)

    def test_faster_cycle_moves_faster(self):
        self.assertGreater(advance_hue(0.0, 1.0, 2), advance_hue(0.0, 1.0, 20))

    def test_aurora_color_follows_hue(self):
        self.assertEqual(color_for(Settings(Mode.AURORA), 90.0), hsv(90.0))

    def test_solid_brightness_is_applied(self):
        s = Settings(Mode.SOLID, solid=(200, 100, 0), brightness=50)
        self.assertEqual(color_for(s, 0.0), (100, 50, 0))

    def test_aurora_brightness_is_applied(self):
        full = color_for(Settings(Mode.AURORA, brightness=100), 0.0)
        half = color_for(Settings(Mode.AURORA, brightness=50), 0.0)
        self.assertLess(sum(half), sum(full))

    def test_off_is_black(self):
        self.assertEqual(color_for(Settings(Mode.OFF, solid=(255, 0, 0)), 0.0), (0, 0, 0))


class WaitTests(unittest.TestCase):
    def test_aurora_runs_fast_frames(self):
        self.assertLess(wait_after(Mode.AURORA, 0), 0.1)

    def test_static_modes_refresh_slowly(self):
        self.assertEqual(wait_after(Mode.SOLID, 0), 5.0)
        self.assertEqual(wait_after(Mode.OFF, 0), 5.0)

    def test_failures_back_off_up_to_cap(self):
        waits = [wait_after(Mode.AURORA, n) for n in range(1, 9)]
        self.assertEqual(waits, [1.0, 2.0, 4.0, 8.0, 10.0, 10.0, 10.0, 10.0])


class AuroraPhaseTests(unittest.TestCase):
    def test_follows_clock_and_is_shared(self):
        clock = FakeClock()
        phase = AuroraPhase(clock)
        clock.now += 2
        self.assertEqual(phase.advance(8), 90.0)
        clock.now += 2
        self.assertEqual(phase.advance(8), 180.0)  # a second reader sees the same phase

    def test_speed_change_does_not_jump(self):
        clock = FakeClock()
        phase = AuroraPhase(clock)
        clock.now += 2
        before = phase.advance(8)
        self.assertEqual(phase.advance(2), before)


if __name__ == "__main__":
    unittest.main()
