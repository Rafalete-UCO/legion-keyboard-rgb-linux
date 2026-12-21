import tempfile
import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
