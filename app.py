"""Видеоскачиватель — точка входа: аргументы, выбор режима (CLI или GUI), показ ошибки.

Режимы:
   GUI    python app.py
   CLI    python app.py --url <ссылка> [--info] [--quality max|1080|720|480|360] [--audio]
                         [--cookies файл] [--browser Chrome] [--speed 500]

   Права  python app.py --legal           (показать правовую информацию)
          python app.py --accept-terms    (принять условия и не показывать их в CLI)

Зависимости: yt-dlp[default], certifi, Pillow, customtkinter, imageio-ffmpeg (для сборки exe).
Данные приложения лежат в папке приложения, не на C:.

Логика разложена по модулям: core/ (настройки, темы, проверка ссылки, скачивание, CLI)
и gui/ (окно, настройки, оформление). Куда идти за правкой — в КАРТА-КОДА.md.
"""

from __future__ import annotations

import argparse
import os

try:
    import certifi

    os.environ.setdefault("SSL_CERT_FILE", certifi.where())
except Exception:
    pass

# ---------------------------------------------------------------- ре-экспорты
# Тесты и старые скрипты продолжают делать `import app` / `from app import ...`,
# поэтому все прежние имена остаются доступны прямо из app.

from core.config import (APP_NAME, APP_VERSION, CHECK_LIMIT, COOKIE_SOURCES, DEFAULT_OUT, DATA_DIR,
                        NET_RETRIES, NET_TIMEOUT, QUALITY_FORMATS, SUPPORTED_QUALITIES, append_log,
                        app_root, config_path, cookie_opts, default_out_dir, find_ffmpeg, load_config,
                        save_config)
from core.palette import ACCENT, ACCENT_SOFT, BG, CARD, DEFAULT_THEME, MUTED, TEXT, THEMES, theme_palette
from core.probe import count_items, load_thumbnail, probe, probe_like, quality_options
from core.utils import friendly_error, human_duration, human_size, sanitize
from core.downloader import Downloader, PauseRequested
from core.history import add_record, format_rows, history_path, load_history
from core.updater import check_update, run_update
from core.cli import resolve_quality, run_cli

try:
    import customtkinter as ctk
except ImportError:  # pragma: no cover - только для понятного сообщения пользователю
    ctk = None

if ctk is not None:
    from gui.app import App
else:
    App = None


def show_fatal(exc: Exception) -> int:
    import traceback

    text = traceback.format_exc()
    append_log(text)
    try:
        from tkinter import Tk, messagebox

        root = Tk()
        root.withdraw()
        messagebox.showerror(APP_NAME, f"Не удалось запустить приложение.\n\n{exc}")
        root.destroy()
    except Exception:
        print(text)
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description=APP_NAME)
    parser.add_argument("--url", help="Ссылка на видео (CLI-режим)")
    parser.add_argument("--out", default=default_out_dir(), help="Папка для сохранения")
    parser.add_argument("--quality", default="max",
                        help="max | 1080 | 720 | … (реальная высота) или yt-dlp выражение формата")
    parser.add_argument("--container", default="mp4", choices=["mp4", "mkv"])
    parser.add_argument("--audio", action="store_true", help="Скачать только звук в mp3")
    parser.add_argument("--playlist", action="store_true", help="Скачать весь плейлист")
    parser.add_argument("--cookies", help="Файл cookies в формате Netscape (.txt)")
    parser.add_argument("--browser", choices=COOKIE_SOURCES[2:], help="Взять cookies из браузера")
    parser.add_argument("--info", action="store_true", help="Только показать варианты качества")
    parser.add_argument("--speed", type=int, default=0, help="Ограничить входящий трафик в КБ/с (0 — без ограничения)")
    parser.add_argument("--install", help="Установить программу в указанную папку (без GUI)")
    parser.add_argument("--uninstall", help="Удалить папку установки (безопасно, трогает только её)")
    parser.add_argument("--accept-terms", action="store_true",
                        help="Принять правовую информацию и больше не показывать её в CLI")
    parser.add_argument("--legal", action="store_true",
                        help="Показать правовую информацию и выйти")
    args = parser.parse_args()

    if args.legal:
        from core.legal import DISCLAIMER_TEXT, DISCLAIMER_TITLE, document_path

        print(DISCLAIMER_TITLE + "\n")
        print(DISCLAIMER_TEXT)
        print(f"\nПолный текст: {document_path()}")
        return 0

    if args.accept_terms:
        from core.legal import accept

        accept()
        print("Правовая информация принята: запись в data\\config.json.")
        if not args.url:
            return 0

    if args.uninstall:
        from core.installer import run_uninstaller

        return run_uninstaller(args.uninstall)

    if args.install:
        from core.installer import install

        ok, message, path = install(args.install)
        print(message)
        return 0 if ok else 1

    if args.url:
        return run_cli(args)

    if ctk is None:
        return show_fatal(RuntimeError("Не установлен customtkinter. Выполните: pip install customtkinter"))

    try:
        App().run()
    except Exception as exc:
        return show_fatal(exc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
