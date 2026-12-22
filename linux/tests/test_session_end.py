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
    def test_wayland_loss_returns_the_keyboard_and_says_why_without_warning(self):
        lamp = FakeLamp()
        with self.assertLogs("legion_kbd_rgb.session_end", "INFO") as logs:
            after_stop(stopped("exited", "255"), lamp)
        self.assertEqual(lamp.handed_back, 1)
        self.assertEqual([r.levelname for r in logs.records], ["INFO"])  # every logout ends this way
        self.assertIn("Wayland session went away", logs.output[0])

    def test_a_clean_stop_leaves_it_alone_because_the_daemon_already_did_it(self):
        lamp = FakeLamp()
        with self.assertNoLogs("legion_kbd_rgb.session_end", "WARNING"):
            after_stop(stopped("exited", "0"), lamp)
        self.assertEqual(lamp.handed_back, 0)

    def test_a_daemon_that_could_not_start_is_not_logged_twice(self):
        # Exit 78 is a missing QML module, found before the daemon ever wrote to the keyboard.
        lamp = FakeLamp()
        with self.assertNoLogs("legion_kbd_rgb.session_end", "WARNING"):
            after_stop(stopped("exited", "78", "exit-code"), lamp)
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
            after_stop(stopped("exited", "255"), lamp, shutting_down=lambda: False)
        self.assertIn("no ITE LampArray keyboard found", logs.output[-1])

    def test_a_refused_hand_back_during_shutdown_is_left_to_the_shutdown_unit(self):
        lamp = FakeLamp(ConnectionResetError(104, "Connection reset by peer"))
        with self.assertLogs("legion_kbd_rgb.session_end", "INFO") as logs:
            after_stop(stopped("exited", "255"), lamp, shutting_down=lambda: True)
        self.assertEqual([r.levelname for r in logs.records], ["INFO"])
        self.assertIn("shutdown unit", logs.output[0])

    def test_outside_systemd_it_hands_back_unconditionally(self):
        lamp = FakeLamp()
        with self.assertLogs("legion_kbd_rgb.session_end", "INFO"):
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


class ShutdownTests(unittest.TestCase):
    """At shutdown the user manager stops the daemon, which asks the firmware helper for its profile.
    Each connection starts a new helper instance while shutdown.target is already queued."""

    def test_a_helper_instance_can_start_while_the_system_shuts_down(self):
        # Default dependencies (and the default per-template slice) imply Conflicts=shutdown.target,
        # which makes systemd refuse the instance and reset the connection.
        helper = unit("legion-kbd-rgb-firmware@.service")
        self.assertEqual(helper["Unit"]["DefaultDependencies"], "no")
        self.assertNotIn("shutdown.target", helper["Unit"].get("Conflicts", ""))
        self.assertEqual(helper["Service"]["Slice"], "system.slice")

    def test_the_socket_keeps_its_default_ordering_after_the_user_managers(self):
        # Default dependencies put it Before=sockets.target, and user@.service is After=basic.target,
        # which is After=sockets.target: on stop, the socket goes after every user manager.
        self.assertNotIn("DefaultDependencies", unit("legion-kbd-rgb-firmware.socket")["Unit"])


if __name__ == "__main__":
    unittest.main()
