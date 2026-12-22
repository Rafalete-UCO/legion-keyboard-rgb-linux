import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from legion_kbd_rgb import __main__ as cli
from legion_kbd_rgb import controllers, probe
from legion_kbd_rgb.controllers import Controller

# The two report descriptors of the Legion 5 15AHP11's controller (048D:C615).
INTERFACE_00 = bytes.fromhex(
    "0689ff0910a101855a0901150026ff0075089510b100c00689ff0907a10185070901150026ff00750896bf03b100c006"
    "89ff09cca10185cc0901150026ff0075089520b100c005010906a101850175019508050719e029e71500250181029501"
    "75088103050819012905950575019102950175039103050719002aff00150026ff00950c750881000507190029df1500"
    "250195e075018102c00699ff0910a10185051a00ff2a10ff1600ff2610ff750895098100c0050c0901a101850219002a"
    "3c021500263c02751095018100c00501090ca10185031500250109c695017501810675078103c0")
INTERFACE_01 = bytes.fromhex(
    "05590901a10185010902a1020903150027ffff000075109501b10309040905090609070908150027ffffff7f75209505"
    "b103c085020920a1020921150027ffff000075109501b102c085030922a1020921150027ffff000075109501b1020923"
    "0924092509270926150027ffffff7f75209505b10209280929092a092b092c092d150026ff0075089506b102c0850409"
    "50a102090309551500250875089502b1020921150027ffff000075109508b10209510952095309540951095209530954"
    "095109520953095409510952095309540951095209530954095109520953095409510952095309540951095209530954"
    "150026ff0075089520b102c085050960a10209551500250875089501b10209610962150027ffff000075109502b10209"
    "51095209530954150026ff0075089504b102c085060970a10209711500250175089501b102c0c0")


class FeatureReportSizesTest(unittest.TestCase):
    def test_sizes_include_the_report_id(self):
        self.assertEqual(probe.feature_report_sizes(INTERFACE_00), {7: 960, 0x5A: 17, 0xCC: 33})
        self.assertEqual(probe.feature_report_sizes(INTERFACE_01), {1: 23, 2: 3, 3: 29, 4: 51, 5: 10, 6: 2})

    def test_a_truncated_descriptor_does_not_raise(self):
        for end in range(len(INTERFACE_00)):
            probe.feature_report_sizes(INTERFACE_00[:end])
        self.assertEqual(probe.feature_report_sizes(bytes([0xB4, 0xFE])), {})

def fake_sysfs(test, *nodes):
    """A /sys/class/hidraw with one directory per (vendor, product, interface, descriptor)."""
    directory = tempfile.TemporaryDirectory()
    test.addCleanup(directory.cleanup)
    sysfs = Path(directory.name)
    for i, (vendor, product, interface, descriptor) in enumerate(nodes):
        device = sysfs / f"hidraw{i}" / "device"
        device.mkdir(parents=True)
        (device / "uevent").write_text(f"HID_ID=0003:{vendor:08X}:{product:08X}\n"
                                       f"HID_PHYS=usb-0000:c3:00.3-4/input{interface}\n")
        (device / "report_descriptor").write_bytes(descriptor)
    return sysfs


class ReportTest(unittest.TestCase):
    def test_the_supported_controller(self):
        sysfs = fake_sysfs(self, (0x048D, 0xC615, 0, INTERFACE_00), (0x048D, 0xC615, 1, INTERFACE_01),
                           (0x04F3, 0x327E, 0, INTERFACE_01))  # not ITE: left out
        self.assertEqual(probe.report(sysfs), """\
ITE (048D) HID devices

hidraw0: 048D:C615, interface 00
  In the supported table: yes, verified
  LampArray: no
  Feature reports (bytes, ID included): 7: 960, 90: 17, 204: 33
  Declares report 7 of 960 bytes: yes

hidraw1: 048D:C615, interface 01
  In the supported table: yes, verified
  LampArray: yes
  Feature reports (bytes, ID included): 1: 23, 2: 3, 3: 29, 4: 51, 5: 10, 6: 2
  Declares report 7 of 960 bytes: no
  udev rule:
    ACTION!="remove", SUBSYSTEM=="hidraw", KERNELS=="0003:048D:C615.*", IMPORT{builtin}="usb_id"
    ACTION!="remove", SUBSYSTEM=="hidraw", KERNELS=="0003:048D:C615.*", ENV{ID_USB_INTERFACE_NUM}=="01", TAG+="uaccess"
""")

    def test_the_udev_lines_of_the_supported_controller_are_the_ones_shipped(self):
        report = probe.report(fake_sysfs(self, (0x048D, 0xC615, 1, INTERFACE_01)))
        shipped = (Path(__file__).parents[1] / "70-legion-kbd-rgb.rules").read_text().splitlines()
        # A locally added controller has lines of its own.
        for line in (l for l in shipped if l.startswith("ACTION") and "048D:C615" in l):
            self.assertIn(line, report)

    def test_an_unknown_controller(self):
        report = probe.report(fake_sysfs(self, (0x048D, 0xFFFE, 2, INTERFACE_01)))
        self.assertIn("hidraw0: 048D:FFFE, interface 02", report)
        self.assertIn("In the supported table: no", report)
        self.assertIn("LampArray: yes", report)
        self.assertIn('KERNELS=="0003:048D:FFFE.*", ENV{ID_USB_INTERFACE_NUM}=="02", TAG+="uaccess"', report)

    def test_a_controller_in_the_table_that_nobody_has_verified(self):
        table = controllers.SUPPORTED_CONTROLLERS + (Controller(0x048D, 0xC999, False, "test"),)
        with mock.patch.object(controllers, "SUPPORTED_CONTROLLERS", table):
            report = probe.report(fake_sysfs(self, (0x048D, 0xC999, 1, INTERFACE_01)))
        self.assertIn("In the supported table: yes, not verified", report)

    def test_no_ite_device(self):
        self.assertEqual(probe.report(fake_sysfs(self)), "ITE (048D) HID devices\n\nNone found.\n")


class CommandTest(unittest.TestCase):
    def test_probe_needs_no_daemon_and_opens_no_device(self):
        sysfs = fake_sysfs(self, (0x048D, 0xC615, 1, INTERFACE_01))
        out = io.StringIO()
        with mock.patch.object(probe, "SYSFS", sysfs), mock.patch.dict("os.environ", clear=True), \
             mock.patch.object(os, "open", side_effect=AssertionError("probe opened a device")), \
             mock.patch("sys.argv", ["legion-kbd-rgb", "probe"]), contextlib.redirect_stdout(out):
            code = cli.main()
        self.assertEqual(code, 0)
        self.assertIn("hidraw0: 048D:C615, interface 01", out.getvalue())


if __name__ == "__main__":
    unittest.main()
