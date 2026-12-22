import unittest

from legion_kbd_rgb import commands
from legion_kbd_rgb.model import Controller, Mode, Role, Settings
from legion_kbd_rgb.scheme import MemorySchemeSource
from legion_kbd_rgb.store import MemorySettingsStore
from tests.test_commands import PASTEL
from tests.test_transitions import TransitionView
from tests.test_wallpaper_wheel import SwatchView

PALE_GREEN = (127, 255, 127)  # secondary, hue 120, at 50 %


class WallpaperSaturationCommandTest(unittest.TestCase):
    """`wallpaper saturation [N]`: how close to white the wallpaper scheme's roles are on the keyboard."""

    def setUp(self):
        self.view = TransitionView()
        self.source = MemorySchemeSource(dict(PASTEL))
        self.store = MemorySettingsStore(Settings(Mode.AURORA, solid=(1, 2, 3), cycle=8, brightness=50))
        self.c = Controller(self.store, self.view, scheme_source=self.source)
        self.s = self.c.settings

    def run_line(self, line):
        return commands.execute(line, self.c)

    def test_at_first_it_answers_100_percent(self):
        self.assertEqual(self.run_line("wallpaper saturation"), "100%")

    def test_absolute_relative_and_clamped(self):
        for line, answer in [("60", "60%"), ("+10", "70%"), ("-20", "50%"), ("80%", "80%"),
                             ("+500", "100%"), ("-500", "0%"), ("0", "0%"), ("101", "100%")]:
            with self.subTest(line=line):
                self.run_line(f"wallpaper saturation {line}")
                self.assertEqual(self.run_line("wallpaper saturation"), answer)

    def test_a_bad_value_is_a_command_error_and_changes_nothing(self):
        for line in ["wallpaper", "wallpaper foo", "wallpaper saturation x", "wallpaper saturation +",
                     "wallpaper saturation 1 2", "wallpaper brightness 50"]:
            with self.subTest(line=line), self.assertRaises(commands.CommandError):
                self.run_line(line)
        self.assertEqual(self.run_line("wallpaper saturation"), "100%")
        self.assertEqual(self.store.saves, 0)

    def test_while_following_the_keyboard_moves_to_the_new_color_saves_it_and_shows_no_osd(self):
        self.run_line("solid wallpaper secondary")
        self.view.shown.clear()
        self.run_line("wallpaper saturation 50")
        self.assertEqual(self.view.rendered[-1], (Mode.SOLID, PALE_GREEN, 50))
        self.assertTrue(self.view.transitions[-1])
        self.assertEqual(self.view.shown, [])
        self.assertEqual(self.store.saved, self.s)
        self.assertEqual(self.run_line("status"), "solid color=#7FFF7F cycle=8s brightness=50% wallpaper=secondary")

    def test_in_aurora_off_or_with_a_color_by_hand_it_is_only_saved(self):
        for setup in [["solid wallpaper secondary", "aurora"], ["solid wallpaper secondary", "off"], ["solid #ff8000"]]:
            with self.subTest(setup=setup):
                for line in setup:
                    self.run_line(line)
                rendered, shown = len(self.view.rendered), len(self.view.shown)
                self.run_line("wallpaper saturation 50")
                self.assertEqual((len(self.view.rendered), len(self.view.shown)), (rendered, shown))
                self.assertEqual(self.store.saved.wallpaper_saturation, 50)
                self.run_line("wallpaper saturation 100")

    def test_the_saved_value_is_used_the_next_time_solid_follows_the_wallpaper(self):
        self.run_line("wallpaper saturation 50")
        self.run_line("solid wallpaper secondary")
        self.assertEqual(self.view.rendered[-1], (Mode.SOLID, PALE_GREEN, 50))

    def test_an_almost_grey_role_still_shows_white(self):
        self.source.scheme["secondary"] = (128, 130, 128)
        self.run_line("wallpaper saturation 50")
        self.run_line("solid wallpaper secondary")
        self.assertEqual(self.s.solid, (255, 255, 255))

    def test_0_percent_shows_white(self):
        self.run_line("solid wallpaper secondary")
        self.run_line("wallpaper saturation 0")
        self.assertEqual(self.view.rendered[-1], (Mode.SOLID, (255, 255, 255), 50))

    def test_a_new_wallpaper_uses_it(self):
        self.run_line("solid wallpaper primary")
        self.run_line("wallpaper saturation 50")
        self.source.scheme = dict(PASTEL, primary=(128, 192, 128))  # hue 120
        self.c.scheme_changed()
        self.assertEqual(self.view.rendered[-1], (Mode.SOLID, PALE_GREEN, 50))

    def test_status_is_unchanged(self):
        self.run_line("wallpaper saturation 50")
        self.assertEqual(self.run_line("status"), "aurora color=#010203 cycle=8s brightness=50%")


class WallpaperSaturationRestoreTest(unittest.TestCase):
    def test_startup_and_resume_use_the_saved_value(self):
        view = TransitionView()
        store = MemorySettingsStore(Settings(Mode.SOLID, solid=(0, 0, 255), brightness=50, following=True,
                                             role="secondary", wallpaper_saturation=50))
        Controller(store, view, scheme_source=MemorySchemeSource(dict(PASTEL))).start()
        self.assertEqual(view.rendered[-1], (Mode.SOLID, PALE_GREEN, 50))
        self.assertEqual(store.saved.solid, PALE_GREEN)


class WallpaperSaturationSwatchesTest(unittest.TestCase):
    def test_the_wheel_offers_each_role_at_the_wallpaper_saturation(self):
        view = SwatchView()
        c = Controller(MemorySettingsStore(Settings(Mode.SOLID, wallpaper_saturation=50)), view,
                       scheme_source=MemorySchemeSource(dict(PASTEL)))
        c.open_wheel()
        self.assertEqual(view.swatches[-1][Role.SECONDARY], PALE_GREEN)
        self.assertEqual(view.swatches[-1][Role.TERTIARY], (255, 127, 127))


if __name__ == "__main__":
    unittest.main()
