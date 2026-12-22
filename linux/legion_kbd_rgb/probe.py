"""`legion-kbd-rgb probe`: a read-only report of the ITE controllers. Only reads sysfs; it never
opens a hidraw node, so it needs no root and no daemon."""
from . import controllers
from .firmware_mode import REPORT_ID, REPORT_LEN, feature_report_sizes
from .lamp import LAMP_ARRAY_PREFIX, SYSFS, VENDOR, hid_nodes


def _udev_rule(product, interface):
    match = f'ACTION!="remove", SUBSYSTEM=="hidraw", KERNELS=="0003:{VENDOR:04X}:{product:04X}.*"'
    return [f'{match}, IMPORT{{builtin}}="usb_id"',
            f'{match}, ENV{{ID_USB_INTERFACE_NUM}}=="{interface}", TAG+="uaccess"']


def _describe(node, fields, vendor, product, descriptor):
    """The lines about one hidraw node of an ITE device."""
    _, found, number = fields.get("HID_PHYS", "").rpartition("/input")  # usbhid's interface number
    interface = f"{int(number):02x}" if found and number.isdigit() else "unknown"
    known = controllers.lookup(vendor, product)
    lamp_array = descriptor.startswith(LAMP_ARRAY_PREFIX)
    sizes = feature_report_sizes(descriptor)
    listed = ", ".join(f"{report_id}: {size}" for report_id, size in sorted(sizes.items()))
    lines = [f"{node.name}: {vendor:04X}:{product:04X}, interface {interface}",
             f"  In the supported table: {'no' if known is None else 'yes, verified' if known.verified else 'yes, not verified'}",
             f"  LampArray: {'yes' if lamp_array else 'no'}",
             f"  Feature reports (bytes, ID included): {listed or 'none'}",
             f"  Declares report {REPORT_ID} of {REPORT_LEN} bytes: {'yes' if sizes.get(REPORT_ID) == REPORT_LEN else 'no'}"]
    if lamp_array and interface != "unknown":  # only the LampArray interface is given to the user
        lines += ["  udev rule:", *(f"    {line}" for line in _udev_rule(product, interface))]
    return lines


def report(sysfs=None):
    blocks = [_describe(node, fields, vendor, product, descriptor)
              for node, fields, vendor, product, descriptor in hid_nodes(sysfs or SYSFS) if vendor == VENDOR]
    body = "\n\n".join("\n".join(lines) for lines in blocks) or "None found."
    return f"ITE ({VENDOR:04X}) HID devices\n\n{body}\n"
