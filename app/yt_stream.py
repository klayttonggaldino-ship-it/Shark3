"""Resolução de streams do YouTube para o player.

Responsabilidades:
- escolher formatos de áudio/vídeo via yt-dlp;
- testar se a URL responde (alguns itags devolvem 403 sem PO token);
- baixar+juntar vídeo em cache quando a qualidade pedida supera o progressivo;
- proxy HTTP local para o QMediaPlayer (cabeçalhos + Range/seek);
- tarefa assíncrona `_ResolveTask` executada em QThreadPool.
"""
from __future__ import annotations

import http.server
import logging
import secrets
import threading
import time
import urllib.error
import urllib.request

import shiboken6
import yt_dlp
from PySide6.QtCore import QObject, QRunnable, Signal

from .paths import TMP_DIR
from .workers import base_opts, friendly_error

log = logging.getLogger("yt_stream")

CACHE_DIR = TMP_DIR / "player_cache"
CACHE_MAX_AGE = 7 * 24 * 3600
CACHE_MAX_BYTES = 900 * 1024 * 1024


# --------------------------------------------------------------------------- resolução do stream
def _is_http(fmt: dict) -> bool:
    return bool(fmt.get("url")) and str(fmt.get("protocol") or "").startswith("http")


def _max_available_height(info: dict) -> int:
    heights = [int(f.get("height") or 0) for f in info.get("formats") or []
               if f.get("vcodec") not in (None, "none") and f.get("height")]
    return max(heights) if heights else 0


def _prune_cache() -> None:
    try:
        if not CACHE_DIR.exists():
            return
        now = time.time()
        files = sorted(CACHE_DIR.glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
        total = 0
        for path in files:
            stat = path.stat()
            total += stat.st_size
            if now - stat.st_mtime > CACHE_MAX_AGE or total > CACHE_MAX_BYTES:
                try:
                    path.unlink()
                    total -= stat.st_size
                except OSError:
                    pass
    except OSError:
        pass


def _download_video(cfg: dict, item, target: int) -> tuple[str, int]:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    _prune_cache()
    vid = getattr(item, "media_id", "") or "video"
    cached = sorted(CACHE_DIR.glob(f"{vid}_{target}_*.mp4"))
    if cached:
        return str(cached[0]), target
    fmt = (f"bestvideo[height<=?{target}][ext=mp4][vcodec^=avc1]+bestaudio[ext=m4a]"
           f"/bestvideo[height<=?{target}]+bestaudio/best[height<=?{target}]")
    opts = base_opts(cfg)
    opts.update({
        "quiet": True,
        "noprogress": True,
        "noplaylist": True,
        "format": fmt,
        "merge_output_format": "mp4",
        "outtmpl": str(CACHE_DIR / f"{vid}_{target}_%(format_id)s.%(ext)s"),
    })
    with yt_dlp.YoutubeDL(opts) as ydl:
        out = ydl.extract_info(item.url, download=True)
        path = None
        for rd in out.get("requested_downloads") or []:
            path = rd.get("filepath") or path
        if not path:
            path = ydl.prepare_filename(out)
    final = next((p for p in CACHE_DIR.glob(f"{vid}_{target}_*.mp4")), None)
    if final is None and path:
        candidate = path if str(path).lower().endswith(".mp4") else str(path).rsplit(".", 1)[0] + ".mp4"
        if candidate:
            from pathlib import Path
            if Path(candidate).exists():
                final = Path(candidate)
    if final is None or not final.exists():
        raise RuntimeError("Falha ao preparar o vídeo para reprodução.")
    height = int(out.get("height") or target)
    return str(final), height


_AUDIO_FMT = ("bestaudio[ext=m4a][protocol^=http]/bestaudio[ext=mp4][protocol^=http]"
              "/bestaudio[protocol^=http]/bestaudio")
_PROGRESSIVE_FMT = ("best[ext=mp4][vcodec^=avc1][protocol^=http][acodec!=none]"
                    "/best[ext=mp4][protocol^=http][acodec!=none]/best[protocol^=http][acodec!=none]")

# Preferência de formatos de áudio que costumam tocar sem PO token.
_AUDIO_PREF = {"140": 0, "139": 1, "258": 2, "251": 3, "250": 4, "249": 5, "234": 6, "233": 7}


def _extract_with_format(cfg: dict, url: str, fmt: str | None) -> tuple[dict, dict]:
    """Extrai com o seletor do próprio yt-dlp (garante URL de cliente que toca)."""
    opts = base_opts(cfg)
    opts.update({"skip_download": True, "quiet": True, "noprogress": True, "noplaylist": True})
    if fmt:
        opts["format"] = fmt
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    if info and info.get("_type") == "playlist" and info.get("entries"):
        entries = [e for e in info["entries"] if e]
        if not entries:
            raise RuntimeError("Nada para reproduzir.")
        first = entries[0]
        next_url = first.get("webpage_url") or first.get("url")
        if next_url:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(next_url, download=False)
    if not info:
        raise RuntimeError("Vídeo indisponível.")
    downloads = info.get("requested_downloads") or []
    chosen = downloads[0] if downloads else info
    return info, chosen


def _probe_stream(url: str, headers: dict) -> bool:
    """Confere se a URL responde (206/200) antes de entregar ao player."""
    hdrs = dict(headers or {})
    hdrs["Accept-Encoding"] = "identity"
    hdrs["Range"] = "bytes=0-63"
    hdrs.setdefault("User-Agent", "Mozilla/5.0")
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=hdrs), timeout=10) as resp:
                if resp.status in (200, 206):
                    resp.read(16)
                    return True
        except urllib.error.HTTPError as exc:
            if exc.code in (403, 404, 410):
                time.sleep(0.2)
                continue
        except Exception:  # noqa: BLE001
            time.sleep(0.2)
    return False


