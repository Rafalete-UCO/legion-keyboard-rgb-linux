import threading
import unittest

from legion_kbd_rgb.model import Mode, Settings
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


class WorkerTests(unittest.TestCase):
    def start(self, lamp):
        w = LightingWorker(lamp)
        w.start()
        self.addCleanup(w.stop)
        return w

    def test_writes_the_frame_color_with_brightness(self):
        lamp = FakeLamp()
        w = self.start(lamp)
        w.apply(Settings(Mode.SOLID, solid=(200, 100, 0), brightness=50))
        self.assertTrue(wait_for_color(lamp, (100, 50, 0)))

    def test_off_writes_black(self):
        lamp = FakeLamp()
        w = self.start(lamp)
        w.apply(Settings(Mode.SOLID, solid=(9, 9, 9)))
        self.assertTrue(wait_for_color(lamp, (9, 9, 9)))
        w.apply(Settings(Mode.OFF))
        lamp.colors.clear()
        self.assertTrue(wait_for_color(lamp, (0, 0, 0)))

    def test_retries_after_failure(self):
        lamp = FakeLamp(fail=1)
        w = self.start(lamp)
        w.apply(Settings(Mode.SOLID, solid=(7, 7, 7)))
        self.assertTrue(wait_for_color(lamp, (7, 7, 7), timeout=4))

    def test_mode_change_and_reapply_claim_the_keyboard(self):
        lamp = FakeLamp()
        w = self.start(lamp)
        w.apply(Settings(Mode.SOLID, solid=(5, 5, 5)))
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
        w.apply(Settings(Mode.SOLID, solid=(5, 5, 5)))
        w.stop()
        self.assertTrue(lamp.released)
        self.assertTrue(lamp.closed)

    def test_settings_changes_after_set_are_not_seen(self):
        lamp = FakeLamp()
        w = self.start(lamp)
        s = Settings(Mode.SOLID, solid=(5, 5, 5))
        w.apply(s)
        s.solid = (6, 6, 6)
        self.assertTrue(wait_for_color(lamp, (5, 5, 5)))


if __name__ == "__main__":
    unittest.main()
