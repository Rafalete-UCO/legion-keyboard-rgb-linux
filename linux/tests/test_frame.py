import unittest

from legion_kbd_rgb.frame import (TRANSITION, FrameState, Transition, advance_hue, blend, ease, entry_hue, step,
                                  wait_after)
from legion_kbd_rgb.model import Mode, Settings, hsv


class ColorTests(unittest.TestCase):
    def test_aurora_hue_advances_by_speed(self):
        self.assertEqual(advance_hue(0.0, 2.0, 8), 90.0)  # a quarter of the cycle

    def test_aurora_hue_wraps(self):
        self.assertAlmostEqual(advance_hue(350.0, 1.0, 10), 26.0)

    def test_faster_cycle_moves_faster(self):
        self.assertGreater(advance_hue(0.0, 1.0, 2), advance_hue(0.0, 1.0, 20))



class StepTests(unittest.TestCase):
    """One frame: the color to send, brightness applied, and whether a transition is under way."""
    def color(self, settings, hue):
        return step(FrameState(settings), hue, 0.0)[0]

    def test_aurora_color_follows_hue(self):
        self.assertEqual(self.color(Settings(Mode.AURORA), 90.0), hsv(90.0))

    def test_solid_brightness_is_applied(self):
        s = Settings(Mode.SOLID, solid=(200, 100, 0), brightness=50)
        self.assertEqual(self.color(s, 0.0), (100, 50, 0))

    def test_aurora_brightness_is_applied(self):
        full = self.color(Settings(Mode.AURORA, brightness=100), 0.0)
        half = self.color(Settings(Mode.AURORA, brightness=50), 0.0)
        self.assertLess(sum(half), sum(full))

    def test_off_is_black(self):
        self.assertEqual(self.color(Settings(Mode.OFF, solid=(255, 0, 0)), 0.0), (0, 0, 0))

    def test_during_a_transition_it_sends_the_color_in_between_with_brightness(self):
        state = FrameState(Settings(Mode.SOLID, solid=BLUE, brightness=50), Transition(RED, 10.0))
        self.assertEqual(step(state, 0.0, 10.0 + TRANSITION / 2), ((128, 0, 128), True))

    def test_once_the_transition_is_over_it_sends_the_target_and_slows_down(self):
        state = FrameState(Settings(Mode.SOLID, solid=BLUE), Transition(RED, 10.0))
        self.assertEqual(step(state, 0.0, 10.0 + TRANSITION), (BLUE, False))


class WaitTests(unittest.TestCase):
    def test_aurora_runs_fast_frames(self):
        self.assertLess(wait_after(Mode.AURORA, 0), 0.1)

    def test_static_modes_refresh_slowly(self):
        self.assertEqual(wait_after(Mode.SOLID, 0), 5.0)
        self.assertEqual(wait_after(Mode.OFF, 0), 5.0)

    def test_a_transition_runs_fast_frames_in_solid(self):
        self.assertLess(wait_after(Mode.SOLID, 0, transitioning=True), 0.1)

    def test_failures_back_off_also_during_a_transition(self):
        self.assertEqual(wait_after(Mode.SOLID, 1, transitioning=True), 1.0)

    def test_failures_back_off_up_to_cap(self):
        waits = [wait_after(Mode.AURORA, n) for n in range(1, 9)]
        self.assertEqual(waits, [1.0, 2.0, 4.0, 8.0, 10.0, 10.0, 10.0, 10.0])


class EaseTests(unittest.TestCase):
    def test_starts_and_ends_at_the_ends(self):
        self.assertEqual((ease(0.0), ease(1.0)), (0.0, 1.0))

    def test_is_halfway_at_half_time(self):
        self.assertAlmostEqual(ease(0.5), 0.5)

    def test_starts_and_ends_slowly(self):
        self.assertLess(ease(0.1), 0.1)
        self.assertGreater(ease(0.9), 0.9)


RED, BLUE, WHITE, BLACK = (255, 0, 0), (0, 0, 255), (255, 255, 255), (0, 0, 0)
MAGENTA = (255, 0, 255)


class BlendTests(unittest.TestCase):
    def test_ends_are_the_two_colors(self):
        self.assertEqual(blend(RED, BLUE, 0.0), RED)
        self.assertEqual(blend(RED, BLUE, 1.0), BLUE)

    def test_hue_goes_the_shortest_way(self):
        # red (0°) to blue (240°) passes magenta (300°), not green (120°)
        self.assertEqual(blend(RED, BLUE, 0.5), (255, 0, 255))

    def test_shortest_way_also_the_other_way_round(self):
        self.assertEqual(blend(BLUE, RED, 0.5), (255, 0, 255))

    def test_white_to_a_color_keeps_the_color_hue_and_fades_saturation(self):
        self.assertEqual(blend(WHITE, RED, 0.5), (255, 128, 128))
        self.assertEqual(blend(BLUE, WHITE, 0.5), (128, 128, 255))

    def test_black_to_a_color_keeps_its_hue_and_saturation(self):
        self.assertEqual(blend(BLACK, RED, 0.5), (128, 0, 0))
        self.assertEqual(blend(BLUE, BLACK, 0.5), (0, 0, 128))


    def test_keeping_the_end_hue_moves_only_saturation_and_value(self):
        self.assertEqual(blend(WHITE, BLUE, 0.5, end_hue=True), (128, 128, 255))
        self.assertEqual(blend((128, 0, 0), BLUE, 0.5, end_hue=True), (0, 0, 192))


