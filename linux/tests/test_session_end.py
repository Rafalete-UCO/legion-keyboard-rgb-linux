"""Giving the keyboard back when the session ends without Qt's normal shutdown (see issue #13)."""
import unittest
from pathlib import Path

from legion_kbd_rgb.model import Mode, Settings
from legion_kbd_rgb.session_end import give_back_and_exit
from legion_kbd_rgb.worker import LightingWorker
from tests.test_worker import FakeLamp, wait_for_color

ROOT = Path(__file__).resolve().parent.parent


class SessionEndTests(unittest.TestCase):
    def test_disconnect_returns_the_keyboard_to_firmware_before_exiting_cleanly(self):
        lamp = FakeLamp()
        worker = LightingWorker(lamp)
        worker.start()
        worker.apply(Settings(Mode.SOLID, solid=(5, 5, 5)))
        self.assertTrue(wait_for_color(lamp, (5, 5, 5)))
        seen = []
        with self.assertLogs("legion_kbd_rgb.session_end", "WARNING") as logs:
            give_back_and_exit(worker, lambda code: seen.append((code, lamp.released)))
        self.assertEqual(seen, [(0, True)])
        self.assertIn("Wayland", logs.output[0])

    def test_running_it_twice_is_harmless(self):
        lamp = FakeLamp()
        worker = LightingWorker(lamp)
        worker.start()
        codes = []
        give_back_and_exit(worker, codes.append)
        give_back_and_exit(worker, codes.append)
        self.assertEqual(codes, [0, 0])


class ShutdownOrderTests(unittest.TestCase):
    def test_firmware_helper_outlives_the_user_manager_at_shutdown(self):
        # Stop order is the reverse of start order: Before= means "stopped after".
        for name in ("legion-kbd-rgb-firmware.socket", "legion-kbd-rgb-firmware@.service"):
            with self.subTest(name):
                lines = (ROOT / name).read_text().splitlines()
                self.assertIn("Before=systemd-user-sessions.service", lines)


if __name__ == "__main__":
    unittest.main()
