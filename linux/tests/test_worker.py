import threading
import unittest

from legion_kbd_rgb.model import Mode, Settings, hsv
from legion_kbd_rgb.phase import AuroraPhase
from legion_kbd_rgb.worker import LightingWorker


class FakeLamp:
    def __init__(self, fail=0):
        self.colors, self.claims, self.released, self.closed = [], 0, False, False
        self.fail = fail
        self.written = threading.Event()

    def claim(self):
        self.claims += 1

    def set_color(self, rgb):
        if self.fail:
            self.fail -= 1
            raise OSError("gone")
        self.colors.append(rgb)
        self.written.set()

    def release_to_firmware(self):
        self.released = True

    def close(self):
        self.closed = True


def wait_for_color(lamp, color, timeout=3):
    end = threading.Event()
    for _ in range(int(timeout / 0.01)):
        if color in lamp.colors:
            return True
        end.wait(0.01)
    return False


class ShutdownHandBackTests(unittest.TestCase):
    def stop_with(self, lamp, shutting_down):
        worker = LightingWorker(lamp=lamp, shutting_down=lambda: shutting_down)
        worker.start()
        worker.stop()

    class RefusingLamp(FakeLamp):
        def release_to_firmware(self):
            raise ConnectionResetError(104, "Connection reset by peer")

    def test_a_refused_hand_back_during_shutdown_is_only_informational(self):
        with self.assertLogs("legion_kbd_rgb.worker", "INFO") as logs:
            self.stop_with(self.RefusingLamp(), True)
        self.assertEqual([r.levelname for r in logs.records], ["INFO"])
        self.assertIn("shutdown", logs.output[0])

    def test_a_refused_hand_back_otherwise_is_a_warning(self):
        with self.assertLogs("legion_kbd_rgb.worker", "WARNING") as logs:
            self.stop_with(self.RefusingLamp(), False)
        self.assertEqual(logs.records[0].levelname, "WARNING")


class SystemStoppingTests(unittest.TestCase):
    def fake_run(self, stdout, code=1):
        import subprocess
        return lambda *a, **k: subprocess.CompletedProcess(a, code, stdout=stdout)

    def test_stopping_means_shutdown(self):
        from legion_kbd_rgb.worker import system_is_stopping
        self.assertTrue(system_is_stopping(self.fake_run("stopping\n")))

    def test_running_does_not(self):
        from legion_kbd_rgb.worker import system_is_stopping
        self.assertFalse(system_is_stopping(self.fake_run("running\n", 0)))

    def test_no_systemctl_does_not(self):
        from legion_kbd_rgb.worker import system_is_stopping

        def boom(*a, **k):
            raise FileNotFoundError("systemctl")
        self.assertFalse(system_is_stopping(boom))

    def test_systemctl_is_given_a_short_timeout_and_a_hang_does_not_count_as_stopping(self):
        import subprocess
        from legion_kbd_rgb.worker import system_is_stopping
        seen = {}

        def hang(*a, **k):
            seen.update(k)
            raise subprocess.TimeoutExpired("systemctl", k["timeout"])
        self.assertFalse(system_is_stopping(hang))
        self.assertLessEqual(seen["timeout"], 2)


