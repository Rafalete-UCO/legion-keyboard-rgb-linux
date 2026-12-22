"""Static check of the installed udev rule: it must import usb_id itself (not rely on
60-persistent-hidraw.rules) and grant uaccess to interface 01 only."""
import unittest
from pathlib import Path

RULE = Path(__file__).resolve().parent.parent / "70-legion-kbd-rgb.rules"


def rule_lines():
    return [l.strip() for l in RULE.read_text().splitlines() if l.strip() and not l.lstrip().startswith("#")]


class UdevRuleTest(unittest.TestCase):
    def test_usb_id_import_precedes_uaccess_line(self):
        lines = rule_lines()
        imports = [i for i, l in enumerate(lines) if 'IMPORT{builtin}="usb_id"' in l]
        uaccess = [i for i, l in enumerate(lines) if "uaccess" in l]
        self.assertEqual(len(imports), 1)
        self.assertEqual(len(uaccess), 1)
        self.assertLess(imports[0], uaccess[0])

    def test_both_lines_match_only_the_controller_on_hidraw(self):
        for line in rule_lines():
            self.assertIn('SUBSYSTEM=="hidraw"', line)
            self.assertIn('KERNELS=="0003:048D:C615.*"', line)

    def test_only_interface_01_gets_uaccess(self):
        (line,) = [l for l in rule_lines() if "uaccess" in l]
        self.assertIn('ENV{ID_USB_INTERFACE_NUM}=="01"', line)
        self.assertNotIn("usb_id", line)
        self.assertNotIn('=="00"', line)


if __name__ == "__main__":
    unittest.main()
