"""Player de áudio/vídeo do YouTube integrado à área YouTube do Shark3.

- O stream é resolvido pelo yt-dlp em segundo plano (QMediaPlayer + QAudioOutput).
- "Só áudio" toca o melhor stream de áudio (m4a) direto da rede.
- Modo vídeo usa o stream progressivo mp4 quando disponível; para qualidades
  maiores o yt-dlp baixa vídeo+áudio e junta num mp4 em cache local.
- PlayerController concentra o estado; FullPlayer (tela cheia) e MiniBar
  (barra inferior) são apenas duas visões do mesmo controlador.
"""
from __future__ import annotations

import logging
import random

import shiboken6
from PySide6.QtCore import (QEvent, QObject, QPointF, QRectF, QRunnable, QSize, Qt, QThreadPool, QTimer, QUrl, Signal)
from PySide6.QtGui import (QColor, QDesktopServices, QFont, QFontMetrics, QGuiApplication, QLinearGradient, QPainter,
                           QPainterPath, QPen, QPixmap, QPalette)
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMenu, QPushButton, QSizePolicy,
                               QSlider, QStackedWidget, QStyle, QToolButton, QVBoxLayout, QWidget)

from .i18n import tr
from .yt_icons import make_icon
from .yt_player_widgets import (QUALITIES, ArtView, AudioStage, ElidedLabel, QueueRow, SeekSlider,
                                WaveformWidget)
from .yt_stream import CACHE_DIR, _ResolveSignals, _ResolveTask, resolve_stream  # noqa: F401 (reexport)
from .yt_util import fmt_ms, fmt_seconds  # noqa: F401 (reexport)

log = logging.getLogger("yt_player")


# resolução de streams/proxy em app/yt_stream.py