class WorkerTests(unittest.TestCase):
    def start(self, lamp):
        w = LightingWorker(lamp)
        w.start()
        self.addCleanup(w.stop)
        return w

    def test_writes_the_frame_color_with_brightness(self):
        lamp = FakeLamp()
        w = self.start(lamp)
        w.apply(Settings(Mode.SOLID, solid=(200, 100, 0), brightness=50), transition=False)
        self.assertTrue(wait_for_color(lamp, (100, 50, 0)))

    def test_off_writes_black(self):
        lamp = FakeLamp()
        w = self.start(lamp)
        w.apply(Settings(Mode.SOLID, solid=(9, 9, 9)), transition=False)
        self.assertTrue(wait_for_color(lamp, (9, 9, 9)))
        w.apply(Settings(Mode.OFF), transition=False)
        lamp.colors.clear()
        self.assertTrue(wait_for_color(lamp, (0, 0, 0)))

    def test_retries_after_failure(self):
        lamp = FakeLamp(fail=1)
        w = self.start(lamp)
        w.apply(Settings(Mode.SOLID, solid=(7, 7, 7)), transition=False)
        self.assertTrue(wait_for_color(lamp, (7, 7, 7), timeout=4))

    def test_mode_change_and_reapply_claim_the_keyboard(self):
        lamp = FakeLamp()
        w = self.start(lamp)
        w.apply(Settings(Mode.SOLID, solid=(5, 5, 5)), transition=False)
        self.assertTrue(wait_for_color(lamp, (5, 5, 5)))
        claims = lamp.claims
        w.reapply()
        for _ in range(300):
            if lamp.claims > claims:
                break
            threading.Event().wait(0.01)
        self.assertGreater(lamp.claims, claims)

    def test_stop_returns_keyboard_to_firmware(self):
        lamp = FakeLamp()
        w = self.start(lamp)
        w.apply(Settings(Mode.SOLID, solid=(5, 5, 5)), transition=False)
        w.stop()
        self.assertTrue(lamp.released)
        self.assertTrue(lamp.closed)

    def test_settings_changes_after_set_are_not_seen(self):
        lamp = FakeLamp()
        w = self.start(lamp)
        s = Settings(Mode.SOLID, solid=(5, 5, 5))
        w.apply(s, transition=False)
        s.solid = (6, 6, 6)
        self.assertTrue(wait_for_color(lamp, (5, 5, 5)))


RED, BLUE, MAGENTA = (255, 0, 0), (0, 0, 255), (255, 0, 255)


class TransitionTests(unittest.TestCase):
    def setUp(self):
        self.now = 10.0
        self.lamp = FakeLamp()
        self.w = LightingWorker(self.lamp, clock=lambda: self.now)
        self.w.start()
        self.addCleanup(self.w.stop)
        self.w.apply(Settings(Mode.SOLID, solid=RED), transition=False)
        self.assertTrue(wait_for_color(self.lamp, RED))

    def apply(self, settings, *, transition=False, frames=2):
        """Apply and wait until the worker has drawn `frames` frames with it."""
        drawn = len(self.lamp.colors)
        self.w.apply(settings, transition=transition)
        for _ in range(300):
            if len(self.lamp.colors) >= drawn + frames:
                return
            threading.Event().wait(0.01)
        self.fail("no frames drawn")

    def test_a_change_moves_gradually_to_the_new_color(self):
        self.apply(Settings(Mode.SOLID, solid=BLUE), transition=True)
        self.assertEqual(self.lamp.colors[-1], RED)
        self.now = 10.5
        self.assertTrue(wait_for_color(self.lamp, MAGENTA))
        self.now = 11.0
        self.assertTrue(wait_for_color(self.lamp, BLUE))

    def test_without_a_transition_the_color_changes_at_once(self):
        self.w.apply(Settings(Mode.SOLID, solid=BLUE), transition=False)
        self.assertTrue(wait_for_color(self.lamp, BLUE))

    def test_brightness_applies_at_once_on_top_of_the_color_in_progress(self):
        self.apply(Settings(Mode.SOLID, solid=BLUE), transition=True)
        self.now = 10.5
        self.assertTrue(wait_for_color(self.lamp, MAGENTA))
        self.w.apply(Settings(Mode.SOLID, solid=BLUE, brightness=50), transition=False)
        self.assertTrue(wait_for_color(self.lamp, (128, 0, 128)))
        self.now = 11.0
        self.assertTrue(wait_for_color(self.lamp, (0, 0, 128)))

    def test_a_change_during_one_starts_from_the_color_shown(self):
        self.apply(Settings(Mode.SOLID, solid=BLUE), transition=True)
        self.now = 10.5
        self.assertTrue(wait_for_color(self.lamp, MAGENTA))
        self.apply(Settings(Mode.SOLID, solid=RED), transition=True)
        self.assertEqual(self.lamp.colors[-1], MAGENTA)
        self.now = 11.0  # the first one would be over by now
        self.apply(Settings(Mode.SOLID, solid=RED), transition=True)
        self.assertNotEqual(self.lamp.colors[-1], RED)
        self.now = 11.5
        self.assertTrue(wait_for_color(self.lamp, RED))

    def test_afterwards_solid_goes_back_to_its_slow_refresh(self):
        self.apply(Settings(Mode.SOLID, solid=BLUE), transition=True)
        self.now = 11.0
        self.assertTrue(wait_for_color(self.lamp, BLUE))
        threading.Event().wait(0.1)
        drawn = len(self.lamp.colors)
        threading.Event().wait(0.3)
        self.assertEqual(len(self.lamp.colors), drawn)

    def test_off_fades_the_color_to_black(self):
        self.apply(Settings(Mode.OFF, solid=RED), transition=True)
        self.assertEqual(self.lamp.colors[-1], RED)
        self.now = 10.5
        self.assertTrue(wait_for_color(self.lamp, (128, 0, 0)))
        self.now = 11.0
        self.assertTrue(wait_for_color(self.lamp, (0, 0, 0)))

    def test_solid_fades_in_from_black(self):
        self.apply(Settings(Mode.OFF, solid=RED), frames=1)
        self.assertEqual(self.lamp.colors[-1], (0, 0, 0))
        self.apply(Settings(Mode.SOLID, solid=BLUE), transition=True)
        self.assertEqual(self.lamp.colors[-1], (0, 0, 0))
        self.now = 10.5
        self.assertTrue(wait_for_color(self.lamp, (0, 0, 127)))  # half, rounded down
        self.now = 11.0
        self.assertTrue(wait_for_color(self.lamp, BLUE))

    def test_back_to_solid_during_the_fade_starts_from_the_brightness_shown(self):
        self.apply(Settings(Mode.OFF, solid=RED), transition=True)
        self.now = 10.5
        self.assertTrue(wait_for_color(self.lamp, (128, 0, 0)))
        self.apply(Settings(Mode.SOLID, solid=RED), transition=True)
        self.assertEqual(self.lamp.colors[-1], (128, 0, 0))
        self.now = 11.0
        self.apply(Settings(Mode.SOLID, solid=RED), transition=True)
        self.assertNotIn(self.lamp.colors[-1], (RED, (0, 0, 0)))
        self.now = 11.5
        self.assertTrue(wait_for_color(self.lamp, RED))

    def test_off_without_a_transition_is_black_at_once(self):
        self.apply(Settings(Mode.OFF, solid=RED), frames=1)
        self.assertEqual(self.lamp.colors[-1], (0, 0, 0))


