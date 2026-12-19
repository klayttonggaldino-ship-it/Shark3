"""Filtros de pesquisa do YouTube (equivalente ao "Filtrar" do YMusic).

Os filtros são codificados no parâmetro ``sp=`` do YouTube (protobuf em base64),
o mesmo usado pela interface web. O painel é um popup escuro com chips.
"""
from __future__ import annotations

import base64
import urllib.parse
from dataclasses import dataclass, replace

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget)

from .i18n import tr

# (chave, rótulo) na ordem em que aparecem no painel
KINDS = [("video", "Vídeos"), ("shorts", "Shorts"), ("channel", "Canais"), ("playlist", "Playlists"),
         ("movie", "Filmes")]
DURATIONS = [("short", "Menos de 3 minutos"), ("medium", "De 3 a 20 minutos"), ("long", "Com mais de 20 minutos")]
DATES = [("today", "Hoje"), ("week", "Esta semana"), ("month", "Este mês"), ("year", "Este ano")]
FEATURES = [("live", "Ao vivo"), ("4k", "4K"), ("hd", "Alta Definição"), ("subtitles", "Legendas/CC"),
            ("cc", "Creative Commons"), ("360", "360°"), ("vr180", "VR180"), ("3d", "3D"), ("hdr", "HDR"),
            ("location", "Local"), ("purchased", "Comprado")]
SORTS = [("", "Relevância"), ("popularity", "Popularidade")]

_KIND_VALUES = {"video": 1, "channel": 2, "playlist": 3, "movie": 4, "shorts": 9}
_DURATION_VALUES = {"short": 1, "long": 2, "medium": 3}
_DATE_VALUES = {"today": 2, "week": 3, "month": 4, "year": 5}
_FEATURE_FIELDS = {"hd": 4, "subtitles": 5, "cc": 6, "3d": 7, "live": 8, "purchased": 9, "4k": 14, "360": 15,
                   "location": 23, "hdr": 25, "vr180": 26}

_LABELS = dict(KINDS + DURATIONS + DATES + FEATURES + [("popularity", "Popularidade")])


def _varint(value: int) -> bytes:
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        out.append(byte | (0x80 if value else 0))
        if not value:
            return bytes(out)


def _tag_varint(field: int, value: int) -> bytes:
    return _varint(field << 3) + _varint(value)


def _tag_message(field: int, data: bytes) -> bytes:
    return _varint((field << 3) | 2) + _varint(len(data)) + data


@dataclass(frozen=True)
class SearchFilters:
    kind: str = ""                 # video | shorts | channel | playlist | movie
    duration: str = ""             # short | medium | long
    date: str = ""                 # today | week | month | year
    features: tuple[str, ...] = ()
    sort: str = ""                 # "" (relevância) | popularity

    def active(self) -> bool:
        return bool(self.kind or self.duration or self.date or self.features or self.sort)

    def sp(self) -> str:
        """Parâmetro ``sp`` pronto para a URL (base64 codificado p/ URL) ou ''."""
        inner = b""
        if self.date in _DATE_VALUES:
            inner += _tag_varint(1, _DATE_VALUES[self.date])
        if self.kind in _KIND_VALUES:
            inner += _tag_varint(2, _KIND_VALUES[self.kind])
        if self.duration in _DURATION_VALUES:
            inner += _tag_varint(3, _DURATION_VALUES[self.duration])
        for key in self.features:
            field = _FEATURE_FIELDS.get(key)
            if field:
                inner += _tag_varint(field, 1)
        outer = b""
        if self.sort == "popularity":
            outer += _tag_varint(1, 3)
        if inner:
            outer += _tag_message(2, inner)
        if not outer:
            return ""
        return urllib.parse.quote(base64.b64encode(outer).decode("ascii"), safe="")

    def summary(self) -> str:
        parts: list[str] = []
        if self.kind:
            parts.append(tr(_LABELS.get(self.kind, self.kind)))
        if self.duration:
            parts.append(tr(_LABELS.get(self.duration, self.duration)))
        if self.date:
            parts.append(tr(_LABELS.get(self.date, self.date)))
        parts.extend(tr(_LABELS.get(f, f)) for f in self.features)
        if self.sort:
            parts.append(tr(_LABELS.get(self.sort, self.sort)))
        return " · ".join(parts)


class _Flow(QWidget):
    """Layout de chips com quebra de linha (largura fixa)."""

    def __init__(self, width: int, spacing: int = 8, vspacing: int = 9, parent=None):
        super().__init__(parent)
        self.setFixedWidth(width)
        self._spacing = spacing
        self._vspacing = vspacing
        self._items: list[QWidget] = []

    def add(self, widget: QWidget) -> None:
        widget.setParent(self)
        widget.show()
        self._items.append(widget)
        self._relayout()

    def _relayout(self) -> None:
        x = y = row_h = 0
        avail = self.width()
        for widget in self._items:
            hint = widget.sizeHint()
            ww = max(hint.width(), widget.minimumWidth())
            hh = max(hint.height(), widget.minimumHeight())
            if x and x + ww > avail:
                x = 0
                y += row_h + self._vspacing
                row_h = 0
            widget.setGeometry(x, y, ww, hh)
            x += ww + self._spacing
            row_h = max(row_h, hh)
        self.setFixedHeight(y + row_h)


