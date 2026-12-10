"""Помощь с cookies: определить браузеры, объяснить, что реально сработает.

Зачем модуль: в Chromium 127+ (Edge, Chrome, Brave, Vivaldi) включено App-Bound
Encryption — cookies шифруются ключом, привязанным к процессу браузера, и имеют
префикс `v20`. Прочитать их сторонней программой **невозможно в принципе**: ключ
не выводится из DPAPI. Поэтому нельзя честно обещать «нажми и всё само» для Edge.

Что делает модуль:
- находит установленные браузеры и их профили;
- пробует понять, читаются ли cookies штатным путём (Firefox читается, Chromium 127+ — нет);
- возвращает список «что можно сделать» с готовыми шагами для человека.

Ничего не расшифровывает сам и не обходит защиту браузера.
"""

from __future__ import annotations

import os
import sqlite3
import tempfile
from pathlib import Path

FF_EXE = ("firefox.exe",)

# Chromium-браузеры: у всех одна и та же структура профиля и та же защита v20.
CHROMIUM_DIRS = {
    "Chrome": ("LOCALAPPDATA", "Google", "Chrome", "User Data"),
    "Vivaldi": ("LOCALAPPDATA", "Vivaldi", "User Data"),
    "Edge": ("LOCALAPPDATA", "Microsoft", "Edge", "User Data"),
    "Brave": ("LOCALAPPDATA", "BraveSoftware", "Brave-Browser", "User Data"),
    "Opera": ("APPDATA", "Opera Software", "Opera Stable"),
    "Yandex": ("LOCALAPPDATA", "Yandex", "YandexBrowser", "User Data"),
}
FIREFOX_DIR = ("APPDATA", "Mozilla", "Firefox")
COOKIE_PREFIX_V20 = b"v20"


def _env_path(parts: tuple[str, ...]) -> Path | None:
    base = os.environ.get(parts[0])
    if not base:
        return None
    return Path(base, *parts[1:])


def browser_profile(browser: str) -> Path | None:
    """Папка профиля браузера, если он установлен."""
    if browser == "Firefox":
        root = _env_path(FIREFOX_DIR)
        return root / "Profiles" if root and root.is_dir() else None
    parts = CHROMIUM_DIRS.get(browser)
    if not parts:
        return None
    path = _env_path(parts)
    return path if path and path.is_dir() else None


def cookie_db(browser: str) -> Path | None:
    """Файл базы cookies выбранного браузера (самый свежий профиль)."""
    if browser == "Firefox":
        profiles = browser_profile(browser)
        if not profiles:
            return None
        dbs = sorted(profiles.glob("*/cookies.sqlite"), key=lambda p: p.stat().st_mtime, reverse=True)
        return dbs[0] if dbs else None

    root = browser_profile(browser)
    if not root:
        return None
    # обычные профили: Default, Profile 1, Profile 2 … (Network\Cookies в новых версиях)
    candidates = list(root.glob("*/Network/Cookies")) + list(root.glob("Cookies"))
    candidates = [p for p in candidates if p.is_file()]
    if not candidates:
        return None
    return max(candidates, key=lambda p: p.stat().st_mtime)


def encryption_kind(browser: str) -> str:
    """Как зашифрованы cookies: 'v20' (не прочесть), 'plain' (Firefox), 'unknown'.

    Читаем только префикс зашифрованного значения и ничего не расшифровываем.
    Отдельно различаем «база занята запущенным браузером» и «формат неизвестен»:
    занятую базу можно прочитать, если браузер закрыть, а неизвестный формат — нет.
    """
    db = cookie_db(browser)
    if db is None:
        return "unknown"
    if browser == "Firefox":
        return "plain"  # Firefox хранит cookies открытым SQLite

    tmp = Path(tempfile.gettempdir()) / f"vsk_cookies_{browser.lower()}.db"
    try:
        import shutil

        try:
            shutil.copy2(db, tmp)  # база может быть занята работающим браузером
        except PermissionError:
            return "locked"
        connection = sqlite3.connect(str(tmp))
        cursor = connection.cursor()
        cursor.execute("SELECT substr(encrypted_value,1,3), COUNT(*) FROM cookies GROUP BY 1")
        rows = cursor.fetchall()
        connection.close()
        prefixes = {r[0]: r[1] for r in rows if r[0]}
        if COOKIE_PREFIX_V20 in prefixes:
            return "v20"
        if not prefixes:
            return "plain"
        return "v10"  # старый формат: DPAPI, читается, если тот же пользователь Windows
    except Exception:
        return "unknown"
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except Exception:
            pass


