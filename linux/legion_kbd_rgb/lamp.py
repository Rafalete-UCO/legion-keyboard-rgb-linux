"""HID LampArray output through hidraw (usage page 0x59, see "How it works" in README.md)."""
import fcntl
import logging
import os
import socket
from pathlib import Path

from . import controllers
from .firmware_mode import feature_report_sizes

log = logging.getLogger(__name__)

VENDOR = 0x048D  # ITE: any of its LampArray keyboards is tried if no verified one is present
LAMP_ARRAY_PREFIX = bytes.fromhex("05590901a101")  # Usage Page 0x59, Usage 1, Collection(Application)

FIRMWARE_SOCKET = "/run/legion-kbd-rgb-firmware.sock"

# Feature report sizes including the report ID. Never pad them: an over-long report has put the
# controller into its firmware upgrade mode.
ATTRIBUTES_LEN, RANGE_UPDATE_LEN, CONTROL_LEN = 23, 10, 2
# {report ID: size} of every feature report this module reads or writes: LampArrayAttributes,
# LampRangeUpdate, LampArrayControl. A node must declare each of them at exactly this size.
SENT_REPORTS = {1: ATTRIBUTES_LEN, 5: RANGE_UPDATE_LEN, 6: CONTROL_LEN}

_skipped = set()  # nodes already logged as skipped, so the journal says why once


def _ioc(nr, size):
    return (3 << 30) | (size << 16) | (ord("H") << 8) | nr  # _IOC(READ|WRITE, 'H', nr, size)


def _set_feature(fd, data):
    fcntl.ioctl(fd, _ioc(0x06, len(data)), bytes(data))


def _get_feature(fd, report_id, size):
    buf = bytearray(size)
    buf[0] = report_id
    fcntl.ioctl(fd, _ioc(0x07, size), buf)
    return bytes(buf)


def set_firmware_mode(mode, path=FIRMWARE_SOCKET):
    """Ask the privileged helper for "app" or "firmware" mode (see firmware_mode.py)."""
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.settimeout(3)
        s.connect(path)
        s.sendall(mode.encode() + b"\n")
        with s.makefile() as f:
            reply = f.readline().strip()
    if reply != "ok":
        raise OSError(reply or "no reply from the firmware mode helper")


SYSFS = Path("/sys/class/hidraw")


def hid_nodes(sysfs=SYSFS):
    """(node, uevent fields, vendor, product, descriptor) of each hidraw node, in name order,
    skipping one that is unplugged while scanning or has no USB IDs."""
    for node in sorted(sysfs.glob("hidraw*")):
        try:
            uevent = (node / "device/uevent").read_text()
            descriptor = (node / "device/report_descriptor").read_bytes()
        except OSError:
            continue
        fields = dict(line.split("=", 1) for line in uevent.splitlines() if "=" in line)
        try:
            _, vendor, product = (int(x, 16) for x in fields.get("HID_ID", "").split(":"))
        except ValueError:
            continue
        yield node, fields, vendor, product, descriptor


def find_lamp_array(sysfs=SYSFS):
    """Path of the keyboard's LampArray hidraw node, preferring a verified controller from
    controllers.SUPPORTED_CONTROLLERS. A node that does not declare SENT_REPORTS at exactly those
    sizes is skipped."""
    best = None
    for node, _, vendor, product, descriptor in hid_nodes(sysfs):
        if vendor != VENDOR or not descriptor.startswith(LAMP_ARRAY_PREFIX):
            continue
        if not _declares_sent_reports(f"/dev/{node.name}", descriptor):
            continue
        known = controllers.lookup(vendor, product)
        if known is not None and known.verified:
            return f"/dev/{node.name}"
        best = best or f"/dev/{node.name}"
    return best


def _declares_sent_reports(path, descriptor):
    sizes = feature_report_sizes(descriptor)
    wrong = [f"report {report_id} of {sizes.get(report_id, 'no')} bytes, not {size}"
             for report_id, size in SENT_REPORTS.items() if sizes.get(report_id) != size]
    if wrong and path not in _skipped:
        _skipped.add(path)
        log.warning("Skipping %s: its LampArray declares %s", path, ", ".join(wrong))
    return not wrong


class Lamp:
    def __init__(self):
        self._fd = None
        self._last_lamp = 0
        self._claimed = False
        self._claim_failed = False

    def _open(self):
        if self._fd is not None:
            return
        path = find_lamp_array()
        if path is None:
            raise FileNotFoundError("no ITE LampArray keyboard found")
        self._fd = os.open(path, os.O_RDWR | os.O_CLOEXEC)
        attributes = _get_feature(self._fd, 1, ATTRIBUTES_LEN)
        count = max(1, int.from_bytes(attributes[1:3], "little"))
        self._last_lamp = count - 1
        log.info("Opened %s (%d lamp(s))", path, count)

    def claim(self):
        """Make the next write ask the firmware again to show our colors."""
        self._claimed = False

    def _claim(self):
        if self._claimed:
            return
        self._claimed = True  # on failure, wait for the next claim() instead of retrying every frame
        try:
            set_firmware_mode("app")
            self._claim_failed = False
        except OSError as e:
            if not self._claim_failed:
                log.warning("Could not switch the firmware to app colors (%s); if the keyboard ignores "
                            "them, enable legion-kbd-rgb-firmware.socket", e)
            self._claim_failed = True

    def _write(self, reports):
        for attempt in range(2):
            try:
                self._open()
                self._claim()
                for report in reports():
                    _set_feature(self._fd, report)
                return
            except OSError:
                # The device may have been re-enumerated (resume): reopen once.
                stale = self._fd is not None
                self.close()
                if attempt or not stale:
                    raise

    def set_color(self, rgb):
        def reports():
            yield bytes([6, 0])  # LampArrayControl: autonomous mode off
            # LampRangeUpdate: complete flag, first and last lamp, RGB + intensity
            yield (bytes([5, 1, 0, 0]) + self._last_lamp.to_bytes(2, "little")
                   + bytes(rgb) + bytes([1 if any(rgb) else 0]))
        self._write(reports)

    def release_to_firmware(self):
        if self._fd is not None:
            _set_feature(self._fd, bytes([6, 1]))
            if not self._claim_failed:
                set_firmware_mode("firmware")

    def hand_back(self):
        """Give the keyboard to the firmware from a process that never drew on it. Both steps are
        tried, so the firmware profile comes back even if the LampArray node is out of reach."""
        errors = []
        try:
            self._open()
            _set_feature(self._fd, bytes([6, 1]))
        except OSError as e:
            errors.append(e)
        finally:
            self.close()
        try:
            set_firmware_mode("firmware")
        except OSError as e:
            errors.append(e)
        if errors:
            raise OSError("; ".join(map(str, errors)))

    def close(self):
        if self._fd is not None:
            os.close(self._fd)
            self._fd = None
            self._claimed = False
