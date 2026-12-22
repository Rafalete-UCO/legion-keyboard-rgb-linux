import unittest

from legion_kbd_rgb import commands
from legion_kbd_rgb.model import Controller, Mode, Role, Settings
from legion_kbd_rgb.scheme import MemorySchemeSource
from legion_kbd_rgb.store import MemorySettingsStore
from tests.test_commands import PASTEL, RecordingView


class SwatchView(RecordingView):
    def __init__(self):
        super().__init__()
        self.swatches, self.hues = [], []

    def open_picker(self, s, swatches=None, hues=None):
        super().open_picker(s)
        self.swatches.append(swatches)
        self.hues.append(hues)


class WheelSwatchesTest(unittest.TestCase):
    """The color wheel offers the wallpaper scheme's colors as swatches."""

    def setUp(self):
        self.view = SwatchView()
        self.source = MemorySchemeSource(dict(PASTEL))
        self.store = MemorySettingsStore(Settings(Mode.SOLID, solid=(1, 2, 3), cycle=8, brightness=50))
        self.c = Controller(self.store, self.view, scheme_source=self.source)
        self.s = self.c.settings

    def test_the_wheel_opens_with_each_role_at_full_saturation(self):
        self.c.open_wheel()
        swatches = self.view.swatches[-1]
        self.assertEqual(list(swatches), list(Role))
        self.assertEqual(swatches[Role.SECONDARY], (0, 255, 0))
        self.assertEqual(swatches[Role.TERTIARY], (255, 0, 0))

    def test_without_a_scheme_the_wheel_opens_without_swatches(self):
        self.source.scheme = None
        self.c.open_wheel()
        self.assertIsNone(self.view.swatches[-1])

    def test_accepting_a_swatch_follows_its_role_and_keeps_the_brightness(self):
        self.c.open_wheel()
        self.c.preview_solid((0, 255, 0))
        self.c.accept_wheel((0, 255, 0), 70, Role.SECONDARY)
        self.assertEqual(commands.execute("status", self.c),
                         "solid color=#00FF00 cycle=8s brightness=70% wallpaper=secondary")
        self.assertEqual(self.store.saved, self.s)

    def test_a_swatch_follows_the_current_scheme_even_if_it_changed_while_open(self):
        self.c.open_wheel()
        self.source.scheme = dict(PASTEL, secondary=(128, 128, 192))  # hue 240
        self.c.accept_wheel((0, 255, 0), 50, Role.SECONDARY)
        self.assertEqual(self.view.rendered[-1], (Mode.SOLID, (0, 0, 255), 50))

    def test_a_swatch_whose_scheme_disappeared_keeps_its_color_by_hand(self):
        self.c.open_wheel()
        self.source.scheme = None
        self.c.accept_wheel((0, 255, 0), 50, Role.SECONDARY)
        self.assertEqual((self.s.solid, self.s.following), ((0, 255, 0), False))

    def test_accepting_a_color_without_a_role_still_stops_following(self):
        commands.execute("solid wallpaper tertiary", self.c)
        self.c.open_wheel()
        self.c.accept_wheel((255, 128, 0), 50)
        self.assertFalse(self.s.following)


class SwatchLayoutTest(unittest.TestCase):
    def test_each_swatch_is_hit_at_its_center_and_nothing_between(self):
        from legion_kbd_rgb.picker import SWATCH_R, swatch_at, swatch_centers
        centers = swatch_centers()
        self.assertEqual([swatch_at(c.x(), c.y()) for c in centers], list(Role))
        first = centers[0]
        self.assertIsNone(swatch_at(first.x(), first.y() + SWATCH_R * 3))
        self.assertIsNone(swatch_at((first.x() + centers[1].x()) / 2, first.y() + SWATCH_R * 1.5))


if __name__ == "__main__":
    unittest.main()
