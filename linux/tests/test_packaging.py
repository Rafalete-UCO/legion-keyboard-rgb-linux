"""Static checks on the installed files: the units, the .desktop entry and the PKGBUILD."""
import configparser
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DESKTOP = "legion-kbd-rgb.desktop"


SHUTDOWN_UNIT = "legion-kbd-rgb-firmware-shutdown.service"


def read(name):
    return (ROOT / name).read_text()


def unit_file(name):
    unit = configparser.ConfigParser(strict=False, interpolation=None)
    unit.optionxform = str
    unit.read_string(read(name))
    return unit


def words(section, key):
    return section.get(key, "").split()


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


class ShutdownHandBackUnitTest(unittest.TestCase):
    """At reboot no new unit may start (the socket's helper instances fail), so a unit started
    at boot hands the keyboard back as it stops, once every user session has stopped."""

    def setUp(self):
        self.unit = unit_file(SHUTDOWN_UNIT)

    def test_is_active_from_boot_and_does_its_work_on_stop(self):
        service = self.unit["Service"]
        self.assertEqual(service["Type"], "oneshot")
        self.assertEqual(service["RemainAfterExit"], "yes")
        self.assertNotIn("ExecStart", service)
        self.assertEqual(service["ExecStop"],
                         "/usr/bin/python3 -I /usr/lib/legion-kbd-rgb/legion_kbd_rgb/firmware_mode.py hand-back")
        self.assertIn("multi-user.target", words(self.unit["Install"], "WantedBy"))

    def test_stops_after_user_sessions(self):
        # Stop order is the reverse of start order. user@.service and session scopes are
        # After=systemd-user-sessions.service, so being Before= it makes this unit stop last.
        self.assertIn("systemd-user-sessions.service", words(self.unit["Unit"], "Before"))
        self.assertNotIn("systemd-user-sessions.service", words(self.unit["Unit"], "After"))

    def test_is_stopped_at_shutdown_by_the_default_dependencies(self):
        self.assertNotEqual(self.unit["Unit"].get("DefaultDependencies", "yes"), "no")

    def test_pulls_in_no_mounts(self):
        # PrivateTmp= requires /tmp and /var/tmp, a separate var.mount on Fedora (see #30).
        service = self.unit["Service"]
        for key in ("PrivateTmp", "RequiresMountsFor", "WorkingDirectory", "RootDirectory",
                    "StateDirectory", "CacheDirectory", "LogsDirectory", "RuntimeDirectory",
                    "JoinsNamespaceOf"):
            self.assertIn(service.get(key, "no"), ("no", "false"), key)

    def test_can_reach_hidraw_only(self):
        service = self.unit["Service"]
        self.assertEqual(service["DevicePolicy"], "closed")
        self.assertEqual(service["DeviceAllow"], "char-hidraw rw")

    def test_pkgbuild_installs_it_as_a_system_unit(self):
        self.assertRegex(read("PKGBUILD"),
                         r'install -Dm644 -t "\$pkgdir/usr/lib/systemd/system"[^\n]*' + re.escape(SHUTDOWN_UNIT))

    def test_readme_enables_it(self):
        readme = (ROOT.parent / "README.md").read_text()
        self.assertIn(f"sudo systemctl enable --now legion-kbd-rgb-firmware.socket {SHUTDOWN_UNIT}", readme)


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

class PortalRegistrationTest(unittest.TestCase):
    def test_qt_is_told_not_to_register_with_the_portal_before_the_app_exists(self):
        # The app uses no portal feature, and under systemd the portal already knows the connection's app ID,
        # so Qt's own registration only logs "Connection already associated with an application ID".
        source = read("legion_kbd_rgb/app.py")
        flag = source.index('os.environ.setdefault("QT_NO_XDG_DESKTOP_PORTAL", "1")')
        self.assertLess(flag, source.index("QApplication(sys.argv"))


if __name__ == "__main__":
    unittest.main()
