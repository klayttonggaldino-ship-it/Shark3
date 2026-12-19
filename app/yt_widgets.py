"""Widgets da área YouTube do Shark3.

Componentes visuais reutilizados pela página (`youtube.py`):
LogoBadge, miniaturas (`ThumbLoader`/`ThumbView`), tarefas de dados
(`_FeedTask`/`_PlaylistTask`), cards (`MediaCard`, `SkeletonCard`, `CardGrid`),
`DetailView` e `PlaceholderView`.
"""
from __future__ import annotations

import logging
import urllib.request

import shiboken6
from PySide6.QtCore import QObject, QPointF, QRunnable, QSize, Qt, QThreadPool, QUrl, Signal
from PySide6.QtGui import (QColor, QDesktopServices, QFont, QFontMetrics, QGuiApplication, QImage, QPainter,
                           QPainterPath, QPixmap, QPolygonF)
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMenu,
                               QPushButton, QScrollArea, QSizePolicy, QToolButton, QVBoxLayout, QWidget)

from .i18n import tr
from .workers import base_opts, friendly_error
from .yt_feed import MediaItem, fetch_feed, fetch_playlist, fmt_duration

log = logging.getLogger("yt_widgets")


class LogoBadge(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(42, 42)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        from PySide6.QtGui import QLinearGradient
        grad = QLinearGradient(0, 0, 42, 42)
        grad.setColorAt(0.0, QColor("#9b4dff"))
        grad.setColorAt(1.0, QColor("#6f1fae"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(grad)
        p.drawEllipse(1, 1, 40, 40)
        p.setBrush(QColor("#ffffff"))
        poly = QPolygonF()
        poly.append(QPointF(17.0, 13.0))
        poly.append(QPointF(30.0, 21.0))
        poly.append(QPointF(17.0, 29.0))
        p.drawPolygon(poly)


# --------------------------------------------------------------------------- miniaturas
class _ThumbSignals(QObject):
    loaded = Signal(str, QImage)


class _ThumbTask(QRunnable):
    def __init__(self, url: str, signals: _ThumbSignals):
        super().__init__()
        self.setAutoDelete(False)
        self.url, self.signals = url, signals

    def run(self) -> None:
        image = QImage()
        try:
            req = urllib.request.Request(self.url, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36",
                "Referer": "https://www.youtube.com/",
            })
            with urllib.request.urlopen(req, timeout=12) as resp:
                image.loadFromData(resp.read(3_000_000))
        except Exception:  # noqa: BLE001 - miniatura é opcional
            pass
        if shiboken6.isValid(self.signals):
            self.signals.loaded.emit(self.url, image)


class ThumbLoader(QObject):
    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self._cache: dict[str, QPixmap] = {}
        self._pending: dict[str, list] = {}
        self._failed: set[str] = set()
        self._tasks: set[_ThumbTask] = set()
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(4)
        self._signals = _ThumbSignals(self)
        self._signals.loaded.connect(self._on_loaded)

    def request(self, url: str, callback) -> None:
        if not url:
            return
        pm = self._cache.get(url)
        if pm is not None:
            callback(pm)
            return
        if url in self._failed:
            return
        if url not in self._pending:
            self._pending[url] = []
            task = _ThumbTask(url, self._signals)
            self._tasks.add(task)
            self._pool.start(task)
        self._pending[url].append(callback)

    def _on_loaded(self, url: str, image: QImage) -> None:
        callbacks = self._pending.pop(url, [])
        self._tasks = {t for t in self._tasks if t.url != url}
        if image.isNull():
            self._failed.add(url)
            return
        pm = QPixmap.fromImage(image).scaled(640, 360, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                              Qt.TransformationMode.SmoothTransformation)
        self._cache[url] = pm
        for callback in callbacks:
            try:
                callback(pm)
            except RuntimeError:
                pass


class ThumbView(QWidget):
    clicked = Signal()

    def __init__(self, loader: ThumbLoader, height: int = 156, parent=None):
        super().__init__(parent)
        self.loader = loader
        self.pixmap: QPixmap | None = None
        self.badge = ""
        self.hover = False
        self.setFixedHeight(height)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def set_source(self, url: str, badge: str = "") -> None:
        self.badge = badge
        self.pixmap = None
        self.update()
        self.loader.request(url, self._apply)

    def _apply(self, pm: QPixmap) -> None:
        if shiboken6.isValid(self):
            self.pixmap = pm
            self.update()

    def set_hover(self, value: bool) -> None:
        if self.hover != value:
            self.hover = value
            self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect()
        path = QPainterPath()
        path.addRoundedRect(rect.x(), rect.y(), rect.width(), rect.height(), 10, 10)
        p.setClipPath(path)
        if self.pixmap is None:
            p.fillRect(rect, QColor("#242424"))
            p.setPen(QColor("#4a4a4a"))
            f = QFont("Segoe UI Symbol", 28)
            p.setFont(f)
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, "♪")
        else:
            pm = self.pixmap.scaled(rect.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                    Qt.TransformationMode.SmoothTransformation)
            p.drawPixmap((rect.width() - pm.width()) // 2, (rect.height() - pm.height()) // 2, pm)
        if self.hover:
            p.fillRect(rect, QColor(0, 0, 0, 75))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 235))
            cx, cy = rect.center().x(), rect.center().y()
            poly = QPolygonF()
            poly.append(QPointF(cx - 7, cy - 12))
            poly.append(QPointF(cx + 13, cy))
            poly.append(QPointF(cx - 7, cy + 12))
            p.drawPolygon(poly)
        if self.badge:
            p.setFont(QFont("Segoe UI", 8, QFont.Weight.DemiBold))
            metrics = QFontMetrics(p.font())
            text_w = metrics.horizontalAdvance(self.badge)
            box_w, box_h = text_w + 14, 20
            x, y = rect.width() - box_w - 8, rect.height() - box_h - 8
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 190))
            p.drawRoundedRect(x, y, box_w, box_h, 6, 6)
            p.setPen(QColor("#ffffff"))
            p.drawText(x, y, box_w, box_h, Qt.AlignmentFlag.AlignCenter, self.badge)


