"""CLI-режим: разбор качества и вывод в консоль."""

from __future__ import annotations

import argparse
import sys
import time
import traceback
from pathlib import Path

import yt_dlp

from .config import NET_RETRIES, NET_TIMEOUT, QUALITY_FORMATS, append_log, cookie_opts, find_ffmpeg
from .downloader import Downloader
from .history import add_record
from .legal import DISCLAIMER_TITLE, SHORT_NOTICE, is_accepted
from .probe import count_items, probe_like, quality_options
from .utils import friendly_error, human_duration


def resolve_quality(value: str) -> str:
    """max/1080/720 → готовые selectors; число → реальная высота; остальное → как есть."""
    if value in QUALITY_FORMATS:
        return QUALITY_FORMATS[value]
    if value.isdigit():
        return f"bestvideo[height<={value}]+bestaudio/best[height<={value}]"
    return value


def run_cli(args: argparse.Namespace) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    def log(msg: str) -> None:
        print(msg)
        append_log(msg)

    if not is_accepted():
        print(f"{DISCLAIMER_TITLE}\n{SHORT_NOTICE}")
        print("Принять условия: python app.py --accept-terms\n")
        append_log("CLI: правовая информация ещё не принята")

    state = {"last": -1, "last_ready": -1, "ready_ts": 0.0}

    def safe_print(text: str) -> None:
        """Печать в консоль не должна ломать скачивание: в exe без консоли stdout может
        отсутствовать, а потоковая запись иногда даёт OSError."""
        try:
            print(text, end="", flush=True)
        except Exception:
            pass

    def progress(pct: float, msg: str) -> None:
        line = f"{pct:5.1f}%  {msg}"
        safe_print(f"\r{line}")
        if int(pct) % 10 == 0 and int(pct) != state["last"]:
            state["last"] = int(pct)
            append_log(line)

    def ready(percent: float, text: str) -> None:
        # показываем готовность не чаще раза в секунду и только если она реально изменилась
        if int(percent) == state["last_ready"] and time.time() - state["ready_ts"] < 1.0:
            return
        state["last_ready"] = int(percent)
        state["ready_ts"] = time.time()
        safe_print(f"\rГотовность: {text}")

    cookies = cookie_opts(args.browser or "не нужны", args.cookies)

    if args.info:
        try:
            with yt_dlp.YoutubeDL({"skip_download": True, "quiet": True, "no_warnings": True,
                                   "timeout": NET_TIMEOUT, "retries": NET_RETRIES, **cookies}) as ydl:
                info = probe_like(ydl.extract_info(args.url, download=False))
        except Exception as exc:
            print(f"Ошибка: {exc}")
            append_log(f"Ошибка: {exc}")
            return 1
        print(f"{info['title']} · {human_duration(info['duration'])} · {info['uploader']}")
        for opt in quality_options(info, find_ffmpeg()):
            print(f"  {opt['label']} — {opt['note']}")
        return 0

    total = count_items(args.url, args.browser or "не нужны", args.cookies or "", args.playlist)

    def ready(percent: float, text: str) -> None:
        print(f"\rГотовность: {text}", end="", flush=True)

    def merge(state: str, text: str) -> None:
        print(f"\n{text}")
        append_log(text)

    dl = Downloader(args.out, resolve_quality(args.quality), args.audio, args.container,
                   args.playlist, args.browser or "не нужны", args.cookies or "", log, progress,
                   ready, merge, total, ratelimit_kb=args.speed or 0)
    try:
        path = dl.run(args.url)
        print()
        if path:
            size = Path(path).stat().st_size / 1024 / 1024
            print(f"Готово: {path} ({size:.1f} МБ)")
            append_log(f"Готово: {path} ({size:.1f} МБ)")
            kind = "звук" if args.audio else "плейлист" if args.playlist else "видео"
            add_record(Path(path).stem, args.url, kind, path, Path(path).stat().st_size, source="CLI")
            return 0
        print("Файл не найден после скачивания")
        return 1
    except Exception as exc:
        print(f"\nОшибка: {exc}")
        print(f"Подсказка: {friendly_error(exc)}")
        append_log(f"Ошибка: {exc}")
        append_log("Подробности: " + " | ".join(traceback.format_exc().splitlines()[-4:]))
        return 1