def _can_extract(browser: str) -> tuple[bool, str]:
    """Честная проверка: получится ли взять cookies штатным путём.

    Пробуем реально (yt-dlp копирует базу и расшифровывает). Только так можно
    отличить «в теории читается» от «на этой машине действительно работает».
    """
    try:
        from yt_dlp.cookies import extract_cookies_from_browser

        jar = extract_cookies_from_browser(browser.lower(), logger=None)
        if jar is not None and len(jar) > 0:
            return True, f"читается: получено cookies {len(jar)}"
        return False, "база пустая или не содержит cookies"
    except Exception as exc:
        text = str(exc)
        if "DPAPI" in text or "decrypt" in text.lower():
            return False, "Windows не смог расшифровать cookies (App-Bound Encryption)"
        if "could not copy" in text.lower() or "cookie database" in text.lower():
            return False, "браузер открыт и держит файл cookies — его нужно закрыть"
        if "could not find" in text.lower():
            return False, "база cookies не найдена"
        return False, text[:120]


def installed_browsers(check_usable: bool = True) -> list[dict]:
    """Что установлено и что из этого реально читается.

    Возвращает список: {'name', 'cookie_db', 'encryption', 'usable', 'reason'}.
    `check_usable=True` делает настоящую попытку разбора cookies (медленнее, но честно);
    `False` — быстрый ответ по формату шифрования.
    """
    result = []
    for name in ("Firefox", "Chrome", "Edge", "Vivaldi", "Brave", "Opera", "Yandex"):
        if browser_profile(name) is None:
            continue
        db = cookie_db(name)
        kind = encryption_kind(name) if db else "unknown"

        if not db:
            usable, reason = False, "база cookies не найдена"
        elif name == "Firefox":
            usable, reason = True, "Firefox хранит cookies без шифрования — читается напрямую"
        elif kind == "v20":
            usable, reason = False, ("защита App-Bound Encryption (Chromium 127+): "
                                     "другой программе эти cookies прочитать нельзя")
        elif kind == "locked":
            usable, reason = True, "база занята работающим браузером — прочитается, если его закрыть"
        elif check_usable:
            usable, reason = _can_extract(name)
        else:
            usable, reason = True, "формат не вызывает вопросов"

        result.append({"name": name, "cookie_db": str(db) if db else "", "encryption": kind,
                       "usable": usable, "reason": reason})
    return result


def best_source() -> dict | None:
    """Лучший вариант без ручного файла — только если он реально читается."""
    for item in installed_browsers():
        if item["usable"]:
            return item
    return None


def help_steps() -> list[str]:
    """Что сделать человеку, если автоматически читать нечего.

    Коротко и по делу: два действия с расширением, вместо непонятного
    «закрой Vivaldi/Chrome и повтори».
    """
    return [
        "1. Установи в свой браузер расширение для экспорта cookies "
        "(например, «Get cookies.txt LOCALLY» или «Cookie-Editor»).",
        "2. Зайди на youtube.com под своим аккаунтом, открой расширение и нажми «Export» "
        "/ «Экспорт» в формате Netscape.",
        "3. В программе выбери в списке «файл cookies.txt» и нажми кнопку «Cookies…», "
        "укажи сохранённый файл.",
    ]


def summary() -> str:
    """Короткий отчёт в одну строку для лога."""
    found = installed_browsers()
    if not found:
        return "cookies: браузеров не найдено"
    parts = [f"{b['name']}{' (читается)' if b['usable'] else ' (v20, не читается)'}" for b in found]
    return "cookies: " + ", ".join(parts)