# --------------------------------------------------------------------------- tarefas
class _FeedSignals(QObject):
    done = Signal(int, list)
    failed = Signal(int, str)


class _PlaylistSignals(QObject):
    done = Signal(int, list)
    failed = Signal(int, str)


class _FeedTask(QRunnable):
    def __init__(self, rid: int, cfg: dict, query: str, playlists: bool, limit: int, signals: _FeedSignals,
                 filters: SearchFilters | None = None):
        super().__init__()
        self.setAutoDelete(False)
        self.rid, self.cfg, self.query = rid, cfg, query
        self.playlists, self.limit, self.signals = playlists, limit, signals
        self.filters = filters

    def run(self) -> None:
        try:
            items = fetch_feed(self.cfg, self.query, self.playlists, self.limit, self.filters)
        except Exception as exc:  # noqa: BLE001
            log.warning("Falha na busca do YouTube (%s): %s", self.query, exc)
            if shiboken6.isValid(self.signals):
                self.signals.failed.emit(self.rid, friendly_error(exc))
        else:
            if shiboken6.isValid(self.signals):
                self.signals.done.emit(self.rid, items)


class _PlaylistTask(QRunnable):
    def __init__(self, rid: int, cfg: dict, url: str, limit: int, signals: _PlaylistSignals):
        super().__init__()
        self.setAutoDelete(False)
        self.rid, self.cfg, self.url, self.limit, self.signals = rid, cfg, url, limit, signals

    def run(self) -> None:
        try:
            items = fetch_playlist(self.cfg, self.url, self.limit)
        except Exception as exc:  # noqa: BLE001
            log.warning("Falha ao abrir playlist %s: %s", self.url, exc)
            if shiboken6.isValid(self.signals):
                self.signals.failed.emit(self.rid, friendly_error(exc))
        else:
            if shiboken6.isValid(self.signals):
                self.signals.done.emit(self.rid, items)


