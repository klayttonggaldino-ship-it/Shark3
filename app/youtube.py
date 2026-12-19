"""Página YouTube do Shark3 (estilo YMusic).

A coleta de dados fica em `yt_feed.py`, os widgets em `yt_widgets.py`, os
filtros em `yt_filters.py` e o player em `yt_player.py`/`yt_stream.py`.
Este módulo contém apenas a montagem e a lógica da página (`YouTubePage`).
"""
from __future__ import annotations

import itertools
import logging

from PySide6.QtCore import QPoint, QSize, Qt, QThreadPool, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QScrollArea, QSizePolicy, QStackedLayout, QStackedWidget, QToolButton, QVBoxLayout,
                               QWidget)

from .i18n import tr
from .paths import APP_NAME
from .yt_feed import MediaItem, fetch_feed, fetch_playlist, fmt_duration  # noqa: F401 (reexport)
from .yt_filters import FilterPanel, SearchFilters
from .yt_icons import make_icon as _icon
from .yt_player import FullPlayer, MiniBar, PlayerController
from .yt_widgets import (CardGrid, DetailView, LogoBadge, PlaceholderView, ThumbLoader, _FeedSignals, _FeedTask,
                         _PlaylistSignals, _PlaylistTask)

log = logging.getLogger("youtube")

# consultas usadas nos chips (o filtro sp=EgIQAw devolve mixes/playlists)
CATEGORIES = {
    "all": ("Tudo", "mix músicas para ouvir"),
    "music": ("Música", "músicas mais ouvidas 2026"),
    "mixes": ("Mixes", "mix música"),
    "funk": ("Funk", "mix funk"),
    "sertanejo": ("Sertanejo", "mix sertanejo"),
    "gospel": ("Gospel", "mix gospel"),
    "pagode": ("Pagode", "mix pagode"),
    "rock": ("Rock", "mix rock"),
    "pop": ("Pop", "mix pop"),
    "eletronica": ("Eletrônica", "mix eletrônica"),
    "hiphop": ("Hip Hop", "mix hip hop"),
    "mpb": ("MPB", "mix mpb"),
    "forro": ("Forró", "mix forró"),
    "samba": ("Samba", "mix samba"),
    "aovivo": ("Ao vivo", "música ao vivo"),
}
CHIP_ORDER = list(CATEGORIES)