class AuroraTransitionTests(unittest.TestCase):
    """Into and out of Aurora; the phase runs on the same fake clock as the worker."""
    def setUp(self):
        self.now = 10.0
        self.lamp = FakeLamp()
        self.phase = AuroraPhase(clock=lambda: self.now)
        self.w = LightingWorker(self.lamp, phase=self.phase, clock=lambda: self.now)
        self.w.start()
        self.addCleanup(self.w.stop)
        self.w.apply(Settings(Mode.SOLID, solid=BLUE), transition=False)
        self.assertTrue(wait_for_color(self.lamp, BLUE))

    apply = TransitionTests.apply

    def test_solid_to_aurora_starts_turning_from_the_solid_hue(self):
        self.apply(Settings(Mode.AURORA, cycle=8), transition=True)
        self.assertEqual(self.lamp.colors[-1], BLUE)
        self.now = 11.0
        self.assertTrue(wait_for_color(self.lamp, hsv(285)))

    def test_the_osd_sees_the_new_phase_as_soon_as_aurora_is_applied(self):
        self.w.apply(Settings(Mode.AURORA, cycle=8), transition=True)
        self.assertAlmostEqual(self.phase.advance(8), 240.0)

    def test_off_to_aurora_fades_in_while_the_hue_turns(self):
        self.apply(Settings(Mode.OFF), frames=1)
        self.phase.start_at(0.0)
        self.apply(Settings(Mode.AURORA, cycle=16), transition=True)
        self.assertEqual(self.lamp.colors[-1], (0, 0, 0))
        self.now = 10.5
        self.assertTrue(wait_for_color(self.lamp, (127, 23, 0)))  # hsv(11.25) at about half
        self.now = 11.0
        self.assertTrue(wait_for_color(self.lamp, hsv(22.5)))

    def in_aurora_at_45(self):
        self.apply(Settings(Mode.AURORA, cycle=8), frames=1)
        self.phase.start_at(0.0)
        self.now = 11.0
        self.assertTrue(wait_for_color(self.lamp, hsv(45)))

    def test_aurora_to_solid_freezes_the_hue_and_moves_to_the_color(self):
        self.in_aurora_at_45()
        self.apply(Settings(Mode.SOLID, solid=BLUE), transition=True)
        self.assertEqual(self.lamp.colors[-1], hsv(45))
        self.now = 11.5
        self.assertTrue(wait_for_color(self.lamp, (255, 0, 160)))  # 45° to 240° the short way, past red
        self.now = 12.0
        self.assertTrue(wait_for_color(self.lamp, BLUE))

    def test_aurora_to_off_freezes_the_hue_and_fades_it_to_black(self):
        self.in_aurora_at_45()
        self.apply(Settings(Mode.OFF), transition=True)
        self.assertEqual(self.lamp.colors[-1], hsv(45))
        self.now = 11.5
        self.assertTrue(wait_for_color(self.lamp, (128, 96, 0)))
        self.now = 12.0
        self.assertTrue(wait_for_color(self.lamp, (0, 0, 0)))