class TransitionTests(unittest.TestCase):
    def test_going_to_aurora_shows_the_live_aurora_hue_while_it_turns(self):
        t = Transition((128, 0, 0), began=10.0, end_hue=True)
        self.assertEqual(t.color(hsv(120), 10.0 + TRANSITION / 2), (0, 192, 0))
        self.assertEqual(t.color(hsv(240), 10.0 + TRANSITION), hsv(240))

    def test_takes_about_a_second(self):
        self.assertAlmostEqual(TRANSITION, 1.0)

    def test_starts_at_the_color_shown_and_ends_at_the_target(self):
        t = Transition(RED, began=10.0)
        self.assertEqual(t.color(BLUE, 10.0), RED)
        self.assertEqual(t.color(BLUE, 10.0 + TRANSITION), BLUE)
        self.assertEqual(t.color(BLUE, 10.0 + 5 * TRANSITION), BLUE)

    def test_is_halfway_at_half_time(self):
        t = Transition(RED, began=10.0)
        self.assertEqual(t.color(BLUE, 10.0 + TRANSITION / 2), (255, 0, 255))

    def test_eases_in(self):
        t = Transition(BLACK, began=0.0)
        self.assertLess(t.color(RED, TRANSITION / 10)[0], 255 // 10)

    def test_is_done_after_its_time(self):
        t = Transition(RED, began=10.0)
        self.assertFalse(t.done(10.0 + TRANSITION * 0.9))
        self.assertTrue(t.done(10.0 + TRANSITION))


class ChangeTests(unittest.TestCase):
    """What becomes of the transition when `new` settings are requested at 5.0 (Aurora hue 0)."""
    def change(self, old, new, transition=True, current=None):
        return FrameState(old, current).change(new, 0.0, 5.0, transition=transition).transition

    def test_a_new_solid_color_starts_one_from_the_color_shown(self):
        t = self.change(Settings(Mode.SOLID, solid=RED), Settings(Mode.SOLID, solid=BLUE))
        self.assertEqual(t, Transition(RED, 5.0))

    def test_a_change_during_one_starts_a_new_one_from_the_color_in_between(self):
        t = self.change(Settings(Mode.SOLID, solid=RED), Settings(Mode.SOLID, solid=BLUE),
                        current=Transition(BLUE, 5.0 - TRANSITION / 2))
        self.assertEqual(t, Transition(MAGENTA, 5.0))

    def test_an_instant_change_drops_it(self):
        t = self.change(Settings(Mode.SOLID, solid=RED), Settings(Mode.SOLID, solid=BLUE),
                        transition=False, current=Transition(WHITE, 4.5))
        self.assertIsNone(t)

    def test_brightness_keeps_it_going(self):
        current = Transition(WHITE, 4.5)
        for transition in (True, False):
            t = self.change(Settings(Mode.SOLID, solid=RED, brightness=100),
                            Settings(Mode.SOLID, solid=RED, brightness=40), transition, current)
            self.assertIs(t, current)

    def test_brightness_after_one_is_over_has_none(self):
        t = self.change(Settings(Mode.SOLID, solid=RED, brightness=100),
                        Settings(Mode.SOLID, solid=RED, brightness=40), current=Transition(WHITE, 3.0))
        self.assertIsNone(t)

    def test_solid_to_off_starts_one_from_the_color_shown(self):
        t = self.change(Settings(Mode.SOLID, solid=RED), Settings(Mode.OFF, solid=RED))
        self.assertEqual(t, Transition(RED, 5.0))

    def test_off_to_solid_starts_one_from_black(self):
        t = self.change(Settings(Mode.OFF, solid=RED), Settings(Mode.SOLID, solid=RED))
        self.assertEqual(t, Transition(BLACK, 5.0))

    def test_an_instant_mode_change_has_none(self):
        t = self.change(Settings(Mode.SOLID, solid=RED), Settings(Mode.OFF, solid=RED), transition=False)
        self.assertIsNone(t)

    def test_leaving_aurora_starts_one_from_the_hue_shown(self):
        for new in (Mode.OFF, Mode.SOLID):
            t = self.change(Settings(Mode.AURORA, solid=BLUE), Settings(new, solid=BLUE))
            self.assertEqual(t, Transition(hsv(0), 5.0), new)

    def test_entering_aurora_starts_one_that_keeps_the_live_aurora_hue(self):
        for old, shown in ((Mode.OFF, BLACK), (Mode.SOLID, RED)):
            t = self.change(Settings(old, solid=RED), Settings(Mode.AURORA, solid=RED))
            self.assertEqual(t, Transition(shown, 5.0, end_hue=True), old)

    def test_an_instant_change_to_aurora_has_none(self):
        t = self.change(Settings(Mode.SOLID, solid=RED), Settings(Mode.AURORA, solid=RED), transition=False)
        self.assertIsNone(t)


class EntryHueTests(unittest.TestCase):
    """The hue Aurora starts turning from, given the color shown when it is entered."""
    def test_is_the_hue_shown(self):
        self.assertAlmostEqual(entry_hue(BLUE), 240.0)
        self.assertAlmostEqual(entry_hue((64, 0, 0)), 0.0)

    def test_black_and_grey_have_none(self):
        self.assertIsNone(entry_hue(BLACK))
        self.assertIsNone(entry_hue(WHITE))


if __name__ == "__main__":
    unittest.main()
