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

    def test_turns_on_from_a_hue_it_is_set_to(self):
        clock = FakeClock()
        phase = AuroraPhase(clock)
        clock.now += 3
        phase.start_at(200.0)
        self.assertEqual(phase.advance(8), 200.0)
        clock.now += 2
        self.assertEqual(phase.advance(8), 290.0)



if __name__ == "__main__":
    unittest.main()
