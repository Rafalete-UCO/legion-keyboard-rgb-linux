"""The table of supported controllers, and the daemon following it."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from legion_kbd_rgb import controllers, lamp
from legion_kbd_rgb.controllers import Controller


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

    def test_daemon_prefers_a_verified_controller_from_the_table(self):
        table = (Controller(0x048D, 0xBEEF, True, "test"), Controller(0x048D, 0xC615, False, "test"))
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(controllers, "SUPPORTED_CONTROLLERS", table):
            sysfs = Path(tmp)
            fake_node(sysfs, "hidraw0", 0x048D, 0xC615, lamp.LAMP_ARRAY_PREFIX)
            fake_node(sysfs, "hidraw1", 0x048D, 0xBEEF, lamp.LAMP_ARRAY_PREFIX)
            self.assertEqual(lamp.find_lamp_array(sysfs), "/dev/hidraw1")


if __name__ == "__main__":
    unittest.main()
