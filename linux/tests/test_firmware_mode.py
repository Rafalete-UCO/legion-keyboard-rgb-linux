import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from legion_kbd_rgb import firmware_mode, lamp


class FirmwareModeTest(unittest.TestCase):
    def test_reports_are_exact(self):
        for mode, value in (("app", 0), ("firmware", 1)):
            data = firmware_mode.report(mode)
            self.assertEqual(len(data), 960)
            self.assertEqual(data[:5], bytes([7, 0xAA, 0xC0, 3, value]))
            self.assertFalse(any(data[5:]))

    def test_only_matching_device(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, product, desc in (("hidraw0", "89DB", firmware_mode.COLLECTION),
                                        ("hidraw1", "C615", lamp.LAMP_ARRAY_PREFIX),
                                        ("hidraw2", "C615", b"x" + firmware_mode.COLLECTION)):
                d = Path(tmp, name, "device")
                d.mkdir(parents=True)
                (d / "uevent").write_text(f"HID_ID=0003:0000048D:0000{product}\n")
                (d / "report_descriptor").write_bytes(desc)
            self.assertEqual(firmware_mode.find_device(Path(tmp)), "/dev/hidraw2")


def fake_keyboard(sysfs, lamp_array=True):
    """The 15AHP11 controller as sysfs shows it: LampArray on interface 01, report 7 on 00."""
    nodes = [("hidraw3", firmware_mode.COLLECTION)]
    if lamp_array:
        nodes.append(("hidraw4", lamp.LAMP_ARRAY_PREFIX + b"rest of the descriptor"))
    for name, desc in nodes:
        d = Path(sysfs, name, "device")
        d.mkdir(parents=True)
        (d / "uevent").write_text("HID_ID=0003:0000048D:0000C615\n")
        (d / "report_descriptor").write_bytes(desc)


class ShutdownHandBackTest(unittest.TestCase):
    """`firmware_mode.py hand-back`: what the shutdown unit runs as its ExecStop."""

    def run_hand_back(self, **keyboard):
        writes = []
        with tempfile.TemporaryDirectory() as tmp:
            fake_keyboard(tmp, **keyboard)
            with mock.patch.object(firmware_mode, "SYSFS", Path(tmp)), \
                    mock.patch.object(firmware_mode.os, "open", side_effect=lambda path, flags: path), \
                    mock.patch.object(firmware_mode.os, "close"), \
                    mock.patch.object(firmware_mode.fcntl, "ioctl",
                                      side_effect=lambda fd, req, data: writes.append((fd, bytes(data)))), \
                    mock.patch("sys.stdout", new_callable=io.StringIO) as out, \
                    mock.patch("sys.stderr", new_callable=io.StringIO) as err:
                status = firmware_mode.main(["hand-back"])
        self.out, self.err = out.getvalue(), err.getvalue()
        return status, writes

    def test_success_leaves_one_line_for_the_journal(self):
        self.run_hand_back()
        self.assertEqual(self.out.splitlines(), ["Keyboard handed back to the firmware"])
        self.assertEqual(self.err, "")

    def test_failure_leaves_a_line_for_the_journal_too(self):
        self.run_hand_back(lamp_array=False)
        self.assertEqual(self.out, "")
        self.assertIn("Could not return the keyboard to the firmware", self.err)

    def test_turns_lamp_array_autonomous_on_then_switches_to_the_firmware_profile(self):
        status, writes = self.run_hand_back()
        self.assertEqual(status, 0)
        self.assertEqual(writes, [("/dev/hidraw4", bytes([6, 1])),
                                  ("/dev/hidraw3", firmware_mode.report("firmware"))])

    def test_still_switches_the_profile_without_the_lamp_array_node(self):
        status, writes = self.run_hand_back(lamp_array=False)
        self.assertNotEqual(status, 0)
        self.assertEqual(writes, [("/dev/hidraw3", firmware_mode.report("firmware"))])


if __name__ == "__main__":
    unittest.main()
