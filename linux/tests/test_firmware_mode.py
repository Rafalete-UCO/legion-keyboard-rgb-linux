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


def report_7(kind, count):
    """A vendor collection declaring report 7 as `kind` (0xB1 feature, 0x81 input) with `count`
    data bytes, encoded differently from the 15AHP11's own descriptor."""
    return (bytes.fromhex("0689ff0907a1018507750896") + count.to_bytes(2, "little")
            + bytes([kind, 0x02, 0xC0]))


class DescriptorCheckTest(unittest.TestCase):
    """The helper sends report 7 only to a node whose descriptor declares it as a 960-byte
    feature report (see the WARNING in README.md about ITE Upgrade Mode)."""

    def send_to(self, descriptor):
        writes = []
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp, "hidraw0", "device")
            d.mkdir(parents=True)
            (d / "uevent").write_text("HID_ID=0003:0000048D:0000C615\n")
            (d / "report_descriptor").write_bytes(descriptor)
            with mock.patch.object(firmware_mode, "SYSFS", Path(tmp)), \
                    mock.patch.object(firmware_mode.os, "open", side_effect=lambda path, flags: path), \
                    mock.patch.object(firmware_mode.os, "close"), \
                    mock.patch.object(firmware_mode.fcntl, "ioctl",
                                      side_effect=lambda fd, req, data: writes.append((fd, len(data)))), \
                    mock.patch("sys.stdin", io.StringIO("app\n")), \
                    mock.patch("sys.stdout", new_callable=io.StringIO) as out, \
                    mock.patch("sys.stderr", new_callable=io.StringIO) as err:
                firmware_mode.main([])
        return writes, out.getvalue(), err.getvalue()

    def test_sends_to_the_15ahp11_descriptor(self):
        writes, out, err = self.send_to(firmware_mode.COLLECTION)
        self.assertEqual(writes, [("/dev/hidraw0", 960)])
        self.assertEqual((out, err), ("ok\n", ""))

    def test_sends_when_the_same_report_is_encoded_differently(self):
        writes, out, _ = self.send_to(report_7(0xB1, 959))
        self.assertEqual(writes, [("/dev/hidraw0", 960)])

    def test_refuses_and_logs_a_feature_report_7_of_another_size(self):
        for count in (63, 960, 1023):
            writes, out, err = self.send_to(report_7(0xB1, count))
            self.assertEqual(writes, [])
            self.assertTrue(out.startswith("error: "), out)
            self.assertIn(f"report 7 of {count + 1} bytes", err)
            self.assertIn("refusing", err)

    def test_an_input_report_7_is_not_the_mode_switch(self):
        writes, out, _ = self.send_to(report_7(0x81, 959))
        self.assertEqual(writes, [])
        self.assertTrue(out.startswith("error: "), out)

    def test_a_truncated_descriptor_is_not_trusted(self):
        writes, out, _ = self.send_to(firmware_mode.COLLECTION[:-2])  # Feature item without its data
        self.assertEqual(writes, [])
        self.assertTrue(out.startswith("error: "), out)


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
