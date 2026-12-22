# The keyboard shows the role's hue at full saturation, not its exact color

_Superseded by [ADR 0003](0003-wallpaper-saturation-is-the-users-choice.md)._

In dark mode, Material You roles are pastels. Caelestia's `primary` was at about 19 % saturation when we tested, and that looks almost white on the keyboard LEDs. So the keyboard takes only the hue of the chosen role and sets saturation to 100 %. Brightness stays the user's own setting. A role below about 5 % saturation has no real hue: forcing it to full saturation would give red, so it shows white instead. The keyboard color will not match the desktop exactly, and that is on purpose.
