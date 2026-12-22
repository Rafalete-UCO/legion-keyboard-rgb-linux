"""Static checks on the installed files: the user unit, the .desktop entry and the PKGBUILD."""
import configparser
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DESKTOP = "legion-kbd-rgb.desktop"


def read(name):
    return (ROOT / name).read_text()


class UserServiceTest(unittest.TestCase):
    def test_only_starts_in_a_wayland_session(self):
        unit = configparser.ConfigParser(strict=False, interpolation=None)
        unit.optionxform = str
        unit.read_string(read("legion-kbd-rgb.service"))
        self.assertIn("WAYLAND_DISPLAY", unit["Unit"].get("ConditionEnvironment", ""))

    def test_does_not_restart_when_the_daemon_reports_a_configuration_error(self):
        unit = configparser.ConfigParser(strict=False, interpolation=None)
        unit.optionxform = str
        unit.read_string(read("legion-kbd-rgb.service"))
        self.assertIn("78", unit["Service"].get("RestartPreventExitStatus", "").split())


class DesktopEntryTest(unittest.TestCase):
    def test_is_hidden_from_menus(self):
        entry = configparser.ConfigParser(interpolation=None)
        entry.read_string(read(DESKTOP))
        self.assertEqual(entry["Desktop Entry"]["NoDisplay"], "true")
        self.assertEqual(entry["Desktop Entry"]["Type"], "Application")

    def test_pkgbuild_installs_it_to_applications(self):
        self.assertRegex(read("PKGBUILD"), r"install -Dm644[^\n]*" + re.escape(DESKTOP) + r"[^\n]*usr/share/applications|"
                         r"install -Dm644 -t \"\$pkgdir/usr/share/applications\"[^\n]*" + re.escape(DESKTOP))

    def test_app_declares_the_desktop_file_name(self):
        self.assertIn('setDesktopFileName("legion-kbd-rgb")', read("legion_kbd_rgb/app.py"))
        self.assertEqual(DESKTOP, "legion-kbd-rgb.desktop")


if __name__ == "__main__":
    unittest.main()
