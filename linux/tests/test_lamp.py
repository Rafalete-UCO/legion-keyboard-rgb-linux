import unittest
from unittest import mock

from legion_kbd_rgb import lamp
from legion_kbd_rgb.model import hsv


class LampTest(unittest.TestCase):
    def setUp(self):
        self.modes = []
        patcher = mock.patch.object(lamp, "set_firmware_mode", self.modes.append)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_reports(self):
        sent = []
        with mock.patch.object(lamp, "_set_feature", lambda fd, d: sent.append(d)), \
             mock.patch.object(lamp, "_get_feature", lambda *a: bytes([1, 1, 0] + [0] * 20)), \
             mock.patch.object(lamp, "find_lamp_array", lambda: "/dev/null"):
            l = lamp.Lamp()
            l.set_color(hsv(0))
            l.set_color((0, 0, 0))
            l.release_to_firmware()
            l.close()
        self.assertEqual(self.modes, ["app", "firmware"])  # claimed once, not per frame
        self.assertEqual(sent, [b"\6\0", b"\5\1\0\0\0\0\xff\0\0\1", b"\6\0", b"\5\1\0\0\0\0\0\0\0\0", b"\6\1"])

    def test_reopens_stale_device_once(self):
        calls = []

        def flaky(fd, data):
            calls.append(data)
            if len(calls) == 1:
                raise OSError(19, "gone")
        with mock.patch.object(lamp, "_set_feature", flaky), \
             mock.patch.object(lamp, "_get_feature", lambda *a: bytes(23)), \
             mock.patch.object(lamp, "find_lamp_array", lambda: "/dev/null"):
            l = lamp.Lamp()
            l.set_color((1, 2, 3))
            l.close()
        self.assertEqual(len(calls), 3)
        self.assertEqual(self.modes, ["app", "app"])  # a re-enumerated device is claimed again

    def test_hand_back_from_a_fresh_process_opens_the_device_itself(self):
        sent = []
        with mock.patch.object(lamp, "_set_feature", lambda fd, d: sent.append(d)), \
             mock.patch.object(lamp, "_get_feature", lambda *a: bytes(23)), \
             mock.patch.object(lamp, "find_lamp_array", lambda: "/dev/null"):
            lamp.Lamp().hand_back()
        self.assertEqual(sent, [b"\6\1"])
        self.assertEqual(self.modes, ["firmware"])

    def test_hand_back_still_asks_the_helper_when_the_lamp_array_is_unreachable(self):
        with mock.patch.object(lamp, "find_lamp_array", lambda: None):
            with self.assertRaises(OSError):
                lamp.Lamp().hand_back()
        self.assertEqual(self.modes, ["firmware"])


if __name__ == "__main__":
    unittest.main()
