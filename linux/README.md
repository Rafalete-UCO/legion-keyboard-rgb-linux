# LegionKbdRgb for Linux

Linux port of LegionKbdRgb, made for CachyOS / Arch. It has the same modes, on-screen display, tap/hold hotkey and tray icon as the Windows version, and talks to the same HID LampArray device through `hidraw`. No kernel module is needed.

Verified on a Legion 5 15AHP11 (83Q7, ITE `048D:C615`) with CachyOS and Hyprland 0.57.

## Install

```sh
cd linux
makepkg -si
sudo udevadm control --reload && sudo udevadm trigger --subsystem-match=hidraw --action=add
sudo systemctl daemon-reload
sudo systemctl enable --now legion-kbd-rgb-firmware.socket
systemctl --user enable --now legion-kbd-rgb
```

Then bind the hotkey in Hyprland. Lua configuration:

```lua
hl.bind("CTRL + ALT + B", hl.dsp.global("legion-kbd-rgb:toggle"), { locked = true })
```

Classic `hyprland.conf`:

```ini
bindl = CTRL ALT, B, global, legion-kbd-rgb:toggle
```

Uninstall with `systemctl --user disable --now legion-kbd-rgb`, `sudo systemctl disable --now legion-kbd-rgb-firmware.socket` and `sudo pacman -R legion-kbd-rgb`. Stopping the service hands the keyboard back to its firmware.

## Use

Tap **Ctrl+Alt+B** for Off → Solid → Aurora. Hold it to adjust:

- **Solid** opens a color wheel. Click or drag with the mouse and the keyboard follows live; the center is white. You can also type or paste a code such as `FF8800` (or `F80` and Enter). Click outside or press Enter to keep the color, or Esc to cancel. The wheel is also in the tray menu. (The Windows version sweeps through the hues instead.)
- **Aurora** steps the speed. Release to keep it.

Everything is also available from the command line:

```sh
legion-kbd-rgb next | off | status | quit
legion-kbd-rgb solid '#FF8800'
legion-kbd-rgb pick               # open the color wheel
legion-kbd-rgb aurora 12          # seconds per color cycle, 2-20
```

If Fn+Space brings back a firmware effect, change the mode once to take the keyboard back.

## Firmware mode

The 15AHP11 firmware accepts LampArray colors but keeps showing its own profile until it receives Lenovo Spectrum operation `0xAA` (`07 AA C0 03 00`, padded to the declared 960 bytes; value `01` gives control back). The command was [first reported for the Legion Pro 7 16IAX10H](https://github.com/LenovoLegionToolkit-Team/LenovoLegionToolkit/issues/555).

It goes to USB interface 00, which is also a keyboard interface, so the app has no access to it. `legion-kbd-rgb-firmware.socket` starts a small sandboxed root helper that can only send those two fixed reports, and only to `048D:C615`.

**Do not experiment with report sizes.** A LampArray report padded beyond its declared length switched this controller into *ITE Upgrade Mode* (`048d:89db`). A full power-off (charger unplugged, power button held for 30 s) brought it back.

## Other desktops

- **Hold to adjust** needs Hyprland's global shortcuts protocol. Elsewhere, bind a custom shortcut to `legion-kbd-rgb next` and set values with the commands above.
- **The OSD** needs a Wayland compositor with layer-shell (Hyprland, KDE Plasma, Sway). GNOME does not have it.
- Only Hyprland has been tested.

## Files

| Item | Location |
|---|---|
| State | `~/.local/state/legion-kbd-rgb/state.json` |
| Log | `journalctl --user -u legion-kbd-rgb` |
| Device access | `/usr/lib/udev/rules.d/70-legion-kbd-rgb.rules` (user at the seat, LampArray interface only) |

For another ITE LampArray keyboard, change the product ID and interface number in the udev rule. The firmware mode helper deliberately supports only `048D:C615`.

## Develop

`./legion-kbd-rgb daemon` runs from the checkout. `python -m unittest discover -s tests -t .` runs the tests, and `./legion-kbd-rgb render-osd PREFIX` writes the OSD states to PNG files.
