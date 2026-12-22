"""Privileged helper: choose whether the firmware shows LampArray colors or its own profile.

On the Legion 5 15AHP11 the firmware accepts LampArray colors but ignores them until it gets
Lenovo "Spectrum" operation 0xAA with value 0; value 1 restores its own profile. That report goes
to USB interface 00, which is also a keyboard interface, so users get no access to it. Instead
systemd starts this script as root for each connection to legion-kbd-rgb-firmware.socket, and it
can only send these two fixed reports.

At shutdown no new unit may start, so legion-kbd-rgb-firmware-shutdown.service, started at boot,
runs `firmware_mode.py hand-back` as its ExecStop once every user session has stopped.

Standalone on purpose: it runs as root with `python3 -I` and imports nothing from the package.
"""
import fcntl
import os
import sys
from pathlib import Path

# Copy of controllers.SUPPORTED_CONTROLLERS (this script cannot import it), as the HID_ID values
# in uevent; tests/test_firmware_parity.py fails if they differ.
SUPPORTED_HID_IDS = (
    "0003:0000048D:0000C615",  # Legion 5 15AHP11 (83Q7)
)
# The 15AHP11's declaration on interface 00: usage page 0xFF89, usage 0x07, feature report 7 with
# 0x03BF data bytes.
COLLECTION = bytes.fromhex("0689ff0907a10185070901150026ff00750896bf03b100c0")
REPORT_ID = 7
# Including the report ID. An over-long report (to the LampArray interface) has put this
# controller into its firmware upgrade mode, so report 7 is sent only to a node whose descriptor
# declares it as a feature report of exactly this size.
REPORT_LEN = 960
MODES = {"app": 0, "firmware": 1}
# The same controller's LampArray interface (01): Usage Page 0x59, Usage 1, Collection(Application).
LAMP_ARRAY_PREFIX = bytes.fromhex("05590901a101")
AUTONOMOUS_ON = bytes([6, 1])  # LampArrayControl, exactly 2 bytes
SYSFS = Path("/sys/class/hidraw")


class Refused(OSError):
    """A supported controller declares report 7 with another size: it is never sent."""


def feature_report_sizes(descriptor):
    """{report ID: bytes, the ID included} for the feature reports a HID report descriptor
    declares. A truncated item and whatever follows it are ignored, so nothing is counted that the
    descriptor does not fully declare."""
    bits, glob, stack, i = {}, {7: 0, 8: 0, 9: 0}, [], 0  # Report Size, Report ID, Report Count
    while i < len(descriptor):
        prefix = descriptor[i]
        if prefix == 0xFE:  # long item: data length in the next byte, then its tag
            if i + 1 >= len(descriptor):
                break
            i += 3 + descriptor[i + 1]
            continue
        length = (0, 1, 2, 4)[prefix & 3]
        if i + 1 + length > len(descriptor):
            break
        value = int.from_bytes(descriptor[i + 1:i + 1 + length], "little")
        kind, tag = (prefix >> 2) & 3, prefix >> 4
        if kind == 1:  # global item
            if tag in glob:
                glob[tag] = value
            elif tag == 10:  # push
                stack.append(dict(glob))
            elif tag == 11 and stack:  # pop
                glob = stack.pop()
        elif kind == 0 and tag == 11:  # Feature
            bits[glob[8]] = bits.get(glob[8], 0) + glob[7] * glob[9]
        i += 1 + length
    return {report_id: (n + 7) // 8 + (report_id != 0) for report_id, n in bits.items()}


def _nodes(sysfs=None):
    """(path, descriptor) of each hidraw node of a supported controller."""
    hid_ids = {"HID_ID=" + i for i in SUPPORTED_HID_IDS}
    for node in sorted((sysfs or SYSFS).glob("hidraw*")):
        try:
            uevent = (node / "device/uevent").read_text()
            descriptor = (node / "device/report_descriptor").read_bytes()
        except OSError:
            continue
        if hid_ids.intersection(uevent.splitlines()):
            yield f"/dev/{node.name}", descriptor


def find_device(sysfs=None):
    """The node whose descriptor declares feature report 7 of REPORT_LEN bytes. Raises Refused if
    a supported controller declares report 7 with another size."""
    refused = None
    for path, descriptor in _nodes(sysfs):
        length = feature_report_sizes(descriptor).get(REPORT_ID)
        if length == REPORT_LEN:
            return path
        if length is not None:
            refused = refused or Refused(f"{path} declares feature report {REPORT_ID} of {length} bytes, "
                                         f"not {REPORT_LEN}: refusing to send it")
    raise refused or FileNotFoundError("no supported keyboard controller")


def find_lamp_array(sysfs=None):
    for path, descriptor in _nodes(sysfs):
        if descriptor.startswith(LAMP_ARRAY_PREFIX):
            return path
    raise FileNotFoundError("no supported keyboard LampArray interface")


def report(mode):
    return bytes([0x07, 0xAA, 0xC0, 0x03, MODES[mode]]).ljust(REPORT_LEN, b"\0")


def _set_feature(path, data):
    fd = os.open(path, os.O_RDWR | os.O_CLOEXEC)
    try:
        fcntl.ioctl(fd, (3 << 30) | (len(data) << 16) | (ord("H") << 8) | 0x06, data)  # HIDIOCSFEATURE
    finally:
        os.close(fd)


def send(mode):
    _set_feature(find_device(), report(mode))


def hand_back():
    """Give the keyboard to its firmware as the daemon does when it stops: LampArray autonomous
    mode, then the firmware profile. Both are tried; returns the errors."""
    errors = []
    for step in (lambda: _set_feature(find_lamp_array(), AUTONOMOUS_ON), lambda: send("firmware")):
        try:
            step()
        except OSError as e:
            errors.append(e)
    return errors


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["hand-back"]:
        errors = hand_back()
        for e in errors:
            print(f"Could not return the keyboard to the firmware: {e}", file=sys.stderr, flush=True)
        if not errors:
            print("Keyboard handed back to the firmware", flush=True)
        return 1 if errors else 0
    mode = sys.stdin.readline(32).strip()
    if mode not in MODES:
        print("error: expected app or firmware", flush=True)
        return 0
    try:
        send(mode)
        print("ok", flush=True)
    except Refused as e:
        print(e, file=sys.stderr, flush=True)  # the journal: the daemon only says the switch failed
        print(f"error: {e}", flush=True)
    except OSError as e:
        print(f"error: {e}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
