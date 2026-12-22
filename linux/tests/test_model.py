import unittest

from legion_kbd_rgb.model import Controller, Mode, Settings, dim
from legion_kbd_rgb.store import MemorySettingsStore


class View:
    def __init__(self):
        self.ticking = False
        self.opened = 0

    def render(self, s, *, transition): pass
    def show_mode(self, s): pass
    def show_adjust(self, s): pass
    def show_brightness(self, s): pass
    def open_picker(self, s, swatches=None, hues=None): self.opened += 1
    def set_ticking(self, on): self.ticking = on


class ControllerTest(unittest.TestCase):
    def setUp(self):
        self.store = MemorySettingsStore()
        self.now = 100.0
        self.view = View()

    def make(self, mode, **kw):
        self.store.saved = Settings(mode, **kw)
        self.store.saves = 0
        c = Controller(self.store, self.view, lambda: self.now)
        self.s = c.settings
        return c

    def hold(self, c, seconds):
        for _ in range(round(seconds / 0.03)):
            self.now += 0.03
            c.tick()

    def test_taps_cycle_modes(self):
        c = self.make(Mode.OFF)
        seen = []
        for _ in range(3):
            c.press(); self.now += 0.08; c.release(); self.now += 0.08
            seen.append(self.s.mode)
        self.assertEqual(seen, [Mode.SOLID, Mode.AURORA, Mode.OFF])

    def test_a_burst_of_next_commands_changes_the_mode_once(self):
        c = self.make(Mode.OFF)
        for _ in range(45):  # a held desktop shortcut auto-repeating at 30 Hz for 1.5 s
            c.next(); self.now += 1 / 30
        self.assertEqual(self.s.mode, Mode.SOLID)

    def test_a_held_shortcut_with_a_slow_first_repeat_changes_the_mode_once(self):
        c = self.make(Mode.OFF)
        c.next(); self.now += 0.6  # VM finding: first auto-repeat arrives 0.5-0.6 s after the press
        for _ in range(45):  # then 30 Hz
            c.next(); self.now += 1 / 30
        self.assertEqual(self.s.mode, Mode.SOLID)

    def test_next_commands_apart_change_the_mode_each_time(self):
        c = self.make(Mode.OFF)
        c.next(); self.now += 1.0; c.next()
        self.assertEqual(self.s.mode, Mode.AURORA)

    def test_hold_in_solid_opens_wheel(self):
        c = self.make(Mode.SOLID, solid=(255, 0, 0))
        c.press(); self.hold(c, 0.5)
        self.assertEqual(self.view.opened, 1)
        self.hold(c, 1); c.release()
        self.assertEqual((self.view.opened, self.view.ticking), (1, False))
        self.assertEqual((self.s.mode, self.s.solid), (Mode.SOLID, (255, 0, 0)))
        c.preview_solid((1, 2, 3))
        self.assertEqual(self.store.saves, 0)
        c.set_solid((1, 2, 3))
        self.assertEqual(self.store.saved, self.s)

    def test_cancel_wheel_from_aurora_restores_mode(self):
        c = self.make(Mode.AURORA, solid=(9, 9, 9), cycle=20, brightness=40)
        c.open_wheel()
        self.assertEqual(self.view.opened, 1)
        c.preview_solid((1, 2, 3)); c.preview_brightness(80)
        c.cancel_wheel()
        self.assertEqual((self.s.mode, self.s.solid, self.s.cycle, self.s.brightness),
                         (Mode.AURORA, (9, 9, 9), 20, 40))
        self.assertEqual(self.store.saves, 0)

    def test_cancel_wheel_from_off_restores_off(self):
        c = self.make(Mode.OFF, brightness=70)
        c.open_wheel()
        c.preview_brightness(10)
        c.cancel_wheel()
        self.assertEqual((self.s.mode, self.s.brightness), (Mode.OFF, 70))
        self.assertEqual(self.store.saves, 0)

    def test_cancel_wheel_from_held_solid_restores_color_and_brightness(self):
        c = self.make(Mode.SOLID, solid=(255, 0, 0), brightness=50)
        c.press(); self.hold(c, 0.5)
        self.assertEqual(self.view.opened, 1)
        c.preview_solid((1, 2, 3)); c.preview_brightness(90)
        c.cancel_wheel()
        self.assertEqual((self.s.mode, self.s.solid, self.s.brightness), (Mode.SOLID, (255, 0, 0), 50))
        self.assertEqual(self.store.saves, 0)

    def test_reopening_the_wheel_keeps_the_original_look(self):
        c = self.make(Mode.AURORA, solid=(9, 9, 9), brightness=40)
        c.open_wheel()
        c.preview_solid((1, 2, 3))
        c.open_wheel()  # second pick / tray "Choose color..." while open
        c.cancel_wheel()
        self.assertEqual((self.s.mode, self.s.solid, self.s.brightness), (Mode.AURORA, (9, 9, 9), 40))

    def test_changing_mode_while_the_wheel_is_open_drops_the_snapshot(self):
        c = self.make(Mode.AURORA, solid=(9, 9, 9))
        c.open_wheel()
        c.next()
        self.assertEqual(self.s.mode, Mode.AURORA)  # SOLID -> AURORA
        c.apply(Mode.OFF, transition=True)
        c.cancel_wheel()  # a stale cancel must not bring the old look back
        self.assertEqual(self.s.mode, Mode.OFF)

    def test_set_cycle_clamps_saves_and_renders(self):
        c = self.make(Mode.SOLID)
        c.set_cycle(99)
        self.assertEqual((self.s.mode, self.s.cycle, self.store.saved.cycle), (Mode.AURORA, 20, 20))
        c.set_cycle(1)
        self.assertEqual(self.s.cycle, 2)

    def test_accept_wheel_sets_color_brightness_solid_and_saves(self):
        c = self.make(Mode.AURORA, brightness=40)
        c.open_wheel()
        c.accept_wheel((1, 2, 3), 80)
        self.assertEqual((self.s.mode, self.s.solid, self.s.brightness), (Mode.SOLID, (1, 2, 3), 80))
        self.assertEqual(self.store.saved, self.s)

    def test_hold_steps_speed_and_wraps(self):
        c = self.make(Mode.AURORA, cycle=3)
        c.press(); self.hold(c, 0.4 + 0.5); c.release()
        self.assertEqual((self.s.mode, self.s.cycle), (Mode.AURORA, 20))

    def test_lost_release_ends(self):
        c = self.make(Mode.AURORA)
        c.press(); self.hold(c, 31)
        self.assertFalse(self.view.ticking or c.adjusting)

    def test_brightness(self):
        c = self.make(Mode.AURORA, brightness=90)
        for _ in range(3):
            c.step_brightness(1)
        self.assertEqual(self.s.brightness, 100)
        c.set_brightness(3)
        self.assertEqual(self.store.saved, self.s)
        self.assertEqual(self.s.brightness, 10)
        self.assertEqual(dim((255, 4, 0), 10), (26, 1, 0))
        self.assertEqual(dim((1, 2, 255), 100), (1, 2, 255))

    def test_loads_what_the_store_holds(self):
        self.store.saved = Settings(Mode.SOLID, (1, 2, 3), 3, 50)
        c = Controller(self.store, self.view)
        self.assertEqual(c.settings, Settings(Mode.SOLID, (1, 2, 3), 3, 50))

    def test_changes_are_saved_in_the_store(self):
        c = self.make(Mode.OFF)
        c.next()
        self.assertEqual((self.store.saved.mode, self.store.saves), (Mode.SOLID, 1))


class ModeLabelTests(unittest.TestCase):
    def test_every_mode_has_one_label(self):
        from legion_kbd_rgb.model import MODE_LABELS, Mode
        self.assertEqual(MODE_LABELS, {Mode.OFF: "Off", Mode.SOLID: "Solid", Mode.AURORA: "Aurora"})


if __name__ == "__main__":
    unittest.main()
