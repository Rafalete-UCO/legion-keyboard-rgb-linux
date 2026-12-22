# LegionKbdRgb for Linux: Lenovo Legion 5 15AHP11 keyboard RGB

Keyboard backlight (RGB) control for the **Lenovo Legion 5 15AHP11** (machine type 83Q7, ITE `048D:C615` controller) on **CachyOS / Arch Linux with Hyprland**, with a reduced experience on Plasma, GNOME and COSMIC ([compatibility](#compatibility)): one hotkey, an on-screen display, a color wheel and a tray icon. No kernel module and no Lenovo software.

<p align="center"><img src="docs/linux/wheel-typed.png" alt="Color wheel with the code FF8800 typed in" width="300"></p>

This is a fork of [nodi-inc/utils-legion-keyboard-rgb](https://github.com/nodi-inc/utils-legion-keyboard-rgb), a Windows application. The Linux version in [`linux/`](linux) is a new implementation with the same look and behavior, plus a color wheel and a command line. The original Windows code is still here, with its documentation in [WINDOWS.md](WINDOWS.md).

**Contents:** [How to use](#how-to-use) · [Compatibility](#compatibility) · [Try it on another Legion](#try-it-on-another-legion) · [Installation](#installation) · [Command line](#command-line) · [Troubleshooting](#troubleshooting) · [How it works](#how-it-works) · [Development](#development)

## How to use

Everything is done with **Ctrl+Alt+B**. Each press shows a panel near the bottom of the active monitor. It is click-through, never takes focus, and fades out after 2 seconds.

### Tap to switch modes

A short press cycles **Off → Solid → Aurora → Off**.

| Off | Solid | Aurora |
|:---:|:---:|:---:|
| <img src="docs/linux/off.png" alt="Panel in Off mode" width="280"> | <img src="docs/linux/solid.png" alt="Panel in Solid mode" width="280"> | <img src="docs/linux/aurora.png" alt="Panel in Aurora mode" width="280"> |
| Backlight off | One fixed color. The default is the Legion purple `#5805FF`. | The whole keyboard flows through the color wheel. |

Changes are gradual: switching modes or choosing a new Solid color moves the keyboard to the new color over about a second, the short way around the color wheel, instead of jumping. To and from Off it fades. Aurora starts turning from the color the keyboard already shows, and leaving Aurora starts from the color shown at that moment. Brightness, the color wheel's live preview, startup and resume stay instant.

### Hold in Solid: choose a color

Holding only works where the hotkey is the Hyprland global shortcut, and the panel shows its "Hold" hints only while that shortcut is registered. On other desktops, open the wheel from the tray menu or with `legion-kbd-rgb pick`. Hold the hotkey for about 0.4 s in Solid mode and a color wheel opens. It stays open when you let go, and the keyboard follows your choice live.

| Pick with the mouse | Type a code | The color applies when complete |
|:---:|:---:|:---:|
| <img src="docs/linux/wheel.png" alt="Color wheel" width="240"> | <img src="docs/linux/wheel-typing.png" alt="Color wheel with a half-typed code" width="240"> | <img src="docs/linux/wheel-typed.png" alt="Color wheel with a complete code" width="240"> |

| Action | Result |
|---|---|
| Click or drag on the wheel | Pick a color. Vivid colors are at the edge, white is in the center. |
| Type six hex digits, e.g. `FF8800` | Set that exact color. There is no field to click, and the `#` is optional. |
| Type three digits and Enter, e.g. `F80` | Short form of `FF8800` |
| Backspace | Edit the current code |
| Ctrl+V | Paste a code |
| Click a *Wallpaper* swatch | Preview that role of the [wallpaper scheme](#command-line); keeping it makes Solid follow the wallpaper with that role. While Solid follows the wallpaper, its role is already marked. Without a scheme, the row says so. |
| Drag the slider under the swatches | Set the [wallpaper saturation](#command-line), from white on the left to the role's pure hue on the right. The swatches change live, and so does the keyboard while a swatch is chosen. The slider is only there while there is a wallpaper scheme. |
| Enter, or click outside the panel | Keep the color, and the wallpaper saturation even if the color was picked by hand |
| Esc | Cancel and restore the previous color, brightness and wallpaper saturation |

<p align="center"><img src="docs/linux/wheel-saturation.png" alt="Color wheel with the primary swatch chosen and the wallpaper saturation slider at 50%" width="240"></p>


### Hold in Off

Holding the hotkey in Off mode only switches to Solid, at the moment you press. It does not open the wheel. Release, then hold again in Solid to pick a color.

### Hold in Aurora: choose the speed

<p align="center"><img src="docs/linux/aurora-adjust.png" alt="Adjusting the Aurora speed" width="430"></p>

The speed steps from 20 s to 2 s per color cycle while you hold, then wraps back to the slowest. Release to keep it.

The panel shows the "Hold" hints only while the global shortcut is registered (Hyprland). Everywhere else, and on Hyprland until the registration finishes, it shows just the "Press" hint:

| Solid | Aurora |
|:---:|:---:|
| <img src="docs/linux/solid-no-hold.png" alt="Solid panel without the Hold hint" width="280"> | <img src="docs/linux/aurora-no-hold.png" alt="Aurora panel without the Hold hint" width="280"> |

### Brightness

| In the panel | In the color wheel |
|:---:|:---:|
| <img src="docs/linux/dimmed.png" alt="Panel showing 40% brightness" width="400"> | <img src="docs/linux/wheel-brightness.png" alt="Color wheel with the brightness slider at 40%" width="240"> |

Brightness goes from 10 % to 100 % and applies to both Solid and Aurora. Change it with any of these:

- **Ctrl+Alt+Up / Ctrl+Alt+Down**, once [bound in Hyprland](#3-bind-the-hotkeys-in-hyprland);
- the slider in the color wheel, the mouse wheel over it, or the Up / Down keys while it is open;
- *Brighter* and *Dimmer* in the tray menu;
- `legion-kbd-rgb brightness 60`, `+10` or `-10`.

### Tray icon

<p align="center"><img src="docs/linux/tray-menu.png" alt="Tray menu" width="202"></p>

Left-click selects the next mode. (With the AppIndicator extension on GNOME, a left-click opens the menu instead: that is how the extension works.) The menu selects a mode, changes the brightness, opens the color wheel or restores the default color. Its look depends on your desktop.

On GNOME the tray needs the AppIndicator extension. On Fedora it is the package `gnome-shell-extension-appindicator`. Enable it, then log out and in if it does not appear:

```sh
sudo dnf install gnome-shell-extension-appindicator
gnome-extensions enable appindicatorsupport@rgcjonas.gmail.com
```

The mode, color, speed and brightness are saved on every change and restored at login.

## Compatibility

| Status | Hardware |
|---|---|
| ✅ Verified | Lenovo **Legion 5 15AHP11** (83Q7), keyboard controller **ITE `048D:C615`**, single-zone RGB |
| ❔ Untested | Other ITE keyboards with a HID LampArray interface. Only `C615` has been checked. You can [try yours](#try-it-on-another-legion) and report what happens. |
| ❌ Not supported | Older 4-zone Legion keyboards. Use [L5P-Keyboard-RGB](https://github.com/4JX/L5P-Keyboard-RGB) or [LegionAura](https://github.com/Nivedck/LegionAura). |

Check yours with `lsusb -d 048d:` (`lsusb` is in the `usbutils` package, which a minimal install may lack).

Only Wayland sessions are supported. The service does not start under X11.

| Desktop | Panel | Color wheel | Tray | Tap | Hold |
|---|:---:|:---:|:---:|---|:---:|
| Hyprland (0.57, Arch) | ✅ Layer | ✅ Layer | ✅ | ✅ Built in: Ctrl+Alt+B | ✅ |
| KDE Plasma (6.8 on Arch, 6.3 on Debian 13) | ✅ Layer | ✅ Layer | ✅ | [Bind a shortcut](#other-desktops-bind-a-shortcut-to-next) | ❌ Use the tray or `legion-kbd-rgb pick` |
| GNOME (Fedora 45, Ubuntu 26.04) | ❌ Never shown, because without layer-shell it would steal the keyboard focus | ✅ Normal window with focus | Needs the [AppIndicator extension](#tray-icon); left-click opens the menu | [Bind a shortcut](#other-desktops-bind-a-shortcut-to-next) | ❌ Use the tray or `legion-kbd-rgb pick` |
| COSMIC (Fedora 45) | ✅ Layer | ✅ Layer | ✅ | [Bind a shortcut](#other-desktops-bind-a-shortcut-to-next) | ❌ Use the tray or `legion-kbd-rgb pick` |
| Sway, X11 | Not supported | | | | |

"Layer" means a layer-shell surface above other windows, without taking focus. On GNOME there is no visual feedback when you change mode except the keyboard itself.

On Debian 13 the layer-shell-qt version is old (6.3.4). It works, but without two optional behaviors of newer versions: the panel is not activated on show and may not follow the active monitor.

## Try it on another Legion

Only `048D:C615` has been checked. Another controller may work fully, only in part or not at all. If yours is a single-zone RGB keyboard, this is how to find out. Whatever the result, please [open a "My Legion" issue](https://github.com/Rafalete-UCO/legion-keyboard-rgb-linux/issues/new?template=my-legion.yml).

> [!WARNING]
> **Never edit the report sizes in the code.** A report of the wrong length can put the controller into its firmware upgrade mode (see [How it works](#how-it-works)). The firmware helper refuses to send its report to a device that does not declare report 7 as 960 bytes, but the daemon does **not** check the sizes of the LampArray reports, so check them yourself in step 2.

### 1. Check the controller

```sh
lsusb -d 048d:
```

`048d:c615` is already supported: just [install](#installation). For another ID, continue. If nothing is listed, this program has nothing to talk to.

### 2. Run `probe`

It only reads `/sys`, so it needs no installation and no root:

```sh
git clone https://github.com/Rafalete-UCO/legion-keyboard-rgb-linux.git
cd legion-keyboard-rgb-linux/linux
./legion-kbd-rgb probe
```

It prints one block per HID interface:

| Answer | Meaning |
|---|---|
| `In the supported table: no` | Expected for a new controller. The next step adds it. |
| `LampArray: yes` | The interface that takes the colors. If no block says yes, stop: this program cannot light the keyboard. |
| `interface 01` (on the LampArray block) | The udev rule and its test expect `01`. With another number, stop and report it. |
| `Feature reports` (on the LampArray block) | The program sends reports 1, 5 and 6 as 23, 10 and 2 bytes. It must list `1: 23`, `5: 10` and `6: 2`. If any differs, **stop** and report it. |
| `Declares report 7 of 960 bytes: yes` (on any block) | The helper can send the firmware switch. That does not prove the firmware understands it as the 15AHP11 does. |
| `Declares report 7 of 960 bytes: no` (on every block) | The helper will not send the switch. The keyboard may accept colors and keep showing its own. |

### 3. Add the ID locally

With the ID `048D:XXXX`, change these three places in `linux/`, using uppercase hex digits:

1. `legion_kbd_rgb/controllers.py`, a line in `SUPPORTED_CONTROLLERS`:
   ```python
   SupportedController(vendor=0x048D, product=0xXXXX, verified=False, model="your model"),
   ```
2. `legion_kbd_rgb/firmware_mode.py`, a line in `SUPPORTED_HID_IDS`:
   ```python
   "0003:0000048D:0000XXXX",
   ```
3. `70-legion-kbd-rgb.rules`, the two `udev rule` lines that `probe` printed.

The tests compare the three, and fail if one is missing or different:

```sh
python -m unittest discover -s tests -t .
```

Then [install](#installation) from this checkout (`makepkg -si` also runs the tests; if the package was already installed, use `makepkg -sif` and follow [Update](#update), then run the two `udevadm` commands of [step 2](#2-enable-it)). Try each mode, then stop the service and see that the keyboard returns to its own lighting.

To undo it, [uninstall](#uninstall) the package.

## Installation

### 1. Build and install the package

On Arch and CachyOS:

```sh
git clone https://github.com/Rafalete-UCO/legion-keyboard-rgb-linux.git
cd legion-keyboard-rgb-linux/linux
makepkg -si
```

For other distributions, see [Installation outside Arch](#installation-outside-arch) and then come back to step 2.

### 2. Enable it

```sh
sudo udevadm control --reload
sudo udevadm trigger --subsystem-match=hidraw --action=add
sudo systemctl daemon-reload
sudo systemctl enable --now legion-kbd-rgb-firmware.socket legion-kbd-rgb-firmware-shutdown.service
systemctl --user enable --now legion-kbd-rgb
```

The user service starts with `graphical-session.target`. Plasma, GNOME and COSMIC start that target, and so does Hyprland when it is launched through uwsm. Whether a Hyprland started directly (`Hyprland` from a TTY, or a display manager entry without uwsm) starts it depends on the version and how it is launched. Hyprland 0.57.2 on Arch, started from a TTY, also starts `hyprland-session.target`, which pulls in `graphical-session.target`, and the service starts by itself. If yours does not (check with `systemctl --user is-active graphical-session.target`), start the service from your Hyprland configuration instead:

```ini
exec-once = systemctl --user import-environment WAYLAND_DISPLAY && systemctl --user start legion-kbd-rgb
```

In a Lua configuration, run the same command once at startup.

### 3. Bind the hotkeys in Hyprland

Lua configuration:

```lua
hl.bind("CTRL + ALT + B", hl.dsp.global("legion-kbd-rgb:toggle"), { locked = true })
hl.bind("CTRL + ALT + Up", hl.dsp.exec_cmd("legion-kbd-rgb brightness +10"), { locked = true, repeating = true })
hl.bind("CTRL + ALT + Down", hl.dsp.exec_cmd("legion-kbd-rgb brightness -10"), { locked = true, repeating = true })
```

Classic `hyprland.conf`:

```ini
bindl = CTRL ALT, B, global, legion-kbd-rgb:toggle
bindel = CTRL ALT, Up, exec, legion-kbd-rgb brightness +10
bindel = CTRL ALT, Down, exec, legion-kbd-rgb brightness -10
```

### Other desktops: bind a shortcut to `next`

Outside Hyprland, bind any key you like to the command `legion-kbd-rgb next`. Each press switches to the next mode. Holding the key does not repeat it: `next` commands that arrive less than 0.8 s apart are ignored.

**KDE Plasma:** *System Settings → Keyboard → Shortcuts → Add New → Command or Script*. Enter `legion-kbd-rgb next` and press the key combination.

**GNOME:** *Settings → Keyboard → View and Customize Shortcuts → Custom Shortcuts → +*, or from a terminal (this replaces any other custom shortcuts, so merge the list if you have some):

```sh
P=/org/gnome/settings-daemon/plugins/media-keys
gsettings set org.gnome.settings-daemon.plugins.media-keys custom-keybindings "['$P/custom-keybindings/legion-kbd-rgb/']"
gsettings set org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:$P/custom-keybindings/legion-kbd-rgb/ name 'Legion keyboard backlight'
gsettings set org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:$P/custom-keybindings/legion-kbd-rgb/ command 'legion-kbd-rgb next'
gsettings set org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:$P/custom-keybindings/legion-kbd-rgb/ binding '<Ctrl><Alt>b'
```

**COSMIC:** *Settings → Keyboard → Keyboard shortcuts → Custom*, add a shortcut with the command `legion-kbd-rgb next`. COSMIC stores them in `~/.config/cosmic/com.system76.CosmicSettings.Shortcuts/v1/custom`.

### Update

```sh
git pull
makepkg -sif
sudo systemctl daemon-reload
systemctl --user daemon-reload
systemctl --user restart legion-kbd-rgb
```

### Uninstall

```sh
systemctl --user disable --now legion-kbd-rgb
sudo systemctl disable --now legion-kbd-rgb-firmware.socket legion-kbd-rgb-firmware-shutdown.service
sudo pacman -R legion-kbd-rgb
```

Stopping the service, logging out or shutting down hands the keyboard back to its firmware (see [How it works](#how-it-works)). Remove the hotkeys from your Hyprland configuration too.

## Installation outside Arch

There is no `.rpm` or `.deb` package yet. Install the dependencies, copy the files and enable the services by hand. The tests have been run on Fedora 45 (GNOME and COSMIC), Ubuntu 26.04 (GNOME) and Debian 13 (Plasma).

### Dependencies

| Distribution | Packages |
|---|---|
| Fedora | `python3-pyside6 layer-shell-qt google-noto-sans-fonts usbutils` |
| Ubuntu, Debian | `python3-pyside6.qtcore python3-pyside6.qtgui python3-pyside6.qtwidgets python3-pyside6.qtqml python3-pyside6.qtquick python3-pyside6.qtdbus python3-pyside6.qtnetwork layer-shell-qt qml6-module-org-kde-layershell qml6-module-qtquick qt6-wayland fonts-noto-core usbutils` |

On Debian and Ubuntu the layer-shell QML module is a separate package, `qml6-module-org-kde-layershell`. Without it the daemon exits with a message in the journal that names it. You also need `git` to clone the repository.

### Install

From the `linux/` directory of the checkout. These commands work in any POSIX shell, including `dash`:

```sh
sudo install -d /usr/lib/legion-kbd-rgb/legion_kbd_rgb
sudo install -m755 legion-kbd-rgb /usr/lib/legion-kbd-rgb/
sudo install -m644 legion_kbd_rgb/*.py legion_kbd_rgb/*.qml legion_kbd_rgb/*.png /usr/lib/legion-kbd-rgb/legion_kbd_rgb/
sudo ln -s /usr/lib/legion-kbd-rgb/legion-kbd-rgb /usr/bin/legion-kbd-rgb
sudo install -Dm644 legion-kbd-rgb.service /usr/lib/systemd/user/legion-kbd-rgb.service
sudo install -Dm644 legion-kbd-rgb.desktop /usr/share/applications/legion-kbd-rgb.desktop
sudo install -Dm644 legion_kbd_rgb/icon.png /usr/share/icons/hicolor/64x64/apps/legion-kbd-rgb.png
sudo gtk-update-icon-cache -f /usr/share/icons/hicolor
sudo install -Dm644 legion-kbd-rgb-firmware.socket legion-kbd-rgb-firmware@.service legion-kbd-rgb-firmware-shutdown.service /usr/lib/systemd/system/
sudo install -Dm644 70-legion-kbd-rgb.rules /usr/lib/udev/rules.d/70-legion-kbd-rgb.rules
```

The icon cache update matters: without it GNOME showed a generic gear icon and the name `legion-kbd-rgb` for the app until the cache was rebuilt (the Arch package depends on `gtk-update-icon-cache`, whose pacman hook refreshes it on install). If `gtk-update-icon-cache` is not installed, skip it and log out and in.

Then follow [step 2](#2-enable-it). The user service starts only in a Wayland graphical session. If you enable it from SSH or a text console it does nothing and starts at your next graphical login. Then bind a shortcut: step 3 for Hyprland, or [the section above](#other-desktops-bind-a-shortcut-to-next) for other desktops.

## Command line

```text
legion-kbd-rgb next              switch to the next mode
legion-kbd-rgb off               backlight off
legion-kbd-rgb solid [#RRGGBB]   solid color, optionally setting it
legion-kbd-rgb solid wallpaper [primary|secondary|tertiary]
                                 solid color from a role of Caelestia's wallpaper scheme
                                 (default: the last role chosen, at first primary)
legion-kbd-rgb pick              open the color wheel
legion-kbd-rgb aurora [SECONDS]  color cycle, optionally setting its length (2-20)
legion-kbd-rgb brightness [N]    print the brightness, or set it: 60, +10 or -10
legion-kbd-rgb wallpaper saturation [N]
                                 print the wallpaper saturation, or set it: 60, +10 or -10 (0-100 %)
legion-kbd-rgb status            print the current mode
legion-kbd-rgb probe             describe the ITE controllers (read-only)
legion-kbd-rgb quit              stop the daemon
legion-kbd-rgb hand-back         return the keyboard to the firmware if the daemon died without doing it
                                 (systemd runs it after the daemon stops)
```

Quote colors in the shell: `legion-kbd-rgb solid '#FF8800'`.

`solid wallpaper` reads the wallpaper scheme that [Caelestia](https://github.com/caelestia-dots/shell) writes to `$XDG_STATE_HOME/caelestia/scheme.json` (by default `~/.local/state/caelestia/scheme.json`). The keyboard shows the role's hue at the wallpaper saturation, not the role's own saturation, because the scheme's pastel colors look almost white on the LEDs; a role that is nearly grey shows white. Brightness does not change. While Solid follows the wallpaper, a new wallpaper changes the keyboard by itself, without the on-screen display; in Aurora or Off the mode stays and the new color is there the next time you switch to Solid. If the file goes missing or is corrupt, the keyboard keeps its last color and picks up the next scheme Caelestia writes. Without that file the command answers `no wallpaper scheme found`, and `status` ends in `wallpaper=<role>` while Solid follows the wallpaper. The *Wallpaper* swatches of the color wheel and the tray's *Follow wallpaper* submenu do the same with the mouse. The submenu it checks the role followed, is greyed out while there is no scheme, and the tray tooltip reads `LegionKbdRgb - Solid (wallpaper)`.

`wallpaper saturation` sets how close to white the wallpaper colors are on the keyboard: 100 % (the default) is the role's pure hue, lower values give pastel tones, 0 % is white. One value applies to every role, and colors chosen by hand on the color wheel are not affected. While Solid follows the wallpaper, the keyboard moves to the new color without the on-screen display; otherwise the value is only saved and used the next time Solid follows the wallpaper. It is saved and restored at login like the other settings.

`legion-kbd-rgb probe` lists every ITE (`048D`) HID interface with what it declares: whether it is a LampArray, its feature report sizes, whether it has the 960-byte report 7 used by the firmware switch, whether the controller is in the supported table and, for a LampArray, the udev rule that grants access to it. It only reads `/sys`: it opens no device, needs neither root nor the daemon, and its output can be pasted into an issue.

## Troubleshooting

- **The panel appears but the keyboard keeps its own colors.** The firmware has not been switched to app colors. Check that `systemctl is-active legion-kbd-rgb-firmware.socket` prints `active`, then change the mode once.
- **Fn+Space brought back a factory effect.** Change the mode with Ctrl+Alt+B to take the keyboard back.
- **The daemon exits because of the layer-shell QML module.** On Debian and Ubuntu install `qml6-module-org-kde-layershell`. The journal says so.
- **The keyboard is not accessible (permission denied on hidraw).** Reload the rules and replug or trigger the device: `sudo udevadm control --reload && sudo udevadm trigger --subsystem-match=hidraw --action=add`. The rule grants access to interface 01 only, to the user at the seat.
- **The tray icon is gone on GNOME after a gnome-shell crash.** The crash can leave `disable-user-extensions` set to true, which turns off the tray extension. Run `gsettings set org.gnome.shell disable-user-extensions false`, then log out and in.
- **The hotkey does nothing.** `hyprctl globalshortcuts` should list `legion-kbd-rgb:toggle`. If it does not, check `systemctl --user status legion-kbd-rgb`.
- **The keyboard shows a factory effect before login.** This is expected: the service starts with your graphical session.
- **Logs:**
  ```sh
  journalctl --user -b -u legion-kbd-rgb
  journalctl -b -u 'legion-kbd-rgb-firmware*'
  ```

## How it works

```mermaid
flowchart LR
    H[Hyprland hotkey] --> D
    C[Command line] --> D
    T[Tray and color wheel] --> D
    D[legion-kbd-rgb daemon<br>runs as your user] -- colors --> L[USB interface 01<br>HID LampArray]
    D -- "app / firmware" --> S[Firmware helper<br>root, sandboxed]
    S -- "operation 0xAA" --> V[USB interface 00<br>Lenovo Spectrum + keyboard]
```

- **Colors** go to a standard HID LampArray collection (usage page `0x59`) through `hidraw`: report 6 turns autonomous mode off and report 5 sets the color. Aurora and transitions send about 30 updates per second. Static modes are re-applied every 5 seconds. Brightness is applied by scaling the color, because this controller has a single intensity level.
- **The firmware switch.** The 15AHP11 firmware accepts those reports without error but keeps showing its own profile until it receives Lenovo Spectrum operation `0xAA`: `07 AA C0 03 00`, in a report of exactly 960 bytes. Value `01` gives control back. This was [first reported for the Legion Pro 7 16IAX10H](https://github.com/LenovoLegionToolkit-Team/LenovoLegionToolkit/issues/555). The daemon sends it at startup, after resume, on reconnection and on mode changes.
- **Permissions.** That switch goes to an interface that is also a keyboard, so it stays closed to normal users. A socket-activated root helper can send only those two fixed reports, only to a controller in the supported table (today just `048D:C615`), and only to an interface whose descriptor declares report 7 as a feature report of exactly 960 bytes inside Lenovo's vendor collection (usage page `0xFF89`, usage 7). Its `hand-back` also sends the 2-byte LampArrayControl report 6, only to a LampArray interface whose descriptor declares report 6 as exactly 2 bytes. Otherwise it refuses and says why in `journalctl -b -u 'legion-kbd-rgb-firmware*'`. Any local program can ask it to switch between the two modes, and nothing else. The udev rule opens just the lighting interface, to the user at the seat.
- **The hotkey** uses Hyprland's global shortcuts protocol, because plain `release` binds do not fire when Ctrl or Alt is let go before B. If Hyprland is slow to answer at login, the daemon retries registering it with growing waits (up to every 30 s), without blocking the panel, and registers it again if the connection is lost. A lost connection alone is not a warning; if registering fails, the outage leaves a single one in the journal.
- **Handing the keyboard back.** On a normal stop the daemon gives the keyboard back to the firmware itself. When the compositor goes away first (logout, shutdown, a crash), Qt ends the daemon at once with exit status 255 and no cleanup. systemd counts that as a clean end, not a failure to restart, and runs `legion-kbd-rgb hand-back` after the daemon has stopped: it returns the keyboard to the firmware and logs "Returned the keyboard to the firmware because the Wayland session went away".
- **At reboot and power-off** systemd starts no new units, so the socket's helper cannot run; the daemon and `hand-back` note that at INFO level. Instead `legion-kbd-rgb-firmware-shutdown.service`, started at boot and doing nothing until then, stops after every user session and hands the keyboard back as it stops (LampArray autonomous mode, then the firmware profile). Stopping it by hand does the same. That also means that stopping or restarting it by hand while the daemon is running (or a package upgrade that restarts it) gives the keyboard to the firmware: the lighting then shows the firmware profile until the daemon's next write (a mode or color change, or `legion-kbd-rgb next`).

> [!WARNING]
> **Do not experiment with report sizes.** During development, a LampArray report padded beyond its declared length put the controller into *ITE Upgrade Mode* (`048d:89db`), with no lighting control. A full power-off brought it back: charger unplugged, power button held for 30 seconds. The released code only sends reports of the declared size.

## Files

| Item | Location |
|---|---|
| Saved settings | `~/.local/state/legion-kbd-rgb/state.json` |
| Program | `/usr/lib/legion-kbd-rgb/` |
| User service | `legion-kbd-rgb.service` |
| Firmware helper | `legion-kbd-rgb-firmware.socket`, `legion-kbd-rgb-firmware-shutdown.service` |
| Device access | `/usr/lib/udev/rules.d/70-legion-kbd-rgb.rules` |

## Development

The daemon is Python with PySide6 and layer-shell-qt. From `linux/`:

```sh
python -m unittest discover -s tests -t .     # tests, no hardware needed
./legion-kbd-rgb daemon                       # run from the checkout
./legion-kbd-rgb render-osd PREFIX            # regenerate the images in this README (source checkout only; not in the installed package)
```

| Path in `linux/legion_kbd_rgb/` | Purpose |
|---|---|
| `__main__.py` | Command line: sends commands to the daemon's socket, or starts the daemon |
| `app.py` | Composition root: builds the pieces and wires them together |
| `model.py` | Modes, settings, tap/hold `Controller` (no Qt, no I/O) |
| `commands.py` | The one table of commands, shared by the CLI and the socket |
| `probe.py` | `probe`: read-only report of the ITE controllers, from sysfs |
| `control_socket.py` | Unix socket that receives commands for the daemon |
| `store.py` | Where settings are saved |
| `scheme.py` | Scheme sources: reads the wallpaper scheme (Caelestia's `scheme.json`) |
| `scheme_watch.py` | Tells the controller when the wallpaper scheme file changes |
| `frame.py`, `phase.py` | Pure lighting math, including transitions; the shared Aurora hue |
| `worker.py`, `lamp.py` | Lighting thread and LampArray output |
| `controllers.py` | The table of supported keyboard controllers (USB IDs, verified or not); the udev rule and `firmware_mode.py` keep a copy that tests check |
| `session_end.py` | `hand-back`: run by systemd after the daemon stops, returns the keyboard if the daemon could not |
| `firmware_mode.py` | Privileged firmware helper, and `hand-back` for the shutdown unit; also the HID report descriptor parser that `probe` and the daemon use |
| `osd.py`, `osd.qml` | On-screen panel |
| `layershell.py` | Asks the compositor whether it offers layer-shell; without it the panel is never shown |
| `qml_load.py` | Loads a QML window, with one actionable error when a QML module is missing |
| `picker.py`, `picker.qml` | Color wheel and code entry |
| `draw.py` | Drawing helpers shared by the panel and the wheel |
| `display.py` | The Controller's view: delegates to the panel, wheel, tray and keyboard |
| `tray.py` | Tray icon and menu |
| `suspend.py` | Re-applies the colors after resume |
| `hyprland.py` | Global shortcuts client, and the policy that keeps it registered: retries with growing waits off the GUI thread, one warning per outage |
| `wire.py` | The few pieces of the Wayland wire protocol that `hyprland.py` and `layershell.py` share |

`linux/dev/render_previews.py` draws the images; it is not installed by the package.

The images above are drawn by the application's own code, without a desktop behind them.

## Credits

- [nodi-inc/utils-legion-keyboard-rgb](https://github.com/nodi-inc/utils-legion-keyboard-rgb): the original application, its design and the LampArray research.
- [LenovoLegionToolkit issue #555](https://github.com/LenovoLegionToolkit-Team/LenovoLegionToolkit/issues/555): the `0xAA` operation.

## Disclaimer

Not affiliated with, endorsed by, or supported by Lenovo. "Lenovo" and "Legion" are trademarks of Lenovo. Use at your own risk.

## License

[MIT](LICENSE), like the original project.
