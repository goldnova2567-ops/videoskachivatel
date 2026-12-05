"""Проверка модуля истории: добавление, лимит, отключение, format_rows, site_of.

Тест пишет в реальный data/history.json, поэтому сначала сохраняет его (и config.json),
а в конце восстанавливает.
"""
import json
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.config import DATA_DIR, config_path, load_config, save_config
from core.history import (add_record, format_rows, history_path, history_stats,
                          load_history, site_of)

CHECKS = 0
FAILED = []


def check(condition: bool, label: str) -> None:
    global CHECKS
    CHECKS += 1
    if condition:
        print(f"  ok: {label}")
    else:
        FAILED.append(label)
        print(f"  FAIL: {label}")


def main() -> int:
    history_backup = history_path().read_bytes() if history_path().is_file() else None
    config_backup = config_path().read_bytes() if config_path().is_file() else None
    print(f"сохранено: history.json {len(history_backup or b'')} байт, "
          f"config.json {len(config_backup or b'')} байт")

    try:
        # 1. три записи
        cfg = load_config()
        cfg["history_enabled"] = True
        cfg["history_limit"] = 0
        save_config(cfg)
        if history_path().is_file():
            history_path().write_text("[]", encoding="utf-8")

        add_record("Первое видео", "https://vk.com/video-123_456", "видео",
                   r"F:\Скачанное\first.mp4", 12_000_000)
        add_record("Второе видео", "https://www.youtube.com/watch?v=abc", "видео",
                   r"F:\Скачанное\second.mp4", 5_500_000, source="youtube")
        add_record("Мелодия", "https://rutube.ru/play/audio/xyz", "звук",
                   r"F:\Скачанное\song.mp3", 3_000_000)

        records = load_history()
        check(len(records) == 3, "добавлено 3 записей")
        check(records[0]["title"] == "Мелодия", "newest идёт первой")
        check(records[0]["kind"] == "звук", "kind сохранён")
        check(records[1]["site"] == "youtube", "site берётся из source, если он указан")
        check(records[2]["site"] == "vk.com", "site из url (vk.com)")
        check(site_of("https://www.youtube.com/watch?v=abc") == "youtube.com", "site_of без source")
        check(records[0]["date"] >= records[2]["date"], "дата ISO упорядочена newest→oldest")
        check(bool(records[0]["date"]), "дата ISO заполнена")
        check(isinstance(records[0]["size_bytes"], int), "size_bytes — int")

        # 2. лимит 2 — обрезка старых
        cfg = load_config()
        cfg["history_limit"] = 2
        save_config(cfg)
        add_record("Третье видео", "https://ok.ru/video/777", "видео",
                   r"F:\Скачанное\third.mp4", 1_000_000)
        records = load_history()
        check(len(records) == 2, "лимит 2: осталось 2 записи")
        check(records[0]["title"] == "Третье видео", "новая запись наверху")
        check("Первое видео" not in [rec["title"] for rec in records], "старая запись обрезана")

        # 3. история выключена — ничего не пишется
        before = len(load_history())
        cfg = load_config()
        cfg["history_enabled"] = False
        save_config(cfg)
        result = add_record("Не должно сохраниться", "https://t.me/chan/1", "плейлист",
                            r"F:\Скачанное\skip.mp4", 999)
        check(result is None, "add_record вернул None при history_enabled=False")
        check(len(load_history()) == before, "при history_enabled=False файл не изменился")

        # 4. format_rows
        cfg = load_config()
        cfg["history_enabled"] = True
        cfg["history_limit"] = 0
        save_config(cfg)
        add_record("Очень длинное название, которое тянет окно и обрезается до шестидесяти символов",
                   "https://rutube.ru/video/12345/", "плейлист", r"F:\Скачанное\pl.mp4", 5_000_000)
        rows = format_rows()
        check(len(rows) == 3, "format_rows вернул 3 строки")
        check(all(len(row) == 6 for row in rows), "каждая строка — кортеж из 6 полей")
        date, title, site, kind, path, size = rows[0]
        check(len(title) <= 60 and title.endswith("…"), "название обрезано с «…»")
        check(kind == "▶ плейлист", "тип с эмодзи: ▶ плейлист")
        check(site == "rutube", "сайт rutube")
        check(size == "4.8 МБ", f"размер человекочитаемый ({size})")
        check(len(date) == 16 and date[2] == ".", f"дата в виде дд.мм.гггг чч:мм ({date})")
        check(path == r"F:\Скачанное\pl.mp4", "путь сохранён")

        # 5. site_of
        check(site_of("https://m.vk.com/video-1_2") == "vk.com", "site_of: m.vk.com → vk.com")
        check(site_of("https://youtu.be/xyz") == "youtube.com", "site_of: youtu.be → youtube.com")
        check(site_of("http://rutube.ru/watch/1") == "rutube", "site_of: rutube.ru → rutube")
        check(site_of("https://ok.ru/video/1") == "ok.ru", "site_of: ok.ru")
        check(site_of("https://t.me/s/channel") == "telegram", "site_of: t.me → telegram")
        check(site_of("https://dailymotion.com/video/1") == "dailymotion.com", "site_of: другой домен")
        check(site_of("") == "неизвестный сайт", "site_of: пустая ссылка")

        # 6. статистика
        total, size_sum = history_stats()
        check(total == 3, "history_stats: всего записей")
        check(size_sum == 5_000_000 + 1_000_000 + 3_000_000, "history_stats: суммарный размер")
        raw = json.loads(history_path().read_text(encoding="utf-8"))
        check(isinstance(raw, list) and len(raw) == 3, "history.json — список из 3 записей (UTF-8)")
    finally:
        if history_backup is not None:
            history_path().write_bytes(history_backup)
        else:
            history_path().unlink(missing_ok=True)
        if config_backup is not None:
            config_path().write_bytes(config_backup)
        restored = history_path().read_bytes() if history_path().is_file() else b""
        print(f"восстановлено: history.json {len(restored)} байт "
              f"(было {len(history_backup or b'')})")

    if FAILED:
        print("ПРОВАЛЫ:", FAILED)
        return 1
    print(f"всего проверок: {CHECKS}")
    print("ТЕСТ ПРОЙДЕН")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
