# Legion keyboard RGB

Controls the backlight of a Lenovo Legion keyboard: what it shows, how bright, and where its color comes from.

## Modes

**Mode**:
What the keyboard backlight is doing: one of Off, Solid or Aurora. A tap on the hotkey moves to the next one.

**Solid**:
The mode in which every key shows one fixed color.
_Avoid_: static, single color

**Aurora**:
The mode in which the keyboard cycles through hues at a set speed.
_Avoid_: rainbow, cycle mode

**Color wheel**:
The on-screen picker for the Solid color and brightness, opened by holding the hotkey in Solid.
_Avoid_: picker, color dialog

**Transition**:
The gradual change of the keyboard from the color it shows to a new one, when the Solid color or the mode changes. Restoring the keyboard, as at startup or after resume, has none.
_Avoid_: fade, smooth, blend

## Wallpaper colors

**Wallpaper scheme**:
The Material You palette that the desktop generates from the current wallpaper.
_Avoid_: MaterialYou, theme, palette

**Role**:
Which color of the wallpaper scheme the keyboard uses: primary, secondary or tertiary.
_Avoid_: accent, slot

**Following the wallpaper**:
The state of Solid in which its color comes from a role of the wallpaper scheme instead of the color wheel. It is not a mode of its own.
_Avoid_: auto, auto color, wallpaper mode

**Wallpaper saturation**:
How much color the roles of the wallpaper scheme have on the keyboard, from 0 to 100 %. At 100 % the keyboard shows the role's pure hue; lower values bring it closer to white, for pastel tones. One value applies to all roles.
_Avoid_: pastel, whiteness, tint, intensity

**Scheme source**:
A desktop tool whose wallpaper scheme the keyboard can read, such as Caelestia.
_Avoid_: provider, backend, integration