def _meta_from_info(info: dict, item) -> dict:
    return {
        "title": str(info.get("title") or getattr(item, "title", "")),
        "channel": str(info.get("channel") or info.get("uploader") or getattr(item, "channel", "")),
        "duration": int(info.get("duration") or getattr(item, "duration", 0) or 0),
    }


def _audio_candidates(info: dict, chosen: dict | None) -> list[dict]:
    seen: set[str] = set()
    out: list[dict] = []

    def add(fmt: dict | None) -> None:
        if not fmt:
            return
        url = fmt.get("url")
        if not url or not _is_http(fmt) or url in seen:
            return
        if fmt.get("vcodec") not in (None, "none"):
            return
        seen.add(url)
        out.append(fmt)

    add(chosen)
    fmts = [f for f in info.get("formats") or []
            if f.get("acodec") not in (None, "none") and f.get("vcodec") in (None, "none") and _is_http(f)]
    fmts.sort(key=lambda f: (_AUDIO_PREF.get(str(f.get("format_id")), 20),
                             0 if f.get("ext") in ("m4a", "mp4") else 1,
                             -float(f.get("abr") or f.get("tbr") or 0)))
    for fmt in fmts:
        add(fmt)
    return out


def _progressive_candidates(info: dict, chosen: dict | None, max_height: int) -> list[dict]:
    seen: set[str] = set()
    out: list[dict] = []

    def add(fmt: dict | None) -> None:
        if not fmt:
            return
        url = fmt.get("url")
        if not url or not _is_http(fmt) or url in seen:
            return
        if fmt.get("acodec") in (None, "none") or fmt.get("vcodec") in (None, "none"):
            return
        height = int(fmt.get("height") or 0)
        if max_height and height > max_height:
            return
        seen.add(url)
        out.append(fmt)

    add(chosen)
    fmts = [f for f in info.get("formats") or []
            if f.get("acodec") not in (None, "none") and f.get("vcodec") not in (None, "none") and _is_http(f)]
    fmts.sort(key=lambda f: (0 if (f.get("ext") == "mp4" and "avc1" in str(f.get("vcodec") or "")) else 1,
                             -int(f.get("height") or 0)))
    for fmt in fmts:
        add(fmt)
    return out


def resolve_stream(cfg: dict, item, mode: str, quality: str) -> dict:
    url = item.url
    if mode == "audio":
        info, chosen = _extract_with_format(cfg, url, _AUDIO_FMT)
        meta = _meta_from_info(info, item)
        headers = info.get("http_headers") or {}
        for fmt in _audio_candidates(info, chosen):
            if _probe_stream(fmt["url"], headers):
                return {"url": _proxy_url(fmt["url"], headers), "local": False, "mode": "audio",
                        "height": 0, **meta}
        raise RuntimeError("Nenhum formato de áudio disponível para este vídeo.")

    # ---- vídeo: tenta primeiro o progressivo (rápido, sem baixar)
    target = 0
    if quality != "auto":
        try:
            target = int(quality)
        except (TypeError, ValueError):
            target = 720
        if target <= 0:
            target = 720

    fmt = _PROGRESSIVE_FMT if not target else _PROGRESSIVE_FMT.replace("best[", f"best[height<=?{target}][")
    try:
        info, chosen = _extract_with_format(cfg, url, fmt)
    except Exception:  # noqa: BLE001
        info, chosen = _extract_with_format(cfg, url, None)

    meta = _meta_from_info(info, item)
    headers = info.get("http_headers") or {}
    for cand in _progressive_candidates(info, chosen, target):
        if _probe_stream(cand["url"], headers):
            height = int(cand.get("height") or 0)
            if target and height < target * 0.75 and height < target:
                continue
            return {"url": _proxy_url(cand["url"], headers), "local": False, "mode": "video",
                    "height": height, **meta}

    # ---- qualidade pedida acima do progressivo: baixa e junta em cache
    max_h = _max_available_height(info)
    if max_h and target:
        target = min(target, max_h)
    path, out_height = _download_video(cfg, item, target or 720)
    return {"url": path, "local": True, "mode": "video", "height": out_height, **meta}


