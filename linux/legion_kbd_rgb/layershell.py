"""Does the compositor offer layer-shell? Without it (GNOME) windows are plain, focus-stealing toplevels."""
import os
import socket
import struct

INTERFACE = "zwlr_layer_shell_v1"
DISPLAY, REGISTRY, SYNC = 1, 2, 3  # object IDs


def _uint(*values):
    return struct.pack(f"={len(values)}I", *values)


def compositor_has_layer_shell(path=None):
    """Ask the compositor for its globals on a throwaway connection; False if it cannot be reached."""
    path = path or os.path.join(os.environ.get("XDG_RUNTIME_DIR", ""), os.environ.get("WAYLAND_DISPLAY", "wayland-0"))
    found, buffer = False, b""
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(2)
            s.connect(path)
            s.sendall(_uint(DISPLAY, 12 << 16 | 1, REGISTRY) + _uint(DISPLAY, 12 << 16 | 0, SYNC))  # get_registry, sync
            while True:
                data = s.recv(65536)
                if not data:
                    return found
                buffer += data
                while len(buffer) >= 8:
                    obj, word = struct.unpack("=II", buffer[:8])
                    size = word >> 16
                    if len(buffer) < size:
                        break
                    body, buffer = buffer[8:size], buffer[size:]
                    if obj == SYNC:
                        return found
                    if obj == REGISTRY and word & 0xFFFF == 0:  # global: name, interface, version
                        length, = struct.unpack("=I", body[4:8])
                        found |= body[8:7 + length].decode(errors="replace") == INTERFACE
    except (OSError, struct.error):
        return False
