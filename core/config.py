"""Настройки приложения: пути, конфиг, лог, таймауты, поиск ffmpeg, cookies."""

from __future__ import annotations

import json
import shutil
import socket
import sys
import time
from pathlib import Path

APP_NAME = "Видеоскачиватель"
APP_VERSION = "2.3.1"

# Релизы всегда лежат в одном репозитории — он вшит в код, поле в настройках не нужен.
# Обновление: сравниваем APP_VERSION с версией на GitHub; если на GitHub выше — обновляемся.
GITHUB_REPO = "goldnova2567-ops/videoskachivatel"
GITHUB_URL = f"https://github.com/{GITHUB_REPO}"

# Поддерживаемые варианты качества: имя → выражение формата yt-dlp.
QUALITY_FORMATS = {
    "max": "bestvideo+bestaudio/best",
    "1080": "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
    "720": "bestvideo[height<=720]+bestaudio/best[height<=720]",
    "480": "bestvideo[height<=480]+bestaudio/best[height<=480]",
    "360": "bestvideo[height<=360]+bestaudio/best[height<=360]",
    "single": "best[ext=mp4]/best",
}

# То же самое, другое имя — удобнее читать в CLI и в окне.
SUPPORTED_QUALITIES = QUALITY_FORMATS

COOKIE_SOURCES = ["не нужны", "файл cookies.txt", "Chrome", "Vivaldi", "Edge", "Firefox", "Safari", "Opera", "Brave"]

# Сколько ждать ответ сайта при проверке ссылки (сек). Без этого проверка может висеть.
NET_TIMEOUT = 20
NET_RETRIES = 2
CHECK_LIMIT = 45  # секунд, после которых считаем проверку зависшей

# Страховка: любой сетевой запрос не должен висеть дольше NET_TIMEOUT секунд.
socket.setdefaulttimeout(NET_TIMEOUT)


def app_root() -> Path:
    """Папка приложения: для скрипта — папка app.py, для exe — папка выше dist/.

    config.py лежит в core/, поэтому корень проекта — папка выше.
    """
    if getattr(sys, "frozen", False):
        exe = Path(sys.executable)
        if exe.parent.name.lower() == "dist":
            return exe.parent.parent
        return exe.parent
    return Path(__file__).resolve().parent.parent


DATA_DIR = app_root() / "data"
DEFAULT_OUT = app_root() / "Скачанное"


def config_path() -> Path:
    return DATA_DIR / "config.json"


def load_config() -> dict:
    try:
        return json.loads(config_path().read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_config(cfg: dict) -> None:
    try:
        config_path().parent.mkdir(parents=True, exist_ok=True)
        config_path().write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def append_log(text: str) -> None:
    """Пишет строку в лог-файл (в exe консоль недоступна)."""
    try:
        path = DATA_DIR / "log.txt"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {text}\n")
    except Exception:
        pass


def default_out_dir() -> str:
    cfg = load_config()
    if cfg.get("out_dir") and Path(cfg["out_dir"]).is_dir():
        return cfg["out_dir"]
    return str(DEFAULT_OUT)


# ---------------------------------------------------------------- ffmpeg

def find_ffmpeg() -> str | None:
    """Системный ffmpeg, вшитый в exe или imageio-ffmpeg."""
    found = shutil.which("ffmpeg")
    if found:
        return found

    if getattr(sys, "frozen", False):
        bundle_dir = DATA_DIR / "ffmpeg"
        if not bundle_dir.is_dir():
            meipass = Path(getattr(sys, "_MEIPASS", "")) / "ffmpeg"
            candidates = sorted(meipass.glob("*.exe")) if meipass.is_dir() else []
            if candidates:
                try:
                    bundle_dir.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(candidates[0], bundle_dir / "ffmpeg.exe")
                except Exception:
                    return str(candidates[0])
        cached = bundle_dir / "ffmpeg.exe"
        if cached.is_file():
            return str(cached)

    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


# ---------------------------------------------------------------- cookies

def cookie_opts(source: str, cookie_file: str) -> dict:
    if source == "файл cookies.txt":
        if cookie_file and Path(cookie_file).is_file():
            return {"cookiefile": cookie_file}
        return {}
    if source and source != "не нужны":
        return {"cookiesfrombrowser": (source.lower(),)}
    return {}
