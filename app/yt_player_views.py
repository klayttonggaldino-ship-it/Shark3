"""Visões do player: tela cheia (`FullPlayer`) e barra inferior (`MiniBar`).

São apenas visões do `PlayerController` (em `yt_player.py`).
"""
from __future__ import annotations

import shiboken6
from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, QUrl, Signal
from PySide6.QtGui import (QColor, QDesktopServices, QFont, QFontMetrics, QGuiApplication, QLinearGradient, QPainter,
                           QPen, QPixmap)
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMenu, QPushButton,
                               QSizePolicy, QSlider, QStackedWidget, QToolButton, QVBoxLayout, QWidget)

from .i18n import tr
from .yt_icons import make_icon
from .yt_player_widgets import QUALITIES, ArtView, AudioStage, ElidedLabel, QueueRow, SeekSlider
from .yt_util import fmt_ms


class FullPlayer(QWidget):
    minimizeRequested = Signal()
    downloadRequested = Signal(str)

    def __init__(self, controller: PlayerController, loader, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.loader = loader
        self.setObjectName("ytFullPlayer")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._bg: QPixmap | None = None
        self._thumb_url = ""
        self._slider_dragging = False
        self._was_maximized = False

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        left = QWidget()
        left.setObjectName("ytPlayerLeft")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(26, 18, 24, 16)
        ll.setSpacing(10)
        root.addWidget(left, 1)

        # ---- topo: título, canal e ações
        top = QHBoxLayout()
        top.setSpacing(8)
        titles = QVBoxLayout()
        titles.setSpacing(3)
        self.title = ElidedLabel()
        self.title.setObjectName("ytPlayerTitle")
        self.channel = ElidedLabel()
        self.channel.setObjectName("ytPlayerChannel")
        self.channel.setMaximumWidth(520)
        titles.addWidget(self.title)
        titles.addWidget(self.channel)
        top.addLayout(titles, 1)

        self.min_btn = self._icon_btn("chevron_down", tr("Minimizar player"))
        self.min_btn.clicked.connect(self.minimizeRequested)
        self.dl_btn = self._icon_btn("download", tr("Baixar este vídeo"))
        self.dl_btn.clicked.connect(self._download_current)
        self.quality_btn = QPushButton(tr("Só áudio"))
        self.quality_btn.setObjectName("ytQualityPill")
        self.quality_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.quality_menu = QMenu(self)
        self.quality_actions: dict[str, object] = {}
        for key, label in QUALITIES:
            act = self.quality_menu.addAction(tr(label))
            act.setCheckable(True)
            act.triggered.connect(lambda checked=False, k=key: self._select_quality(k))
            self.quality_actions[key] = act
        self.quality_btn.setMenu(self.quality_menu)
        self.more_btn = self._icon_btn("more", tr("Mais opções"))
        self.more_menu = QMenu(self.more_btn)
        self.more_menu.addAction(tr("Abrir no YouTube"), self._open_external)
        self.more_menu.addAction(tr("Copiar link"), self._copy_link)
        self.more_menu.addAction(tr("Baixar áudio/vídeo"), self._download_current)
        self.more_btn.setMenu(self.more_menu)
        self.more_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        for button in (self.min_btn, self.dl_btn, self.quality_btn, self.more_btn):
            top.addWidget(button, 0, Qt.AlignmentFlag.AlignTop)
        ll.addLayout(top)

        # ---- centro (áudio x vídeo)
        self.center_stack = QStackedWidget()
        self.audio_page = QWidget()
        al = QHBoxLayout(self.audio_page)
        al.setContentsMargins(14, 10, 14, 10)
        al.setSpacing(36)
        self.art = ArtView(336, 189, 12)
        self.art.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        al.addWidget(self.art, 0, Qt.AlignmentFlag.AlignVCenter)
        self.stage = AudioStage()
        al.addWidget(self.stage, 1)
        self.center_stack.addWidget(self.audio_page)

        self.video_page = QWidget()
        vl = QVBoxLayout(self.video_page)
        vl.setContentsMargins(14, 10, 14, 4)
        vl.setSpacing(8)
        self.video_widget = QVideoWidget()
        self.video_widget.setMinimumHeight(220)
        self.video_widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        vl.addWidget(self.video_widget, 1)
        vrow = QHBoxLayout()
        vrow.setSpacing(14)
        vrow.addStretch(1)
        self.v_prev = self._transport_btn("prev", 42, tr("Anterior"))
        self.v_play = self._transport_btn("play", 56, tr("Reproduzir"), big=True)
        self.v_next = self._transport_btn("next", 42, tr("Próxima"))
        self.v_prev.clicked.connect(controller.prev)
        self.v_next.clicked.connect(controller.next)
        self.v_play.clicked.connect(controller.toggle_play)
        vrow.addWidget(self.v_prev)
        vrow.addWidget(self.v_play)
        vrow.addWidget(self.v_next)
        vrow.addStretch(1)
        vl.addLayout(vrow)
        self.center_stack.addWidget(self.video_page)
        ll.addWidget(self.center_stack, 1)

        # ---- base: tempo, status e ícones + barra de progresso
        bottom = QVBoxLayout()
        bottom.setSpacing(4)
        brow = QHBoxLayout()
        brow.setSpacing(10)
        self.time_label = QLabel("0:00 / 0:00")
        self.time_label.setObjectName("ytTimeLabel")
        brow.addWidget(self.time_label)
        self.status_label = QLabel("")
        self.status_label.setObjectName("ytPlayerStatus")
        self.status_label.setProperty("state", "loading")
        brow.addWidget(self.status_label, 1)
        brow.addStretch(0)
        self.captions_btn = self._icon_btn("lyrics", tr("Legendas/CC e letras (em breve)"))
        self.captions_btn.setEnabled(False)
        self.captions_btn.setVisible(False)
        self.queue_btn = self._icon_btn("queue", tr("Mostrar/ocultar fila"))
        self.queue_btn.clicked.connect(self._toggle_queue)
        self.fs_btn = self._icon_btn("fullscreen", tr("Tela cheia"))
        self.fs_btn.clicked.connect(self._toggle_fullscreen)
        brow.addWidget(self.captions_btn)
        brow.addWidget(self.queue_btn)
        brow.addWidget(self.fs_btn)
        bottom.addLayout(brow)
        self.seek = SeekSlider()
        bottom.addWidget(self.seek)
        ll.addLayout(bottom)

        # ---- fila lateral
        self.queue_panel = QFrame()
        self.queue_panel.setObjectName("ytQueuePanel")
        self.queue_panel.setFixedWidth(360)
        root.addWidget(self.queue_panel)
        ql = QVBoxLayout(self.queue_panel)
        ql.setContentsMargins(0, 16, 0, 8)
        ql.setSpacing(10)
        qhead = QHBoxLayout()
        qhead.setContentsMargins(18, 0, 12, 0)
        qtitle = QLabel(tr("A seguir"))
        qtitle.setObjectName("ytQueueHeading")
        qhead.addWidget(qtitle)
        self.queue_count = QLabel("0 de 0")
        self.queue_count.setObjectName("ytQueueCount")
        qhead.addSpacing(4)
        qhead.addWidget(self.queue_count)
        qhead.addStretch(1)
        self.shuffle_btn = QToolButton()
        self.shuffle_btn.setObjectName("ytQueueTool")
        self.shuffle_btn.setIcon(make_icon("shuffle", "#b0b0b0", "#c9a6ff"))
        self.shuffle_btn.setIconSize(QSize(20, 20))
        self.shuffle_btn.setCheckable(True)
        self.shuffle_btn.setFixedSize(34, 34)
        self.shuffle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.shuffle_btn.setToolTip(tr("Embaralhar fila"))
        self.shuffle_btn.clicked.connect(controller.set_shuffle)
        qhead.addWidget(self.shuffle_btn)
        ql.addLayout(qhead)
        self.queue_list = QListWidget()
        self.queue_list.setObjectName("ytQueue")
        self.queue_list.setFrameShape(QFrame.Shape.NoFrame)
        self.queue_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.queue_list.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        self.queue_list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        ql.addWidget(self.queue_list, 1)

        # ---- conexões
        controller.set_video_widget(self.video_widget)
        controller.trackChanged.connect(self._sync_track)
        controller.queueChanged.connect(self._rebuild_queue)
        controller.stateChanged.connect(self._sync_state)
        controller.positionChanged.connect(self._sync_position)
        controller.durationChanged.connect(self._sync_duration)
        controller.modeChanged.connect(self._sync_mode)
        controller.shuffleChanged.connect(self._sync_shuffle)
        self.shuffle_btn.clicked.connect(lambda checked: controller.set_shuffle(checked))
        self.stage.prevClicked.connect(controller.prev)
        self.stage.nextClicked.connect(controller.next)
        self.stage.playClicked.connect(controller.toggle_play)
        self.stage.wave.seekRequested.connect(self._seek_ratio)
        self.seek.sliderPressed.connect(self._on_seek_pressed)
        self.seek.sliderMoved.connect(self._on_seek_moved)
        self.seek.sliderReleased.connect(self._on_seek_released)

        self._sync_mode()
        self._sync_track()
        self._rebuild_queue()
        self._sync_state()

    # ---- helpers de UI
    def _icon_btn(self, name: str, tip: str) -> QToolButton:
        button = QToolButton()
        button.setObjectName("ytPlayerIcon")
        button.setIcon(make_icon(name, "#d8d8d8", "#c9a6ff"))
        button.setIconSize(QSize(20, 20))
        button.setFixedSize(38, 38)
        button.setToolTip(tip)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        return button

    def _transport_btn(self, name: str, size: int, tip: str, big: bool = False) -> QToolButton:
        button = QToolButton()
        button.setObjectName("ytPlayBig" if big else "ytPlaySmall")
        button.setIcon(make_icon(name, "#ffffff", "#ffffff", size=size))
        button.setIconSize(QSize(size, size))
        button.setFixedSize(size, size)
        button.setToolTip(tip)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        return button

    # ---- ações
    def _select_quality(self, key: str) -> None:
        if key == "audio":
            self.controller.set_quality("audio", "auto")
        else:
            self.controller.set_quality("video", key)

    def _download_current(self) -> None:
        item = self.controller.current_item
        if item is not None:
            self.downloadRequested.emit(item.url)

    def _open_external(self) -> None:
        item = self.controller.current_item
        if item is not None:
            QDesktopServices.openUrl(QUrl(item.url))

    def _copy_link(self) -> None:
        item = self.controller.current_item
        if item is not None:
            QGuiApplication.clipboard().setText(item.url)

    def _toggle_queue(self) -> None:
        self.queue_panel.setVisible(not self.queue_panel.isVisible())

    def _toggle_fullscreen(self) -> None:
        win = self.window()
        if win.isFullScreen():
            if self._was_maximized:
                win.showMaximized()
            else:
                win.showNormal()
        else:
            self._was_maximized = win.isMaximized()
            win.showFullScreen()

    def _seek_ratio(self, ratio: float) -> None:
        duration = self.controller.duration
        if duration > 0:
            self.controller.seek(int(duration * max(0.0, min(1.0, ratio))))

    # ---- sincronização com o controlador
    def _set_status(self, text: str, state: str = "loading") -> None:
        self.status_label.setText(text)
        if self.status_label.property("state") != state:
            self.status_label.setProperty("state", state)
            self.status_label.style().unpolish(self.status_label)
            self.status_label.style().polish(self.status_label)

    def _sync_track(self) -> None:
        c = self.controller
        item = c.current_item
        self.title.setText(c.title or tr("Nada reproduzindo"))
        self.channel.setText(c.channel or "YouTube")
        if item is None:
            return
        thumb = str(getattr(item, "thumb", "") or "")
        self.stage.wave.set_seed(f"{getattr(item, 'media_id', '')}:{getattr(item, 'url', '')}")
        if thumb != self._thumb_url:
            self._thumb_url = thumb
            self._bg = None
            self.art.set_pixmap(None)
            if thumb:
                self.loader.request(thumb, self._apply_thumb)
        if c.loading:
            self._set_status(tr("Carregando áudio…") if c.mode == "audio" else tr("Carregando vídeo…"), "loading")
        elif c.error_text:
            self._set_status(c.error_text, "error")
        else:
            self._set_status("", "ok")
        self._refresh_play_icons()
        self._sync_position()
        self._sync_quality()

    def _apply_thumb(self, pm: QPixmap) -> None:
        if not shiboken6.isValid(self):
            return
        self.art.set_pixmap(pm)
        self._bg = pm
        self.update()

    def _sync_state(self) -> None:
        c = self.controller
        self.stage.wave.set_playing(c.playing and not c.loading)
        if c.loading:
            self._set_status(tr("Carregando áudio…") if c.mode == "audio" else tr("Carregando vídeo…"), "loading")
        elif c.error_text:
            self._set_status(c.error_text, "error")
        else:
            self._set_status("", "ok")
        self._refresh_play_icons()

    def _refresh_play_icons(self) -> None:
        c = self.controller
        name = "pause" if (c.playing and not c.loading) else "play"
        self.stage.set_play_icon(name)
        self.v_play.setIcon(make_icon(name, "#ffffff", "#ffffff", size=56))

    def _sync_mode(self) -> None:
        c = self.controller
        self.center_stack.setCurrentWidget(self.audio_page if c.mode == "audio" else self.video_page)
        self._sync_quality()

    def _sync_quality(self) -> None:
        c = self.controller
        active = "audio" if c.mode == "audio" else c.quality
        for key, action in self.quality_actions.items():
            action.setChecked(key == active)
        if c.mode == "audio":
            self.quality_btn.setText(tr("Só áudio"))
        elif c.quality == "auto":
            h = c.stream_height
            self.quality_btn.setText(tr("Vídeo {h}p").format(h=h) if h else tr("Vídeo"))
        else:
            self.quality_btn.setText(tr("Vídeo {h}p").format(h=c.quality))

    def _sync_shuffle(self, enabled: bool) -> None:
        if self.shuffle_btn.isChecked() != enabled:
            self.shuffle_btn.setChecked(enabled)

    def _sync_position(self, *args) -> None:
        c = self.controller
        pos = c.position
        dur = c.duration
        self.time_label.setText(f"{fmt_ms(pos)} / {fmt_ms(dur)}")
        if dur > 0:
            self.stage.wave.set_progress(pos / dur)
            if not self._slider_dragging:
                self.seek.blockSignals(True)
                self.seek.setValue(int(max(0.0, min(1.0, pos / dur)) * 1000))
                self.seek.blockSignals(False)
        else:
            self.stage.wave.set_progress(0.0)

    def _sync_duration(self, *args) -> None:
        self._sync_position()

    def _on_seek_pressed(self) -> None:
        self._slider_dragging = True

    def _on_seek_moved(self, value: int) -> None:
        self._slider_dragging = True
        dur = self.controller.duration
        if dur > 0:
            self.time_label.setText(f"{fmt_ms(dur * value / 1000)} / {fmt_ms(dur)}")

    def _on_seek_released(self) -> None:
        self._slider_dragging = False
        value = self.seek.value()
        self._seek_ratio(value / 1000)

    def _rebuild_queue(self) -> None:
        c = self.controller
        self.queue_list.clear()
        total = len(c.queue)
        self.queue_count.setText(tr("{i} de {n}").format(i=c.index + 1 if total else 0, n=total))
        for i, item in enumerate(c.queue):
            row = QueueRow(i, item, i == c.index, self.loader)
            row.clicked.connect(c.play_index)
            row.downloadRequested.connect(lambda it: self.downloadRequested.emit(it.url))
            entry = QListWidgetItem()
            entry.setSizeHint(QSize(10, 62))
            self.queue_list.addItem(entry)
            self.queue_list.setItemWidget(entry, row)
        if 0 <= c.index < self.queue_list.count():
            self.queue_list.scrollToItem(self.queue_list.item(c.index), QListWidget.ScrollHint.PositionAtCenter)

    # ---- eventos
    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#0c0a10"))
        pm = self._bg
        if pm is not None and not pm.isNull():
            small = pm.scaled(64, 36, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                              Qt.TransformationMode.SmoothTransformation)
            blurred = small.scaled(self.size(), Qt.AspectRatioMode.IgnoreAspectRatio,
                                   Qt.TransformationMode.SmoothTransformation)
            p.setOpacity(0.8)
            p.drawPixmap(0, 0, blurred)
            p.setOpacity(1.0)
        grad = QLinearGradient(0, 0, 0, self.height())
        grad.setColorAt(0.0, QColor(10, 8, 14, 140))
        grad.setColorAt(0.45, QColor(10, 8, 14, 46))
        grad.setColorAt(1.0, QColor(10, 8, 14, 190))
        p.fillRect(self.rect(), grad)
        p.end()

    def keyPressEvent(self, event) -> None:
        key = event.key()
        if key == Qt.Key.Key_Space:
            self.controller.toggle_play()
            event.accept()
            return
        if key == Qt.Key.Key_Left:
            self.controller.seek(self.controller.position - 5000)
            event.accept()
            return
        if key == Qt.Key.Key_Right:
            self.controller.seek(self.controller.position + 5000)
            event.accept()
            return
        if key == Qt.Key.Key_Escape:
            win = self.window()
            if win.isFullScreen():
                self._toggle_fullscreen()
            else:
                self.minimizeRequested.emit()
            event.accept()
            return
        super().keyPressEvent(event)


# --------------------------------------------------------------------------- mini player
def _mini_button(name: str, tip: str, checkable: bool = False, size: int = 34) -> QToolButton:
    button = QToolButton()
    button.setObjectName("ytMiniBtn")
    button.setIcon(make_icon(name, "#c8c8c8", "#c9a6ff"))
    button.setIconSize(QSize(19, 19))
    button.setFixedSize(size, size)
    button.setCheckable(checkable)
    button.setToolTip(tip)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button


class MiniBar(QFrame):
    restoreRequested = Signal()

    def __init__(self, controller: PlayerController, loader, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.loader = loader
        self._thumb_url = ""
        self.setObjectName("ytMiniBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedHeight(72)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 8, 16, 8)
        lay.setSpacing(8)

        self.art = ArtView(48, 48, 8)
        self.art.interactive = True
        self.art.setCursor(Qt.CursorShape.PointingHandCursor)
        self.art.clicked.connect(self.restoreRequested)
        lay.addWidget(self.art)

        info = QVBoxLayout()
        info.setSpacing(1)
        self.title = ElidedLabel()
        self.title.setObjectName("ytMiniTitle")
        self.title.setMinimumWidth(140)
        self.title.setMaximumWidth(320)
        self.channel = ElidedLabel()
        self.channel.setObjectName("ytMiniSub")
        self.channel.setMaximumWidth(320)
        for label in (self.title, self.channel):
            label.setCursor(Qt.CursorShape.PointingHandCursor)
            label.installEventFilter(self)
        info.addWidget(self.title)
        info.addWidget(self.channel)
        lay.addLayout(info)
        lay.addStretch(1)

        self.shuffle_btn = _mini_button("shuffle", tr("Embaralhar"), checkable=True)
        self.prev_btn = _mini_button("prev", tr("Anterior"))
        self.play_btn = QToolButton()
        self.play_btn.setObjectName("ytMiniPlay")
        self.play_btn.setIcon(make_icon("play", "#ffffff", "#ffffff", size=20))
        self.play_btn.setIconSize(QSize(20, 20))
        self.play_btn.setFixedSize(38, 38)
        self.play_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.play_btn.setToolTip(tr("Reproduzir/Pausar"))
        self.next_btn = _mini_button("next", tr("Próxima"))
        self.repeat_btn = _mini_button("repeat", tr("Repetir"), checkable=True)
        for button in (self.shuffle_btn, self.prev_btn, self.play_btn, self.next_btn, self.repeat_btn):
            lay.addWidget(button)

        lay.addSpacing(10)
        self.queue_btn = _mini_button("queue", tr("Abrir player e fila"))
        self.lyrics_btn = _mini_button("lyrics", tr("Abrir player"))
        self.timer_btn = _mini_button("timer", tr("Temporizador de sono"))
        for button in (self.queue_btn, self.lyrics_btn, self.timer_btn):
            lay.addWidget(button)

        self.time_label = QLabel("0:00 / 0:00")
        self.time_label.setObjectName("ytMiniTime")
        lay.addSpacing(6)
        lay.addWidget(self.time_label)

        self.vol_btn = _mini_button("volume", tr("Silenciar"))
        lay.addSpacing(6)
        lay.addWidget(self.vol_btn)
        self.vol_slider = QSlider(Qt.Orientation.Horizontal)
        self.vol_slider.setObjectName("ytVolume")
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(controller.volume)
        self.vol_slider.setFixedWidth(92)
        self.vol_slider.setCursor(Qt.CursorShape.PointingHandCursor)
        self.vol_slider.setToolTip(tr("Volume"))
        lay.addWidget(self.vol_slider)

        self.timer_menu = QMenu(self)
        for minutes, label in ((0, "Desligado"), (15, "15 minutos"), (30, "30 minutos"), (60, "60 minutos")):
            self.timer_menu.addAction(tr(label), lambda m=minutes: controller.set_sleep(m))
        self.timer_btn.setMenu(self.timer_menu)
        self.timer_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)

        self.shuffle_btn.clicked.connect(lambda checked: controller.set_shuffle(checked))
        self.repeat_btn.clicked.connect(controller.cycle_repeat)
        self.play_btn.clicked.connect(controller.toggle_play)
        self.prev_btn.clicked.connect(controller.prev)
        self.next_btn.clicked.connect(controller.next)
        self.queue_btn.clicked.connect(self.restoreRequested)
        self.lyrics_btn.clicked.connect(self.restoreRequested)
        self.vol_btn.clicked.connect(self._toggle_mute)
        self.vol_slider.valueChanged.connect(controller.set_volume)

        controller.trackChanged.connect(self._sync_track)
        controller.stateChanged.connect(self._sync_state)
        controller.positionChanged.connect(self._sync_position)
        controller.durationChanged.connect(self._sync_position)
        controller.volumeChanged.connect(self._sync_volume)
        controller.shuffleChanged.connect(self._sync_toggles)
        controller.repeatChanged.connect(self._sync_toggles)
        controller.sleepChanged.connect(self._sync_timer_label)
        controller.modeChanged.connect(self._sync_state)

        self._sync_track()
        self._sync_state()
        self._sync_position()

    # ---- ações
    def _toggle_mute(self) -> None:
        self.controller.set_muted(not self.controller.muted)

    def _on_timer(self, action) -> None:
        minutes = action.data()
        if isinstance(minutes, int):
            self.controller.set_sleep(minutes)

    def eventFilter(self, obj, event) -> bool:
        if event.type() == QEvent.Type.MouseButtonRelease and event.button() == Qt.MouseButton.LeftButton:
            if obj in (self.title, self.channel):
                self.restoreRequested.emit()
                return True
        return super().eventFilter(obj, event)

    # ---- sincronização
    def _sync_track(self) -> None:
        c = self.controller
        item = c.current_item
        if item is None:
            self.title.setText("")
            self.channel.setText("")
            self.art.set_pixmap(None)
            self._thumb_url = ""
            return
        title = c.title or "YouTube"
        if c.error_text:
            self.title.setText(f"{title} — {c.error_text}")
        elif c.loading:
            self.title.setText(tr("Carregando… {title}").format(title=title) if not c.playing else title)
        else:
            self.title.setText(title)
        self.channel.setText(c.channel or "YouTube")
        self.title.setToolTip(title)
        self.channel.setToolTip(c.channel or "")
        thumb = str(getattr(item, "thumb", "") or "")
        if thumb != self._thumb_url:
            self._thumb_url = thumb
            self.art.set_pixmap(None)
            if thumb:
                self.loader.request(thumb, self._apply_thumb)
        self._sync_state()
        self._sync_position()

    def _apply_thumb(self, pm: QPixmap) -> None:
        if shiboken6.isValid(self):
            self.art.set_pixmap(pm)

    def _sync_state(self) -> None:
        c = self.controller
        playing = c.playing and not c.loading
        name = "pause" if playing else "play"
        self.play_btn.setIcon(make_icon(name, "#ffffff", "#ffffff", size=20))
        self.play_btn.setToolTip(tr("Pausar") if playing else (tr("Carregando…") if c.loading else tr("Reproduzir")))
        self._sync_toggles()

    def _sync_toggles(self, *args) -> None:
        c = self.controller
        if self.shuffle_btn.isChecked() != c.shuffle:
            self.shuffle_btn.setChecked(c.shuffle)
        if self.repeat_btn.isChecked() != (c.repeat > 0):
            self.repeat_btn.setChecked(c.repeat > 0)
        self.repeat_btn.setIcon(make_icon("repeat_one" if c.repeat == 2 else "repeat",
                                         "#9b4dff" if c.repeat else "#c8c8c8", "#c9a6ff"))
        self.repeat_btn.setToolTip(tr({0: "Repetir: desligado", 1: "Repetir: fila", 2: "Repetir: uma faixa"}[c.repeat]))

    def _sync_timer_label(self, minutes: int) -> None:
        self.timer_btn.setToolTip(tr("Temporizador de sono: {m} min").format(m=minutes) if minutes
                                  else tr("Temporizador de sono"))

    def _sync_volume(self, value: int) -> None:
        c = self.controller
        if self.vol_slider.value() != value:
            self.vol_slider.blockSignals(True)
            self.vol_slider.setValue(value)
            self.vol_slider.blockSignals(False)
        muted = c.muted or value == 0
        self.vol_btn.setIcon(make_icon("mute" if muted else "volume", "#c8c8c8", "#c9a6ff"))
        self.vol_btn.setToolTip(tr("Reativar som") if muted else tr("Silenciar"))

    def _sync_position(self, *args) -> None:
        c = self.controller
        self.time_label.setText(f"{fmt_ms(c.position)} / {fmt_ms(c.duration)}")
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        c = self.controller
        if c.duration > 0:
            ratio = max(0.0, min(1.0, c.position / c.duration))
            width = int(self.width() * ratio)
            if width > 0:
                p = QPainter(self)
                p.fillRect(0, 0, width, 2, QColor("#7b2cbf"))
                p.end()

    def mouseDoubleClickEvent(self, event) -> None:
        self.restoreRequested.emit()
        super().mouseDoubleClickEvent(event)
