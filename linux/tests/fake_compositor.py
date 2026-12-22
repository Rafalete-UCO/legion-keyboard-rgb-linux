"""A minimal fake Wayland compositor on a Unix socket: registry, sync and the Hyprland global shortcut manager."""
import os
import socket
import struct
import tempfile
import threading
import time

from legion_kbd_rgb.hyprland import MANAGER
from legion_kbd_rgb.wire import DISPLAY, Framer, message, read_uint, string, uint


class FakeCompositor:
    """`interfaces`: the globals it advertises (without MANAGER, registering the shortcut is impossible).
    `delays`: seconds to stall each successive connection before answering (missing entries mean 0).
    `drop_after_register`: close each connection once the shortcut is registered, for that many connections."""

    def __init__(self, interfaces=(MANAGER,), delays=(), drop_after_register=0):
        self.interfaces, self.delays, self.drop_after_register = list(interfaces), list(delays), drop_after_register
        self.registrations = 0
        self.connections = 0
        self._dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self._dir.name, "wayland-fake")
        self._server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self._server.bind(self.path)
        self._server.listen()
        self._clients, self._shortcut_obj = [], {}
        self._lock = threading.Lock()
        threading.Thread(target=self._accept, daemon=True).start()

    def close(self):
        self._server.close()
        with self._lock:
            clients = list(self._clients)
        for c in clients:
            try:
                c.shutdown(socket.SHUT_RDWR)  # close() alone sends no EOF while _serve is in recv
            except OSError:
                pass
            c.close()
        self._dir.cleanup()

    def send_press(self):
        self._event(0)

    def send_release(self):
        self._event(1)

    def _event(self, opcode):
        with self._lock:
            client = self._clients[-1]
            client.sendall(message(self._shortcut_obj[client], opcode, struct.pack("=QI", 0, 0)))

    def _accept(self):
        while True:
            try:
                client, _ = self._server.accept()
            except OSError:
                return
            with self._lock:
                self._clients.append(client)
                index = self.connections
                self.connections += 1
            delay = self.delays[index] if index < len(self.delays) else 0
            threading.Thread(target=self._serve, args=(client, delay, index), daemon=True).start()

    def _serve(self, client, delay, index):
        time.sleep(delay)
        framer, registry = Framer(), None
        try:
            while True:
                data = client.recv(65536)
                if not data:
                    return
                for obj, opcode, body in framer.feed(data):
                    if obj == DISPLAY and opcode == 1:  # get_registry(new id)
                        registry = read_uint(body)
                    elif obj == DISPLAY and opcode == 0:  # sync(callback)
                        self._answer_sync(client, registry, read_uint(body))
                    elif obj == registry:  # bind: global, interface, version, new id
                        pass
                    elif opcode == 0 and len(body) > 4 and self._registered(client, read_uint(body), index):
                        client.close()
                        return
        except OSError:
            pass

    def _answer_sync(self, client, registry, callback):
        for name, interface in enumerate(self.interfaces, 1):
            client.sendall(message(registry, 0, uint(name) + string(interface) + uint(1)))  # wl_registry.global
        client.sendall(message(callback, 0, uint(0)))  # wl_callback.done

    def _registered(self, client, shortcut_obj, index):
        """manager.register_shortcut(new id, ...); True if this connection should now be dropped."""
        with self._lock:
            self._shortcut_obj[client] = shortcut_obj
            self.registrations += 1
        return index < self.drop_after_register
