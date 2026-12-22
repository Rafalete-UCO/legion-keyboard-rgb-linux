"""`legion-kbd-rgb probe`: a read-only report of the ITE controllers. Only reads sysfs; it never
opens a hidraw node, so it needs no root and no daemon."""
from pathlib import Path

from . import controllers
from .firmware_mode import REPORT_LEN, feature_report_sizes
from .lamp import LAMP_ARRAY_PREFIX, VENDOR

SYSFS = Path("/sys/class/hidraw")


def _status(vendor, product):
    """The controller's status in controllers.SUPPORTED_CONTROLLERS, or None if it is not there."""
    for c in controllers.SUPPORTED_CONTROLLERS:
        if (c.vendor, c.product) == (vendor, product):
            return "verified" if c.verified else "not verified"
    return None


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
    status = _status(vendor, product)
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
