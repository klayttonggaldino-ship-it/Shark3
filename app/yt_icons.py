"""Ícones vetoriais desenhados em QPainter para a área YouTube.

Mantidos num módulo próprio para serem usados tanto pela página (youtube.py)
quanto pelo player (yt_player.py) sem import circular.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF


def _fill_poly(p: QPainter, points) -> None:
    poly = QPolygonF()
    for x, y in points:
        poly.append(QPointF(x, y))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(p.brush())
    p.drawPolygon(poly)


def draw_icon(p: QPainter, name: str, color: str) -> None:
    pen = QPen(QColor(color), 1.6)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    solid = QColor(color)

    if name == "home":
        path = QPainterPath()
        path.moveTo(3, 8.2)
        path.lineTo(9, 3.2)
        path.lineTo(15, 8.2)
        path.lineTo(15, 15)
        path.lineTo(11, 15)
        path.lineTo(11, 10.8)
        path.lineTo(7, 10.8)
        path.lineTo(7, 15)
        path.lineTo(3, 15)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "music":
        p.drawLine(11.2, 4.2, 11.2, 13.0)
        p.drawLine(11.2, 4.2, 15.2, 5.2)
        p.drawEllipse(6.8, 11.8, 4.4, 4.0)
    elif name == "library":
        p.drawRoundedRect(2.8, 4.0, 4.6, 11.4, 1.0, 1.0)
        p.drawLine(10.2, 4.4, 15.2, 4.4)
        p.drawLine(10.2, 7.6, 15.2, 7.6)
        p.drawLine(10.2, 10.8, 14.2, 10.8)
    elif name == "history":
        p.drawArc(3.0, 3.0, 12.0, 12.0, 40 * 16, 285 * 16)
        p.drawLine(9, 2.6, 9, 6.2)
        p.drawLine(9, 2.6, 6.2, 5.0)
    elif name == "download":
        p.drawLine(9, 3.0, 9, 11.4)
        p.drawLine(5.0, 7.8, 9, 11.8)
        p.drawLine(13.0, 7.8, 9, 11.8)
        p.drawLine(3.0, 14.2, 15.0, 14.2)
    elif name == "settings":
        p.drawEllipse(6.0, 6.0, 6.0, 6.0)
        for x1, y1, x2, y2 in ((9, 1.8, 9, 4.2), (9, 13.8, 9, 16.2), (1.8, 9, 4.2, 9), (13.8, 9, 16.2, 9),
                               (3.9, 3.9, 5.6, 5.6), (12.4, 12.4, 14.1, 14.1),
                               (14.1, 3.9, 12.4, 5.6), (5.6, 12.4, 3.9, 14.1)):
            p.drawLine(x1, y1, x2, y2)
    elif name == "star":
        points = []
        for i in range(10):
            angle = -math.pi / 2 + i * math.pi / 5
            radius = 6.8 if i % 2 == 0 else 3.0
            points.append((9 + radius * math.cos(angle), 9 + radius * math.sin(angle)))
        p.setBrush(solid)
        _fill_poly(p, points)
        p.setBrush(Qt.BrushStyle.NoBrush)
    elif name == "trend":
        path = QPainterPath()
        path.moveTo(2.8, 13.2)
        path.lineTo(6.8, 9.0)
        path.lineTo(9.8, 11.2)
        path.lineTo(15.0, 5.4)
        p.drawPath(path)
        p.drawLine(12.2, 5.4, 15.0, 5.4)
        p.drawLine(15.0, 5.4, 15.0, 8.2)
    elif name == "account":
        p.drawEllipse(5.4, 2.8, 7.2, 7.0)
        path = QPainterPath()
        path.moveTo(3.0, 15.6)
        path.quadTo(9.0, 9.6, 15.0, 15.6)
        p.drawPath(path)
    elif name == "search":
        p.drawEllipse(3.2, 3.2, 8.6, 8.6)
        p.drawLine(10.4, 10.4, 14.6, 14.6)
    elif name == "filter":
        path = QPainterPath()
        path.moveTo(2.4, 4.0)
        path.lineTo(15.6, 4.0)
        path.lineTo(10.5, 9.8)
        path.lineTo(10.5, 14.8)
        path.lineTo(7.5, 12.9)
        path.lineTo(7.5, 9.8)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "external":
        p.drawLine(6.0, 12.0, 14.0, 4.0)
        p.drawLine(8.0, 4.0, 14.0, 4.0)
        p.drawLine(14.0, 4.0, 14.0, 10.0)
        p.drawRoundedRect(3.0, 7.0, 7.0, 8.0, 1.2, 1.2)
    elif name == "hamburger":
        for y in (4.6, 9.0, 13.4):
            p.drawLine(3.0, y, 15.0, y)
    elif name == "back":
        p.drawLine(14.4, 9.0, 4.0, 9.0)
        p.drawLine(4.0, 9.0, 8.2, 4.8)
        p.drawLine(4.0, 9.0, 8.2, 13.2)
    elif name == "play":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(solid)
        _fill_poly(p, [(6.0, 4.0), (14.0, 9.0), (6.0, 14.0)])
        p.setBrush(Qt.BrushStyle.NoBrush)
    elif name == "pause":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(solid)
        p.drawRoundedRect(QRectF(5.0, 3.8, 2.9, 10.4), 1.0, 1.0)
        p.drawRoundedRect(QRectF(10.1, 3.8, 2.9, 10.4), 1.0, 1.0)
        p.setBrush(Qt.BrushStyle.NoBrush)
    elif name == "prev":
        p.setPen(QPen(QColor(color), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(solid)
        _fill_poly(p, [(14.2, 3.8), (6.6, 9.0), (14.2, 14.2)])
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(4.0, 3.8, 1.9, 10.4), 0.9, 0.9)
        p.setBrush(Qt.BrushStyle.NoBrush)
    elif name == "next":
        p.setPen(QPen(QColor(color), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(solid)
        _fill_poly(p, [(3.8, 3.8), (11.4, 9.0), (3.8, 14.2)])
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(12.1, 3.8, 1.9, 10.4), 0.9, 0.9)
        p.setBrush(Qt.BrushStyle.NoBrush)
    elif name == "shuffle":
        p.drawLine(2.8, 5.2, 7.0, 5.2)
        p.drawLine(7.0, 5.2, 11.0, 12.8)
        p.drawLine(11.0, 12.8, 15.2, 12.8)
        p.drawLine(13.2, 10.8, 15.2, 12.8)
        p.drawLine(13.2, 14.8, 15.2, 12.8)
        p.drawLine(2.8, 12.8, 7.0, 12.8)
        p.drawLine(7.0, 12.8, 11.0, 5.2)
        p.drawLine(11.0, 5.2, 15.2, 5.2)
        p.drawLine(13.2, 3.2, 15.2, 5.2)
        p.drawLine(13.2, 7.2, 15.2, 5.2)
    elif name in ("repeat", "repeat_one"):
        path = QPainterPath()
        path.moveTo(4.8, 8.4)
        path.lineTo(4.8, 6.6)
        path.lineTo(13.2, 6.6)
        p.drawPath(path)
        p.drawLine(11.3, 4.7, 13.2, 6.6)
        p.drawLine(11.3, 8.5, 13.2, 6.6)
        path = QPainterPath()
        path.moveTo(13.2, 9.6)
        path.lineTo(13.2, 11.4)
        path.lineTo(4.8, 11.4)
        p.drawPath(path)
        p.drawLine(6.7, 9.5, 4.8, 11.4)
        p.drawLine(6.7, 13.3, 4.8, 11.4)
        if name == "repeat_one":
            p.drawLine(8.7, 8.6, 9.5, 7.9)
            p.drawLine(9.5, 7.9, 9.5, 10.6)
            p.drawLine(8.5, 10.6, 10.5, 10.6)
    elif name == "equalizer":
        p.setPen(QPen(QColor(color), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(4.6, 6.6, 4.6, 11.4)
        p.drawLine(9.0, 3.6, 9.0, 14.4)
        p.drawLine(13.4, 7.4, 13.4, 10.6)
    elif name == "queue":
        for y in (5.2, 9.0, 12.8):
            p.drawLine(3.0, y, 10.6, y)
        p.drawLine(13.0, 6.0, 15.6, 8.4)
        p.drawLine(15.6, 8.4, 13.0, 10.8)
    elif name == "lyrics":
        p.drawRoundedRect(2.8, 3.6, 12.4, 10.8, 2.0, 2.0)
        p.drawLine(5.6, 7.2, 12.4, 7.2)
        p.drawLine(5.6, 10.2, 10.2, 10.2)
    elif name == "fullscreen":
        for pts in (((3.0, 6.6), (3.0, 3.0), (6.6, 3.0)), ((11.4, 3.0), (15.0, 3.0), (15.0, 6.6)),
                    ((15.0, 11.4), (15.0, 15.0), (11.4, 15.0)), ((6.6, 15.0), (3.0, 15.0), (3.0, 11.4))):
            path = QPainterPath()
            path.moveTo(*pts[0])
            path.lineTo(*pts[1])
            path.lineTo(*pts[2])
            p.drawPath(path)
    elif name == "chevron_down":
        p.drawLine(4.8, 7.0, 9.0, 11.2)
        p.drawLine(9.0, 11.2, 13.2, 7.0)
    elif name == "chevron_up":
        p.drawLine(4.8, 11.0, 9.0, 6.8)
        p.drawLine(9.0, 6.8, 13.2, 11.0)
    elif name == "timer":
        p.drawEllipse(QRectF(3.4, 4.2, 11.2, 11.2))
        p.drawLine(7.4, 2.2, 10.6, 2.2)
        p.drawLine(9.0, 2.2, 9.0, 4.2)
        p.drawLine(9.0, 7.0, 9.0, 10.1)
        p.drawLine(9.0, 10.1, 11.2, 11.2)
    elif name == "volume":
        p.setBrush(solid)
        _fill_poly(p, [(2.8, 7.2), (5.4, 7.2), (8.4, 4.4), (8.4, 13.6), (5.4, 10.8), (2.8, 10.8)])
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(7.4, 6.2, 4.6, 5.6), -55 * 16, 110 * 16)
        p.drawArc(QRectF(7.4, 4.2, 7.6, 9.6), -55 * 16, 110 * 16)
    elif name == "mute":
        p.setBrush(solid)
        _fill_poly(p, [(2.8, 7.2), (5.4, 7.2), (8.4, 4.4), (8.4, 13.6), (5.4, 10.8), (2.8, 10.8)])
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(10.8, 6.8, 14.8, 10.8)
        p.drawLine(14.8, 6.8, 10.8, 10.8)
    elif name == "video":
        p.drawRoundedRect(2.4, 4.2, 13.2, 9.6, 2.0, 2.0)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(solid)
        _fill_poly(p, [(7.4, 6.6), (11.6, 9.0), (7.4, 11.4)])
        p.setBrush(Qt.BrushStyle.NoBrush)
    elif name == "check":
        p.drawLine(4.0, 9.4, 7.4, 12.6)
        p.drawLine(7.4, 12.6, 14.0, 5.6)
    elif name == "close":
        p.drawLine(4.6, 4.6, 13.4, 13.4)
        p.drawLine(13.4, 4.6, 4.6, 13.4)
    elif name == "more":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(solid)
        for cy in (4.4, 9.0, 13.6):
            p.drawEllipse(QPointF(9.0, cy), 1.25, 1.25)
        p.setBrush(Qt.BrushStyle.NoBrush)


def make_icon(name: str, color: str = "#b8b8b8", on_color: str = "#c9a6ff", size: int = 20) -> QIcon:
    icon = QIcon()
    for state, tint in ((QIcon.State.Off, color), (QIcon.State.On, on_color)):
        scale = 2
        pm = QPixmap(size * scale, size * scale)
        pm.setDevicePixelRatio(scale)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.scale(size / 18, size / 18)
        draw_icon(p, name, tint)
        p.end()
        icon.addPixmap(pm, QIcon.Mode.Normal, state)
        icon.addPixmap(pm, QIcon.Mode.Active, state)
    return icon


def make_pixmap(name: str, color: str, size: int = 18) -> QPixmap:
    scale = 2
    pm = QPixmap(size * scale, size * scale)
    pm.setDevicePixelRatio(scale)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size / 18, size / 18)
    draw_icon(p, name, color)
    p.end()
    return pm
