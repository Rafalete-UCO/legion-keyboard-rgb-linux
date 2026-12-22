import logging
import os
import tempfile
import time
import unittest

from PySide6.QtWidgets import QApplication

from legion_kbd_rgb.hyprland import ShortcutKeeper
from tests.fake_compositor import FakeCompositor

os.environ["QT_QPA_PLATFORM"] = "offscreen"
app = QApplication.instance() or QApplication([])


def wait_for(condition, timeout=3):
    end = time.monotonic() + timeout
    while not condition() and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.002)
    return condition()


class ShortcutKeeperTest(unittest.TestCase):
    def start(self, timeout=0.2, path=None, **compositor):
        if path is None:
            self.compositor = FakeCompositor(**compositor)
            self.addCleanup(self.compositor.close)
            path = self.compositor.path
        self.events, self.changes = [], []
        self.keeper = ShortcutKeeper(lambda: self.events.append("press"), lambda: self.events.append("release"),
                                     self.changes.append, path=path, timeout=timeout, backoff=(0.01, 0.02))
        self.addCleanup(self.keeper.stop)
        self.keeper.start()

    def test_registers_and_delivers_press_and_release(self):
        self.start()
        self.assertTrue(wait_for(lambda: self.keeper.registered and self.compositor.registrations == 1))
        self.compositor.send_press()
        self.compositor.send_release()
        self.assertTrue(wait_for(lambda: self.events == ["press", "release"]))
        self.assertEqual(self.changes, [True])

    def test_slow_compositor_is_retried_until_registered(self):
        self.start(delays=[1.0, 1.0])
        self.assertFalse(self.keeper.registered)
        self.assertTrue(wait_for(lambda: self.keeper.registered, 5))
        self.assertGreaterEqual(self.compositor.connections, 3)

    def test_lost_connection_registers_again(self):
        self.start(drop_after_register=1)
        self.assertTrue(wait_for(lambda: self.compositor.registrations == 2 and self.keeper.registered))
        self.assertEqual(self.changes, [True, False, True])

    def test_a_lost_connection_that_registers_again_is_not_a_warning(self):
        with self.assertNoLogs("legion_kbd_rgb.hyprland", logging.WARNING):
            self.start(drop_after_register=1)
            self.assertTrue(wait_for(lambda: self.compositor.registrations == 2 and self.keeper.registered))

    def test_a_compositor_that_stays_gone_after_the_loss_warns_once(self):
        with self.assertLogs("legion_kbd_rgb.hyprland", logging.DEBUG) as logs:
            self.start()
            self.assertTrue(wait_for(lambda: self.keeper.registered and self.compositor.registrations == 1))
            self.compositor.close()
            wait_for(lambda: len(logs.records) >= 5)
        self.assertGreaterEqual(len(logs.records), 5)  # it kept retrying
        self.assertEqual([r.levelno for r in logs.records].count(logging.WARNING), 1)
        self.assertFalse(self.keeper.registered)

    def test_missing_protocol_warns_once_and_never_retries(self):
        with self.assertLogs("legion_kbd_rgb.hyprland", logging.WARNING) as logs:
            self.start(interfaces=())
            wait_for(lambda: False, 0.3)
        self.assertEqual(len(logs.records), 1)
        self.assertEqual(self.compositor.connections, 1)
        self.assertFalse(self.keeper.registered)

    def test_a_stalled_compositor_does_not_block_the_gui_thread(self):
        began = time.monotonic()
        self.start(timeout=2, delays=[1.0])
        self.assertLess(time.monotonic() - began, 0.1)
        self.assertTrue(wait_for(lambda: self.keeper.registered, 3))

    def test_an_unreachable_compositor_warns_once_per_outage(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        with self.assertLogs("legion_kbd_rgb.hyprland", logging.DEBUG) as logs:
            self.start(path=os.path.join(directory.name, "wayland-gone"))
            wait_for(lambda: len(logs.records) >= 5)
        self.assertGreaterEqual(len(logs.records), 5)  # it kept retrying
        self.assertEqual([r.levelno for r in logs.records].count(logging.WARNING), 1)
        self.assertFalse(self.keeper.registered)


if __name__ == "__main__":
    unittest.main()
