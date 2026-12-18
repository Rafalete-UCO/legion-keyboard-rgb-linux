"""Color wheel: hue around the circle, saturation from the white center to the edge."""
import math
from pathlib import Path

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, QUrl, Signal, Slot
from PySide6.QtGui import QColor, QConicalGradient, QLinearGradient, QPainter, QPen, QRadialGradient
from PySide6.QtQml import QQmlApplicationEngine, qmlRegisterType
from PySide6.QtQuick import QQuickPaintedItem

from .model import DEFAULT_SOLID, hex_of, hsv, hue_sat_of
from .osd import draw_box, draw_dot, draw_text, font, text_width, white

SIZE = (320, 392)
CENTER, WHEEL_R = QPointF(160, 174), 124


def color_at(x, y):
    """Color under a point of the panel; points outside the wheel clamp to its edge."""
    dx, dy = x - CENTER.x(), CENTER.y() - y
    return hsv(math.degrees(math.atan2(dy, dx)), min(1.0, math.hypot(dx, dy) / WHEEL_R))


def point_of(rgb):
    hue, sat = hue_sat_of(rgb)
    angle = math.radians(hue)
    return CENTER + QPointF(math.cos(angle), -math.sin(angle)) * (sat * WHEEL_R)


def draw_wheel_panel(p, rgb):
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    panel = QRectF(0.5, 0.5, SIZE[0] - 1, SIZE[1] - 1)
    background = QLinearGradient(panel.topLeft(), panel.bottomLeft())
    background.setColorAt(0, QColor(32, 32, 40, 245))
    background.setColorAt(1, QColor(20, 20, 26, 245))
    draw_box(p, panel, 20, background, white(40))
    draw_text(p, 18, 22, "KEYBOARD COLOR", font(12, bold=True), white(150))

    hues = QConicalGradient(CENTER, 0)
    for i in range(7):
        hues.setColorAt(i / 6, QColor(*hsv(i * 60)))
    draw_dot(p, CENTER, WHEEL_R, hues)
    fade = QRadialGradient(CENTER, WHEEL_R)
    fade.setColorAt(0, white(255))
    fade.setColorAt(1, white(0))
    draw_dot(p, CENTER, WHEEL_R, fade)

    at, color = point_of(rgb), QColor(*rgb)
    draw_dot(p, at + QPointF(0, 2), 12, QColor(0, 0, 0, 90))
    draw_dot(p, at, 11, color, QPen(white(255), 3))
    draw_dot(p, at, 13, Qt.BrushStyle.NoBrush, QPen(QColor(0, 0, 0, 120), 1))

    mono, text = font(14, mono=True), hex_of(rgb)
    x = (SIZE[0] - (19 + text_width(mono, text))) / 2
    draw_dot(p, QPointF(x + 6, 330), 6, color)
    draw_text(p, x + 19, 330, text, mono, white(200))
    small, hint = font(13), "Click outside to keep  ·  Esc to cancel"
    draw_text(p, (SIZE[0] - text_width(small, hint)) / 2, 362, hint, small, white(150))


class Wheel(QQuickPaintedItem):
    picked = Signal(object)
    accepted = Signal()
    cancelled = Signal()
    rgb = DEFAULT_SOLID

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton)
        self._dragging = False

    def paint(self, p):
        draw_wheel_panel(p, self.rgb)

    def show_color(self, rgb):
        self.rgb = tuple(rgb)
        self.update()

    @Slot()
    def accept(self):
        self.accepted.emit()

    def _pick(self, position):
        self.show_color(color_at(position.x(), position.y()))
        self.picked.emit(self.rgb)

    def mousePressEvent(self, event):
        offset = event.position() - CENTER
        self._dragging = math.hypot(offset.x(), offset.y()) <= WHEEL_R + 8
        if self._dragging:
            self._pick(event.position())
        event.accept()  # clicks on the panel but off the wheel must not close it

    def mouseMoveEvent(self, event):
        if self._dragging:
            self._pick(event.position())

    def mouseReleaseEvent(self, event):
        self._dragging = False

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.cancelled.emit()
        elif event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.accepted.emit()


class Picker(QObject):
    """on_pick(rgb) runs live while dragging, on_close(rgb) once with the final color."""

    def __init__(self, on_pick, on_close, parent=None):
        super().__init__(parent)
        self._on_close = on_close
        self._original = DEFAULT_SOLID
        qmlRegisterType(Wheel, "LegionKbdRgb", 1, 0, "Wheel")
        self._engine = QQmlApplicationEngine(self)
        self._engine.load(QUrl.fromLocalFile(str(Path(__file__).with_name("picker.qml"))))
        if not self._engine.rootObjects():
            raise RuntimeError("could not create the color wheel window")
        self._window = self._engine.rootObjects()[0]
        self._wheel = self._window.findChild(Wheel, "wheel")
        self._wheel.picked.connect(on_pick)
        self._wheel.accepted.connect(lambda: self._finish(self._wheel.rgb))
        self._wheel.cancelled.connect(lambda: self._finish(self._original))

    def open(self, rgb):
        if self._window.isVisible():
            return
        self._original = tuple(rgb)
        self._wheel.show_color(rgb)
        self._window.setVisible(True)

    def close(self):
        self._window.setVisible(False)

    def _finish(self, rgb):
        self.close()
        self._on_close(rgb)
