import logging
import time
import unittest

from PySide6.QtCore import QCoreApplication

from legion_kbd_rgb.hyprland import ShortcutKeeper
from tests.fake_compositor import FakeCompositor

app = QCoreApplication.instance() or QCoreApplication([])


def wait_for(condition, timeout=3):
    end = time.monotonic() + timeout
    while not condition() and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.002)
    return condition()


class ShortcutKeeperTest(unittest.TestCase):
    def start(self, **compositor):
        self.compositor = FakeCompositor(**compositor)
        self.addCleanup(self.compositor.close)
        self.events, self.changes = [], []
        self.keeper = ShortcutKeeper(lambda: self.events.append("press"), lambda: self.events.append("release"),
                                     self.changes.append, path=self.compositor.path, timeout=0.2,
                                     backoff=(0.01, 0.02))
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

    def test_missing_protocol_warns_once_and_never_retries(self):
        with self.assertLogs("legion_kbd_rgb.hyprland", logging.WARNING) as logs:
            self.start(offer_protocol=False)
            wait_for(lambda: False, 0.3)
        self.assertEqual(len(logs.records), 1)
        self.assertEqual(self.compositor.connections, 1)
        self.assertFalse(self.keeper.registered)


if __name__ == "__main__":
    unittest.main()
