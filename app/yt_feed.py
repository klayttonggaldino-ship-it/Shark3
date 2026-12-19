"""Coleta de dados do YouTube (yt-dlp) usada pela página.

- `MediaItem`: item normalizado (vídeo, playlist ou canal);
- `fetch_feed`: categorias/chips e buscas (com filtros `sp`);
- `fetch_playlist`: faixas de playlist ou vídeos de canal.
"""
from __future__ import annotations

import urllib.parse
from dataclasses import dataclass

import yt_dlp

from .workers import base_opts
from .yt_filters import SearchFilters
from .yt_util import fmt_duration  # noqa: F401 (reexport)


@dataclass
class MediaItem:
    kind: str                 # video | playlist | channel
    media_id: str
    title: str
    channel: str
    duration: int
    url: str
    thumb: str
    badge_text: str = ""

    @property
    def badge(self) -> str:
        if self.badge_text:
            return self.badge_text
        if self.kind == "playlist":
            return "Playlist"
        if self.kind == "channel":
            return "Canal"
        return fmt_duration(self.duration)


def _search_url(query: str, playlists: bool, limit: int = 18, filters: SearchFilters | None = None) -> str:
    if playlists:
        q = urllib.parse.quote_plus(query)
        return f"https://www.youtube.com/results?search_query={q}&sp=EgIQAw%253D%253D"
    if filters is not None and filters.active():
        q = urllib.parse.quote_plus(query)
        return f"https://www.youtube.com/results?search_query={q}&sp={filters.sp()}"
    return f"ytsearch{limit}:{query}"


def _best_thumb(entry: dict, video_id: str, playlist: bool) -> str:
    thumbs = entry.get("thumbnails") or []
    if thumbs:
        best = max(thumbs, key=lambda t: (t.get("width") or 0) * (t.get("height") or 0))
        if best.get("url"):
            return str(best["url"])
    if video_id and not playlist:
        return f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
    return ""


def _normalize(entry: dict, default_kind: str | None = None) -> MediaItem | None:
    media_id = str(entry.get("id") or "")
    title = str(entry.get("title") or "").strip()
    if not media_id or not title or title.lower() in ("[private video]", "[deleted video]", "[unavailable video]"):
        return None
    url = str(entry.get("webpage_url") or entry.get("url") or "")
    low = url.lower()
    is_watch = "/watch" in low or "youtu.be/" in low or "/shorts/" in low or "v=" in low
    if default_kind == "playlist":
        kind = "playlist"
    elif "/playlist" in low or ("list=" in low and "/watch" not in low) or "youtu.be/" in low and "list=" in low:
        kind = "playlist"
    elif not is_watch and (any(seg in low for seg in ("/@", "/channel/", "/c/", "/user/"))
                           or entry.get("ie_key") == "YoutubeTab"):
        kind = "channel"
    elif default_kind in ("video", "channel"):
        kind = default_kind
    else:
        kind = "video"
    if not url:
        if kind == "playlist":
            url = f"https://www.youtube.com/playlist?list={media_id}"
        elif kind == "channel":
            url = f"https://www.youtube.com/channel/{media_id}"
        else:
            url = f"https://www.youtube.com/watch?v={media_id}"
    channel = str(entry.get("channel") or entry.get("uploader") or "").strip()
    duration = int(entry.get("duration") or 0)
    badge = ""
    if kind == "playlist":
        badge = "Mix" if default_kind == "playlist" else "Playlist"
    elif kind == "channel":
        badge = "Canal"
    elif "/shorts/" in low:
        badge = "Short"
    return MediaItem(kind, media_id, title, channel, duration, url, _best_thumb(entry, media_id, kind != "video"), badge)


def fetch_feed(cfg: dict, query: str, playlists: bool, limit: int = 18,
               filters: SearchFilters | None = None) -> list[MediaItem]:
    opts = base_opts(cfg)
    opts.update({
        "skip_download": True,
        "extract_flat": "in_playlist",
        "playlistend": limit,
        "noplaylist": not playlists,
        "quiet": True,
        "noprogress": True,
    })
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(_search_url(query, playlists, limit, filters), download=False)
    if not info:
        return []
    entries = info.get("entries")
    if entries is None:
        entries = [info]
    result: list[MediaItem] = []
    seen: set[str] = set()
    default = "playlist" if playlists else None
    for entry in entries or []:
        item = _normalize(entry or {}, default)
        if item and item.media_id not in seen:
            result.append(item)
            seen.add(item.media_id)
    return result


def fetch_playlist(cfg: dict, url: str, limit: int = 40) -> list[MediaItem]:
    opts = base_opts(cfg)
    opts.update({
        "skip_download": True,
        "extract_flat": "in_playlist",
        "playlistend": limit,
        "noplaylist": False,
        "quiet": True,
        "noprogress": True,
    })
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    if not info:
        return []
    result: list[MediaItem] = []
    for entry in info.get("entries") or []:
        item = _normalize(entry or {}, "video")
        if item:
            result.append(item)
    return result
