"""A minimal fake Wayland compositor on a Unix socket: registry, sync and the Hyprland global shortcut manager."""
import os
import socket
import struct
import tempfile
import threading
import time

from legion_kbd_rgb.hyprland import MANAGER, _string, _uint


class FakeCompositor:
    """`delays`: seconds to stall each successive connection before answering (missing entries mean 0).
    `drop_after_register`: close each connection once the shortcut is registered, for that many connections."""

    def __init__(self, offer_protocol=True, delays=(), drop_after_register=0):
        self.offer_protocol, self.delays, self.drop_after_register = offer_protocol, list(delays), drop_after_register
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
        for c in self._clients:
            c.close()
        self._dir.cleanup()

    def send_press(self):
        self._event(0)

    def send_release(self):
        self._event(1)

    def _event(self, opcode):
        with self._lock:
            client = self._clients[-1]
            client.sendall(_uint(self._shortcut_obj[client], 20 << 16 | opcode) + struct.pack("=QI", 0, 0))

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
        buffer = b""
        try:
            while True:
                data = client.recv(65536)
                if not data:
                    return
                buffer += data
                while len(buffer) >= 8:
                    obj, word = struct.unpack("=II", buffer[:8])
                    size = word >> 16
                    if len(buffer) < size:
                        break
                    body, buffer = buffer[8:size], buffer[size:]
                    if self._handle(client, obj, word & 0xFFFF, body, index):
                        client.close()
                        return
        except OSError:
            pass

    def _handle(self, client, obj, opcode, body, index):
        if obj == 1 and opcode == 1:  # get_registry
            self._registry = struct.unpack("=I", body)[0]
        elif obj == 1 and opcode == 0:  # sync
            callback, = struct.unpack("=I", body)
            if self.offer_protocol:
                name = _string(MANAGER)
                msg = _uint(1) + name + _uint(1)
                client.sendall(_uint(self._registry, (8 + len(msg)) << 16 | 0) + msg)
            client.sendall(_uint(callback, 12 << 16 | 0) + _uint(0))
        elif obj == self._registry and opcode == 0:  # bind: global, interface, version, new id
            pass
        elif opcode == 0 and len(body) > 4:  # manager.register_shortcut(new id, ...)
            self._shortcut_obj[client] = struct.unpack("=I", body[:4])[0]
            self.registrations += 1
            return index < self.drop_after_register
        return False
