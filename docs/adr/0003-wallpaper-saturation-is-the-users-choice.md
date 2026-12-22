# The keyboard shows the role's hue at the user's wallpaper saturation

Supersedes [ADR 0002](0002-wallpaper-hue-at-full-saturation.md).

ADR 0002 took only the hue of the chosen role and forced saturation to 100 %, because Material You roles are pastels in dark mode (Caelestia's `primary` was at about 19 %) and look almost white on the LEDs. That stays the default, but some people want pastel tones on the keyboard, so the saturation is now the user's wallpaper saturation, from 0 to 100 % and 100 % by default. One value applies to all roles.

We still ignore the role's own saturation instead of scaling it. Scaling would bring back the near-white keyboard that ADR 0002 fixed, and how pastel the scheme is depends on the desktop and on light or dark mode, not on what the user wants. A role below about 5 % saturation still has no real hue and shows white, whatever the wallpaper saturation. The wallpaper saturation applies only to colors that come from the wallpaper scheme: a color chosen on the color wheel already has its own saturation.
