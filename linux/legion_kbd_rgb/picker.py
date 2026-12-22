"""Color wheel: hue around the circle, saturation from the white center to the edge."""
import math
import string

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, Signal, Slot
from PySide6.QtGui import (QColor, QConicalGradient, QGuiApplication, QKeySequence, QLinearGradient, QPainter,
                           QPen, QRadialGradient)
from PySide6.QtQml import QQmlApplicationEngine, qmlRegisterType
from PySide6.QtQuick import QQuickPaintedItem

from .model import (BRIGHTNESS_STEP, DEFAULT_SOLID, MAX_BRIGHTNESS, MAX_WALLPAPER_SATURATION, MIN_BRIGHTNESS,
                    MIN_WALLPAPER_SATURATION, Role, clamp_brightness, clamp_wallpaper_saturation, hex_of, hsv,
                    hue_sat_of, parse_hex)
from .qml_load import load_window
from .draw import (add_hue_stops, draw_box, draw_dot, draw_marker, draw_panel_background, draw_percent_slider, draw_sun,
                   draw_text, draw_wallpaper_saturation_icon, font, text_width, white)

SIZE = (320, 508)  # without a wallpaper scheme; with one, the panel is GROWTH taller
CENTER, WHEEL_R = QPointF(160, 174), 124
SLIDER = QRectF(56, 323, 166, 10)  # brightness
SWATCH_Y, SWATCH_R, SWATCH_X, SWATCH_GAP = 410, 11, 168, 36  # one swatch for each role of the wallpaper scheme
WALLPAPER_SATURATION_SLIDER = QRectF(56, 440, 166, 10)  # only with a wallpaper scheme
# Room for the wallpaper saturation slider's row: the 30 px from SWATCH_Y down to the slider, and 4 px more
# before the hints.
GROWTH = 34
HINT_YS = (55, 32)  # how far above the panel's lower edge the two hints sit, so GROWTH moves them down


def color_at(x, y):
    """Color under a point of the panel; points outside the wheel clamp to its edge."""
    dx, dy = x - CENTER.x(), CENTER.y() - y
    return hsv(math.degrees(math.atan2(dy, dx)), min(1.0, math.hypot(dx, dy) / WHEEL_R))


def point_of(rgb):
    hue, sat = hue_sat_of(rgb)
    angle = math.radians(hue)
    return CENTER + QPointF(math.cos(angle), -math.sin(angle)) * (sat * WHEEL_R)


def swatch_centers():
    return [QPointF(SWATCH_X + i * SWATCH_GAP, SWATCH_Y) for i in range(len(Role))]


def swatch_at(x, y):
    """The role whose wallpaper swatch is under a point, or None."""
    for role, center in zip(Role, swatch_centers()):
        if math.hypot(x - center.x(), y - center.y()) <= SWATCH_R + 4:
            return role
    return None


def _percent_at(slider, x, low, high):
    """Percent under a point of `slider`, in steps of 5 so that the ends are easy to hit."""
    return max(low, min(high, 5 * round((low + (x - slider.x()) / slider.width() * (high - low)) / 5)))


def brightness_at(x):
    return _percent_at(SLIDER, x, MIN_BRIGHTNESS, MAX_BRIGHTNESS)


def wallpaper_saturation_at(x):
    return _percent_at(WALLPAPER_SATURATION_SLIDER, x, MIN_WALLPAPER_SATURATION, MAX_WALLPAPER_SATURATION)


def panel_height(swatches):
    return SIZE[1] + (GROWTH if swatches is not None else 0)


