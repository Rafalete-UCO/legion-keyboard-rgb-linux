"""Giving the keyboard back after the daemon has died with the session (issues #13 and #25).

Qt's Wayland plugin ends the process with _exit(-1) when the compositor goes away, so nothing in
the daemon runs: systemd's ExecStopPost runs `legion-kbd-rgb hand-back` from outside instead."""
import configparser
import unittest
from pathlib import Path

from legion_kbd_rgb.session_end import after_stop

ROOT = Path(__file__).resolve().parent.parent


class FakeLamp:
    def __init__(self, error=None):
        self.handed_back = 0
        self.error = error

    def hand_back(self):
        self.handed_back += 1
        if self.error:
            raise self.error


def stopped(code, status, result="success"):
    return {"SERVICE_RESULT": result, "EXIT_CODE": code, "EXIT_STATUS": status}


class AfterStopTests(unittest.TestCase):
    def test_wayland_loss_returns_the_keyboard_and_says_why(self):
        lamp = FakeLamp()
        with self.assertLogs("legion_kbd_rgb.session_end", "WARNING") as logs:
            after_stop(stopped("exited", "255"), lamp)
        self.assertEqual(lamp.handed_back, 1)
        self.assertIn("Wayland session went away", logs.output[0])

    def test_a_clean_stop_leaves_it_alone_because_the_daemon_already_did_it(self):
        lamp = FakeLamp()
        with self.assertNoLogs("legion_kbd_rgb.session_end", "WARNING"):
            after_stop(stopped("exited", "0"), lamp)
        self.assertEqual(lamp.handed_back, 0)

    def test_a_crash_also_returns_the_keyboard(self):
        lamp = FakeLamp()
        with self.assertLogs("legion_kbd_rgb.session_end", "WARNING") as logs:
            after_stop(stopped("killed", "SEGV", "signal"), lamp)
        self.assertEqual(lamp.handed_back, 1)
        self.assertIn("signal", logs.output[0])

    def test_a_missing_keyboard_is_reported_not_raised(self):
        lamp = FakeLamp(FileNotFoundError("no ITE LampArray keyboard found"))
        with self.assertLogs("legion_kbd_rgb.session_end", "WARNING") as logs:
            after_stop(stopped("exited", "255"), lamp)
        self.assertIn("no ITE LampArray keyboard found", logs.output[-1])

    def test_outside_systemd_it_hands_back_unconditionally(self):
        lamp = FakeLamp()
        with self.assertLogs("legion_kbd_rgb.session_end", "WARNING"):
            after_stop({}, lamp)
        self.assertEqual(lamp.handed_back, 1)


def unit(name):
    parser = configparser.ConfigParser(strict=False, interpolation=None)
    parser.optionxform = str
    parser.read_string((ROOT / name).read_text())
    return parser


class UserUnitTests(unittest.TestCase):
    def test_runs_the_hand_back_after_every_stop_and_ignores_its_failure(self):
        self.assertEqual(unit("legion-kbd-rgb.service")["Service"]["ExecStopPost"],
                         "-/usr/bin/legion-kbd-rgb hand-back")

    def test_wayland_loss_is_a_clean_end_not_a_restart(self):
        self.assertIn("255", unit("legion-kbd-rgb.service")["Service"]["SuccessExitStatus"].split())


if __name__ == "__main__":
    unittest.main()
