import os
import socket
import struct
import tempfile
import threading
import unittest


def _uint(*values):
    return struct.pack(f"={len(values)}I", *values)


def _global(name, interface):
    data = interface.encode() + b"\0"
    body = _uint(name, len(data)) + data + b"\0" * (-len(data) % 4) + _uint(1)
    return _uint(2, (8 + len(body)) << 16 | 0) + body  # wl_registry.global


def _serve(path, interfaces):
    """A fake compositor: answers get_registry + sync with the given globals."""
    server = socket.socket(socket.AF_UNIX)
    server.bind(path)
    server.listen(1)

    def run():
        conn, _ = server.accept()
        with conn, server:
            seen = b""
            while len(seen) < 24:  # get_registry (12 bytes) + sync (12 bytes)
                chunk = conn.recv(64)
                if not chunk:
                    return
                seen += chunk
            conn.sendall(b"".join(_global(i + 1, n) for i, n in enumerate(interfaces))
                         + _uint(3, 8 << 16 | 0))  # wl_callback.done on the sync object
            conn.recv(64)

    threading.Thread(target=run, daemon=True).start()


class LayerShellAvailableTest(unittest.TestCase):
    def check(self, interfaces):
        from legion_kbd_rgb.layershell import compositor_has_layer_shell
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "wayland-test")
            _serve(path, interfaces)
            return compositor_has_layer_shell(path)

    def test_compositor_with_layer_shell(self):
        self.assertTrue(self.check(["wl_compositor", "zwlr_layer_shell_v1"]))

    def test_compositor_without_layer_shell(self):  # GNOME
        self.assertFalse(self.check(["wl_compositor", "xdg_wm_base"]))

    def test_unreachable_compositor(self):
        from legion_kbd_rgb.layershell import compositor_has_layer_shell
        self.assertFalse(compositor_has_layer_shell("/nonexistent/wayland-0"))


class OsdWithoutLayerShellTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def show(self, layer_shell):
        from legion_kbd_rgb.model import Settings
        from legion_kbd_rgb.osd import Osd
        osd = Osd(layer_shell=layer_shell)
        osd.show_mode(Settings())
        visible = osd._window.isVisible()
        osd.hide()
        return visible

    def test_panel_is_never_shown_without_layer_shell(self):
        self.assertFalse(self.show(False))

    def test_panel_is_shown_with_layer_shell(self):
        self.assertTrue(self.show(True))