def _chip(text: str) -> QPushButton:
    button = QPushButton(text)
    button.setObjectName("ytFilterChip")
    button.setCheckable(True)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setFixedHeight(34)
    metrics = button.fontMetrics()
    button.setMinimumWidth(metrics.horizontalAdvance(text) + 34)
    return button


class FilterPanel(QFrame):
    """Popup "Filtrar pesquisa"."""

    applied = Signal(object)  # SearchFilters

    PANEL_WIDTH = 560
    FLOW_WIDTH = 512

    def __init__(self, current: SearchFilters | None = None, parent=None):
        super().__init__(parent, Qt.WindowType.Popup)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setObjectName("ytFilterPopup")
        self._state = current or SearchFilters()
        self._single: dict[str, QPushButton] = {}
        self._feature_buttons: dict[str, QPushButton] = {}

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        panel = QFrame()
        panel.setObjectName("ytFilterPanel")
        panel.setFixedWidth(self.PANEL_WIDTH)
        outer.addWidget(panel)

        lay = QVBoxLayout(panel)
        lay.setContentsMargins(24, 18, 24, 16)
        lay.setSpacing(0)

        title = QLabel(tr("Filtrar pesquisa"))
        title.setObjectName("ytFilterTitle")
        lay.addWidget(title)
        line = QFrame()
        line.setObjectName("ytFilterLine")
        line.setFixedHeight(1)
        lay.addSpacing(12)
        lay.addWidget(line)
        lay.addSpacing(10)

        self._add_section(lay, tr("TIPO"), KINDS, "kind")
        self._add_section(lay, tr("DURAÇÃO"), DURATIONS, "duration")
        self._add_section(lay, tr("DATA DO UPLOAD"), DATES, "date")
        self._add_features(lay)
        self._add_section(lay, tr("PRIORIDADE"), SORTS, "sort")

        lay.addSpacing(14)
        footer = QHBoxLayout()
        footer.setContentsMargins(0, 0, 0, 0)
        footer.setSpacing(10)
        clear = QPushButton(tr("Limpar"))
        clear.setObjectName("ytFilterClear")
        clear.setCursor(Qt.CursorShape.PointingHandCursor)
        clear.clicked.connect(self._clear)
        footer.addWidget(clear)
        footer.addStretch(1)
        cancel = QPushButton(tr("Cancelar"))
        cancel.setObjectName("ytFilterCancel")
        cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel.clicked.connect(self.close)
        footer.addWidget(cancel)
        apply_btn = QPushButton(tr("Aplicar"))
        apply_btn.setObjectName("ytPrimary")
        apply_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_btn.clicked.connect(self._apply)
        footer.addWidget(apply_btn)
        lay.addLayout(footer)

    # ---- construção
    def _heading(self, lay: QVBoxLayout, text: str, top: int = 12) -> None:
        lay.addSpacing(top)
        label = QLabel(text)
        label.setObjectName("ytFilterHeading")
        lay.addWidget(label)
        lay.addSpacing(8)

    def _add_section(self, lay: QVBoxLayout, heading: str, options, attr: str) -> None:
        self._heading(lay, heading)
        flow = _Flow(self.FLOW_WIDTH)
        selected = getattr(self._state, attr)
        buttons: dict[str, QPushButton] = {}
        for key, text in options:
            button = _chip(tr(text))
            button.setChecked(key == selected)
            button.clicked.connect(lambda checked, k=key, b=button, a=attr: self._on_single(a, k, b))
            buttons[key] = button
            flow.add(button)
        self._single[attr] = buttons  # type: ignore[assignment]
        lay.addWidget(flow)

    def _add_features(self, lay: QVBoxLayout) -> None:
        self._heading(lay, tr("CARACTERÍSTICAS"))
        flow = _Flow(self.FLOW_WIDTH)
        chosen = set(self._state.features)
        for key, text in FEATURES:
            button = _chip(tr(text))
            button.setChecked(key in chosen)
            button.clicked.connect(lambda checked, k=key: self._on_feature(k, checked))
            self._feature_buttons[key] = button
            flow.add(button)
        lay.addWidget(flow)

    # ---- interação
    def _on_single(self, attr: str, key: str, button: QPushButton) -> None:
        buttons = self._single[attr]
        if not button.isChecked():
            value = ""
        else:
            value = key
            for other_key, other in buttons.items():
                if other_key != key:
                    other.setChecked(False)
        self._state = replace(self._state, **{attr: value})

    def _on_feature(self, key: str, checked: bool) -> None:
        chosen = set(self._state.features)
        if checked:
            chosen.add(key)
        else:
            chosen.discard(key)
        ordered = tuple(k for k, _ in FEATURES if k in chosen)
        self._state = replace(self._state, features=ordered)

    def _clear(self) -> None:
        self._state = SearchFilters()
        for buttons in self._single.values():
            for button in buttons.values():
                button.setChecked(False)
        for button in self._feature_buttons.values():
            button.setChecked(False)

    def _apply(self) -> None:
        self.applied.emit(self._state)
        self.close()
