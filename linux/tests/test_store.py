import tempfile
import unittest
from pathlib import Path

from legion_kbd_rgb.model import Mode, Settings
from legion_kbd_rgb.store import FileSettingsStore, MemorySettingsStore


class FileSettingsStoreTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "sub/state.json"
        self.store = FileSettingsStore(self.file)

    def test_missing_file_gives_defaults(self):
        self.assertEqual(self.store.load(), Settings())

    def test_roundtrip_and_format(self):
        s = Settings(Mode.SOLID, (1, 2, 3), 5, 40)
        self.store.save(s)
        self.assertEqual(self.store.load(), s)
        self.assertEqual(self.file.read_text(),
                         '{"mode": 1, "solid": "#010203", "cycle": 5, "brightness": 40, "following": false, "role": "primary"}\n')
        self.assertFalse(self.file.with_suffix(".tmp").exists())

    def test_state_from_older_version(self):
        self.file.parent.mkdir()
        self.file.write_text('{"mode": 1, "solid": "#010203", "cycle": 3}')
        self.assertEqual(self.store.load(), Settings(Mode.SOLID, (1, 2, 3), 3, 100))

    def test_following_the_wallpaper_and_the_role_survive_a_restart(self):
        s = Settings(Mode.AURORA, (1, 2, 3), 5, 40, following=True, role="tertiary")
        self.store.save(s)
        self.assertEqual(self.store.load(), s)

    def test_state_from_before_following_the_wallpaper(self):
        self.file.parent.mkdir()
        self.file.write_text('{"mode": 1, "solid": "#010203", "cycle": 3, "brightness": 40}')
        loaded = self.store.load()
        self.assertEqual((loaded.following, loaded.role), (False, "primary"))

    def test_an_unknown_role_becomes_primary_and_keeps_the_rest(self):
        self.file.parent.mkdir()
        self.file.write_text('{"mode": 1, "solid": "#010203", "cycle": 5, "brightness": 40, "following": true, "role": "accent"}')
        with self.assertLogs("legion_kbd_rgb.store", "WARNING"):
            loaded = self.store.load()
        self.assertEqual(loaded, Settings(Mode.SOLID, (1, 2, 3), 5, 40, following=True, role="primary"))

    def test_bad_state_falls_back(self):
        self.file.parent.mkdir()
        for text in ("", "[]", '{"mode": 9, "solid": "#000000", "cycle": 3}', '{"mode":1,"solid":5,"cycle":3}'):
            self.file.write_text(text)
            self.assertEqual(self.store.load(), Settings())


class MemorySettingsStoreTest(unittest.TestCase):
    def test_keeps_a_copy(self):
        store, s = MemorySettingsStore(), Settings()
        store.save(s)
        s.brightness = 10
        self.assertEqual(store.saved.brightness, 100)
        self.assertEqual(store.saves, 1)
