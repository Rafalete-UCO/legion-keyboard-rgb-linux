"""Just enough of the Wayland wire protocol for the two small clients (hyprland.py, layershell.py).

Messages are a header (object ID, then size << 16 | opcode, native-endian 32-bit words) and a body
of 32-bit words and padded strings. The first three objects are always the display, its registry
and the sync callback that marks the end of the registry's initial list of globals."""
import os
import socket
import struct

DISPLAY, REGISTRY, SYNC = 1, 2, 3  # object IDs


def socket_path():
    return os.path.join(os.environ.get("XDG_RUNTIME_DIR", ""), os.environ.get("WAYLAND_DISPLAY", "wayland-0"))


def uint(*values):
    return struct.pack(f"={len(values)}I", *values)


def string(text):
    data = text.encode() + b"\0"
    return uint(len(data)) + data + b"\0" * (-len(data) % 4)


def read_uint(body, offset=0):
    try:
        return struct.unpack_from("=I", body, offset)[0]
    except struct.error:
        raise ConnectionError("truncated Wayland message") from None


def read_string(body, offset=0):
    length = read_uint(body, offset)
    return body[offset + 4:offset + 3 + length].decode(errors="replace")


def message(obj, opcode, body=b""):
    return uint(obj, (8 + len(body)) << 16 | opcode) + body


class Framer:
    """Splits a byte stream into (object, opcode, body) messages, keeping any incomplete tail."""

    def __init__(self):
        self._buffer = b""

    def feed(self, data):
        self._buffer += data
        while len(self._buffer) >= 8:
            obj, word = struct.unpack_from("=II", self._buffer)
            size = word >> 16
            if size < 8:
                raise ConnectionError(f"malformed Wayland message of {size} bytes")
            if len(self._buffer) < size:
                break
            body, self._buffer = self._buffer[8:size], self._buffer[size:]
            yield obj, word & 0xFFFF, body


class Connection:
    """A client connection. Raises OSError (ConnectionError for protocol errors) on failure."""

    def __init__(self, path=None, timeout=2):
        self._socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self._framer = Framer()
        try:
            self._socket.settimeout(timeout)
            self._socket.connect(path or socket_path())
        except BaseException:
            self._socket.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def fileno(self):
        return self._socket.fileno()

    def close(self):
        self._socket.close()

    def setblocking(self, flag):
        self._socket.setblocking(flag)

    def send(self, obj, opcode, body=b""):
        self._socket.sendall(message(obj, opcode, body))

    def receive(self):
        """Messages from one read (raises BlockingIOError when non-blocking and nothing is there)."""
        data = self._socket.recv(65536)
        if not data:
            raise ConnectionError("compositor closed the connection")
        for obj, opcode, body in self._framer.feed(data):
            if obj == DISPLAY and opcode == 0:  # wl_display.error: object, code, message
                raise ConnectionError(read_string(body, 8))
            yield obj, opcode, body

    def globals(self):
        """{interface: name} of the compositor's globals (wl_display.get_registry, then sync)."""
        self.send(DISPLAY, 1, uint(REGISTRY))
        self.send(DISPLAY, 0, uint(SYNC))
        found = {}
        while True:
            for obj, opcode, body in self.receive():
                if obj == SYNC:
                    return found
                if obj == REGISTRY and opcode == 0:  # global: name, interface, version
                    found[read_string(body, 4)] = read_uint(body)
