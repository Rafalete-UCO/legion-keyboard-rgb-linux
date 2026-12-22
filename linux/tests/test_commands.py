import unittest

from legion_kbd_rgb import commands
from legion_kbd_rgb.model import DEFAULT_SOLID, Controller, Mode, Settings
from legion_kbd_rgb.scheme import MemorySchemeSource
from legion_kbd_rgb.store import MemorySettingsStore


class View:
    def __init__(self):
        self.opened = 0

    def render(self, s, *, transition): pass
    def show_mode(self, s): pass
    def show_adjust(self, s): pass
    def show_brightness(self, s): pass
    def open_picker(self, s, swatches=None, hues=None): self.opened += 1
    def set_ticking(self, on): pass


class CommandsTest(unittest.TestCase):
    def setUp(self):
        self.view = View()
        self.quit = 0
        self.c = Controller(MemorySettingsStore(Settings(Mode.SOLID, solid=(1, 2, 3), cycle=8, brightness=50)), self.view)
        self.s = self.c.settings

    def run_line(self, line):
        return commands.execute(line, self.c, quit=lambda: setattr(self, "quit", self.quit + 1))

    def test_modes(self):
        self.run_line("off"); self.assertEqual(self.s.mode, Mode.OFF)
        self.run_line("next"); self.assertEqual(self.s.mode, Mode.SOLID)
        self.run_line("aurora"); self.assertEqual(self.s.mode, Mode.AURORA)

    def test_solid_with_and_without_color(self):
        self.run_line("off")
        self.run_line("solid")
        self.assertEqual((self.s.mode, self.s.solid), (Mode.SOLID, (1, 2, 3)))
        self.run_line("solid #ff8000")
        self.assertEqual(self.s.solid, (255, 128, 0))

    def test_pick_opens_wheel_in_solid(self):
        self.run_line("aurora"); self.run_line("pick")
        self.assertEqual((self.view.opened, self.s.mode), (1, Mode.SOLID))

    def test_cancelling_a_picked_wheel_restores_the_mode(self):
        self.run_line("aurora"); self.run_line("pick")
        self.c.cancel_wheel()
        self.assertEqual(self.s.mode, Mode.AURORA)

    def test_esc_keeps_the_brightness_the_command_set_while_the_wheel_was_open(self):
        self.run_line("pick")
        self.run_line("brightness 80")
        self.c.cancel_wheel()
        self.assertEqual(self.run_line("brightness"), "80%")
        self.assertEqual(self.c.store.saved.brightness, 80)

    def test_quit_calls_hook(self):
        self.run_line("quit")
        self.assertEqual(self.quit, 1)

    def test_aurora_clamps_cycle(self):
        self.run_line("aurora 12"); self.assertEqual(self.s.cycle, 12)
        self.run_line("aurora 1"); self.assertEqual(self.s.cycle, 2)
        self.run_line("aurora 99"); self.assertEqual(self.s.cycle, 20)

    def test_brightness_absolute_relative_percent_and_clamps(self):
        self.run_line("brightness 60"); self.assertEqual(self.s.brightness, 60)
        self.run_line("brightness +10"); self.assertEqual(self.s.brightness, 70)
        self.run_line("brightness -20"); self.assertEqual(self.s.brightness, 50)
        self.run_line("brightness 80%"); self.assertEqual(self.s.brightness, 80)
        self.run_line("brightness +500"); self.assertEqual(self.s.brightness, 100)
        self.run_line("brightness 1"); self.assertEqual(self.s.brightness, 10)

    def test_queries(self):
        self.assertEqual(self.run_line("brightness"), "50%")
        self.assertEqual(self.run_line("status"), "solid color=#010203 cycle=8s brightness=50%")

    def test_errors(self):
        for line in ["", "bogus", "next now", "off 1", "aurora fast", "brightness x", "brightness +",
                     "solid red", "solid #12 #34", "brightness 1 2"]:
            with self.subTest(line=line), self.assertRaises(commands.CommandError):
                commands.parse(line)
        self.assertEqual(self.s.mode, Mode.SOLID)

    def test_parse_does_not_touch_controller(self):
        commands.parse("off")
        self.assertEqual(self.s.mode, Mode.SOLID)

    def test_names_come_from_table(self):
        self.assertEqual(set(commands.names()),
                         {"next", "off", "solid", "pick", "aurora", "brightness", "wallpaper", "status", "quit"})


class RecordingView(View):
    def __init__(self):
        super().__init__()
        self.rendered, self.shown = [], []

    def render(self, s, *, transition): self.rendered.append((s.mode, s.solid, s.brightness))
    def show_mode(self, s): self.shown.append((s.mode, s.solid))


PASTEL = {"primary": (0xCB, 0xC0, 0xED), "secondary": (128, 192, 128), "tertiary": (192, 128, 128)}


