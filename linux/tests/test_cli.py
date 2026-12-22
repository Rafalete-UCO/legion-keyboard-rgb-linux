import contextlib
import io
import unittest
from unittest import mock

from legion_kbd_rgb import __main__ as cli


def run_cli(*args):
    err = io.StringIO()
    with mock.patch("sys.argv", ["legion-kbd-rgb", *args]), contextlib.redirect_stderr(err):
        code = cli.main()
    return code, err.getvalue()


class CliErrorTest(unittest.TestCase):
    def test_bad_argument_prints_the_parser_error_and_usage(self):
        code, err = run_cli("solid", "red")
        self.assertEqual(code, 2)
        self.assertIn("error: bad color 'red'", err)
        self.assertIn("usage: legion-kbd-rgb", err)

    def test_unknown_command(self):
        code, err = run_cli("bogus")
        self.assertEqual(code, 2)
        self.assertIn("error: unknown command bogus", err)

    def test_render_osd_from_an_installed_copy_explains_itself(self):
        with mock.patch.dict("sys.modules", {"dev": None, "dev.render_previews": None}):
            code, err = run_cli("render-osd", "x/")
        self.assertEqual(code, 1)
        self.assertIn("source checkout", err)

    def test_daemon_missing_qml_module_logs_one_line_and_exits_78(self):
        from legion_kbd_rgb.qml_load import QmlLoadError
        def boom(path):
            raise QmlLoadError("could not create the OSD window: install qml6-module-org-kde-layershell")
        with mock.patch("legion_kbd_rgb.app.run", boom), mock.patch.object(cli, "send", side_effect=FileNotFoundError), \
             self.assertLogs(level="ERROR") as logs:
            code, _ = run_cli("daemon")
        self.assertEqual(code, cli.EX_CONFIG)
        self.assertEqual(len(logs.output), 1)
        self.assertNotIn("Traceback", logs.output[0])
        self.assertIn("qml6-module-org-kde-layershell", logs.output[0])

    def test_hand_back_passes_systemds_exit_details_to_the_session_end_check(self):
        seen = []
        with mock.patch.dict("os.environ", {"EXIT_STATUS": "255"}), \
             mock.patch("legion_kbd_rgb.session_end.after_stop", lambda env, lamp: seen.append(env["EXIT_STATUS"])):
            code, _ = run_cli("hand-back")
        self.assertEqual((code, seen), (0, ["255"]))


if __name__ == "__main__":
    unittest.main()
