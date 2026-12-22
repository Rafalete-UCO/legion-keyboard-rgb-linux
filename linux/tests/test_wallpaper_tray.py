import unittest

from legion_kbd_rgb import commands
from legion_kbd_rgb.model import Controller, Mode, Settings, followed_role, mode_label
from legion_kbd_rgb.scheme import MemorySchemeSource
from legion_kbd_rgb.store import MemorySettingsStore
from tests.test_commands import PASTEL, RecordingView


class WallpaperTrayTest(unittest.TestCase):
    """What the tray shows about following the wallpaper."""

    def setUp(self):
        self.source = MemorySchemeSource(dict(PASTEL))
        self.store = MemorySettingsStore(Settings(Mode.AURORA, solid=(1, 2, 3), cycle=8, brightness=50))
        self.c = Controller(self.store, RecordingView(), scheme_source=self.source)
        self.s = self.c.settings

    def run_line(self, line):
        return commands.execute(line, self.c)

    def test_label_says_wallpaper_only_in_solid_while_following(self):
        self.assertEqual(mode_label(self.s), "Aurora")
        self.run_line("solid wallpaper")
        self.assertEqual(mode_label(self.s), "Solid (wallpaper)")
        for line, label in [("aurora", "Aurora"), ("off", "Off"), ("solid", "Solid (wallpaper)"),
                            ("solid #ff0000", "Solid")]:
            with self.subTest(line=line):
                self.run_line(line)
                self.assertEqual(mode_label(self.s), label)

    def test_the_followed_role_is_checked_until_a_manual_color_or_reset(self):
        self.assertIsNone(followed_role(self.s))
        self.run_line("solid wallpaper tertiary")
        self.assertEqual(followed_role(self.s), "tertiary")
        self.run_line("aurora")  # still following: back in Solid it takes the wallpaper color
        self.assertEqual(followed_role(self.s), "tertiary")
        self.run_line("solid #00ff00")
        self.assertIsNone(followed_role(self.s))

    def test_accepting_the_wheel_or_reset_stops_it_but_cancel_does_not(self):
        self.run_line("solid wallpaper secondary")
        self.c.open_wheel(); self.c.cancel_wheel()
        self.assertEqual(followed_role(self.s), "secondary")
        self.c.open_wheel(); self.c.accept_wheel((0, 0, 255), 50)
        self.assertIsNone(followed_role(self.s))
        self.run_line("solid wallpaper")
        self.c.set_solid((255, 255, 255))  # the tray's reset
        self.assertIsNone(followed_role(self.s))

    def test_the_scheme_is_available_only_while_the_source_has_one(self):
        self.assertTrue(self.c.scheme_available())
        self.source.scheme = None
        self.assertFalse(self.c.scheme_available())
        self.source.scheme = dict(PASTEL)
        self.assertTrue(self.c.scheme_available())
        self.assertFalse(Controller(self.store, RecordingView()).scheme_available())