# --------------------------------------------------------------------------- cards
class MediaCard(QFrame):
    activated = Signal(object)
    play_requested = Signal(object)
    download_requested = Signal(object)

    def __init__(self, item: MediaItem, loader: ThumbLoader, parent=None):
        super().__init__(parent)
        self.item = item
        self.setObjectName("ytCard")
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(252)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 8)
        lay.setSpacing(6)

        self.thumb = ThumbView(loader, 156)
        self.thumb.set_source(item.thumb, item.badge)
        self.thumb.setToolTip(tr("Reproduzir") if item.kind == "video" else tr("Abrir"))
        self.thumb.clicked.connect(lambda: self.play_requested.emit(self.item))
        lay.addWidget(self.thumb)

        row = QHBoxLayout()
        row.setContentsMargins(4, 0, 4, 0)
        row.setSpacing(2)
        title = QLabel(item.title)
        title.setObjectName("ytCardTitle")
        title.setWordWrap(True)
        title.setFixedHeight(38)
        title.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        row.addWidget(title, 1)
        self.more = QToolButton()
        self.more.setObjectName("ytMore")
        self.more.setText("⋮")
        self.more.setToolTip(tr("Mais opções"))
        self.more.setFixedSize(24, 24)
        self.more.setCursor(Qt.CursorShape.PointingHandCursor)
        menu = QMenu(self.more)
        if item.kind == "playlist":
            menu.addAction(tr("Abrir playlist"), lambda: self.activated.emit(self.item))
            menu.addAction(tr("Baixar playlist"), lambda: self.download_requested.emit(self.item))
        elif item.kind == "channel":
            menu.addAction(tr("Abrir canal"), lambda: self.activated.emit(self.item))
        else:
            menu.addAction(tr("Reproduzir"), lambda: self.play_requested.emit(self.item))
            menu.addAction(tr("Baixar áudio"), lambda: self.download_requested.emit(self.item))
        menu.addAction(tr("Copiar link"), lambda: QGuiApplication.clipboard().setText(self.item.url))
        menu.addAction(tr("Abrir no YouTube"), lambda: QDesktopServices.openUrl(QUrl(self.item.url)))
        self.more.setMenu(menu)
        self.more.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        row.addWidget(self.more, 0, Qt.AlignmentFlag.AlignTop)
        lay.addLayout(row)

        sub_text = item.channel or "YouTube"
        if item.kind == "playlist":
            sub_text += " " + tr("· Playlist")
        elif item.kind == "channel":
            sub_text += " " + tr("· Canal")
        elif item.duration:
            sub_text += f" · {fmt_duration(item.duration)}"
        sub = QLabel(sub_text)
        sub.setObjectName("ytCardSub")
        sub.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        sub.setText(QFontMetrics(sub.font()).elidedText(sub_text, Qt.TextElideMode.ElideRight, 280))
        lay.addWidget(sub)

    def enterEvent(self, event) -> None:
        self.thumb.set_hover(True)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self.thumb.set_hover(False)
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.activated.emit(self.item)
        super().mouseReleaseEvent(event)


class SkeletonCard(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("ytCard")
        self.setFixedHeight(252)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 8)
        lay.setSpacing(8)
        block = QFrame()
        block.setObjectName("ytSkeleton")
        block.setFixedHeight(156)
        lay.addWidget(block)
        for width in (210, 150):
            line = QLabel()
            line.setObjectName("ytSkeletonLine")
            line.setFixedHeight(12)
            line.setFixedWidth(width)
            lay.addWidget(line)
        lay.addStretch(1)


