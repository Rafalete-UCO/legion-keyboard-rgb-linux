"""Drawing primitives shared by the OSD and the color wheel, so both look like one app."""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QLinearGradient, QPen

from .model import hsv

HUE_STOPS = 7  # hue every 60 degrees, red back to red


def white(alpha):
    return QColor(255, 255, 255, alpha)


def font(px, bold=False, mono=False):
    f = QFont("monospace" if mono else "Noto Sans")
    f.setPixelSize(px)
    f.setWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Normal)
    return f


def text_width(f, text):
    return QFontMetricsF(f).horizontalAdvance(text)


def draw_box(p, rect, radius, brush, border):
    p.setPen(QPen(border, 1) if border else Qt.PenStyle.NoPen)
    p.setBrush(brush)
    p.drawRoundedRect(rect, radius, radius)


def draw_text(p, x, center_y, text, f, color):
    fm = QFontMetricsF(f)
    p.setFont(f)
    p.setPen(color)
    p.drawText(QPointF(x, center_y + (fm.ascent() - fm.descent()) / 2), text)


def draw_dot(p, center, radius, brush, pen=None):
    p.setPen(pen or Qt.PenStyle.NoPen)
    p.setBrush(brush)
    p.drawEllipse(center, radius, radius)


def draw_sun(p, center, color):
    draw_dot(p, center, 2.8, color)
    p.setPen(QPen(color, 1.3))
    for i in range(8):
        ray = QPointF(math.cos(i * math.pi / 4), math.sin(i * math.pi / 4))
        p.drawLine(center + ray * 4.6, center + ray * 6.4)


def draw_saturation_icon(p, center, color):
    """A ring, half filled: from white to the color."""
    draw_dot(p, center, 5.5, Qt.BrushStyle.NoBrush, QPen(color, 1.3))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(color)
    p.drawPie(QRectF(center.x() - 5.5, center.y() - 5.5, 11, 11), 90 * 16, -180 * 16)


def draw_panel_background(p, rect, radius, alpha):
    """The dark rounded panel; `alpha` is how see-through it is (OSD and wheel differ)."""
    background = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    background.setColorAt(0, QColor(32, 32, 40, alpha))
    background.setColorAt(1, QColor(20, 20, 26, alpha))
    draw_box(p, rect, radius, background, white(40))


def add_hue_stops(gradient, phase=0.0, alpha=255):
    """Fill `gradient` with the hue circle, rotated by `phase` degrees."""
    for i in range(HUE_STOPS):
        gradient.setColorAt(i / (HUE_STOPS - 1), QColor(*hsv(i * 60 + phase), alpha))
    return gradient


def hue_gradient(rect, phase=0.0, alpha=255):
    """Left-to-right hue gradient."""
    return add_hue_stops(QLinearGradient(rect.topLeft(), rect.topRight()), phase, alpha)


def draw_marker(p, center, radius, brush, ring, shadow_radius=None):
    """A round handle with a soft shadow below it."""
    draw_dot(p, QPointF(center.x(), center.y() + 2), shadow_radius or radius, QColor(0, 0, 0, 90))
    draw_dot(p, center, radius, brush, ring)


def _draw_brightness_frame(p, bar, percent, sun_gap, right, text_font, text_color, radius, track, border,
                           icon=draw_sun):
    """The parts both brightness controls share: icon (the sun), track and the "NN%" ending at x=`right`."""
    mid = bar.center().y()
    icon(p, QPointF(bar.x() - sun_gap, mid), white(150))
    draw_box(p, bar, radius, track, border)
    value = f"{percent}%"
    draw_text(p, right - text_width(text_font, value), mid, value, text_font, text_color)


def draw_brightness_meter(p, bar, length, percent, *, sun_gap, right, text_font, text_color, radius, track, fill):
    """Read-only brightness: the level is a filled bar `length` pixels long."""
    _draw_brightness_frame(p, bar, percent, sun_gap, right, text_font, text_color, radius, track, None)
    draw_box(p, QRectF(bar.x(), bar.y(), length, bar.height()), radius, fill, None)


def draw_brightness_slider(p, bar, length, percent, *, sun_gap, right, text_font, text_color, radius, track, border,
                           icon=draw_sun):
    """Draggable brightness, or anything in percent drawn like it with another `icon`:
    a handle sits `length` pixels along the track."""
    _draw_brightness_frame(p, bar, percent, sun_gap, right, text_font, text_color, radius, track, border, icon)
    draw_marker(p, QPointF(bar.x() + length, bar.center().y()), 9, QColor(236, 238, 242),
                QPen(QColor(150, 154, 164), 1.5))
