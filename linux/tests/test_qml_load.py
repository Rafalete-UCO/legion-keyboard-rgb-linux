import unittest


class LoadFailureTest(unittest.TestCase):
    def test_missing_layershell_module_names_the_package(self):
        from legion_kbd_rgb.qml_load import failure_message
        msg = failure_message("the OSD window", ['file:///x/osd.qml:2:1: module "org.kde.layershell" is not installed'])
        self.assertIn("qml6-module-org-kde-layershell", msg)
        self.assertIn("the OSD window", msg)

    def test_other_errors_are_passed_through(self):
        from legion_kbd_rgb.qml_load import failure_message
        msg = failure_message("the color wheel window", ["osd.qml:3: syntax error"])
        self.assertIn("syntax error", msg)
        self.assertNotIn("qml6-module", msg)

    def test_qt_is_not_left_to_print_its_own_warnings_to_stderr(self):
        from unittest import mock
        from legion_kbd_rgb.qml_load import QmlLoadError, load_window
        engine = mock.MagicMock()
        engine.rootObjects.return_value = []
        with self.assertRaises(QmlLoadError):
            load_window(engine, "osd.qml", "the OSD window")
        engine.setOutputWarningsToStandardError.assert_called_once_with(False)

    def test_qt_messages_during_a_failed_load_do_not_reach_the_process_handler(self):
        import os, tempfile
        from pathlib import Path
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtCore import qInstallMessageHandler
        from PySide6.QtGui import QGuiApplication
        from PySide6.QtQml import QQmlApplicationEngine
        from legion_kbd_rgb.qml_load import QmlLoadError, load_window
        app = QGuiApplication.instance() or QGuiApplication([])
        seen = []
        previous = qInstallMessageHandler(lambda kind, ctx, msg: seen.append(msg))
        try:
            with tempfile.TemporaryDirectory() as d:
                qml = Path(d) / "bad.qml"
                qml.write_text("import QtQuick\nimport org.nonexistent.mod\nItem {}\n")
                with self.assertRaises(QmlLoadError):
                    load_window(QQmlApplicationEngine(), str(qml), "w")
            self.assertEqual(seen, [])
            QGuiApplication.instance()  # keep app alive
        finally:
            qInstallMessageHandler(previous)

    def test_a_missing_module_leaves_stderr_free_of_qt_messages(self):
        import subprocess, sys, tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            qml = Path(d) / "bad.qml"
            qml.write_text("import QtQuick\nimport org.nonexistent.mod\nItem {}\n")
            code = ("from PySide6.QtGui import QGuiApplication\n"
                    "from PySide6.QtQml import QQmlApplicationEngine\n"
                    "from legion_kbd_rgb.qml_load import QmlLoadError, load_window\n"
                    "app = QGuiApplication([])\n"
                    f"try: load_window(QQmlApplicationEngine(), {str(qml)!r}, 'w')\n"
                    "except QmlLoadError: print('raised')\n")
            r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                               env={**__import__("os").environ, "QT_QPA_PLATFORM": "offscreen"},
                               cwd=Path(__file__).parent.parent)
        self.assertIn("raised", r.stdout)
        self.assertEqual(r.stderr, "")


if __name__ == "__main__":
    unittest.main()
