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


if __name__ == "__main__":
    unittest.main()
