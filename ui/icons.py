"""Vector icons drawn with QPainter. Package ui, file icons.py.

The main window rail and the menus share these glyphs. Every icon is a
simple line drawing on a transparent 32 px canvas, so no icon font or
extra dependency is needed and the rendering is deterministic, which
matters for the offscreen screenshots in make_shots.py.

Call icon(name) anywhere, the result is cached per name. Unknown names
fall back to the circle glyph instead of raising.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)

CANVAS = 32
LINE = QColor(72, 76, 84)
ACCENT = QColor(0, 128, 192)
PAPER = QColor(255, 255, 255)

_cache: dict[str, QIcon] = {}


def _begin():
    pm = QPixmap(CANVAS, CANVAS)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(LINE, 2.0)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    return pm, p


def _dot(p, x, y, radius=2.0, color=None):
    color = color or LINE
    pen = p.pen()
    pen.setColor(color)
    p.setPen(pen)
    p.setBrush(QBrush(color))
    p.drawEllipse(QPointF(x, y), radius, radius)
    p.setBrush(Qt.BrushStyle.NoBrush)


def _accent_pen(p, dashed=False):
    pen = p.pen()
    pen.setColor(ACCENT)
    if dashed:
        pen.setStyle(Qt.PenStyle.DashLine)
    p.setPen(pen)
    return pen


def _folder(p):
    p.drawRoundedRect(QRectF(4, 12, 24, 15), 2, 2)
    path = QPainterPath()
    path.moveTo(4, 12)
    path.lineTo(4, 8)
    path.lineTo(12, 8)
    path.lineTo(15, 12)
    p.drawPath(path)


def _load(p):
    p.drawLine(QPointF(16, 5), QPointF(16, 19))
    p.drawLine(QPointF(11, 14), QPointF(16, 19))
    p.drawLine(QPointF(21, 14), QPointF(16, 19))
    path = QPainterPath()
    path.moveTo(6, 22)
    path.lineTo(6, 27)
    path.lineTo(26, 27)
    path.lineTo(26, 22)
    p.drawPath(path)


def _trash(p):
    p.drawLine(QPointF(7, 10), QPointF(25, 10))
    lid = QPainterPath()
    lid.moveTo(13, 10)
    lid.lineTo(13, 6)
    lid.lineTo(19, 6)
    lid.lineTo(19, 10)
    p.drawPath(lid)
    body = QPainterPath()
    body.moveTo(9, 10)
    body.lineTo(10.5, 27)
    body.lineTo(21.5, 27)
    body.lineTo(23, 10)
    p.drawPath(body)
    for x in (14, 18):
        p.drawLine(QPointF(x, 14), QPointF(x, 23))


def _disk(p):
    p.drawRoundedRect(QRectF(6, 6, 20, 20), 2, 2)
    p.drawRect(QRectF(11, 17, 10, 7))
    _dot(p, 22, 10, 1.6)


def _disks(p):
    p.drawRoundedRect(QRectF(4, 4, 17, 17), 2, 2)
    _accent_pen(p)
    p.drawRoundedRect(QRectF(12, 12, 16, 16), 2, 2)


def _bars(p):
    p.drawRect(QRectF(6, 17, 5, 9))
    p.drawRect(QRectF(14, 8, 5, 18))
    p.drawRect(QRectF(22, 13, 5, 13))


def _grid(p):
    p.drawRect(QRectF(5, 5, 22, 22))
    for pos in (12.3, 19.7):
        p.drawLine(QPointF(pos, 5), QPointF(pos, 27))
        p.drawLine(QPointF(5, pos), QPointF(27, pos))
    _accent_pen(p, dashed=True)
    p.drawLine(QPointF(13.5, 16), QPointF(18.5, 16))


def _scatter(p):
    for x, y in ((9, 21), (13, 24), (17, 19), (21, 23)):
        _dot(p, x, y, 1.8)
    _accent_pen(p)
    p.drawEllipse(QPointF(24, 9), 3.4, 3.4)


def _compare(p):
    p.drawRect(QRectF(6, 9, 7, 17))
    p.drawRect(QRectF(19, 14, 7, 12))
    _accent_pen(p)
    p.drawLine(QPointF(14, 18), QPointF(18, 18))
    p.drawLine(QPointF(16, 16), QPointF(18, 18))
    p.drawLine(QPointF(16, 20), QPointF(18, 18))


def _search(p):
    p.drawEllipse(QRectF(7, 7, 13, 13))
    p.drawLine(QPointF(18, 18), QPointF(26, 26))


def _circle(p):
    p.drawEllipse(QRectF(6, 6, 20, 20))
    _dot(p, 16, 16, 2.2, ACCENT)


def _curve(p):
    path = QPainterPath()
    path.moveTo(4, 24)
    path.cubicTo(11, 24, 10, 8, 16, 8)
    path.cubicTo(22, 8, 21, 24, 28, 14)
    p.drawPath(path)
    _dot(p, 19, 20, 2.2, ACCENT)


def _rows(p):
    p.drawLine(QPointF(6, 9), QPointF(26, 9))
    p.drawLine(QPointF(6, 16), QPointF(13, 16))
    p.drawLine(QPointF(19, 16), QPointF(26, 16))
    p.drawLine(QPointF(6, 23), QPointF(26, 23))
    _accent_pen(p, dashed=True)
    p.drawLine(QPointF(13, 16), QPointF(19, 16))


def _sliders(p):
    for y, x in ((9, 12), (16, 21), (23, 15)):
        p.drawLine(QPointF(6, y), QPointF(26, y))
        pen = p.pen()
        p.setBrush(QBrush(PAPER))
        p.drawEllipse(QPointF(x, y), 2.6, 2.6)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(pen)


def _cross(p):
    p.drawEllipse(QRectF(6, 6, 20, 20))
    _accent_pen(p)
    p.drawLine(QPointF(12, 12), QPointF(20, 20))
    p.drawLine(QPointF(20, 12), QPointF(12, 20))


def _globe(p):
    p.drawEllipse(QRectF(6, 6, 20, 20))
    p.drawEllipse(QRectF(12, 6, 8, 20))
    p.drawLine(QPointF(6, 16), QPointF(26, 16))


GLYPHS = {
    "folder": _folder,
    "load": _load,
    "trash": _trash,
    "disk": _disk,
    "disks": _disks,
    "bars": _bars,
    "grid": _grid,
    "scatter": _scatter,
    "compare": _compare,
    "search": _search,
    "circle": _circle,
    "curve": _curve,
    "rows": _rows,
    "sliders": _sliders,
    "cross": _cross,
    "globe": _globe,
}


def icon(name: str) -> QIcon:
    """QIcon for a glyph name, cached."""
    if name not in _cache:
        pm, painter = _begin()
        GLYPHS.get(name, _circle)(painter)
        painter.end()
        _cache[name] = QIcon(pm)
    return _cache[name]


def icon_size() -> QSize:
    return QSize(CANVAS, CANVAS)
