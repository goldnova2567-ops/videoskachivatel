"""Проверка ссылки: метаданные, число файлов, реальные варианты качества, превью."""

from __future__ import annotations

import urllib.request
from pathlib import Path

import yt_dlp

from .config import DATA_DIR, NET_TIMEOUT, QUALITY_FORMATS, cookie_opts, find_ffmpeg
from .utils import human_size, sanitize


def probe_like(info: dict) -> dict:
    """Единая форма ответа yt-dlp для видео и плейлиста."""
    if info.get("_type") == "playlist":
        entries = [e for e in (info.get("entries") or []) if e]
        base = entries[0] if entries else info
        return {
            "kind": "playlist",
            "id": info.get("id") or base.get("id") or "",
            "title": info.get("title") or "Плейлист",
            "count": len(entries),
            "thumbnail": base.get("thumbnail"),
            "duration": sum(e.get("duration") or 0 for e in entries),
            "uploader": base.get("uploader") or info.get("uploader") or "",
            "upload_date": base.get("upload_date") or "",
            "view_count": base.get("view_count"),
            "formats": base.get("formats") or [],
        }
    return {
        "kind": "video",
        "id": info.get("id") or "",
        "title": info.get("title") or "видео",
        "count": 1,
        "thumbnail": info.get("thumbnail"),
        "duration": info.get("duration") or 0,
        "uploader": info.get("uploader") or info.get("channel") or "",
        "upload_date": info.get("upload_date") or "",
        "view_count": info.get("view_count"),
        "formats": info.get("formats") or [],
    }


def probe(url: str, source: str, cookie_file: str, playlist: bool) -> dict:
    """Получить метаданные без скачивания. Обязательно с таймаутом, иначе проверка висит."""
    opts = {
        "skip_download": True,
        "noplaylist": not playlist,
        "quiet": True,
        "no_warnings": True,
        "timeout": 15,
        "retries": 1,
        **cookie_opts(source, cookie_file),
    }
    last_exc = None
    info = None
    for check_cert in (True, False):
        opts["check_certificate"] = check_cert
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=False)
            break
        except yt_dlp.DownloadError as exc:
            last_exc = exc
            if "CERTIFICATE_VERIFY_FAILED" in str(exc) and check_cert:
                continue
            raise
    if info is None:
        raise last_exc or yt_dlp.DownloadError("Не удалось прочитать данные о видео")
    return probe_like(info)


def count_items(url: str, source: str, cookie_file: str, playlist: bool) -> int:
    """Сколько файлов ожидается (для плейлиста — число видео, иначе 1). Быстро, без форматов."""
    if not playlist:
        return 1
    try:
        with yt_dlp.YoutubeDL({
            "extract_flat": "url",
            "noplaylist": False,
            "quiet": True,
            "no_warnings": True,
            "timeout": NET_TIMEOUT,
            "retries": 1,
            **cookie_opts(source, cookie_file),
        }) as ydl:
            info = ydl.extract_info(url, download=False)
        if info and info.get("_type") == "playlist":
            return max(1, len([e for e in (info.get("entries") or []) if e]))
    except Exception:
        pass
    return 1


def quality_options(summary: dict, ffmpeg: str | None) -> list[dict]:
    """Реальные варианты качества этого видео: разрешение + чем именно оно отдаётся.

    Возвращает список {'label', 'fmt', 'note'} — только то, что реально есть.
    `ffmpeg` перечитываем сами: папку с ним могли доложить уже после запуска
    программы, и тогда варианты «видео + отдельный звук» должны появиться.
    """
    if not find_ffmpeg():
        ffmpeg = None
    formats = summary.get("formats") or []
    if not formats:
        return [{"label": "Максимальное доступное", "fmt": QUALITY_FORMATS["max"], "note": ""}]

    by_height: dict[int, list[dict]] = {}
    for f in formats:
        height = f.get("height") or 0
        if not height:
            continue
        by_height.setdefault(height, []).append(f)

    options = []
    for height in sorted(by_height, reverse=True):
        group = by_height[height]
        combined = [f for f in group if (f.get("vcodec") or "none") != "none" and (f.get("acodec") or "none") != "none"]
        video_only = [f for f in group if (f.get("vcodec") or "none") != "none" and (f.get("acodec") or "none") == "none"]

        def pick(pool: list[dict]) -> dict:
            """Сначала обычные (Dash/progressive) форматы, HLS — только если других нет."""
            def rank(f: dict) -> tuple:
                fmt_id = str(f.get("format_id", ""))
                return (
                    "hls" in fmt_id,
                    f.get("ext") != "mp4",
                    -(f.get("filesize") or f.get("filesize_approx") or 0),
                )

            return sorted(pool, key=rank)[0]

        if combined:
            best = pick(combined)
            label = f"{height}p · {best.get('ext', '')}"
            note = "видео и звук вместе"
            fmt = best.get("format_id", "")
        elif video_only and ffmpeg:
            best = pick(video_only)
            label = f"{height}p · {best.get('ext', '')}"
            note = "видео + отдельный звук, склеим"
            fmt = f"{best.get('format_id', '')}+bestaudio/best"
        elif video_only:
            best = pick(video_only)
            label = f"{height}p · {best.get('ext', '')}"
            note = "без звука (ffmpeg не найден)"
            fmt = best.get("format_id", "")
        else:
            continue

        fps = best.get("fps")
        if fps:
            label += f" · {int(fps)} fps"

        estimate = best.get("filesize") or best.get("filesize_approx") or 0
        if ffmpeg and not combined and video_only:
            # отдельный звуковой поток тоже нужно посчитать: он качается параллельно
            audios = [f for f in formats if (f.get("vcodec") or "none") == "none"
                      and (f.get("acodec") or "none") != "none"]
            if audios:
                estimate += (pick(audios).get("filesize") or pick(audios).get("filesize_approx") or 0)
        size = human_size(estimate)
        if size:
            label += f" · {size}"
        options.append({"label": label, "fmt": fmt, "note": note, "bytes": estimate, "height": height})

    return options


def load_thumbnail(url: str, ident: str) -> Path | None:
    if not url:
        return None
    thumb_dir = DATA_DIR / "thumbs"
    thumb_dir.mkdir(parents=True, exist_ok=True)
    target = thumb_dir / f"{sanitize(ident)}.jpg"
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(request, timeout=20) as response, target.open("wb") as fh:
            fh.write(response.read())
        return target
    except Exception:
        return None
