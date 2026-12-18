import tempfile
import unittest
from pathlib import Path
from unittest import mock

from legion_kbd_rgb import lamp
from legion_kbd_rgb.model import Controller, Mode, Settings, hsv


class View:
    def __init__(self):
        self.ticking = False

    def render(self, s): pass
    def show_mode(self, s): pass
    def show_adjust(self, s, hue): pass
    def set_ticking(self, on): self.ticking = on


class ControllerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "sub/state.json"
        self.now = 100.0
        self.view = View()

    def make(self, mode, **kw):
        self.s = Settings(mode, **kw)
        return Controller(self.s, self.view, self.file, lambda: self.now)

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

    def test_hold_sweeps_color_and_keeps_mode(self):
        c = self.make(Mode.SOLID, solid=(255, 0, 0))
        c.press(); self.hold(c, 0.4 + 2); c.release()
        self.assertEqual(self.s.mode, Mode.SOLID)
        r, g, b = self.s.solid
        self.assertGreater(g, 200)  # a third of the wheel: about green
        self.assertFalse(self.view.ticking)
        self.assertEqual(Settings.load(self.file), self.s)

    def test_hold_steps_speed_and_wraps(self):
        c = self.make(Mode.AURORA, cycle=3)
        c.press(); self.hold(c, 0.4 + 0.5); c.release()
        self.assertEqual((self.s.mode, self.s.cycle), (Mode.AURORA, 20))

    def test_lost_release_ends(self):
        c = self.make(Mode.SOLID)
        c.press(); self.hold(c, 31)
        self.assertFalse(self.view.ticking or c.adjusting)

    def test_bad_state_falls_back(self):
        self.file.parent.mkdir()
        for text in ("", "[]", '{"mode": 9, "solid": "#000000", "cycle": 3}', '{"mode":1,"solid":5,"cycle":3}'):
            self.file.write_text(text)
            self.assertEqual(Settings.load(self.file), Settings())


class LampTest(unittest.TestCase):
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
