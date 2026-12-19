"""Widgets internos do player (forma de onda, sliders, linhas da fila)."""
from __future__ import annotations

import math
import random

import shiboken6
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (QColor, QDesktopServices, QFont, QFontMetrics, QGuiApplication, QPainter, QPainterPath,
                           QPen, QPixmap, QPalette)
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QMenu, QSizePolicy, QSlider, QStyle, QToolButton, QVBoxLayout,
                               QWidget)

from .i18n import tr
from .yt_icons import make_icon
from .yt_util import fmt_seconds

QUALITIES = [("audio", "Só áudio"), ("auto", "Automática"), ("2160", "2160p"), ("1440", "1440p"),
             ("1080", "1080p"), ("720", "720p"), ("480", "480p"), ("360", "360p"), ("240", "240p")]


class ElidedLabel(QLabel):
    """QLabel de uma linha que elide o texto com '…'."""

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setPen(self.palette().color(QPalette.ColorRole.WindowText))
        p.setFont(self.font())
        text = QFontMetrics(self.font()).elidedText(self.text(), Qt.TextElideMode.ElideRight, self.width())
        p.drawText(self.rect(), self.alignment(), text)
        p.end()


class ArtView(QWidget):
    clicked = Signal()

    def __init__(self, width: int = 336, height: int = 189, radius: int = 12, parent=None):
        super().__init__(parent)
        self.setFixedSize(width, height)
        self.radius = radius
        self._pixmap: QPixmap | None = None
        self.interactive = False

    def set_pixmap(self, pm: QPixmap | None) -> None:
        self._pixmap = pm
        self.update()

    def mouseReleaseEvent(self, event) -> None:
        if self.interactive and event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect()
        path = QPainterPath()
        path.addRoundedRect(QRectF(rect), self.radius, self.radius)
        p.setClipPath(path)
        if self._pixmap is None or self._pixmap.isNull():
            p.fillRect(rect, QColor("#242424"))
            p.setPen(QColor("#4a4a4a"))
            p.setFont(QFont("Segoe UI Symbol", 26))
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, "♪")
        else:
            pm = self._pixmap.scaled(rect.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                     Qt.TransformationMode.SmoothTransformation)
            p.drawPixmap((rect.width() - pm.width()) // 2, (rect.height() - pm.height()) // 2, pm)
        p.end()


class SeekSlider(QSlider):
    """Slider com clique-e-arraste em qualquer ponto da trilha."""

    def __init__(self, parent=None):
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.setRange(0, 1000)
        self.setObjectName("ytSeek")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(22)
        self._dragging = False

    def _value_at(self, x: float) -> int:
        span = max(1, self.width())
        return QStyle.sliderValueFromPosition(self.minimum(), self.maximum(), int(x), span)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self.setSliderDown(True)
            value = self._value_at(event.position().x())
            self.setValue(value)
            self.sliderPressed.emit()
            self.sliderMoved.emit(value)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._dragging:
            value = self._value_at(event.position().x())
            self.setValue(value)
            self.sliderMoved.emit(value)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if self._dragging and event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False
            self.setSliderDown(False)
            self.sliderReleased.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)


# --------------------------------------------------------------------------- forma de onda
class WaveformWidget(QWidget):
    seekRequested = Signal(float)  # 0..1

    def __init__(self, parent=None):
        super().__init__(parent)
        self.progress = 0.0
        self.playing = False
        self._bars: list[float] = []
        self._phase = 0.0
        self._seed = 7
        self._dragging = False
        self.setMinimumHeight(210)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._tick)
        self.set_seed("shark3")

    def set_seed(self, seed: str) -> None:
        self._seed = sum((i + 1) * ord(c) for i, c in enumerate(seed or "shark3"))
        rng = random.Random(self._seed)
        n = 56
        bars = [0.26 + 0.74 * rng.random() for _ in range(n)]
        for _ in range(2):
            bars = [(bars[max(0, i - 1)] + 2 * bars[i] + bars[min(n - 1, i + 1)]) / 4 for i in range(n)]
        self._bars = bars
        self.update()

    def set_progress(self, ratio: float) -> None:
        ratio = max(0.0, min(1.0, float(ratio)))
        if abs(ratio - self.progress) > 1e-4:
            self.progress = ratio
            self.update()

    def set_playing(self, playing: bool) -> None:
        self.playing = bool(playing)
        if self.playing:
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()
        self.update()

    def _tick(self) -> None:
        self._phase += 0.24
        self.update()

    def _seek_to(self, x: float) -> None:
        ratio = max(0.0, min(1.0, x / max(1, self.width())))
        self.progress = ratio
        self.seekRequested.emit(ratio)
        self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._seek_to(event.position().x())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._dragging:
            self._seek_to(event.position().x())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if self._dragging and event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        if w <= 0 or h <= 0:
            return
        bars = self._bars or [0.4]
        n = len(bars)
        spacing = w / n
        bar_w = max(2.5, min(6.0, spacing * 0.34))
        cy = h / 2
        max_h = h * 0.86
        p.setPen(Qt.PenStyle.NoPen)
        for i, amp in enumerate(bars):
            pos = (i + 0.5) / n
            energy = amp
            if self.playing:
                dist = abs(pos - self.progress)
                near = max(0.0, 1.0 - dist / 0.14)
                if near > 0:
                    wave = math.sin(self._phase * 2.2 + i * 0.7 + self._seed * 0.01)
                    energy = amp * (1.0 + 0.32 * near * wave)
            bh = max(4.0, min(max_h, energy * max_h * 0.56))
            x = i * spacing + (spacing - bar_w) / 2
            played = pos <= self.progress
            color = QColor(255, 255, 255, 240 if played else 110)
            p.setBrush(color)
            p.drawRoundedRect(QRectF(x, cy - bh / 2, bar_w, bh), bar_w / 2, bar_w / 2)
        # linha do playhead
        x = self.progress * w
        line_h = max_h * 0.62
        pen = QPen(QColor(255, 255, 255, 250), 3.0)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawLine(QPointF(x, cy - line_h / 2), QPointF(x, cy + line_h / 2))
        p.end()


