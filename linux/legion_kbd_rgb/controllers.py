"""The keyboard controllers this program supports.

Adding a controller, only after someone has reported it, takes three changes: a line in
SUPPORTED_CONTROLLERS here, a pair of lines for it in 70-legion-kbd-rgb.rules, and its HID_ID in
firmware_mode.SUPPORTED_HID_IDS (firmware_mode.py cannot import this module).
tests/test_udev_rule.py and tests/test_firmware_parity.py fail if either copy drifts from this
table.
"""
from typing import NamedTuple


class SupportedController(NamedTuple):
    vendor: int     # USB vendor ID
    product: int    # USB product ID
    verified: bool  # True once someone has confirmed colors and the firmware switch work
    model: str      # the laptop it was reported on


SUPPORTED_CONTROLLERS = (
    SupportedController(vendor=0x048D, product=0xC615, verified=True, model="Legion 5 15AHP11 (83Q7)"),
)


def lookup(vendor, product):
    """The SupportedController with these USB IDs, or None if it is not in the table."""
    return next((c for c in SUPPORTED_CONTROLLERS if (c.vendor, c.product) == (vendor, product)), None)
