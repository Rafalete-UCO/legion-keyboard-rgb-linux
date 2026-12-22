"""firmware_mode.py is standalone (root, `python3 -I`), so it duplicates keyboard constants from
lamp.py and the table in controllers.py. These tests fail if the copies drift apart."""
import ast
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from legion_kbd_rgb import controllers, firmware_mode, lamp
from tests.descriptors import INTERFACE_01


def fake_node(sysfs, name, hid_id, descriptor):
    device = sysfs / name / "device"
    device.mkdir(parents=True)
    (device / "uevent").write_text(f"DRIVER=hid-generic\nHID_ID={hid_id}\n")
    (device / "report_descriptor").write_bytes(descriptor)


def hid_id(vendor, product):
    return f"0003:{vendor:08X}:{product:08X}"


def lamp_autonomous_on():
    """The LampArrayControl report lamp.py sends to give the lamps back to the firmware."""
    keyboard = lamp.Lamp()
    keyboard._fd = -1
    with mock.patch.object(lamp, "_set_feature") as set_feature, mock.patch.object(lamp, "set_firmware_mode"):
        keyboard.release_to_firmware()
    return set_feature.call_args.args[1]


class FirmwareParityTest(unittest.TestCase):
    def test_helper_supports_exactly_the_controllers_in_the_table(self):
        self.assertEqual(sorted(firmware_mode.SUPPORTED_HID_IDS),
                         sorted(hid_id(c.vendor, c.product) for c in controllers.SUPPORTED_CONTROLLERS))

    def test_helper_follows_its_copy_of_the_table(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(firmware_mode, "SUPPORTED_HID_IDS", (hid_id(lamp.VENDOR, 0xBEEF),)):
            sysfs = Path(tmp)
            fake_node(sysfs, "hidraw0", hid_id(lamp.VENDOR, 0xC615), firmware_mode.COLLECTION)
            fake_node(sysfs, "hidraw1", hid_id(lamp.VENDOR, 0xBEEF), firmware_mode.COLLECTION)
            self.assertEqual(firmware_mode.find_device(sysfs), "/dev/hidraw1")

    def test_lamp_array_identity_and_control_report_match(self):
        self.assertEqual(firmware_mode.LAMP_ARRAY_PREFIX, lamp.LAMP_ARRAY_PREFIX)
        self.assertEqual(len(firmware_mode.AUTONOMOUS_ON), lamp.CONTROL_LEN)
        self.assertEqual(firmware_mode.AUTONOMOUS_ON, lamp_autonomous_on())

    def test_feature_report_ioctl_matches(self):
        with mock.patch.object(firmware_mode, "find_device", return_value="/dev/hidrawX"), \
                mock.patch.object(firmware_mode.os, "open", return_value=-1), \
                mock.patch.object(firmware_mode.os, "close"), \
                mock.patch.object(firmware_mode.fcntl, "ioctl") as ioctl:
            firmware_mode.send("app")
        number = ioctl.call_args.args[1]
        self.assertEqual(number, lamp._ioc(0x06, firmware_mode.REPORT_LEN))

    def test_both_find_the_verified_keyboard_and_ignore_other_vendors(self):
        with tempfile.TemporaryDirectory() as tmp:
            sysfs = Path(tmp)
            both = INTERFACE_01 + firmware_mode.COLLECTION
            fake_node(sysfs, "hidraw0", hid_id(0x1234, 0xC615), both)
            fake_node(sysfs, "hidraw1", hid_id(lamp.VENDOR, 0xC615), both)
            self.assertEqual(lamp.find_lamp_array(sysfs), "/dev/hidraw1")
            self.assertEqual(firmware_mode.find_device(sysfs), "/dev/hidraw1")

    def test_neither_matches_other_vendor_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            sysfs = Path(tmp)
            both = INTERFACE_01 + firmware_mode.COLLECTION
            fake_node(sysfs, "hidraw0", hid_id(0x1234, 0xC615), both)
            self.assertIsNone(lamp.find_lamp_array(sysfs))
            with self.assertRaises(FileNotFoundError):
                firmware_mode.find_device(sysfs)

    def test_firmware_helper_stays_standalone(self):
        tree = ast.parse(Path(firmware_mode.__file__).read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                self.assertEqual(node.level, 0)
                self.assertNotIn("legion_kbd_rgb", node.module or "")
            if isinstance(node, ast.Import):
                for a in node.names:
                    self.assertNotIn("legion_kbd_rgb", a.name)


if __name__ == "__main__":
    unittest.main()
