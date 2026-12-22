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
# 0x03BF data bytes. Report 7 is sent only to a node declaring it in this collection.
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
    """A supported controller declares a report otherwise than the helper sends it: it is never
    sent."""


# HID 1.11 section 6.2.2: an item's type is bits 2-3 of its prefix, its tag bits 4-7.
_MAIN, _GLOBAL, _LOCAL = 0, 1, 2
_COLLECTION, _FEATURE, _END_COLLECTION = 10, 11, 12  # main items
_USAGE_PAGE, _REPORT_SIZE, _REPORT_ID, _REPORT_COUNT, _PUSH, _POP = 0, 7, 8, 9, 10, 11  # global items
_USAGE = 0  # local item
_LONG_ITEM = 0xFE


def _feature_reports(descriptor):
    """{report ID: (bits, {(usage page, usage) of each top-level collection declaring it})}. A
    truncated item and whatever follows it are ignored, so nothing is counted that the descriptor
    does not fully declare."""
    reports, stack, usages, depth, top, i = {}, [], [], 0, None, 0
    glob = {_USAGE_PAGE: 0, _REPORT_SIZE: 0, _REPORT_ID: 0, _REPORT_COUNT: 0}
    while i < len(descriptor):
        prefix = descriptor[i]
        if prefix == _LONG_ITEM:  # data length in the next byte, then its tag
            if i + 1 >= len(descriptor):
                break
            i += 3 + descriptor[i + 1]
            continue
        length = (0, 1, 2, 4)[prefix & 3]
        if i + 1 + length > len(descriptor):
            break
        value = int.from_bytes(descriptor[i + 1:i + 1 + length], "little")
        kind, tag = (prefix >> 2) & 3, prefix >> 4
        if kind == _GLOBAL:
            if tag in glob:
                glob[tag] = value
            elif tag == _PUSH:
                stack.append(dict(glob))
            elif tag == _POP and stack:
                glob = stack.pop()
        elif kind == _LOCAL and tag == _USAGE:  # a 4-byte usage carries its own page
            usages.append((value >> 16, value & 0xFFFF) if length == 4 else (glob[_USAGE_PAGE], value))
        elif kind == _MAIN:
            if tag == _COLLECTION:
                if depth == 0:
                    top = usages[0] if usages else None
                depth += 1
            elif tag == _END_COLLECTION and depth:
                depth -= 1
                top = top if depth else None
            elif tag == _FEATURE:
                bits, collections = reports.get(glob[_REPORT_ID], (0, frozenset()))
                reports[glob[_REPORT_ID]] = (bits + glob[_REPORT_SIZE] * glob[_REPORT_COUNT],
                                             collections | {top})
            usages = []  # local items apply to the next main item only
        i += 1 + length
    return reports


def feature_report_sizes(descriptor):
    """{report ID: bytes, the ID included} for the feature reports a HID report descriptor
    declares."""
    return {report_id: (bits + 7) // 8 + (report_id != 0)
            for report_id, (bits, _) in _feature_reports(descriptor).items()}


def feature_report_collections(descriptor):
    """{report ID: {(usage page, usage) of each top-level collection declaring it as a feature}}."""
    return {report_id: collections for report_id, (_, collections) in _feature_reports(descriptor).items()}


# Where report 7 must be declared: the collection in COLLECTION, {(0xFF89, 0x07)}.
LENOVO_COLLECTION = feature_report_collections(COLLECTION)[REPORT_ID]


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
    """The node whose descriptor declares feature report 7 of REPORT_LEN bytes, in the Lenovo
    vendor collection and nowhere else. Raises Refused if a supported controller declares report 7
    otherwise."""
    refused = None
    for path, descriptor in _nodes(sysfs):
        length = feature_report_sizes(descriptor).get(REPORT_ID)
        if length is None:
            continue
        if length != REPORT_LEN:
            why = f"of {length} bytes, not {REPORT_LEN}"
        elif feature_report_collections(descriptor)[REPORT_ID] != LENOVO_COLLECTION:
            why = "outside the Lenovo vendor collection (usage page 0xFF89, usage 7)"
        else:
            return path
        refused = refused or Refused(f"{path} declares feature report {REPORT_ID} {why}: refusing to send it")
    raise refused or FileNotFoundError("no supported keyboard controller")


def find_lamp_array(sysfs=None):
    """The LampArray node, if its descriptor declares report 6 at the size of AUTONOMOUS_ON."""
    refused = None
    for path, descriptor in _nodes(sysfs):
        if not descriptor.startswith(LAMP_ARRAY_PREFIX):
            continue
        length = feature_report_sizes(descriptor).get(AUTONOMOUS_ON[0])
        if length == len(AUTONOMOUS_ON):
            return path
        refused = refused or Refused(f"{path} declares feature report {AUTONOMOUS_ON[0]} of "
                                     f"{length or 'no'} bytes, not {len(AUTONOMOUS_ON)}: refusing to send it")
    raise refused or FileNotFoundError("no supported keyboard LampArray interface")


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
