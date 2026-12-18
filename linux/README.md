# LegionKbdRgb for Linux

Linux port of LegionKbdRgb, made for CachyOS / Arch. It has the same modes, on-screen display, tap/hold hotkey and tray icon as the Windows version, and talks to the same HID LampArray device through `hidraw`. No kernel module is needed.

Verified on a Legion 5 15AHP11 (83Q7, ITE `048D:C615`) with CachyOS and Hyprland 0.57.

## Install

```sh
cd linux
makepkg -si
sudo udevadm control --reload && sudo udevadm trigger --subsystem-match=hidraw --action=add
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

Uninstall with `systemctl --user disable --now legion-kbd-rgb` and `sudo pacman -R legion-kbd-rgb`. Stopping the service hands the keyboard back to its firmware.

## Use

Tap **Ctrl+Alt+B** for Off → Solid → Aurora. Hold it in Solid or Aurora to sweep the color or the speed, and release to keep the value. The [main README](../README.md#how-to-use) has pictures.

Everything is also available from the command line:

```sh
legion-kbd-rgb next | off | status | quit
legion-kbd-rgb solid '#FF8800'
legion-kbd-rgb aurora 12          # seconds per color cycle, 2-20
```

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

For another ITE LampArray keyboard, change the product ID and interface number in the udev rule.

## Develop

`./legion-kbd-rgb daemon` runs from the checkout. `python -m unittest discover -s tests -t .` runs the tests, and `./legion-kbd-rgb render-osd PREFIX` writes the OSD states to PNG files.