class CardGrid(QScrollArea):
    activated = Signal(object)
    play_requested = Signal(object)
    download_requested = Signal(object)

    def __init__(self, loader: ThumbLoader, parent=None):
        super().__init__(parent)
        self.loader = loader
        self._widgets: list[QWidget] = []
        self._single: QWidget | None = None
        self.items: list[MediaItem] = []
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setObjectName("ytGrid")
        inner = QWidget()
        inner.setObjectName("ytGridInner")
        self._grid = QGridLayout(inner)
        self._grid.setContentsMargins(28, 0, 28, 28)
        self._grid.setHorizontalSpacing(18)
        self._grid.setVerticalSpacing(18)
        self._grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.setWidget(inner)

    def _clear(self) -> None:
        while self._grid.count():
            item = self._grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                # tira da tela já (deleteLater só roda ao voltar ao event loop e,
                # sem isso, cards antigos ficam desenhados por cima dos novos)
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        self._widgets = []
        self._single = None

    def set_items(self, items: list[MediaItem]) -> None:
        self._clear()
        self.items = list(items)
        for item in items:
            card = MediaCard(item, self.loader)
            card.activated.connect(self.activated)
            card.play_requested.connect(self.play_requested)
            card.download_requested.connect(self.download_requested)
            self._widgets.append(card)
        self._relayout()
        self.verticalScrollBar().setValue(0)

    def show_loading(self) -> None:
        self._clear()
        self.items = []
        for _ in range(6):
            self._widgets.append(SkeletonCard())
        self._relayout()

    def show_message(self, title: str, text: str) -> None:
        self._clear()
        self.items = []
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(20, 70, 20, 20)
        lay.setSpacing(8)
        head = QLabel(title)
        head.setObjectName("ytPlaceholderTitle")
        head.setAlignment(Qt.AlignmentFlag.AlignCenter)
        body = QLabel(text)
        body.setObjectName("ytPlaceholderText")
        body.setWordWrap(True)
        body.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(head)
        lay.addWidget(body)
        self._single = box
        self._relayout()

    def _relayout(self) -> None:
        while self._grid.count():
            self._grid.takeAt(0)
        for column in range(6):
            self._grid.setColumnStretch(column, 0)
        width = max(1, self.viewport().width())
        columns = max(1, (width - 56 + 18) // (250 + 18))
        columns = min(columns, 6)
        for column in range(columns):
            self._grid.setColumnStretch(column, 1)
        if self._single is not None:
            self._grid.addWidget(self._single, 0, 0, 1, columns)
            return
        for index, widget in enumerate(self._widgets):
            self._grid.addWidget(widget, index // columns, index % columns)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._relayout()


# --------------------------------------------------------------------------- detalhe
class DetailView(QWidget):
    back_requested = Signal()
    download_requested = Signal(object)
    play_requested = Signal()
    play_track = Signal(int)
    track_download = Signal(str)
    playlist_requested = Signal(str)

    def __init__(self, loader: ThumbLoader, parent=None):
        super().__init__(parent)
        self.item: MediaItem | None = None
        self.track_items: list[MediaItem] = []
        self.setObjectName("ytDetail")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 0, 28, 20)
        lay.setSpacing(14)

        top = QHBoxLayout()
        back = QPushButton(tr("←  Voltar"))
        back.setObjectName("ytBack")
        back.setCursor(Qt.CursorShape.PointingHandCursor)
        back.clicked.connect(self.back_requested)
        top.addWidget(back)
        top.addStretch(1)
        lay.addLayout(top)

        hero = QHBoxLayout()
        hero.setSpacing(22)
        self.thumb = ThumbView(loader, 176)
        self.thumb.setFixedWidth(313)
        hero.addWidget(self.thumb, 0, Qt.AlignmentFlag.AlignTop)

        meta = QVBoxLayout()
        meta.setSpacing(9)
        self.kind = QLabel()
        self.kind.setObjectName("ytKindBadge")
        self.kind.setFixedHeight(24)
        self.kind.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        meta.addWidget(self.kind, 0, Qt.AlignmentFlag.AlignLeft)
        self.title = QLabel()
        self.title.setObjectName("ytDetailTitle")
        self.title.setWordWrap(True)
        meta.addWidget(self.title)
        self.meta = QLabel()
        self.meta.setObjectName("ytDetailMeta")
        self.meta.setWordWrap(True)
        meta.addWidget(self.meta)
        meta.addSpacing(4)
        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.play_btn = QPushButton(tr("Reproduzir"))
        self.play_btn.setObjectName("ytPrimary")
        self.play_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.play_btn.clicked.connect(self.play_requested)
        actions.addWidget(self.play_btn)
        self.download_btn = QPushButton()
        self.download_btn.setObjectName("ytGhost")
        self.download_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.download_btn.clicked.connect(self._download)
        actions.addWidget(self.download_btn)
        self.external_btn = QPushButton(tr("Abrir no YouTube"))
        self.external_btn.setObjectName("ytGhost")
        self.external_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.external_btn.clicked.connect(self._external)
        actions.addWidget(self.external_btn)
        actions.addStretch(1)
        meta.addLayout(actions)
        meta.addStretch(1)
        hero.addLayout(meta, 1)
        lay.addLayout(hero)

        self.tracks_title = QLabel(tr("Faixas"))
        self.tracks_title.setObjectName("ytSectionTitle")
        lay.addWidget(self.tracks_title)
        self.tracks_hint = QLabel(tr("Duplo clique em uma faixa para reproduzir. Botão direito para mais opções."))
        self.tracks_hint.setObjectName("ytDetailMeta")
        lay.addWidget(self.tracks_hint)
        self.tracks = QListWidget()
        self.tracks.setObjectName("ytTracks")
        self.tracks.setMinimumHeight(160)
        self.tracks.itemDoubleClicked.connect(self._track_double)
        self.tracks.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tracks.customContextMenuRequested.connect(self._track_menu)
        lay.addWidget(self.tracks, 1)
        self.tracks_title.hide()
        self.tracks_hint.hide()
        self.tracks.hide()

    def show_item(self, item: MediaItem) -> None:
        self.item = item
        self.track_items = []
        self.thumb.set_source(item.thumb, item.badge)
        is_channel = item.kind == "channel"
        is_playlist = item.kind == "playlist"
        self.kind.setText(tr("Canal") if is_channel else (tr("Playlist") if is_playlist else tr("Vídeo")))
        self.title.setText(item.title)
        extra = f" · {fmt_duration(item.duration)}" if item.duration else ""
        self.meta.setText((item.channel or "YouTube") + extra + (" · " + tr("Vídeos do canal") if is_channel else ""))
        if is_channel:
            self.play_btn.setText(tr("Reproduzir canal"))
        elif is_playlist:
            self.play_btn.setText(tr("Reproduzir playlist"))
        else:
            self.play_btn.setText(tr("Reproduzir"))
        self.download_btn.setText(tr("Baixar playlist") if is_playlist else tr("Baixar áudio"))
        self.download_btn.setVisible(not is_channel)
        self.tracks.clear()
        if item.kind in ("playlist", "channel"):
            self.tracks_title.show()
            self.tracks_hint.show()
            self.tracks.show()
            self.tracks_title.setText(tr("Vídeos do canal") if is_channel else tr("Faixas"))
            self.tracks.addItem(tr("Carregando faixas…"))
            self.playlist_requested.emit(item.url)
        else:
            self.tracks_title.hide()
            self.tracks_hint.hide()
            self.tracks.hide()

    def set_tracks(self, items: list[MediaItem]) -> None:
        self.tracks.clear()
        self.track_items = list(items)
        if not items:
            self.tracks.addItem(tr("Nenhuma faixa encontrada."))
            return
        title = tr("Vídeos do canal") if self.item is not None and self.item.kind == "channel" else tr("Faixas")
        self.tracks_title.setText(f"{title} ({len(items)})")
        for index, item in enumerate(items):
            duration = fmt_duration(item.duration)
            text = f"{index + 1:02d}   {item.title}"
            if item.channel or duration:
                text += f"\n       {item.channel}" + (f"  ·  {duration}" if duration else "")
            row = QListWidgetItem(text)
            row.setData(Qt.ItemDataRole.UserRole, index)
            row.setToolTip(item.title)
            self.tracks.addItem(row)

    def set_tracks_error(self, message: str) -> None:
        self.track_items = []
        self.tracks.clear()
        self.tracks.addItem(message)

    def _download(self) -> None:
        if self.item is not None:
            self.download_requested.emit(self.item)

    def _external(self) -> None:
        if self.item is not None:
            QDesktopServices.openUrl(QUrl(self.item.url))

    def _track_double(self, row: QListWidgetItem) -> None:
        index = row.data(Qt.ItemDataRole.UserRole)
        if isinstance(index, int) and 0 <= index < len(self.track_items):
            self.play_track.emit(index)

    def _track_menu(self, pos) -> None:
        row = self.tracks.itemAt(pos)
        if row is None:
            return
        index = row.data(Qt.ItemDataRole.UserRole)
        if not isinstance(index, int) or not (0 <= index < len(self.track_items)):
            return
        item = self.track_items[index]
        menu = QMenu(self.tracks)
        menu.addAction(tr("Reproduzir"), lambda: self.play_track.emit(index))
        menu.addAction(tr("Baixar esta faixa"), lambda: self.track_download.emit(item.url))
        menu.addAction(tr("Copiar link"), lambda: QGuiApplication.clipboard().setText(item.url))
        menu.addAction(tr("Abrir no YouTube"), lambda: QDesktopServices.openUrl(QUrl(item.url)))
        menu.exec(self.tracks.viewport().mapToGlobal(pos))


class PlaceholderView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(30, 30, 30, 30)
        lay.addStretch(1)
        self.icon = QLabel("♪")
        self.icon.setObjectName("ytPlaceholderIcon")
        self.icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title = QLabel()
        self.title.setObjectName("ytPlaceholderTitle")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.text = QLabel()
        self.text.setObjectName("ytPlaceholderText")
        self.text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.text.setWordWrap(True)
        lay.addWidget(self.icon)
        lay.addWidget(self.title)
        lay.addWidget(self.text)
        lay.addStretch(2)

    def set_content(self, title: str, text: str) -> None:
        self.title.setText(title)
        self.text.setText(text)


# --------------------------------------------------------------------------- página
