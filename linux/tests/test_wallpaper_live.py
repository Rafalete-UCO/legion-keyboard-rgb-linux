import unittest

from legion_kbd_rgb import commands
from legion_kbd_rgb.model import Controller, Mode, Settings
from legion_kbd_rgb.scheme import MemorySchemeSource
from legion_kbd_rgb.store import MemorySettingsStore
from tests.test_commands import PASTEL, RecordingView


class SchemeChangedTest(unittest.TestCase):
    """The wallpaper scheme changes while the daemon runs."""

    def setUp(self):
        self.view = RecordingView()
        self.source = MemorySchemeSource(dict(PASTEL))
        self.store = MemorySettingsStore(Settings(Mode.AURORA, solid=(1, 2, 3), cycle=8, brightness=50))
        self.c = Controller(self.store, self.view, scheme_source=self.source)
        self.s = self.c.settings

    def run_line(self, line):
        return commands.execute(line, self.c)

    def new_wallpaper(self, primary):
        self.source.scheme = dict(PASTEL, primary=primary)
        self.c.scheme_changed()

    def test_in_solid_following_the_keyboard_takes_the_new_color_without_the_osd(self):
        self.run_line("solid wallpaper primary")
        self.view.shown.clear()
        saves = self.store.saves
        self.new_wallpaper((128, 192, 128))  # hue 120
        self.assertEqual(self.view.rendered[-1], (Mode.SOLID, (0, 255, 0), 50))
        self.assertEqual(self.view.shown, [])
        self.assertEqual(self.store.saves, saves + 1)
        self.assertEqual(self.store.saved, self.s)

    def test_in_aurora_or_off_the_mode_stays_and_solid_shows_the_new_color_later(self):
        for mode in ["aurora", "off"]:
            with self.subTest(mode=mode):
                self.run_line("solid wallpaper primary")
                self.run_line(mode)
                rendered = len(self.view.rendered)
                self.new_wallpaper((128, 192, 128))
                self.assertEqual(self.s.mode, Mode[mode.upper()])
                self.assertEqual(len(self.view.rendered), rendered)
                self.assertEqual(self.store.saved.solid, (0, 255, 0))
                self.c.press(); self.c.release()  # a tap: Off -> Solid, or Aurora -> Off -> Solid
                if mode == "aurora":
                    self.c.press(); self.c.release()
                self.assertEqual(self.view.rendered[-1], (Mode.SOLID, (0, 255, 0), 50))

    def test_without_following_nothing_changes(self):
        self.run_line("solid #ff8000")
        rendered, saves = len(self.view.rendered), self.store.saves
        self.new_wallpaper((128, 192, 128))
        self.assertEqual(self.s.solid, (255, 128, 0))
        self.assertEqual((len(self.view.rendered), self.store.saves), (rendered, saves))

    def test_a_lost_scheme_keeps_the_last_good_color_and_following_with_a_warning(self):
        self.run_line("solid wallpaper secondary")
        rendered, saves = len(self.view.rendered), self.store.saves
        self.source.scheme = None
        with self.assertLogs("legion_kbd_rgb.model", "WARNING"):
            self.c.scheme_changed()
        self.assertEqual((self.s.solid, self.s.following), ((0, 255, 0), True))
        self.assertEqual((len(self.view.rendered), self.store.saves), (rendered, saves))
        self.assertTrue(self.run_line("status").endswith(" wallpaper=secondary"))

        self.source.scheme = dict(PASTEL, secondary=(128, 128, 192))  # the scheme comes back
        self.c.scheme_changed()
        self.assertEqual(self.view.rendered[-1], (Mode.SOLID, (0, 0, 255), 50))

    def test_a_notice_with_the_same_color_renders_and_saves_nothing(self):
        self.run_line("solid wallpaper primary")
        rendered, saves = len(self.view.rendered), self.store.saves
        self.c.scheme_changed()  # another file in the directory changed, or the same scheme was rewritten
        self.assertEqual((len(self.view.rendered), self.store.saves), (rendered, saves))

    def test_while_the_wheel_is_open_the_preview_stays(self):
        self.run_line("solid wallpaper primary")
        self.c.open_wheel()
        self.c.preview_solid((255, 128, 0))
        self.new_wallpaper((128, 192, 128))
        self.assertEqual(self.view.rendered[-1], (Mode.SOLID, (255, 128, 0), 50))

    def test_a_change_while_the_wheel_is_open_shows_and_saves_after_cancelling(self):
        self.run_line("solid wallpaper primary")
        self.c.open_wheel()
        self.c.preview_solid((255, 128, 0))
        self.new_wallpaper((128, 192, 128))
        self.c.cancel_wheel()
        self.assertEqual(self.view.rendered[-1], (Mode.SOLID, (0, 255, 0), 50))
        self.assertEqual(self.view.shown, [(Mode.SOLID, (0x3E, 0x00, 0xFF))])  # only the first follow
        self.assertEqual(self.store.saved, self.s)
        self.assertEqual(self.store.saved.solid, (0, 255, 0))



class StartTest(unittest.TestCase):
    """The daemon starts after the wallpaper changed while it was not running."""

    def start(self, following):
        self.view = RecordingView()
        self.store = MemorySettingsStore(Settings(Mode.SOLID, solid=(0, 0, 255), cycle=8, brightness=50,
                                                  following=following, role="secondary"))
        self.c = Controller(self.store, self.view, scheme_source=MemorySchemeSource(dict(PASTEL)))
        self.c.start()

    def test_while_following_the_current_wallpaper_color_is_shown_and_saved_without_the_osd(self):
        self.start(following=True)
        self.assertEqual(self.view.rendered[-1], (Mode.SOLID, (0, 255, 0), 50))
        self.assertEqual(self.view.shown, [])
        self.assertEqual(self.store.saved.solid, (0, 255, 0))

    def test_without_following_the_saved_color_is_shown_without_the_osd(self):
        self.start(following=False)
        self.assertEqual(self.view.rendered, [(Mode.SOLID, (0, 0, 255), 50)])
        self.assertEqual(self.view.shown, [])


if __name__ == "__main__":
    unittest.main()
