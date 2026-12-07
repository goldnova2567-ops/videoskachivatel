"""Журнал скачиваний: записи в data/history.json (newest → oldest).

Никаких окон здесь нет — только файл и подготовка строк для интерфейса.
Ключи конфига: history_enabled (bool), history_limit (int, 0 = без ограничений).
"""

from __future__ import annotations

import json
import threading
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from core.config import DATA_DIR, load_config
from core.utils import human_size

# Разновидности, которые понимает журнал.
HISTORY_KINDS = ("видео", "звук", "плейлист")
KIND_ICON = {"видео": "🎬", "звук": "🎵", "плейлист": "▶"}

# Понятные имена сайтов: поддомены (m.vk.com, music.vk.com) попадают к основному имени.
SITE_NAMES = {
    "vk.com": "vk.com",
    "youtube.com": "youtube.com",
    "youtu.be": "youtube.com",
    "rutube.ru": "rutube",
    "ok.ru": "ok.ru",
    "t.me": "telegram",
    "telegram.org": "telegram",
}

DEFAULT_LIMIT = 200
_MAX_TITLE = 60  # название в таблице не должно тянуть окно

_lock = threading.Lock()  # журнал пишет и рабочий поток, и интерфейс


def history_path() -> Path:
    """Файл журнала: data/history.json."""
    return DATA_DIR / "history.json"


def _normalize_kind(kind) -> str:
    text = str(kind or "").strip().lower()
    if text in ("звук", "аудио", "audio", "mp3"):
        return "звук"
    if text in ("плейлист", "playlist", "плейлист"):
        return "плейлист"
    return "видео"


def site_of(url) -> str:
    """Понятное имя сайта: vk.com, youtube.com, rutube, ok.ru, telegram или домен."""
    host = (urlparse(str(url or "").strip()).hostname or "").lower()
    if not host:
        return "неизвестный сайт"
    for marker, name in SITE_NAMES.items():
        if host == marker or host.endswith("." + marker):
            return name
    return host.removeprefix("www.")


def _date_text(iso: str) -> str:
    """ISO-дата в удобный вид: 04.12.2026 22:31."""
    try:
        return datetime.fromisoformat(iso).strftime("%d.%m.%Y %H:%M")
    except Exception:
        return iso or ""


def load_history() -> list[dict]:
    """Список записей newest → oldest: дата, title, url, kind, path, size_bytes, site."""
    try:
        raw = json.loads(history_path().read_text(encoding="utf-8"))
    except Exception:
        return []
    if not isinstance(raw, list):
        return []

    records = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or "")
        try:
            size = int(item.get("size_bytes") or 0)
        except (TypeError, ValueError):
            size = 0
        records.append({
            "date": str(item.get("date") or ""),
            "title": str(item.get("title") or ""),
            "url": url,
            "kind": _normalize_kind(item.get("kind")),
            "path": str(item.get("path") or ""),
            "size_bytes": size,
            "site": str(item.get("site") or site_of(url)),
            "source": str(item.get("source") or ""),
        })
    records.sort(key=lambda rec: rec["date"], reverse=True)
    return records


def add_record(title, url, kind, path, size_bytes, source="") -> dict | None:
    """Добавляет запись в начало журнала. Возвращает запись или None, если история выключена.

    kind: "видео" | "звук" | "плейлист". source — необязательная пометка источника,
    если он понятнее, чем домен ссылки.
    """
    cfg = load_config()
    if not cfg.get("history_enabled", True):
        return None

    record = {
        "date": datetime.now().isoformat(timespec="seconds"),
        "title": str(title or "").strip(),
        "url": str(url or "").strip(),
        "kind": _normalize_kind(kind),
        "path": str(path or "").strip(),
        "size_bytes": int(size_bytes or 0),
        "site": str(source or "").strip() or site_of(url),
        "source": str(source or "").strip(),
    }

    with _lock:
        records = load_history()
        records.insert(0, record)
        try:
            limit = int(cfg.get("history_limit", DEFAULT_LIMIT) or 0)
        except (TypeError, ValueError):
            limit = DEFAULT_LIMIT
        if limit > 0 and len(records) > limit:
            records = records[:limit]

        try:
            path_file = history_path()
            path_file.parent.mkdir(parents=True, exist_ok=True)
            path_file.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            return None
    return record


def clear_history() -> int:
    """Очищает журнал полностью. Возвращает, сколько записей убрали."""
    with _lock:
        removed = len(load_history())
        try:
            path_file = history_path()
            path_file.parent.mkdir(parents=True, exist_ok=True)
            path_file.write_text("[]", encoding="utf-8")
        except Exception:
            return 0
    return removed


def format_rows(records=None):
    """Строки для таблицы: (дата, название, сайт, тип, путь, размер-человек)."""
    rows = load_history() if records is None else list(records)
    result = []
    for rec in rows:
        title = rec.get("title") or rec.get("url") or "без названия"
        if len(title) > _MAX_TITLE:
            title = title[:_MAX_TITLE - 1] + "…"
        kind = rec.get("kind") or "видео"
        result.append((
            _date_text(rec.get("date", "")),
            title,
            rec.get("site") or site_of(rec.get("url", "")),
            f"{KIND_ICON.get(kind, '🎬')} {kind}",
            rec.get("path", ""),
            human_size(rec.get("size_bytes") or 0),
        ))
    return result


def history_stats() -> tuple[int, int]:
    """(всего записей, суммарный размер в байтах)."""
    records = load_history()
    return len(records), sum(int(rec.get("size_bytes") or 0) for rec in records)
