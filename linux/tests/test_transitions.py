"""Which keyboard changes from the Controller ask for a transition (see Transition in GLOSSARY.md)."""
import unittest

from legion_kbd_rgb import commands
from legion_kbd_rgb.model import Controller, Mode, Settings
from legion_kbd_rgb.scheme import MemorySchemeSource
from legion_kbd_rgb.store import MemorySettingsStore
from tests.test_commands import PASTEL, RecordingView

RED, BLUE = (255, 0, 0), (0, 0, 255)


class TransitionView(RecordingView):
    def __init__(self):
        super().__init__()
        self.transitions = []

    def render(self, s, *, transition):
        super().render(s, transition=transition)
        self.transitions.append(transition)


class ControllerTransitionTest(unittest.TestCase):
    def setUp(self):
        self.view = TransitionView()
        self.source = MemorySchemeSource(dict(PASTEL))
        self.store = MemorySettingsStore(Settings(Mode.SOLID, solid=RED, brightness=50))
        self.c = Controller(self.store, self.view, scheme_source=self.source)

    def last(self):
        return self.view.rendered[-1], self.view.transitions[-1]

    def test_startup_shows_the_color_at_once(self):
        self.c.start()
        self.assertEqual(self.last(), ((Mode.SOLID, RED, 50), False))

    def test_a_color_by_hand_has_one(self):
        commands.execute("solid #0000FF", self.c)
        self.assertEqual(self.last(), ((Mode.SOLID, BLUE, 50), True))

    def test_reset_from_the_tray_has_one(self):
        self.c.set_solid((1, 2, 3))
        self.assertTrue(self.view.transitions[-1])

    def test_following_the_wallpaper_has_one(self):
        commands.execute("solid wallpaper secondary", self.c)
        self.assertTrue(self.view.transitions[-1])

    def test_a_new_wallpaper_color_while_following_has_one(self):
        commands.execute("solid wallpaper primary", self.c)
        self.source.scheme = dict(PASTEL, primary=(0, 255, 0))
        self.c.scheme_changed()
        self.assertEqual(self.last(), ((Mode.SOLID, (0, 255, 0), 50), True))

    def test_the_wheel_preview_is_instant(self):
        self.c.open_wheel()
        self.c.preview_solid(BLUE)
        self.assertEqual(self.last(), ((Mode.SOLID, BLUE, 50), False))
        self.c.preview_brightness(70)
        self.assertFalse(self.view.transitions[-1])

    def test_accepting_the_wheel_has_one(self):
        self.c.open_wheel()
        self.c.accept_wheel(BLUE, 50)
        self.assertEqual(self.last(), ((Mode.SOLID, BLUE, 50), True))

    def test_cancelling_the_wheel_goes_back_with_one(self):
        self.c.open_wheel()
        self.c.preview_solid(BLUE)
        self.c.cancel_wheel()
        self.assertEqual(self.last(), ((Mode.SOLID, RED, 50), True))

    def test_brightness_is_instant(self):
        self.c.set_brightness(80)
        self.assertEqual(self.last(), ((Mode.SOLID, RED, 80), False))


class OffTransitionTest(unittest.TestCase):
    """Solid <-> Off: the worker fades the brightness when render asks for a transition."""
    def setUp(self):
        self.view = TransitionView()
        self.store = MemorySettingsStore(Settings(Mode.SOLID, solid=RED, brightness=50))
        self.c = Controller(self.store, self.view, scheme_source=MemorySchemeSource(dict(PASTEL)))

    def last(self):
        return self.view.rendered[-1], self.view.transitions[-1]

    def from_off(self):
        self.store = MemorySettingsStore(Settings(Mode.OFF, solid=RED, brightness=50))
        self.c = Controller(self.store, self.view, scheme_source=MemorySchemeSource(dict(PASTEL)))

    def test_off_from_the_cli_has_one(self):
        commands.execute("off", self.c)
        self.assertEqual(self.last(), ((Mode.OFF, RED, 50), True))

    def test_off_from_the_tray_has_one(self):
        self.c.apply(Mode.OFF, transition=True)
        self.assertEqual(self.last(), ((Mode.OFF, RED, 50), True))

    def test_solid_from_the_cli_has_one(self):
        self.from_off()
        commands.execute("solid", self.c)
        self.assertEqual(self.last(), ((Mode.SOLID, RED, 50), True))

    def test_a_tap_in_off_goes_to_solid_with_one(self):
        self.from_off()
        self.c.press()
        self.assertEqual(self.last(), ((Mode.SOLID, RED, 50), True))

    def test_the_osd_shows_the_target_mode_at_once(self):
        commands.execute("off", self.c)
        self.assertEqual(self.view.shown[-1], (Mode.OFF, RED))

    def test_startup_in_off_is_instant(self):
        self.from_off()
        self.c.start()
        self.assertEqual(self.last(), ((Mode.OFF, RED, 50), False))

    def test_cancelling_the_wheel_opened_from_off_fades_back_to_black(self):
        self.from_off()
        commands.execute("pick", self.c)
        self.c.preview_solid(BLUE)
        self.c.cancel_wheel()
        self.assertEqual(self.last(), ((Mode.OFF, RED, 50), True))


class AuroraTransitionTest(unittest.TestCase):
    """Into and out of Aurora: the worker freezes or seeds the hue when render asks for a transition."""
    def controller(self, mode):
        self.store = MemorySettingsStore(Settings(mode, solid=RED, brightness=50, cycle=8))
        self.c = Controller(self.store, self.view, scheme_source=MemorySchemeSource(dict(PASTEL)))

    def setUp(self):
        self.view = TransitionView()

    def last(self):
        return self.view.rendered[-1][0], self.view.transitions[-1]

    def test_a_tap_from_solid_to_aurora_has_one(self):
        self.controller(Mode.SOLID)
        self.c.press()
        self.c.release()
        self.assertEqual(self.last(), (Mode.AURORA, True))

    def test_aurora_from_the_cli_has_one(self):
        for mode in (Mode.SOLID, Mode.OFF):
            self.controller(mode)
            commands.execute("aurora 8", self.c)
            self.assertEqual(self.last(), (Mode.AURORA, True), mode)

    def test_a_tap_from_aurora_to_off_has_one(self):
        self.controller(Mode.AURORA)
        self.c.press()
        self.c.release()
        self.assertEqual(self.last(), (Mode.OFF, True))

    def test_solid_and_off_from_aurora_on_the_cli_have_one(self):
        for line, mode in (("solid", Mode.SOLID), ("off", Mode.OFF)):
            self.controller(Mode.AURORA)
            commands.execute(line, self.c)
            self.assertEqual(self.last(), (mode, True), line)

    def test_cancelling_the_wheel_opened_from_aurora_goes_back_with_one(self):
        self.controller(Mode.AURORA)
        commands.execute("pick", self.c)
        self.assertEqual(self.last(), (Mode.SOLID, False))  # the preview is instant
        self.c.preview_solid(BLUE)
        self.c.cancel_wheel()
        self.assertEqual(self.last(), (Mode.AURORA, True))

    def test_startup_in_aurora_is_instant(self):
        self.controller(Mode.AURORA)
        self.c.start()
        self.assertEqual(self.last(), (Mode.AURORA, False))


if __name__ == "__main__":
    unittest.main()