class YouTubePage(QWidget):
    download_requested = Signal(str)
    downloads_requested = Signal()
    settings_requested = Signal()

    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self._req = itertools.count(1)
        self._feed_cache: dict[str, list[MediaItem]] = {}
        self._feed_keys: dict[int, str] = {}
        self._feed_titles: dict[int, str] = {}
        self._feed_tasks: set[_FeedTask] = set()
        self._playlist_tasks: set[_PlaylistTask] = set()
        self._active_feed = 0
        self._playlist_req = 0
        self._loaded = False
        self._collapsed = False
        self._current_nav = "discover"
        self._grid_title = "Início"
        self._grid_chips = True
        self._detail_search = False
        self.filters = SearchFilters()
        self._last_search: tuple[str, str] | None = None
        self._minimized = False

        self.loader = ThumbLoader(self)
        self._feed_pool = QThreadPool(self)
        self._feed_pool.setMaxThreadCount(2)
        self._feed_signals = _FeedSignals(self)
        self._feed_signals.done.connect(self._on_feed_done)
        self._feed_signals.failed.connect(self._on_feed_failed)
        self._playlist_signals = _PlaylistSignals(self)
        self._playlist_signals.done.connect(self._on_playlist_done)
        self._playlist_signals.failed.connect(self._on_playlist_failed)

        self.controller = PlayerController(cfg, self)

        self.setObjectName("ytPage")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._build()

    # ---- construção
    def _build(self) -> None:
        self.outer = QStackedLayout(self)
        self.outer.setContentsMargins(0, 0, 0, 0)

        self.browse = QWidget()
        self.browse.setObjectName("ytBrowse")
        self.browse.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        bl = QVBoxLayout(self.browse)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(0)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(0)
        top.addWidget(self._build_sidebar())

        main = QWidget()
        main.setObjectName("ytMain")
        main.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        ml = QVBoxLayout(main)
        ml.setContentsMargins(0, 0, 0, 0)
        ml.setSpacing(0)
        ml.addWidget(self._build_header())
        ml.addWidget(self._build_search())
        ml.addWidget(self._build_chips())

        self.stack = QStackedWidget()
        self.grid = CardGrid(self.loader)
        self.grid.activated.connect(self._open_detail)
        self.grid.play_requested.connect(self._play_from_grid)
        self.grid.download_requested.connect(lambda item: self.download_requested.emit(item.url))
        self.detail = DetailView(self.loader)
        self.detail.back_requested.connect(self._back_to_grid)
        self.detail.download_requested.connect(lambda item: self.download_requested.emit(item.url))
        self.detail.play_requested.connect(self._play_detail)
        self.detail.play_track.connect(self._play_track)
        self.detail.track_download.connect(self.download_requested)
        self.detail.playlist_requested.connect(self._load_playlist_preview)
        self.placeholder = PlaceholderView()
        self.stack.addWidget(self.grid)
        self.stack.addWidget(self.detail)
        self.stack.addWidget(self.placeholder)
        ml.addWidget(self.stack, 1)
        top.addWidget(main, 1)
        bl.addLayout(top, 1)

        self.mini = MiniBar(self.controller, self.loader)
        self.mini.restoreRequested.connect(self._restore_player)
        self.mini.hide()
        bl.addWidget(self.mini)

        self.outer.addWidget(self.browse)

        self.player = FullPlayer(self.controller, self.loader)
        self.player.minimizeRequested.connect(self._minimize_player)
        self.player.downloadRequested.connect(self.download_requested)
        self.outer.addWidget(self.player)
        self.outer.setCurrentWidget(self.browse)

        self.controller.trackChanged.connect(self._sync_mini)
        self.controller.queueChanged.connect(self._sync_mini)

    def _build_sidebar(self) -> QWidget:
        self.sidebar = QFrame()
        self.sidebar.setObjectName("ytSidebar")
        self.sidebar.setFixedWidth(232)
        lay = QVBoxLayout(self.sidebar)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(4)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        self.hamburger = QToolButton()
        self.hamburger.setObjectName("ytHamburger")
        self.hamburger.setIcon(_icon("hamburger", "#d0d0d0"))
        self.hamburger.setIconSize(QSize(20, 20))
        self.hamburger.setFixedSize(36, 36)
        self.hamburger.setCursor(Qt.CursorShape.PointingHandCursor)
        self.hamburger.setToolTip(tr("Recolher menu"))
        self.hamburger.clicked.connect(self._toggle_sidebar)
        top.addWidget(self.hamburger)
        top.addStretch(1)
        lay.addLayout(top)
        lay.addSpacing(6)

        self.brand_row = QWidget()
        brand = QHBoxLayout(self.brand_row)
        brand.setContentsMargins(4, 0, 0, 0)
        brand.setSpacing(10)
        brand.addWidget(LogoBadge())
        self.brand_text = QWidget()
        bt = QVBoxLayout(self.brand_text)
        bt.setContentsMargins(0, 0, 0, 0)
        bt.setSpacing(0)
        name = QLabel(APP_NAME)
        name.setObjectName("ytBrand")
        sub = QLabel("YouTube")
        sub.setObjectName("ytBrandSub")
        bt.addWidget(name)
        bt.addWidget(sub)
        brand.addWidget(self.brand_text)
        brand.addStretch(1)
        lay.addWidget(self.brand_row)
        lay.addSpacing(12)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_buttons: dict[str, QToolButton] = {}
        for key, label, icon_name in (
            ("discover", "Descobrir", "home"),
            ("music", "YT Music", "music"),
            ("library", "Biblioteca", "library"),
            ("history", "Ouvir de novo", "history"),
        ):
            button = self._nav_button(tr(label), icon_name, checkable=True)
            button.clicked.connect(lambda _=False, k=key: self._on_nav(k))
            self.nav_group.addButton(button)
            self.nav_buttons[key] = button
            lay.addWidget(button)

        lay.addSpacing(6)
        downloads = self._nav_button(tr("Gerenciador de downloads"), "download")
        downloads.clicked.connect(self.downloads_requested)
        lay.addWidget(downloads)
        settings = self._nav_button(tr("Configurações"), "settings")
        settings.clicked.connect(self.settings_requested)
        lay.addWidget(settings)
        lay.addStretch(1)

        self.bottom_labels: list[QWidget] = []
        external = self._nav_button(tr("Abrir no navegador"), "external")
        external.setToolTip(tr("Abrir o YouTube no navegador padrão"))
        external.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("https://www.youtube.com")))
        lay.addWidget(external)
        self.bottom_labels.append(external)
        about = QLabel(f"{APP_NAME}\n{tr('YouTube integrado')}")
        about.setObjectName("ytBrandSub")
        about.setContentsMargins(10, 6, 0, 0)
        lay.addWidget(about)
        self.bottom_labels.append(about)

        self.nav_buttons["discover"].setChecked(True)
        return self.sidebar

    def _nav_button(self, text: str, icon_name: str, checkable: bool = False) -> QToolButton:
        button = QToolButton()
        button.setObjectName("ytNav" if checkable else "ytNavAction")
        button.setText(text)
        button.setIcon(_icon(icon_name))
        button.setIconSize(QSize(18, 18))
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        button.setCheckable(checkable)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        button.setFixedHeight(42)
        return button

    def _build_header(self) -> QWidget:
        head = QWidget()
        head.setObjectName("ytHeader")
        head.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        head.setFixedHeight(72)
        lay = QGridLayout(head)
        lay.setContentsMargins(24, 0, 24, 0)
        lay.setHorizontalSpacing(12)
        lay.setColumnStretch(0, 1)
        lay.setColumnStretch(2, 1)

        self.header_title = QLabel(tr("Início"))
        self.header_title.setObjectName("ytTitle")
        lay.addWidget(self.header_title, 0, 0, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        tabs = QWidget()
        tabs_lay = QHBoxLayout(tabs)
        tabs_lay.setContentsMargins(0, 0, 0, 0)
        tabs_lay.setSpacing(6)
        self.tab_group = QButtonGroup(self)
        self.tab_group.setExclusive(True)
        self.tab_buttons: dict[str, QToolButton] = {}
        for key, icon_name, tip in (
            ("home", "home", "Início"),
            ("music", "music", "YT Music"),
            ("favorites", "star", "Favoritos"),
            ("trending", "trend", "Tendências"),
            ("account", "account", "Conta"),
        ):
            button = QToolButton()
            button.setObjectName("ytTab")
            button.setIcon(_icon(icon_name))
            button.setIconSize(QSize(20, 20))
            button.setCheckable(True)
            button.setFixedSize(46, 46)
            button.setToolTip(tr(tip))
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _=False, k=key: self._on_tab(k))
            self.tab_group.addButton(button)
            self.tab_buttons[key] = button
            tabs_lay.addWidget(button)
        self.tab_buttons["home"].setChecked(True)
        lay.addWidget(tabs, 0, 1, Qt.AlignmentFlag.AlignCenter)

        right = QWidget()
        right_lay = QHBoxLayout(right)
        right_lay.setContentsMargins(0, 0, 0, 0)
        right_lay.setSpacing(6)
        search = QToolButton()
        search.setObjectName("ytIconBtn")
        search.setIcon(_icon("search", "#d0d0d0"))
        search.setIconSize(QSize(20, 20))
        search.setFixedSize(40, 40)
        search.setToolTip(tr("Buscar no YouTube"))
        search.setCursor(Qt.CursorShape.PointingHandCursor)
        search.clicked.connect(self._toggle_search)
        right_lay.addWidget(search)
        lay.addWidget(right, 0, 2, Qt.AlignmentFlag.AlignRight)
        return head

    def _build_search(self) -> QWidget:
        self.search_wrap = QFrame()
        self.search_wrap.setObjectName("ytSearchWrap")
        self.search_wrap.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.search_wrap.setFixedHeight(56)
        lay = QHBoxLayout(self.search_wrap)
        lay.setContentsMargins(28, 0, 28, 10)
        lay.setSpacing(8)
        self.search_edit = QLineEdit()
        self.search_edit.setObjectName("ytSearch")
        self.search_edit.setPlaceholderText(tr("Buscar vídeos, canais, playlists…"))
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.returnPressed.connect(self._do_search)
        lay.addWidget(self.search_edit, 1)
        self.filter_btn = QToolButton()
        self.filter_btn.setObjectName("ytFilterBtn")
        self.filter_btn.setText(tr("Filtrar"))
        self.filter_btn.setIcon(_icon("filter", "#d0d0d0", "#ffffff"))
        self.filter_btn.setIconSize(QSize(18, 18))
        self.filter_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.filter_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.filter_btn.setFixedHeight(36)
        self.filter_btn.setToolTip(tr("Filtrar pesquisa"))
        self.filter_btn.clicked.connect(self._open_filter)
        lay.addWidget(self.filter_btn)
        self.filter_badge = QLabel("")
        self.filter_badge.setObjectName("ytFilterBadge")
        self.filter_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.filter_badge.hide()
        lay.addWidget(self.filter_badge)
        go = QPushButton(tr("Buscar"))
        go.setObjectName("ytPrimary")
        go.setCursor(Qt.CursorShape.PointingHandCursor)
        go.clicked.connect(self._do_search)
        lay.addWidget(go)
        close = QToolButton()
        close.setObjectName("ytIconBtn")
        close.setText("✕")
        close.setToolTip(tr("Fechar busca"))
        close.setFixedSize(36, 36)
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        close.clicked.connect(self._hide_search)
        lay.addWidget(close)
        self.search_wrap.hide()
        return self.search_wrap

    def _build_chips(self) -> QWidget:
        self.chips_scroll = QScrollArea()
        self.chips_scroll.setWidgetResizable(True)
        self.chips_scroll.setFixedHeight(56)
        self.chips_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.chips_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.chips_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        lay = QHBoxLayout(inner)
        lay.setContentsMargins(28, 4, 28, 8)
        lay.setSpacing(8)
        self.chip_group = QButtonGroup(self)
        self.chip_group.setExclusive(True)
        self.chip_buttons: dict[str, QPushButton] = {}
        for key in CHIP_ORDER:
            label = tr(CATEGORIES[key][0])
            chip = QPushButton(label)
            chip.setObjectName("ytChip")
            chip.setCheckable(True)
            chip.setCursor(Qt.CursorShape.PointingHandCursor)
            chip.clicked.connect(lambda _=False, k=key: self._on_chip(k))
            self.chip_group.addButton(chip)
            self.chip_buttons[key] = chip
            lay.addWidget(chip)
        lay.addStretch(1)
        self.chip_buttons["all"].setChecked(True)
        self.chips_scroll.setWidget(inner)
        return self.chips_scroll

    # ---- filtros
    def _open_filter(self) -> None:
        panel = FilterPanel(self.filters, self)
        panel.applied.connect(self._apply_filters)
        panel.adjustSize()
        pos = self.filter_btn.mapToGlobal(self.filter_btn.rect().bottomLeft()) + QPoint(-self.filter_btn.width() * 2, 8)
        screen = QGuiApplication.screenAt(pos) or QGuiApplication.primaryScreen()
        if screen is not None:
            area = screen.availableGeometry()
            if pos.x() + panel.width() > area.right():
                pos.setX(max(area.left(), area.right() - panel.width()))
            if pos.x() < area.left():
                pos.setX(area.left())
            if pos.y() + panel.height() > area.bottom():
                pos.setY(max(area.top(), area.bottom() - panel.height()))
        panel.move(pos)
        panel.show()

    def _apply_filters(self, filters: SearchFilters) -> None:
        self.filters = filters
        self._update_filter_badge()
        if self._last_search is not None:
            query, title = self._last_search
            self._load_search(query, title)
        else:
            query = self.search_edit.text().strip()
            if query:
                self._load_search(query, tr("Resultados"))
            else:
                self.search_wrap.show()
                self.search_edit.setFocus()

    def _update_filter_badge(self) -> None:
        count = sum(1 for part in (self.filters.kind, self.filters.duration, self.filters.date,
                                   self.filters.sort) if part) + len(self.filters.features)
        self.filter_badge.setText(str(count) if count else "")
        self.filter_badge.setVisible(count > 0)
        self.filter_btn.setToolTip(self.filters.summary() or tr("Filtrar pesquisa"))
        self.filter_btn.setProperty("active", count > 0)
        self.filter_btn.style().unpolish(self.filter_btn)
        self.filter_btn.style().polish(self.filter_btn)

    # ---- navegação
    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not self._loaded:
            self._loaded = True
            self._load_category("all", tr("Início"))

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self.controller.pause()

    def _on_chip(self, key: str) -> None:
        self._load_category(key, tr("Início"))

    def _on_nav(self, key: str) -> None:
        self._current_nav = key
        if key == "discover":
            self._load_category("all", tr("Início"))
        elif key == "music":
            self._load_category("music", "YT Music")
        elif key == "library":
            self._show_placeholder(tr("Biblioteca"), tr("Seus downloads concluídos e playlists salvas aparecerão aqui."))
        elif key == "history":
            self._show_placeholder(tr("Ouvir de novo"), tr("O histórico de reprodução aparecerá aqui."))

    def _on_tab(self, key: str) -> None:
        if key == "home":
            self._on_nav("discover")
            self.nav_buttons["discover"].setChecked(True)
        elif key == "music":
            self._on_nav("music")
            self.nav_buttons["music"].setChecked(True)
        elif key == "favorites":
            self._show_placeholder(tr("Favoritos"), tr("Marque vídeos e playlists como favoritos para encontrá-los aqui."))
        elif key == "trending":
            self._load_search("música viral 2026", tr("Tendências"))
        elif key == "account":
            self._show_placeholder(tr("Conta"), tr("Entre com sua conta do YouTube para ver recomendações e sua biblioteca."))

    def _set_nav(self, key: str | None) -> None:
        if key and key in self.nav_buttons:
            self.nav_buttons[key].setChecked(True)

    def _toggle_sidebar(self) -> None:
        self._collapsed = not self._collapsed
        self.sidebar.setFixedWidth(72 if self._collapsed else 232)
        self.brand_row.setVisible(not self._collapsed)
        for button in self.nav_buttons.values():
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly if self._collapsed
                                      else Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        for widget in self.bottom_labels:
            widget.setVisible(not self._collapsed)
        self.hamburger.setToolTip(tr("Expandir menu") if self._collapsed else tr("Recolher menu"))

    def _toggle_search(self) -> None:
        if self.search_wrap.isVisible():
            self._hide_search()
        else:
            self.search_wrap.show()
            self.search_edit.setFocus()
            self.search_edit.selectAll()

    def _hide_search(self) -> None:
        self.search_wrap.hide()

    def _do_search(self) -> None:
        query = self.search_edit.text().strip()
        if query:
            self._load_search(query, tr("Resultados"))

    # ---- dados
    def _load_category(self, key: str, title: str) -> None:
        self.header_title.setText(title)
        self.chips_scroll.setVisible(True)
        self._show_grid()
        self._set_nav("music" if key == "music" else "discover")
        chip = self.chip_buttons.get(key)
        if chip is not None:
            chip.setChecked(True)
        self._request_feed(f"cat:{key}", CATEGORIES[key][1], True, title)

    def _load_search(self, query: str, title: str) -> None:
        self._last_search = (query, title)
        self.header_title.setText(title)
        self.chips_scroll.setVisible(False)
        self._show_grid()
        self._request_feed(f"search:{query}|{self.filters.sp()}", query, False, title, self.filters)

    def _request_feed(self, cache_key: str, query: str, playlists: bool, title: str,
                      filters: SearchFilters | None = None) -> None:
        self._grid_title = title
        self._grid_chips = playlists
        cached = self._feed_cache.get(cache_key)
        if cached is not None:
            self.grid.set_items(cached)
            return
        self.grid.show_loading()
        rid = next(self._req)
        self._active_feed = rid
        self._feed_keys[rid] = cache_key
        self._feed_titles[rid] = title
        task = _FeedTask(rid, self.cfg.snapshot(), query, playlists, 18, self._feed_signals, filters)
        self._feed_tasks.add(task)
        self._feed_pool.start(task)

    def _on_feed_done(self, rid: int, items: list) -> None:
        self._feed_tasks = {t for t in self._feed_tasks if t.rid != rid}
        cache_key = self._feed_keys.pop(rid, "")
        self._feed_titles.pop(rid, None)
        if rid != self._active_feed:
            return
        if cache_key:
            self._feed_cache[cache_key] = items
        if not items:
            self.grid.show_message(tr("Nada encontrado"), tr("Tente outro termo de busca ou outro filtro."))
            return
        self.grid.set_items(items)

    def _on_feed_failed(self, rid: int, message: str) -> None:
        self._feed_tasks = {t for t in self._feed_tasks if t.rid != rid}
        self._feed_keys.pop(rid, None)
        self._feed_titles.pop(rid, None)
        if rid == self._active_feed:
            self.grid.show_message(tr("Não foi possível carregar"), message)

    def _load_playlist_preview(self, url: str) -> None:
        target = url.rstrip("/")
        item = self.detail.item
        if item is not None and item.kind == "channel":
            tail = target.rsplit("/", 1)[-1].lower()
            if tail not in ("videos", "shorts", "streams", "playlists", "featured"):
                target = target + "/videos"
        self._playlist_req = next(self._req)
        task = _PlaylistTask(self._playlist_req, self.cfg.snapshot(), target, 40, self._playlist_signals)
        self._playlist_tasks.add(task)
        self._feed_pool.start(task)

    def _on_playlist_done(self, rid: int, items: list) -> None:
        self._playlist_tasks = {t for t in self._playlist_tasks if t.rid != rid}
        if rid == self._playlist_req and self.detail.item is not None:
            self.detail.set_tracks(items)

    def _on_playlist_failed(self, rid: int, message: str) -> None:
        self._playlist_tasks = {t for t in self._playlist_tasks if t.rid != rid}
        if rid == self._playlist_req and self.detail.item is not None:
            self.detail.set_tracks_error(message)

    # ---- player
    def _play_from_grid(self, item: MediaItem) -> None:
        if item.kind != "video":
            self._open_detail(item)
            return
        playable = [it for it in self.grid.items if it.kind == "video"]
        if item not in playable:
            playable = [item]
        self.controller.play_items(playable, playable.index(item))
        self._enter_player()

    def _play_detail(self) -> None:
        item = self.detail.item
        if item is None:
            return
        if item.kind == "video":
            tracks = [item]
        else:
            tracks = list(self.detail.track_items)
        if not tracks:
            self.detail.meta.setText((self.detail.meta.text().split(" \u00b7 Carregando")[0])
                                     + "  \u00b7  " + tr("Carregando faixas\u2026"))
            return
        self.controller.play_items(tracks, 0)
        self._enter_player()

    def _play_track(self, index: int) -> None:
        tracks = list(self.detail.track_items)
        if not tracks:
            return
        self.controller.play_items(tracks, index)
        self._enter_player()

    def _enter_player(self) -> None:
        self._minimized = False
        self.outer.setCurrentWidget(self.player)
        self.mini.hide()
        self.player.setFocus()

    def _minimize_player(self) -> None:
        self._minimized = True
        self.outer.setCurrentWidget(self.browse)
        self._sync_mini()
        self.player.clearFocus()

    def _restore_player(self) -> None:
        if not self.controller.has_track():
            return
        self._enter_player()

    def _sync_mini(self) -> None:
        show = self._minimized and self.controller.has_track()
        if self.mini.isVisible() != show:
            self.mini.setVisible(show)

    # ---- visualizações
    def _show_grid(self) -> None:
        self.stack.setCurrentWidget(self.grid)

    def _open_detail(self, item: MediaItem) -> None:
        self._detail_search = self.search_wrap.isVisible()
        self.chips_scroll.setVisible(False)
        self.search_wrap.hide()
        self.detail.show_item(item)
        self.stack.setCurrentWidget(self.detail)
        self.header_title.setText(tr("Detalhes"))

    def _back_to_grid(self) -> None:
        self.chips_scroll.setVisible(self._grid_chips)
        self.search_wrap.setVisible(self._detail_search)
        self.header_title.setText(self._grid_title)
        self._show_grid()

    def _show_placeholder(self, title: str, text: str) -> None:
        self.chips_scroll.setVisible(False)
        self.search_wrap.hide()
        self.placeholder.set_content(title, text)
        self.stack.setCurrentWidget(self.placeholder)
        self.header_title.setText(title)

    def shutdown(self) -> None:
        try:
            self.controller.shutdown()
        except Exception:  # noqa: BLE001
            pass
        self._feed_pool.clear()
        self._feed_pool.waitForDone(1500)