class SolidWallpaperTest(unittest.TestCase):
    def setUp(self):
        self.view = RecordingView()
        self.source = MemorySchemeSource(dict(PASTEL))
        self.store = MemorySettingsStore(Settings(Mode.AURORA, solid=(1, 2, 3), cycle=8, brightness=50))
        self.c = Controller(self.store, self.view, scheme_source=self.source)
        self.s = self.c.settings

    def run_line(self, line):
        return commands.execute(line, self.c)

    def test_role_hue_at_full_saturation_becomes_solid_shown_and_saved(self):
        self.run_line("solid wallpaper secondary")
        self.assertEqual(self.view.rendered[-1], (Mode.SOLID, (0, 255, 0), 50))
        self.assertEqual(self.view.shown, [(Mode.SOLID, (0, 255, 0))])
        self.assertEqual(self.store.saved, self.s)

    def test_without_a_role_uses_primary_the_first_time(self):
        self.run_line("solid wallpaper")
        self.assertEqual(self.view.rendered[-1], (Mode.SOLID, (0x3E, 0x00, 0xFF), 50))  # #CBC0ED: hue 254.7

    def test_without_a_role_uses_the_last_role_chosen(self):
        self.run_line("solid wallpaper tertiary")
        self.run_line("aurora")
        c = Controller(self.store, self.view, scheme_source=self.source)  # also after a restart
        commands.execute("solid wallpaper", c)
        self.assertEqual(self.view.rendered[-1], (Mode.SOLID, (255, 0, 0), 50))

    def test_an_almost_grey_role_gives_white_not_red(self):
        self.source.scheme["primary"] = (128, 130, 128)
        self.run_line("solid wallpaper primary")
        self.assertEqual(self.s.solid, (255, 255, 255))

    def test_unknown_role_is_a_command_error(self):
        with self.assertRaises(commands.CommandError):
            self.run_line("solid wallpaper foo")
        for line in ["solid wallpaper primary extra", "solid #ff8000 primary"]:
            with self.subTest(line=line), self.assertRaises(commands.CommandError):
                commands.parse(line)

    def test_without_a_scheme_nothing_changes(self):
        self.source.scheme = None
        with self.assertRaisesRegex(commands.CommandError, "^no wallpaper scheme found$"):
            self.run_line("solid wallpaper secondary")
        self.assertEqual((self.s.mode, self.s.solid, self.s.following), (Mode.AURORA, (1, 2, 3), False))
        self.assertEqual((self.store.saves, self.view.rendered), (0, []))

    def test_status_names_the_role_only_while_following(self):
        self.assertEqual(self.run_line("status"), "aurora color=#010203 cycle=8s brightness=50%")
        self.run_line("solid wallpaper secondary")
        self.assertEqual(self.run_line("status"), "solid color=#00FF00 cycle=8s brightness=50% wallpaper=secondary")


class ManualColorStopsFollowingTest(unittest.TestCase):
    def setUp(self):
        self.view = RecordingView()
        self.store = MemorySettingsStore(Settings(Mode.AURORA, solid=(1, 2, 3), cycle=8, brightness=50))
        self.c = Controller(self.store, self.view, scheme_source=MemorySchemeSource(dict(PASTEL)))
        self.s = self.c.settings
        self.run_line("solid wallpaper secondary")

    def run_line(self, line):
        return commands.execute(line, self.c)

    def test_solid_hex_stops_following(self):
        self.run_line("solid #ff8000")
        self.assertEqual(self.run_line("status"), "solid color=#FF8000 cycle=8s brightness=50%")
        self.assertFalse(self.store.saved.following)

    def test_solid_without_an_argument_keeps_following(self):
        self.run_line("aurora")
        self.run_line("solid")
        self.assertEqual(self.run_line("status"), "solid color=#00FF00 cycle=8s brightness=50% wallpaper=secondary")
        self.assertTrue(self.store.saved.following)

    def test_cancelling_the_wheel_keeps_following_the_same_role_and_saves_nothing(self):
        saves = self.store.saves
        self.run_line("pick")
        self.c.preview_solid((255, 128, 0))
        self.c.cancel_wheel()
        self.assertEqual(self.run_line("status"), "solid color=#00FF00 cycle=8s brightness=50% wallpaper=secondary")
        self.assertEqual(self.store.saves, saves)

    def test_solid_hex_while_the_wheel_is_open_stops_following_and_a_cancel_keeps_it(self):
        self.run_line("pick")
        self.run_line("solid #ff8000")
        self.c.cancel_wheel()
        self.assertEqual(self.run_line("status"), "solid color=#FF8000 cycle=8s brightness=50%")
        self.assertEqual(self.store.saved, self.s)

    def test_following_another_role_while_the_wheel_is_open_survives_a_cancel(self):
        self.run_line("pick")
        self.run_line("solid wallpaper tertiary")
        self.c.cancel_wheel()
        self.assertEqual(self.run_line("status"), "solid color=#FF0000 cycle=8s brightness=50% wallpaper=tertiary")

    def test_accepting_a_wheel_color_stops_following_and_saves(self):
        self.run_line("pick")
        self.c.accept_wheel((255, 128, 0), 70)
        self.assertEqual(self.run_line("status"), "solid color=#FF8000 cycle=8s brightness=70%")
        self.assertEqual(self.store.saved, self.s)

    def test_the_tray_reset_stops_following(self):
        self.c.set_solid(DEFAULT_SOLID)  # what "Reset solid color to default" runs
        self.assertFalse(self.store.saved.following)
        self.assertEqual(self.s.solid, DEFAULT_SOLID)


if __name__ == "__main__":
    unittest.main()
