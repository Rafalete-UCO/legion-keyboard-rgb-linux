"""The keyboard controllers this program supports: the one table to change to add a model.

Add a controller only after someone has reported it, with a pair of lines for it in
70-legion-kbd-rgb.rules and its HID_ID in firmware_mode.SUPPORTED_HID_IDS (firmware_mode.py
cannot import this module; tests/test_firmware_parity.py and tests/test_udev_rule.py fail if
either drifts from this table).
"""
from typing import NamedTuple


class Controller(NamedTuple):
    vendor: int     # USB vendor ID
    product: int    # USB product ID
    verified: bool  # True once someone has confirmed colors and the firmware switch work
    model: str      # the laptop it was reported on


SUPPORTED_CONTROLLERS = (
    Controller(vendor=0x048D, product=0xC615, verified=True, model="Legion 5 15AHP11 (83Q7)"),
)
