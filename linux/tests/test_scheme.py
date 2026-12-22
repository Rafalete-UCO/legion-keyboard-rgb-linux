import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from legion_kbd_rgb.scheme import CaelestiaSchemeSource, default_caelestia_file

# The parts of a real Caelestia scheme.json the keyboard reads, plus a few it ignores.
SCHEME = {"name": "dynamic", "flavour": "default", "mode": "dark", "variant": "tonalspot",
          "colours": {"primary": "cbc0ed", "secondary": "c9c3dc", "tertiary": "eeb8ca", "surface": "141318"}}


class CaelestiaSchemeSourceTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "scheme.json"
        self.source = CaelestiaSchemeSource(self.file)

    def write(self, text):
        self.file.write_text(text)

    def test_reads_the_three_roles(self):
        self.write(json.dumps(SCHEME))
        self.assertEqual(self.source.colors(), {"primary": (0xCB, 0xC0, 0xED), "secondary": (0xC9, 0xC3, 0xDC),
                                                "tertiary": (0xEE, 0xB8, 0xCA)})

    def test_rereads_the_file_each_time(self):
        self.write(json.dumps(SCHEME))
        self.source.colors()
        self.write(json.dumps({"colours": {**SCHEME["colours"], "primary": "ff0000"}}))
        self.assertEqual(self.source.colors()["primary"], (255, 0, 0))

    def test_missing_file_is_no_scheme(self):
        self.assertIsNone(self.source.colors())

    def test_corrupt_file_or_missing_role_is_no_scheme(self):
        colours = SCHEME["colours"]
        for text in ("", "{", "[]", '{"colours": []}', json.dumps({"name": "dynamic"}),
                     json.dumps({"colours": {"primary": "cbc0ed", "secondary": "c9c3dc"}}),
                     json.dumps({"colours": {**colours, "tertiary": "zzzzzz"}}),
                     json.dumps({"colours": {**colours, "tertiary": 5}})):
            with self.subTest(text=text):
                self.write(text)
                self.assertIsNone(self.source.colors())

    def test_default_file_is_under_xdg_state_home(self):
        with mock.patch.dict(os.environ, {"XDG_STATE_HOME": "/state"}):
            self.assertEqual(default_caelestia_file(), Path("/state/caelestia/scheme.json"))
        with mock.patch.dict(os.environ, {"XDG_STATE_HOME": ""}):
            self.assertEqual(default_caelestia_file(), Path.home() / ".local/state/caelestia/scheme.json")


if __name__ == "__main__":
    unittest.main()
