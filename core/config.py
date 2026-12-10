"""Настройки приложения: пути, конфиг, лог, таймауты, поиск ffmpeg, cookies."""

from __future__ import annotations

import json
import shutil
import socket
import sys
import time
from pathlib import Path

APP_NAME = "Видеоскачиватель"
APP_VERSION = "2.9"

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

# Источники cookies. Chrome/Edge/Vivaldi/Brave с версии 127 шифруют cookies
# App-Bound Encryption — прочитать их другой программе нельзя (см. core/cookies.py).
COOKIE_SOURCES = ["не нужны", "файл cookies.txt", "Firefox", "Chrome", "Edge", "Vivaldi", "Brave", "Opera"]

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

FFMPEG_EXE = "ffmpeg.exe"


class FFmpegMissing(RuntimeError):
    """ffmpeg не найден, а для выбранного качества он обязателен."""


def ffmpeg_dirs() -> list[Path]:
    """Где вообще может лежать ffmpeg — в порядке предпочтения.

    Новый способ — `Путь\\data\\ffmpeg\\` и `Путь\\ffmpeg\\`. Старые версии
    раскрывали exe во временную папку `_MEIPASS\\ffmpeg\\`.
    """
    dirs = []
    if getattr(sys, "frozen", False):
        meipass = Path(getattr(sys, "_MEIPASS", "") or "")
        if str(meipass) and meipass.is_dir():
            dirs.append(meipass / "ffmpeg")
    root = app_root()
    dirs.append(DATA_DIR / "ffmpeg")
    dirs.append(root / "ffmpeg")
    seen, unique = set(), []
    for path in dirs:
        key = str(path).lower()
        if key not in seen:
            seen.add(key)
            unique.append(path)
    return unique


def unpack_bundled_ffmpeg() -> str | None:
    """Достаёт ffmpeg из внутри exe в `data\\ffmpeg` рядом с программой.

    Порядок: сначала смотрим, что уже есть в обычных папках; только если там
    ничего не нашлось — раскладываем из временной папки `_MEIPASS` (так ведут
    себя однофайловые сборки). Возвращает путь к рабочему файлу или None.
    """
    dirs = ffmpeg_dirs()
    target = DATA_DIR / "ffmpeg" / FFMPEG_EXE

    # 1) уже лежит в постоянной папке рядом с программой — ничего не копируем
    for folder in dirs:
        candidate = folder / FFMPEG_EXE
        if candidate.is_file() and candidate.stat().st_size > 0 and not _is_temp(folder):
            return str(candidate)

    # 2) в постоянной папке лежит файл с «длинным» именем сборки — кладём рядом ffmpeg.exe
    for folder in dirs:
        if not folder.is_dir() or _is_temp(folder):
            continue
        for candidate in sorted(folder.glob("*.exe")):
            if candidate.stat().st_size > 0:
                placed = _place_ffmpeg(candidate, folder / FFMPEG_EXE)
                if placed:
                    return placed

    # 3) вшитый в exe файл из временной папки — раскладываем в data\ffmpeg
    #    (важно: именно сюда, чтобы папка была видна пользователю и пережила перезапуск)
    for folder in dirs:
        if not folder.is_dir() or not _is_temp(folder):
            continue
        for candidate in sorted(folder.glob("*.exe")):
            if candidate.stat().st_size > 0:
                return _place_ffmpeg(candidate, target) or str(candidate)
    return None


def _is_temp(path: Path) -> bool:
    """Папка внутри `_MEIPASS` — временная, её содержимое пропадает после выхода."""
    try:
        meipass = Path(getattr(sys, "_MEIPASS", "") or "")
        return bool(str(meipass)) and meipass in path.resolve().parents
    except Exception:
        return False


def _place_ffmpeg(source: Path, target: Path) -> str | None:
    """Копирует ffmpeg в нужное место. Возвращает путь или None, если не вышло.

    Ошибку записи не считаем провалом: файл всё равно есть по исходному пути,
    а в лог попадает причина — по ней пользователь поймёт, что мешает
    (например, папка только для чтения).
    """
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        if target.is_file() and target.stat().st_size > 0:
            return str(target)
    except Exception as exc:
        append_log(f"ffmpeg: не удалось разложить в {target} ({exc}) — работаю из {source}")
    return None


def find_ffmpeg() -> str | None:
    """Системный ffmpeg, вшитый в exe или imageio-ffmpeg."""
    found = shutil.which("ffmpeg")
    if found:
        return found

    bundled = unpack_bundled_ffmpeg()
    if bundled:
        return bundled

    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def require_ffmpeg() -> str:
    """Высокое качество требует склейки: без ffmpeg файл остался бы без звука.

    Поэтому если ffmpeg нет — это не «мелкое неудобство», а отказ с понятным текстом.
    """
    path = find_ffmpeg()
    if path:
        return path
    raise FFmpegMissing(
        "Не найден ffmpeg.exe — без него видео и звук не склеить, файл остался бы без звука. "
        "Проверь папку «data\\ffmpeg» рядом с программой: внутри должен лежать ffmpeg.exe. "
        "Помогает переустановка (Настройки → Установка → Установить сюда) "
        "или скачивание программы заново."
    )


def ffmpeg_report() -> str:
    """Одна строка для лога: где искали ffmpeg и что нашли (для диагностики у пользователя)."""
    found = find_ffmpeg()
    checked = " | ".join(str(p) for p in ffmpeg_dirs())
    state = found or "НЕ НАЙДЕН"
    return f"ffmpeg: {state} · искал в: {checked}"


# ---------------------------------------------------------------- cookies

def cookie_opts(source: str, cookie_file: str) -> dict:
    if source == "файл cookies.txt":
        if cookie_file and Path(cookie_file).is_file():
            return {"cookiefile": cookie_file}
        return {}
    if source and source != "не нужны":
        return {"cookiesfrombrowser": (source.lower(),)}
    return {}
