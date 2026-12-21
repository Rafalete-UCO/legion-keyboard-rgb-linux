import tempfile
import unittest
from pathlib import Path
from unittest import mock

from legion_kbd_rgb import firmware_mode, lamp
from legion_kbd_rgb.model import Controller, Mode, Settings, dim, hsv
from legion_kbd_rgb.store import MemorySettingsStore


class View:
    def __init__(self):
        self.ticking = False
        self.opened = 0

    def render(self, s): pass
    def show_mode(self, s): pass
    def show_adjust(self, s): pass
    def show_brightness(self, s): pass
    def open_picker(self, s): self.opened += 1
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
        c.apply(Mode.OFF)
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


class LampTest(unittest.TestCase):
    def setUp(self):
        self.modes = []
        patcher = mock.patch.object(lamp, "set_firmware_mode", self.modes.append)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_reports(self):
        sent = []
        with mock.patch.object(lamp, "_set_feature", lambda fd, d: sent.append(d)), \
             mock.patch.object(lamp, "_get_feature", lambda *a: bytes([1, 1, 0] + [0] * 20)), \
             mock.patch.object(lamp, "find_lamp_array", lambda: "/dev/null"):
            l = lamp.Lamp()
            l.set_color(hsv(0))
            l.set_color((0, 0, 0))
            l.release_to_firmware()
            l.close()
        self.assertEqual(self.modes, ["app", "firmware"])  # claimed once, not per frame
        self.assertEqual(sent, [b"\6\0", b"\5\1\0\0\0\0\xff\0\0\1", b"\6\0", b"\5\1\0\0\0\0\0\0\0\0", b"\6\1"])

    def test_reopens_stale_device_once(self):
        calls = []

        def flaky(fd, data):
            calls.append(data)
            if len(calls) == 1:
                raise OSError(19, "gone")
        with mock.patch.object(lamp, "_set_feature", flaky), \
             mock.patch.object(lamp, "_get_feature", lambda *a: bytes(23)), \
             mock.patch.object(lamp, "find_lamp_array", lambda: "/dev/null"):
            l = lamp.Lamp()
            l.set_color((1, 2, 3))
            l.close()
        self.assertEqual(len(calls), 3)
        self.assertEqual(self.modes, ["app", "app"])  # a re-enumerated device is claimed again


class WheelTest(unittest.TestCase):
    def test_points_and_colors(self):
        from legion_kbd_rgb.picker import CENTER, WHEEL_R, color_at, point_of
        x, y = CENTER.x(), CENTER.y()
        self.assertEqual(color_at(x, y), (255, 255, 255))
        self.assertEqual(color_at(x + WHEEL_R * 3, y), (255, 0, 0))  # clamped to the edge
        for rgb in ((255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 128, 128)):
            at = point_of(rgb)
            for got, want in zip(color_at(at.x(), at.y()), rgb):
                self.assertAlmostEqual(got, want, delta=2)


class SliderTest(unittest.TestCase):
    def test_steps_and_ends(self):
        from legion_kbd_rgb.picker import SLIDER, brightness_at
        left, right = SLIDER.left(), SLIDER.right()
        self.assertEqual([brightness_at(x) for x in (left - 50, left, right - 1, right + 50)], [10, 10, 100, 100])
        self.assertEqual(brightness_at((left + right) / 2) % 5, 0)


class HexEntryTest(unittest.TestCase):
    def test_typing(self):
        from legion_kbd_rgb.picker import HexEntry
        e = HexEntry()
        for c in "f\x1bz8 80":
            e.type(c)
        self.assertEqual((e.digits, e.color(), e.color(short=True)), ("F880", None, None))
        e.type("0"); e.type("a")
        self.assertEqual(e.color(), (0xF8, 0x80, 0x0A))
        e.type("1")  # starts a new code
        self.assertEqual(e.digits, "1")
        e.type("#"); self.assertEqual(e.digits, "")
        e.type("f80"); self.assertEqual(e.color(short=True), (255, 0x88, 0))
        e.type("  #12ab34\n"); self.assertEqual(e.color(), (0x12, 0xAB, 0x34))

    def test_backspace_edits_current_color(self):
        from legion_kbd_rgb.picker import HexEntry
        e = HexEntry()
        e.backspace((255, 0, 0)); e.type("8")
        self.assertEqual(e.color(), (255, 0, 8))


class FirmwareModeTest(unittest.TestCase):
    def test_reports_are_exact(self):
        for mode, value in (("app", 0), ("firmware", 1)):
            data = firmware_mode.report(mode)
            self.assertEqual(len(data), 960)
            self.assertEqual(data[:5], bytes([7, 0xAA, 0xC0, 3, value]))
            self.assertFalse(any(data[5:]))

    def test_only_matching_device(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, product, desc in (("hidraw0", "89DB", firmware_mode.COLLECTION),
                                        ("hidraw1", "C615", lamp.LAMP_ARRAY_PREFIX),
                                        ("hidraw2", "C615", b"x" + firmware_mode.COLLECTION)):
                d = Path(tmp, name, "device")
                d.mkdir(parents=True)
                (d / "uevent").write_text(f"HID_ID=0003:0000048D:0000{product}\n")
                (d / "report_descriptor").write_bytes(desc)
            self.assertEqual(firmware_mode.find_device(Path(tmp)), "/dev/hidraw2")


class ModeLabelTests(unittest.TestCase):
    def test_every_mode_has_one_label(self):
        from legion_kbd_rgb.model import MODE_LABELS, Mode
        self.assertEqual(MODE_LABELS, {Mode.OFF: "Off", Mode.SOLID: "Solid color", Mode.AURORA: "Aurora"})