class GatedLamp(FakeLamp):
    """A lamp that can hold the worker in its next write, so changes arrive between two frames."""
    def __init__(self):
        super().__init__()
        self.gate, self.holding = threading.Event(), threading.Event()
        self.gate.set()

    def hold(self):
        self.gate.clear()
        self.holding.clear()

    def set_color(self, rgb):
        if not self.gate.is_set():
            self.holding.set()
            self.gate.wait(3)
        super().set_color(rgb)


class ChangesBetweenFramesTests(unittest.TestCase):
    """Changes that arrive before the worker drew the previous one: each decides against the one
    requested before it and starts from what the keyboard shows at that moment."""
    def setUp(self):
        self.now = 10.0
        self.lamp = GatedLamp()
        self.phase = AuroraPhase(clock=lambda: self.now)
        self.w = LightingWorker(self.lamp, phase=self.phase, clock=lambda: self.now)
        self.addCleanup(self.lamp.gate.set)

    def start(self):
        self.w.start()
        self.addCleanup(self.w.stop)

    def test_aurora_right_after_a_new_solid_starts_at_that_solid_hue(self):
        self.w.apply(Settings(Mode.SOLID, solid=BLUE), transition=False)
        self.w.apply(Settings(Mode.SOLID, solid=(0, 255, 0)), transition=False)
        self.w.apply(Settings(Mode.AURORA, cycle=8), transition=True)
        self.assertAlmostEqual(self.phase.advance(8), 120.0)

    def test_an_interruption_starts_from_the_color_on_screen_at_that_moment(self):
        self.w.apply(Settings(Mode.SOLID, solid=RED), transition=False)
        self.w.apply(Settings(Mode.SOLID, solid=BLUE), transition=True)
        self.now = 10.5  # MAGENTA on screen
        self.w.apply(Settings(Mode.SOLID, solid=RED), transition=True)
        self.now = 11.0
        self.start()
        self.assertTrue(wait_for_color(self.lamp, (255, 0, 128)))  # halfway from MAGENTA back to RED

    def test_a_change_undone_before_the_next_frame_decides_against_the_one_before(self):
        self.start()
        self.w.apply(Settings(Mode.SOLID, solid=RED), transition=False)
        self.assertTrue(wait_for_color(self.lamp, RED))
        self.w.apply(Settings(Mode.SOLID, solid=BLUE), transition=True)
        self.lamp.hold()
        self.assertTrue(self.lamp.holding.wait(3))
        self.now = 10.5
        self.w.apply(Settings(Mode.SOLID, solid=RED), transition=False)  # back at once
        self.w.apply(Settings(Mode.SOLID, solid=BLUE), transition=True)  # and again, from RED
        self.lamp.colors.clear()
        self.lamp.gate.set()  # the held frame, then two drawn after the changes
        for _ in range(300):
            if len(self.lamp.colors) >= 3:
                break
            threading.Event().wait(0.01)
        self.assertEqual(self.lamp.colors[1:3], [RED, RED])
        self.now = 11.0
        self.assertTrue(wait_for_color(self.lamp, MAGENTA))


if __name__ == "__main__":
    unittest.main()