# --------------------------------------------------------------------------- controlador
class PlayerController(QObject):
    trackChanged = Signal()
    queueChanged = Signal()
    stateChanged = Signal()
    positionChanged = Signal(int)
    durationChanged = Signal(int)
    modeChanged = Signal()
    volumeChanged = Signal(int)
    shuffleChanged = Signal(bool)
    repeatChanged = Signal(int)
    sleepChanged = Signal(int)

    QUALITIES = QUALITIES  # definida em yt_player_widgets

    def __init__(self, cfg, parent: QObject | None = None):
        super().__init__(parent)
        self.cfg = cfg
        self.queue: list = []
        self.index = -1
        self.mode = "audio"
        self.quality = "auto"
        self.loading = False
        self.loading_text = ""
        self.error_text = ""
        self.playing = False
        self.title = ""
        self.channel = ""
        self.shuffle = False
        self.repeat = 0            # 0 off, 1 all, 2 one
        self.position = 0
        self.duration = 0
        self.volume = 80
        self.muted = False
        self.sleep_minutes = 0
        self.stream_height = 0

        self._rid = 0
        self._pending_seek = 0
        self._want_play = False
        self._tasks: set[_ResolveTask] = set()
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(2)
        self._signals = _ResolveSignals(self)
        self._signals.done.connect(self._on_resolved)
        self._signals.failed.connect(self._on_failed)

        self._player = QMediaPlayer(self)
        self._audio = QAudioOutput(self)
        self._player.setAudioOutput(self._audio)
        self._audio.setVolume(self.volume / 100)
        self._player.positionChanged.connect(self._on_position)
        self._player.durationChanged.connect(self._on_duration)
        self._player.playbackStateChanged.connect(self._on_playback_state)
        self._player.mediaStatusChanged.connect(self._on_media_status)
        self._player.errorOccurred.connect(self._on_player_error)
        self._video_widget: QVideoWidget | None = None

        self._sleep_timer = QTimer(self)
        self._sleep_timer.setSingleShot(True)
        self._sleep_timer.timeout.connect(self._on_sleep)

        # at\u00e9 2 reconex\u00f5es autom\u00e1ticas quando o stream falha (URLs do googlevideo
        # podem devolver 403 de forma intermitente)
        self._retries = 0
        self._retry_timer = QTimer(self)
        self._retry_timer.setSingleShot(True)
        self._retry_timer.timeout.connect(self._retry_stream)

    # ---- utilidades
    @property
    def current_item(self):
        if 0 <= self.index < len(self.queue):
            return self.queue[self.index]
        return None

    def has_track(self) -> bool:
        return self.current_item is not None

    def set_video_widget(self, widget: QVideoWidget) -> None:
        self._video_widget = widget
        self._apply_video_output()

    def _apply_video_output(self) -> None:
        if self._video_widget is None:
            return
        self._player.setVideoOutput(self._video_widget if self.mode == "video" else None)

    # ---- fila
    def play_items(self, items: list, start_index: int = 0) -> None:
        if not items:
            return
        target = items[start_index] if 0 <= start_index < len(items) else items[0]
        playable = [it for it in items if getattr(it, "kind", "video") == "video"]
        if not playable:
            return
        if target not in playable:
            target = playable[0]
        self.queue = playable
        self.index = playable.index(target)
        self.queueChanged.emit()
        self._start_current(0, autoplay=True)

    def play_index(self, index: int) -> None:
        if not (0 <= index < len(self.queue)):
            return
        if index == self.index and not self.error_text:
            self._want_play = True
            if self._player.playbackState() != QMediaPlayer.PlaybackState.PlayingState:
                self._player.play()
            return
        self.index = index
        self.queueChanged.emit()
        self._start_current(0, autoplay=True)

    def next(self) -> None:
        n = len(self.queue)
        if n == 0:
            return
        if n == 1:
            self.position = 0
            self.seek(0)
            self._want_play = True
            self._player.play()
            return
        if self.shuffle:
            index = random.choice([i for i in range(n) if i != self.index])
        else:
            index = (self.index + 1) % n
        self.play_index(index)

    def prev(self) -> None:
        n = len(self.queue)
        if n == 0:
            return
        if self.position > 3000 and not self.loading:
            self.seek(0)
            return
        if n == 1:
            self.seek(0)
            return
        if self.shuffle:
            index = random.choice([i for i in range(n) if i != self.index])
        else:
            index = (self.index - 1) % n
        self.play_index(index)

    # ---- reprodução
    def _start_current(self, seek_ms: int = 0, autoplay: bool = True, keep_retry: bool = False) -> None:
        item = self.current_item
        if item is None:
            return
        if not keep_retry:
            self._retry_timer.stop()
            self._retries = 0
        self._rid += 1
        rid = self._rid
        self._want_play = autoplay
        self.loading = True
        self.loading_text = tr("Carregando…")
        self.error_text = ""
        self.title = str(getattr(item, "title", "") or "")
        self.channel = str(getattr(item, "channel", "") or "")
        self.position = max(0, int(seek_ms))
        self.duration = int(getattr(item, "duration", 0) or 0) * 1000
        self.stream_height = 0
        self.playing = False
        self._pending_seek = max(0, int(seek_ms))
        self._player.stop()
        self.trackChanged.emit()
        self.positionChanged.emit(self.position)
        self.durationChanged.emit(self.duration)
        self.stateChanged.emit()
        task = _ResolveTask(rid, self.cfg.snapshot(), item, self.mode, self.quality, self._signals)
        self._tasks.add(task)
        self._pool.start(task)

    def _on_resolved(self, rid: int, res: dict) -> None:
        self._tasks = {t for t in self._tasks if t.rid != rid}
        if rid != self._rid:
            return
        self.loading = False
        self.error_text = ""
        self.title = res.get("title") or self.title
        self.channel = res.get("channel") or self.channel
        if res.get("duration"):
            self.duration = int(res["duration"]) * 1000
        self.stream_height = int(res.get("height") or 0)
        self._apply_video_output()
        source = QUrl.fromLocalFile(res["url"]) if res.get("local") else QUrl(res["url"])
        self._player.setSource(source)
        if self._want_play:
            self._player.play()
        self.durationChanged.emit(self.duration)
        self.trackChanged.emit()
        self.stateChanged.emit()

    def _on_failed(self, rid: int, message: str) -> None:
        self._tasks = {t for t in self._tasks if t.rid != rid}
        if rid != self._rid:
            return
        self.loading = False
        self.playing = False
        self.error_text = tr(message)
        self.errorOccurred.emit(self.error_text)
        self.trackChanged.emit()
        self.stateChanged.emit()

    def toggle_play(self) -> None:
        if self.current_item is None or self.loading:
            return
        if self.error_text:
            self._start_current(0, autoplay=True)
            return
        if self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self._want_play = False
            self._player.pause()
        else:
            self._want_play = True
            if self._player.mediaStatus() == QMediaPlayer.MediaStatus.EndOfMedia:
                self._player.setPosition(0)
            self._player.play()

    def pause(self) -> None:
        if self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self._want_play = False
            self._player.pause()

    def seek(self, ms: int) -> None:
        target = max(0, int(ms))
        if self.duration > 0:
            target = min(target, self.duration)
        self.position = target
        self.positionChanged.emit(target)
        if self.loading:
            self._pending_seek = target
        else:
            self._player.setPosition(target)

    def set_quality(self, mode: str, quality: str) -> None:
        if mode == self.mode and quality == self.quality:
            return
        keep_pos = self.position
        want_play = self.playing or self.loading
        self.mode = mode
        self.quality = quality
        self._apply_video_output()
        self.modeChanged.emit()
        if self.current_item is not None:
            self._start_current(keep_pos, autoplay=want_play)

    # ---- ajustes
    def set_shuffle(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if self.shuffle != enabled:
            self.shuffle = enabled
            self.shuffleChanged.emit(enabled)

    def cycle_repeat(self) -> None:
        self.repeat = (self.repeat + 1) % 3
        self.repeatChanged.emit(self.repeat)

    def set_volume(self, value: int) -> None:
        value = max(0, min(100, int(value)))
        self.volume = value
        if value > 0 and self.muted:
            self.muted = False
            self._audio.setMuted(False)
        self._audio.setVolume(value / 100)
        self.volumeChanged.emit(value)

    def set_muted(self, muted: bool) -> None:
        self.muted = bool(muted)
        self._audio.setMuted(self.muted)
        self.volumeChanged.emit(self.volume)

    def set_sleep(self, minutes: int) -> None:
        self.sleep_minutes = max(0, int(minutes))
        if self.sleep_minutes <= 0:
            self._sleep_timer.stop()
        else:
            self._sleep_timer.start(self.sleep_minutes * 60 * 1000)
        self.sleepChanged.emit(self.sleep_minutes)

    def _on_sleep(self) -> None:
        self.sleep_minutes = 0
        self.sleepChanged.emit(0)
        self.pause()

    # ---- slots do QMediaPlayer
    def _on_position(self, pos: int) -> None:
        self.position = int(pos)
        self.positionChanged.emit(self.position)

    def _on_duration(self, duration: int) -> None:
        if duration > 0:
            self.duration = int(duration)
            self.durationChanged.emit(self.duration)

    def _on_playback_state(self, state) -> None:
        self.playing = state == QMediaPlayer.PlaybackState.PlayingState
        self.stateChanged.emit()

    def _on_media_status(self, status) -> None:
        if status == QMediaPlayer.MediaStatus.LoadedMedia:
            if self._pending_seek > 0:
                target = self._pending_seek
                self._pending_seek = 0
                self._player.setPosition(int(target))
        elif status == QMediaPlayer.MediaStatus.EndOfMedia:
            self._handle_end()
        elif status == QMediaPlayer.MediaStatus.InvalidMedia:
            if not self.loading and self.current_item is not None and not self.error_text:
                self._set_stream_error(tr("Não foi possível reproduzir este vídeo."))

    def _on_player_error(self, error, message: str = "") -> None:
        if error == QMediaPlayer.Error.NoError or self.loading:
            return
        log.warning("QMediaPlayer: %s %s", error, message)
        self._set_stream_error(tr("Falha ao reproduzir o stream. Tente outra qualidade ou outro vídeo."))

    def _set_stream_error(self, message: str) -> None:
        """Marca erro de stream; tenta reconectar até 2 vezes antes de desistir."""
        if self.current_item is not None and self._retries < 2:
            self._retries += 1
            self.loading = True
            self.playing = False
            self.error_text = ""
            self._player.stop()
            self.trackChanged.emit()
            self.stateChanged.emit()
            self._retry_timer.start(400)
            return
        self.loading = False
        self.playing = False
        self.error_text = message
        self.trackChanged.emit()
        self.stateChanged.emit()

    def _retry_stream(self) -> None:
        if self.current_item is None or self.error_text or not self.loading:
            return
        self._start_current(self.position, autoplay=True, keep_retry=True)

    def _handle_end(self) -> None:
        n = len(self.queue)
        if n == 0:
            return
        if self.repeat == 2:
            self._want_play = True
            self._player.setPosition(0)
            self._player.play()
            return
        if n == 1:
            if self.repeat == 1:
                self._start_current(0, autoplay=True)
            else:
                self.playing = False
                self.position = self.duration
                self.positionChanged.emit(self.position)
                self.stateChanged.emit()
            return
        if self.shuffle:
            index = random.choice([i for i in range(n) if i != self.index])
        else:
            nxt = self.index + 1
            if nxt < n:
                index = nxt
            elif self.repeat == 1:
                index = 0
            else:
                self.playing = False
                self.position = self.duration
                self.positionChanged.emit(self.position)
                self.stateChanged.emit()
                return
        self.index = index
        self.queueChanged.emit()
        self._start_current(0, autoplay=True)

    # ---- encerramento
    def shutdown(self) -> None:
        self._rid += 1
        self._sleep_timer.stop()
        try:
            self._player.stop()
            self._player.setSource(QUrl())
        except RuntimeError:
            pass
        self._pool.clear()
        self._pool.waitForDone(1200)


# --------------------------------------------------------------------------- widgets base
# widgets internos (ElidedLabel, ArtView, SeekSlider, WaveformWidget, AudioStage, QueueRow)
# ficam em app/yt_player_widgets.py


# FullPlayer e MiniBar ficam em app/yt_player_views.py
from .yt_player_views import FullPlayer, MiniBar  # noqa: E402,F401 (reexport)