class HexEntry:
    """The color code being typed; digits is None while the field just shows the current color."""

    def __init__(self):
        self.digits = None

    def type(self, text):
        """Add typed or pasted text. A "#" starts over; anything that is not a hex digit is skipped."""
        before, hash_sign, after = text.rpartition("#")
        if hash_sign:
            self.digits = ""
        new = "".join(c for c in after if c in string.hexdigits).upper()
        if new:
            # A full code replaces what is there, and so does the next digit after one.
            if self.digits is None or len(new) >= 6 or len(self.digits) >= 6:
                self.digits = ""
            self.digits = (self.digits + new)[:6]

    def backspace(self, rgb):
        self.digits = (hex_of(rgb)[1:] if self.digits is None else self.digits)[:-1]

    def color(self, short=False):
        """The typed color once complete, else None. `short` also takes CSS-style #RGB."""
        digits = self.digits or ""
        if short and len(digits) == 3:
            digits = "".join(c * 2 for c in digits)
        return parse_hex(digits) if len(digits) == 6 else None


def draw_wheel_panel(p, rgb, digits=None, brightness=MAX_BRIGHTNESS, swatches=None, role=None,
                     wallpaper_saturation=MAX_WALLPAPER_SATURATION, hues=None):
    """`swatches` is {role: rgb} of the wallpaper scheme at the wallpaper saturation, or None without one, and
    `hues` the same at 100 %; `role` is the chosen swatch."""
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    height = panel_height(swatches)
    panel = QRectF(0.5, 0.5, SIZE[0] - 1, height - 1)
    draw_panel_background(p, panel, 20, 245)
    draw_text(p, 18, 22, "KEYBOARD COLOR", font(12, bold=True), white(150))

    draw_dot(p, CENTER, WHEEL_R, add_hue_stops(QConicalGradient(CENTER, 0)))
    fade = QRadialGradient(CENTER, WHEEL_R)
    fade.setColorAt(0, white(255))
    fade.setColorAt(1, white(0))
    draw_dot(p, CENTER, WHEEL_R, fade)

    at, color = point_of(rgb), QColor(*rgb)
    draw_marker(p, at, 11, color, QPen(white(255), 3), shadow_radius=12)
    draw_dot(p, at, 13, Qt.BrushStyle.NoBrush, QPen(QColor(0, 0, 0, 120), 1))

    small = font(13)
    slider_style = dict(icon_gap=22, right=282, text_font=small, text_color=white(200), radius=5, border=white(60))
    track = QLinearGradient(SLIDER.topLeft(), SLIDER.topRight())
    track.setColorAt(0, QColor(*(c // 10 for c in rgb)))
    track.setColorAt(1, color)
    draw_percent_slider(p, SLIDER, (brightness - MIN_BRIGHTNESS) / (MAX_BRIGHTNESS - MIN_BRIGHTNESS) * SLIDER.width(),
                        brightness, icon=draw_sun, track=track, **slider_style)

    typing = digits is not None
    mono = font(14, mono=True)
    x = (SIZE[0] - (19 + text_width(mono, "#000000"))) / 2  # fixed, so the text does not move while typing
    draw_box(p, QRectF(x - 14, 356, SIZE[0] - 2 * (x - 14), 30), 8, white(22), white(150 if typing else 60))
    draw_dot(p, QPointF(x + 6, 371), 6, color)
    text = "#" + digits if typing else hex_of(rgb)
    draw_text(p, x + 19, 371, text, mono, white(230))
    if typing and len(digits) < 6:
        caret = x + 20 + text_width(mono, text)
        p.setPen(QPen(white(230), 1.5))
        p.drawLine(QPointF(caret, 363), QPointF(caret, 379))
    if swatches is None:
        hint = "No wallpaper scheme found"
        draw_text(p, (SIZE[0] - text_width(small, hint)) / 2, SWATCH_Y, hint, small, white(90))
    else:
        label = "Wallpaper"
        draw_text(p, SWATCH_X - 24 - text_width(small, label), SWATCH_Y, label, small, white(150))
        for each, center in zip(Role, swatch_centers()):
            draw_dot(p, center, SWATCH_R, QColor(*swatches[each]), QPen(white(255 if each == role else 60),
                                                                         3 if each == role else 1))
        bar = WALLPAPER_SATURATION_SLIDER
        track = QLinearGradient(bar.topLeft(), bar.topRight())
        track.setColorAt(0, white(255))
        track.setColorAt(1, QColor(*(hues or swatches)[role or Role.PRIMARY]))
        draw_percent_slider(p, bar, wallpaper_saturation / MAX_WALLPAPER_SATURATION * bar.width(),
                            wallpaper_saturation, icon=draw_wallpaper_saturation_icon, track=track, **slider_style)
    for above, hint in zip(HINT_YS, ("Use the wheel or type a code", "Enter to keep  ·  Esc to cancel")):
        draw_text(p, (SIZE[0] - text_width(small, hint)) / 2, height - above, hint, small, white(150))


class Wheel(QQuickPaintedItem):
    picked = Signal(object)
    dimmed = Signal(int)
    wallpaper_saturation_changed = Signal(int)  # its slider moved
    accepted = Signal()
    cancelled = Signal()
    rgb = DEFAULT_SOLID
    brightness = MAX_BRIGHTNESS
    wallpaper_saturation = MAX_WALLPAPER_SATURATION
    swatches = None  # {role: rgb} of the wallpaper scheme at the wallpaper saturation, or None without one
    hues = None  # the same at 100 %: the end of the wallpaper saturation slider's track
    role = None  # the chosen swatch; None once a color is picked any other way

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton)
        self._drag = None
        self._scroll = 0
        self._entry = HexEntry()

    def paint(self, p):
        draw_wheel_panel(p, self.rgb, self._entry.digits, self.brightness, self.swatches, self.role,
                         self.wallpaper_saturation, self.hues)

    def show_color(self, rgb, role=None):
        self.rgb, self.role = tuple(rgb), role
        self._entry.digits = None
        self.update()

    def show_swatches(self, swatches, hues=None):
        """New swatches, and `hues` when given; a chosen swatch takes its new color."""
        self.swatches = swatches
        if hues is not None:
            self.hues = hues
        if swatches is not None and self.role is not None:
            self.rgb = swatches[self.role]
        self.setHeight(panel_height(swatches))
        self.update()

    def show_wallpaper_saturation(self, percent):
        self.wallpaper_saturation = percent
        self.update()

    def show_brightness(self, percent):
        self.brightness = percent
        self.update()

    @Slot()
    def accept(self):
        self.accepted.emit()

    def _pick(self, position):
        self.show_color(color_at(position.x(), position.y()))
        self.picked.emit(self.rgb)

    def _dim(self, percent):
        self.show_brightness(clamp_brightness(percent))
        self.dimmed.emit(self.brightness)

    def _move_wallpaper_saturation(self, percent):
        self.show_wallpaper_saturation(clamp_wallpaper_saturation(percent))
        self.wallpaper_saturation_changed.emit(self.wallpaper_saturation)

    def mousePressEvent(self, event):
        offset = event.position() - CENTER
        self._drag = None
        role = swatch_at(event.position().x(), event.position().y()) if self.swatches else None
        if role is not None:
            self.show_color(self.swatches[role], role)
            self.picked.emit(self.rgb)
        elif math.hypot(offset.x(), offset.y()) <= WHEEL_R + 8:
            self._drag = self._pick
        elif SLIDER.adjusted(-12, -8, 12, 8).contains(event.position()):
            self._drag = lambda position: self._dim(brightness_at(position.x()))
        elif self.swatches and WALLPAPER_SATURATION_SLIDER.adjusted(-12, -8, 12, 8).contains(event.position()):
            self._drag = lambda position: self._move_wallpaper_saturation(wallpaper_saturation_at(position.x()))
        self.mouseMoveEvent(event)
        event.accept()  # clicks on the panel but off the wheel must not close it

    def mouseMoveEvent(self, event):
        if self._drag:
            self._drag(event.position())

    def mouseReleaseEvent(self, event):
        self._drag = None

    def wheelEvent(self, event):
        # One notch (120) is 5 %; touchpads send many small deltas, so keep the remainder.
        self._scroll += event.angleDelta().y()
        percent = int(self._scroll / 24)
        self._scroll -= percent * 24
        if percent:
            self._dim(self.brightness + percent)
        event.accept()

    def keyPressEvent(self, event):
        held = event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier
                                    | Qt.KeyboardModifier.MetaModifier)
        if event.key() == Qt.Key.Key_Escape:
            self.cancelled.emit()
        elif event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._enter()
        elif event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            up = event.key() == Qt.Key.Key_Up
            self._dim(self.brightness + (BRIGHTNESS_STEP if up else -BRIGHTNESS_STEP))
        elif event.key() == Qt.Key.Key_Backspace:
            self._entry.backspace(self.rgb)
            self._typed()
        elif event.matches(QKeySequence.StandardKey.Paste):
            self._entry.type(QGuiApplication.clipboard().text()[:64])
            self._typed()
        elif not held:  # the hotkey that opens the wheel contains a B
            self._entry.type(event.text())
            self._typed()

    def _typed(self):
        rgb = self._entry.color()
        if rgb:
            self.rgb, self.role = rgb, None
            self.picked.emit(rgb)
        self.update()

    def _enter(self):
        """Close, unless a code is half typed."""
        if self._entry.digits:
            rgb = self._entry.color(short=True)
            if rgb is None:
                return
            self.rgb, self.role = rgb, None
        self.accepted.emit()


class Picker(QObject):
    """on_pick(rgb), on_dim(percent) and on_wallpaper_saturation(percent, role of the chosen swatch or None) run
    live; on_accept(rgb, percent, role, wallpaper saturation) once on Enter, with the role of the chosen wallpaper
    swatch or None; on_cancel() once on Esc."""

    def __init__(self, on_pick, on_dim, on_wallpaper_saturation, on_accept, on_cancel, parent=None):
        super().__init__(parent)
        self._on_pick = on_pick
        self._on_accept = on_accept
        self._on_cancel = on_cancel
        qmlRegisterType(Wheel, "LegionKbdRgb", 1, 0, "Wheel")
        self._engine = QQmlApplicationEngine(self)
        self._window = load_window(self._engine, "picker.qml", "the color wheel window")
        self._wheel = self._window.findChild(Wheel, "wheel")
        self._wheel.picked.connect(on_pick)
        self._wheel.dimmed.connect(on_dim)
        self._wheel.wallpaper_saturation_changed.connect(lambda percent: on_wallpaper_saturation(percent,
                                                                                                 self._wheel.role))
        self._wheel.accepted.connect(self._accept)
        self._wheel.cancelled.connect(self._cancel)

    def is_open(self):
        return self._window.isVisible()

    def show_brightness(self, percent):
        self._wheel.show_brightness(percent)

    def show_swatches(self, swatches):
        self._wheel.show_swatches(swatches)

    def show_wallpaper_saturation(self, percent, swatches):
        """The wallpaper saturation changed some other way: move the slider and the swatches to it;
        a chosen swatch takes its new color, also on the keyboard."""
        self._wheel.show_wallpaper_saturation(percent)
        self._wheel.show_swatches(swatches)
        if self._wheel.role is not None:
            self._on_pick(self._wheel.rgb)

    def open(self, rgb, brightness, swatches=None, role=None, wallpaper_saturation=MAX_WALLPAPER_SATURATION,
             hues=None):
        """`swatches` is {role: rgb} of the wallpaper scheme at `wallpaper_saturation`, or None, and `hues` the same
        at 100 %; `role` marks the swatch already followed."""
        if self.is_open():
            return
        self._wheel.show_color(rgb, role if swatches else None)
        self._wheel.show_swatches(swatches, hues)
        self._wheel.show_brightness(brightness)
        self._wheel.show_wallpaper_saturation(wallpaper_saturation)
        self._window.setVisible(True)

    def close(self):
        self._window.setVisible(False)

    def _accept(self):
        self.close()
        self._on_accept(self._wheel.rgb, self._wheel.brightness, self._wheel.role, self._wheel.wallpaper_saturation)

    def _cancel(self):
        self.close()
        self._on_cancel()
