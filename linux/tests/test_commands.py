import unittest

from legion_kbd_rgb import commands
from legion_kbd_rgb.model import Controller, Mode, Settings
from legion_kbd_rgb.store import MemorySettingsStore


class View:
    def __init__(self):
        self.opened = 0

    def render(self, s): pass
    def show_mode(self, s): pass
    def show_adjust(self, s): pass
    def show_brightness(self, s): pass
    def open_picker(self, s): self.opened += 1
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
                         {"next", "off", "solid", "pick", "aurora", "brightness", "status", "quit"})
        self.assertTrue(commands.is_valid(["aurora", "5"]))
        self.assertFalse(commands.is_valid(["off", "5"]))
        self.assertFalse(commands.is_valid([]))


if __name__ == "__main__":
    unittest.main()
