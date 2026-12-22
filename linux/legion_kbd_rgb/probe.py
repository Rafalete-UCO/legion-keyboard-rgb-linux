"""`legion-kbd-rgb probe`: a read-only report of the ITE controllers. Only reads sysfs; it never
opens a hidraw node, so it needs no root and no daemon."""
from pathlib import Path

from .firmware_mode import REPORT_LEN
from .lamp import LAMP_ARRAY_PREFIX, VENDOR, VERIFIED_PRODUCT

SYSFS = Path("/sys/class/hidraw")


def _status(product):
    """The controller's status in the supported table, or None if it is not there."""
    return "verified" if product == VERIFIED_PRODUCT else None


def feature_report_sizes(descriptor):
    """{report ID: bytes, the ID included} for the feature reports a HID report descriptor declares."""
    bits, glob, stack = {}, {"size": 0, "count": 0, "id": 0}, []
    i = 0
    while i < len(descriptor):
        prefix = descriptor[i]
        if prefix == 0xFE:  # long item: data length in the next byte
            i += 3 + int.from_bytes(descriptor[i + 1:i + 2], "little")
            continue
        length = (0, 1, 2, 4)[prefix & 3]
        value = int.from_bytes(descriptor[i + 1:i + 1 + length], "little")
        kind, tag = (prefix >> 2) & 3, prefix >> 4
        if kind == 1:  # global item
            if tag in (7, 8, 9):
                glob[{7: "size", 8: "id", 9: "count"}[tag]] = value
            elif tag == 10:  # push
                stack.append(dict(glob))
            elif tag == 11 and stack:  # pop
                glob = stack.pop()
        elif kind == 0 and tag == 11:  # Feature
            bits[glob["id"]] = bits.get(glob["id"], 0) + glob["size"] * glob["count"]
        i += 1 + length
    return {report_id: (n + 7) // 8 + (report_id != 0) for report_id, n in bits.items()}


def _udev_rule(product, interface):
    match = f'ACTION!="remove", SUBSYSTEM=="hidraw", KERNELS=="0003:{VENDOR:04X}:{product:04X}.*"'
    return [f'{match}, IMPORT{{builtin}}="usb_id"',
            f'{match}, ENV{{ID_USB_INTERFACE_NUM}}=="{interface}", TAG+="uaccess"']


def _describe(node):
    """The lines about one hidraw node, or None if it is not an ITE device."""
    try:
        uevent = (node / "device/uevent").read_text()
        descriptor = (node / "device/report_descriptor").read_bytes()
    except OSError:
        return None  # unplugged while scanning
    fields = dict(line.split("=", 1) for line in uevent.splitlines() if "=" in line)
    try:
        _, vendor, product = (int(x, 16) for x in fields.get("HID_ID", "").split(":"))
    except ValueError:
        return None
    if vendor != VENDOR:
        return None
    _, found, number = fields.get("HID_PHYS", "").rpartition("/input")  # usbhid's interface number
    interface = f"{int(number):02x}" if found and number.isdigit() else "unknown"
    status = _status(product)
    lamp_array = descriptor.startswith(LAMP_ARRAY_PREFIX)
    sizes = feature_report_sizes(descriptor)
    listed = ", ".join(f"{report_id}: {size}" for report_id, size in sorted(sizes.items()))
    lines = [f"{node.name}: {vendor:04X}:{product:04X}, interface {interface}",
             f"  In the supported table: {f'yes, {status}' if status else 'no'}",
             f"  LampArray: {'yes' if lamp_array else 'no'}",
             f"  Feature reports (bytes, ID included): {listed or 'none'}",
             f"  Declares report 7 of {REPORT_LEN} bytes: {'yes' if sizes.get(7) == REPORT_LEN else 'no'}"]
    if lamp_array and interface != "unknown":  # only the LampArray interface is given to the user
        lines += ["  udev rule:", *(f"    {line}" for line in _udev_rule(product, interface))]
    return lines


def report(sysfs=None):
    blocks = [lines for node in sorted((sysfs or SYSFS).glob("hidraw*")) if (lines := _describe(node))]
    body = "\n\n".join("\n".join(lines) for lines in blocks) or "None found."
    return f"ITE ({VENDOR:04X}) HID devices\n\n{body}\n"
