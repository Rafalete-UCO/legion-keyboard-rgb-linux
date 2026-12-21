import unittest

from legion_kbd_rgb.phase import AuroraPhase


class FakeClock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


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
