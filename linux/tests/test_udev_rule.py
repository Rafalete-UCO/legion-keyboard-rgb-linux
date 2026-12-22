"""Static check of the installed udev rule: one pair of lines per controller in
controllers.SUPPORTED_CONTROLLERS, each importing usb_id itself (not relying on
60-persistent-hidraw.rules) before granting uaccess to interface 01 only."""
import re
import unittest
from pathlib import Path
from unittest import mock

from legion_kbd_rgb import controllers
from legion_kbd_rgb.controllers import SupportedController

RULE = Path(__file__).resolve().parent.parent / "70-legion-kbd-rgb.rules"


def rule_lines(text=None):
    text = RULE.read_text() if text is None else text
    return [l.strip() for l in text.splitlines() if l.strip() and not l.lstrip().startswith("#")]


def kernels(line):
    (match,) = re.findall(r'KERNELS=="0003:([0-9A-F]{4}):([0-9A-F]{4})\.\*"', line)
    return int(match[0], 16), int(match[1], 16)


def pairs(lines):
    """{(vendor, product): (import line index, uaccess line index)}, failing on anything else."""
    found = {}
    for i, line in enumerate(lines):
        kind = 0 if 'IMPORT{builtin}="usb_id"' in line else 1 if "uaccess" in line else None
        if kind is None:
            raise AssertionError(f"unexpected rule line: {line}")
        slots = found.setdefault(kernels(line), [None, None])
        if slots[kind] is not None:
            raise AssertionError(f"duplicate rule line: {line}")
        slots[kind] = i
    return found


def table_ids():
    return {(c.vendor, c.product) for c in controllers.SUPPORTED_CONTROLLERS}


class UdevRuleTest(unittest.TestCase):
    def test_one_pair_of_lines_per_controller_in_the_table(self):
        self.assertEqual(set(pairs(rule_lines())), table_ids())

    def test_parity_fails_when_the_table_gains_a_controller(self):
        extra = controllers.SUPPORTED_CONTROLLERS + (SupportedController(0x048D, 0xBEEF, False, "test"),)
        with mock.patch.object(controllers, "SUPPORTED_CONTROLLERS", extra):
            self.assertNotEqual(set(pairs(rule_lines())), table_ids())

    def test_usb_id_import_precedes_uaccess_line(self):
        for vid_pid, (imports, uaccess) in pairs(rule_lines()).items():
            self.assertIsNotNone(imports, vid_pid)
            self.assertIsNotNone(uaccess, vid_pid)
            self.assertLess(imports, uaccess)

    def test_every_line_is_on_hidraw(self):
        for line in rule_lines():
            self.assertIn('SUBSYSTEM=="hidraw"', line)
            self.assertIn('ACTION!="remove"', line)

    def test_only_interface_01_gets_uaccess(self):
        for line in rule_lines():
            if "uaccess" in line:
                self.assertIn('ENV{ID_USB_INTERFACE_NUM}=="01"', line)
                self.assertNotIn("usb_id", line)
                self.assertNotIn('=="00"', line)


if __name__ == "__main__":
    unittest.main()
