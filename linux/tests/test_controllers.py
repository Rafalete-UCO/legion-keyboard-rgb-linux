"""The table of supported controllers, and the daemon following it."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from legion_kbd_rgb import controllers, lamp
from legion_kbd_rgb.controllers import SupportedController
from tests.descriptors import INTERFACE_01


def fake_node(sysfs, name, vendor, product, descriptor):
    device = sysfs / name / "device"
    device.mkdir(parents=True)
    (device / "uevent").write_text(f"DRIVER=hid-generic\nHID_ID=0003:{vendor:08X}:{product:08X}\n")
    (device / "report_descriptor").write_bytes(descriptor)


class ControllerTableTest(unittest.TestCase):
    def test_only_the_15ahp11_controller_is_verified(self):
        # Others may be in the table, unverified: someone trying their own Legion adds one, and
        # the package build runs these tests.
        self.assertEqual([(c.vendor, c.product) for c in controllers.SUPPORTED_CONTROLLERS if c.verified],
                         [(0x048D, 0xC615)])

    def test_lookup_by_usb_ids(self):
        self.assertEqual(controllers.lookup(0x048D, 0xC615).model, "Legion 5 15AHP11 (83Q7)")
        self.assertIsNone(controllers.lookup(0x048D, 0xFFFE))

    def test_daemon_prefers_a_verified_controller_from_the_table(self):
        table = (SupportedController(0x048D, 0xBEEF, True, "test"), SupportedController(0x048D, 0xC615, False, "test"))
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(controllers, "SUPPORTED_CONTROLLERS", table):
            sysfs = Path(tmp)
            fake_node(sysfs, "hidraw0", 0x048D, 0xC615, INTERFACE_01)
            fake_node(sysfs, "hidraw1", 0x048D, 0xBEEF, INTERFACE_01)
            self.assertEqual(lamp.find_lamp_array(sysfs), "/dev/hidraw1")


# The 15AHP11's LampArray descriptor with LampArrayControl (report 6) declared 3 bytes long.
CONTROL_OF_3_BYTES = INTERFACE_01.replace(bytes.fromhex("9501b102c0c0"), bytes.fromhex("9502b102c0c0"))


class LampArrayDescriptorTest(unittest.TestCase):
    """The daemon writes only to a LampArray node that declares reports 1, 5 and 6 at the sizes it
    sends (see the WARNING in README.md about ITE Upgrade Mode)."""

    def find(self, *descriptors):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(lamp, "_skipped", set()):
            sysfs = Path(tmp)
            for i, descriptor in enumerate(descriptors):
                fake_node(sysfs, f"hidraw{i}", 0x048D, 0xC615, descriptor)
            return lamp.find_lamp_array(sysfs)

    def test_finds_the_15ahp11_lamp_array(self):
        self.assertEqual(self.find(INTERFACE_01), "/dev/hidraw0")

    def test_skips_a_lamp_array_declaring_another_size_and_says_why(self):
        for descriptor in (CONTROL_OF_3_BYTES, lamp.LAMP_ARRAY_PREFIX):
            with self.assertLogs(lamp.log, "WARNING") as logs:
                self.assertEqual(self.find(descriptor, INTERFACE_01), "/dev/hidraw1")
            self.assertEqual(len(logs.output), 1)
            self.assertIn("/dev/hidraw0", logs.output[0])

    def test_says_why_only_once(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(lamp, "_skipped", set()), \
                self.assertLogs(lamp.log, "WARNING") as logs:
            fake_node(Path(tmp), "hidraw0", 0x048D, 0xC615, CONTROL_OF_3_BYTES)
            self.assertIsNone(lamp.find_lamp_array(Path(tmp)))
            self.assertIsNone(lamp.find_lamp_array(Path(tmp)))
        self.assertEqual(len(logs.output), 1)
        self.assertIn("report 6", logs.output[0])


if __name__ == "__main__":
    unittest.main()
