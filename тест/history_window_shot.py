"""Снимок окна «Журнал скачиваний»: проверяет, что окно собирается без ошибок.

Пишет тестовые записи в реальный data/history.json, но сохраняет и восстанавливает его
(и config.json) в конце.
"""
import sys
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.config import config_path
from core.history import add_record, history_path, history_stats
from gui.history_window import show_history_window
from app import App
from window_shot import render_window

SHOT = ROOT / "тест" / "shots"
SHOT.mkdir(exist_ok=True)

history_backup = history_path().read_bytes() if history_path().is_file() else None
config_backup = config_path().read_bytes() if config_path().is_file() else None

try:
    history_path().parent.mkdir(parents=True, exist_ok=True)
    history_path().write_text("[]", encoding="utf-8")
    add_record("Клип с VK", "https://vk.com/video-114734479_456244958", "видео",
               r"F:\AI\12-Приложения\Видеоскачиватель\Скачанное\clip.mp4", 15_300_000)
    add_record("Длинное название урока, которое нужно обрезать, потому что оно тянет окно за пределы",
               "https://www.youtube.com/watch?v=Zq9x", "видео",
               r"F:\AI\12-Приложения\Видеоскачиватель\Скачанное\lesson.mp4", 248_000_000)
    add_record("Звуковая дорожка", "https://rutube.ru/play/audio/3a1", "звук",
               r"F:\AI\12-Приложения\Видеоскачиватель\Скачанное\track.mp3", 4_200_000)
    add_record("Плейлист каналов", "https://ok.ru/playlist/42", "плейлист",
               r"F:\AI\12-Приложения\Видеоскачиватель\Скачанное", 0)

    app = App()
    app.root.update()
    window = show_history_window(app)
    for _ in range(8):
        app.root.update()
        window.update()
        time.sleep(0.1)
    app.root.update_idletasks()
    window.update_idletasks()

    total, size = history_stats()
    print("окно:", window.winfo_width(), "x", window.winfo_height())
    print("статистика:", total, "записей,", size, "байт")
    texts = []

    def walk(widget):
        for child in widget.winfo_children():
            try:
                texts.append(child.cget("text"))
            except Exception:
                pass
            walk(child)

    walk(window)
    joined = " | ".join(t for t in texts if t)
    print("тексты:", joined[:600])
    print("есть строки:", sum(1 for t in texts if "🎬" in t or "🎵" in t or "▶" in t))
    print("размеры в строках:", sum(1 for t in texts if "МБ" in t or "КБ" in t))

    # пустая история: проверяем сообщение
    history_path().write_text("[]", encoding="utf-8")
    empty_window = show_history_window(app)
    for _ in range(6):
        app.root.update()
        empty_window.update()
        time.sleep(0.1)
    empty_texts = []

    def walk_empty(widget):
        for child in widget.winfo_children():
            try:
                empty_texts.append(child.cget("text"))
            except Exception:
                pass
            walk_empty(child)

    walk_empty(empty_window)
    print("пустое окно:", " | ".join(t for t in empty_texts if t))
    empty_window.destroy()

    render_window(window.winfo_id(), window.winfo_width(), window.winfo_height(),
                  str(SHOT / "history.png"))
    print("снимок:", SHOT / "history.png")
    window.destroy()
    app.root.destroy()
finally:
    if history_backup is not None:
        history_path().write_bytes(history_backup)
    else:
        history_path().unlink(missing_ok=True)
    if config_backup is not None:
        config_path().write_bytes(config_backup)
    print("файлы восстановлены")