class AudioStage(QWidget):
    prevClicked = Signal()
    nextClicked = Signal()
    playClicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.wave = WaveformWidget(self)
        self.prev = self._button("prev", 44, tr("Anterior"))
        self.play = self._button("play", 60, tr("Reproduzir"), big=True)
        self.next = self._button("next", 44, tr("Próxima"))
        self.prev.clicked.connect(self.prevClicked)
        self.play.clicked.connect(self.playClicked)
        self.next.clicked.connect(self.nextClicked)

    def _button(self, name: str, size: int, tip: str, big: bool = False) -> QToolButton:
        button = QToolButton(self)
        button.setObjectName("ytPlayBig" if big else "ytPlaySmall")
        button.setIcon(make_icon(name, "#ffffff", "#ffffff", size=size))
        button.setIconSize(QSize(size, size))
        button.setFixedSize(size, size)
        button.setToolTip(tip)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        return button

    def set_play_icon(self, name: str) -> None:
        self.play.setIcon(make_icon(name, "#ffffff", "#ffffff", size=60))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.wave.setGeometry(self.rect())
        cx, cy = self.width() // 2, self.height() // 2
        self.play.move(cx - self.play.width() // 2, cy - self.play.height() // 2)
        self.prev.move(cx - 34 - self.prev.width(), cy - self.prev.height() // 2)
        self.next.move(cx + 34, cy - self.next.height() // 2)


# --------------------------------------------------------------------------- fila
class QueueRow(QWidget):
    clicked = Signal(int)
    downloadRequested = Signal(object)

    def __init__(self, index: int, item, current: bool, loader, parent=None):
        super().__init__(parent)
        self.index = index
        self.item = item
        self.setObjectName("ytQueueRow")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(62)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 6, 6, 6)
        lay.setSpacing(10)

        self.marker = QLabel()
        self.marker.setFixedWidth(18)
        self.marker.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.marker.setPixmap(make_icon("equalizer", "#7b2cbf" if current else "#555555",
                                        "#7b2cbf", size=16).pixmap(16, 16))
        self.marker.setVisible(current)
        lay.addWidget(self.marker)

        thumb_w = ArtView(48, 48, 8)
        thumb_w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        lay.addWidget(thumb_w)
        if getattr(item, "thumb", ""):
            url = item.thumb
            loader.request(url, lambda pm, w=thumb_w: shiboken6.isValid(w) and w.set_pixmap(pm))

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(1)
        title = ElidedLabel(str(getattr(item, "title", "")))
        title.setObjectName("ytQueueTitleCurrent" if current else "ytQueueTitle")
        title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        sub_bits = []
        dur = fmt_seconds(getattr(item, "duration", 0))
        if dur:
            sub_bits.append(dur)
        channel = str(getattr(item, "channel", "") or "")
        if channel:
            sub_bits.append(channel)
        sub = ElidedLabel(" · ".join(sub_bits))
        sub.setObjectName("ytQueueSub")
        sub.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        text_col.addWidget(title)
        text_col.addWidget(sub)
        lay.addLayout(text_col, 1)

        more = QToolButton()
        more.setObjectName("ytQueueMore")
        more.setIcon(make_icon("more", "#9a9a9a"))
        more.setIconSize(QSize(16, 16))
        more.setFixedSize(28, 28)
        more.setCursor(Qt.CursorShape.PointingHandCursor)
        more.setToolTip(tr("Mais opções"))
        menu = QMenu(more)
        menu.addAction(tr("Reproduzir"), lambda: self.clicked.emit(self.index))
        menu.addAction(tr("Baixar áudio"), lambda: self.downloadRequested.emit(self.item))
        menu.addAction(tr("Abrir no YouTube"), lambda: QDesktopServices.openUrl(QUrl(self.item.url)))
        menu.addAction(tr("Copiar link"), lambda: QGuiApplication.clipboard().setText(self.item.url))
        more.setMenu(menu)
        more.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        lay.addWidget(more, 0, Qt.AlignmentFlag.AlignVCenter)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.index)
        super().mouseReleaseEvent(event)


# --------------------------------------------------------------------------- player cheio