# --------------------------------------------------------------------------- proxy local de mídia
# O QMediaPlayer/FFmpeg não permite definir User-Agent por origem; o googlevideo
# costuma devolver 403 quando o UA não combina com o cliente que gerou a URL.
# Um pequeno proxy HTTP local repassa o stream com os cabeçalhos do yt-dlp e
# suporta Range (busca/seek), mantendo o streaming direto.
_PROXY_LOCK = threading.Lock()
_PROXY: tuple | None = None


def _start_proxy() -> tuple:
    global _PROXY
    streams: dict[str, tuple[str, dict]] = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args) -> None:  # silencia logs
            return

        def _fail(self, code: int) -> None:
            try:
                self.send_response(code)
                self.send_header("Content-Length", "0")
                self.send_header("Connection", "close")
                self.end_headers()
            except OSError:
                pass

        def _serve(self, head_only: bool = False) -> None:
            token = self.path.split("?", 1)[0].rsplit("/", 1)[-1]
            entry = streams.get(token)
            if entry is None:
                self._fail(404)
                return
            url, hdrs = entry
            headers = dict(hdrs)
            headers["Accept-Encoding"] = "identity"
            headers.setdefault("User-Agent", "Mozilla/5.0")
            rng = self.headers.get("Range")
            if rng:
                headers["Range"] = rng
            resp = None
            status = 0
            for attempt in range(3):
                try:
                    resp = urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30)
                    status = resp.status
                    break
                except urllib.error.HTTPError as exc:
                    status = exc.code
                    if exc.code in (403, 429, 500, 502, 503) and attempt < 2:
                        time.sleep(0.25)
                        continue
                    self._fail(exc.code)
                    return
                except Exception:  # noqa: BLE001
                    if attempt < 2:
                        time.sleep(0.25)
                        continue
                    self._fail(502)
                    return
            if resp is None:
                self._fail(502)
                return
            try:
                self.send_response(status)
                for name in ("Content-Type", "Content-Range", "Accept-Ranges", "Content-Length"):
                    value = resp.headers.get(name)
                    if value:
                        self.send_header(name, value)
                self.send_header("Connection", "close")
                self.end_headers()
                if not head_only:
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        self.wfile.write(chunk)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                pass
            finally:
                try:
                    resp.close()
                except Exception:  # noqa: BLE001
                    pass

        def do_GET(self) -> None:  # noqa: N802
            self._serve(False)

        def do_HEAD(self) -> None:  # noqa: N802
            self._serve(True)

    class Server(http.server.ThreadingHTTPServer):
        daemon_threads = True
        allow_reuse_address = True

    server = Server(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, name="shark3-yt-proxy", daemon=True).start()
    _PROXY = (server, server.server_address[1], streams)
    return _PROXY


def _proxy_url(remote: str, headers: dict | None) -> str:
    global _PROXY
    with _PROXY_LOCK:
        if _PROXY is None:
            _start_proxy()
        assert _PROXY is not None
        server, port, streams = _PROXY
        token = secrets.token_urlsafe(12)
        streams[token] = (remote, dict(headers or {}))
    return f"http://127.0.0.1:{port}/s/{token}"


class _ResolveSignals(QObject):
    done = Signal(int, dict)
    failed = Signal(int, str)


class _ResolveTask(QRunnable):
    def __init__(self, rid: int, cfg: dict, item, mode: str, quality: str, signals: _ResolveSignals):
        super().__init__()
        self.setAutoDelete(False)
        self.rid, self.cfg, self.item = rid, cfg, item
        self.mode, self.quality, self.signals = mode, quality, signals

    def run(self) -> None:
        try:
            result = resolve_stream(self.cfg, self.item, self.mode, self.quality)
        except Exception as exc:  # noqa: BLE001
            log.warning("Falha ao preparar reprodução (%s): %s", getattr(self.item, "url", ""), exc)
            if shiboken6.isValid(self.signals):
                self.signals.failed.emit(self.rid, friendly_error(exc))
        else:
            if shiboken6.isValid(self.signals):
                self.signals.done.emit(self.rid, result)
