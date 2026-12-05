"""Проверка версии 2.1: очередь ссылок, имена файлов по качеству, показ логов."""
import sys
import threading
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import app as app_module
from app import App, DATA_DIR
import gui.queue_view as queue_view
from core.downloader import Downloader
from core.config import load_config, save_config
from gui.queue_view import parse_links
from window_shot import render_window

SHOT = ROOT / "тест" / "shots"
SHOT.mkdir(exist_ok=True)
OUT = ROOT / "тест" / "out_queue"
OUT.mkdir(exist_ok=True)

fail: list[str] = []

# --- 1. parse_links: одна ссылка на строке, мусор и дубликаты убираются
links = parse_links("""
https://vk.com/video-1_1
  https://youtu.be/abc123

rutube.ru/video/def/
https://vk.com/video-1_1
какой-то текст без ссылки
""")
if links != ["https://vk.com/video-1_1", "https://youtu.be/abc123", "https://rutube.ru/video/def/"]:
    fail.append(f"parse_links неверно разобрал строки: {links}")
print("разбор ссылок:", links)

# --- 2. Имена файлов: разные разрешения — разные файлы
out = OUT / "names"
out.mkdir(exist_ok=True)


def make_file(path: Path, size: int) -> None:
    """Файл нужного размера без записи мегабайт (разрежённый)."""
    with path.open("wb") as fh:
        fh.seek(size - 1)
        fh.write(b"0")


def tmpl(tag, video_id, expected, existing):
    for name, size in existing.items():
        make_file(out / name, size)
    d = Downloader(str(out), "bestvideo+bestaudio/best", False, "mp4", False, "не нужны", "",
                   lambda m: None, lambda p, m: None, quality_tag=tag, video_id=video_id,
                   expected_bytes=expected)
    return d._outtmpl()


base = out / "Видео [abc].mp4"
if base.exists():
    base.unlink()
t1 = tmpl("720p", "abc", 14_000_000, {})
if "720p" not in t1:
    fail.append(f"нет метки качества в имени: {t1}")
print("первое качание →", t1)

make_file(base, 50_000_000)  # уже скачанное 1080p без метки
t2 = tmpl("720p", "abc", 14_000_000, {})
if "720p" not in t2:
    fail.append(f"720p перезаписывает существующий файл: {t2}")
print("второе разрешение →", t2)

t3 = tmpl("1080p", "abc", 50_000_000, {})
if "1080p" in t3:
    fail.append(f"то же качество создало бы дубликат: {t3}")
print("то же качество (размер совпадает) →", t3)

t4 = tmpl("720p", "abc", 14_000_000, {})
print("повтор того же разрешения →", t4)

# --- 3. Главное окно: лог по умолчанию скрыт
config_backup = (DATA_DIR / "config.json").read_bytes()
cfg = load_config()
cfg["queue_enabled"] = True
cfg["show_logs"] = False
cfg["out_dir"] = str(OUT)
save_config(cfg)

app = App()
app.root.update()

if app.log_box is not None:
    fail.append("лог-панель показана, хотя галочка выключена")
else:
    print("лог-панель скрыта (как и должно быть по умолчанию)")

if app.queue_add_btn is None:
    fail.append("нет кнопки «＋ в очередь» при включённой очереди")
if app.queue_paste_btn is None:
    fail.append("нет кнопки «⧕ Вставить несколько»")
if hasattr(app, "paste_btn"):
    fail.append("старая кнопка «Вставить» осталась в окне")
print("кнопки рядом с полем ссылки:",
      [b.cget("text") for b in (app.queue_add_btn, app.queue_paste_btn) if b is not None])

# --- 4. Очередь: подменяем проверку ссылки и качальщик
ORDER: list[str] = []
PAUSE_SEEN = {"count": 0}


def fake_probe(url, source, cookie_file, playlist):
    time.sleep(0.2)
    ident = url.rstrip("/").rsplit("/", 1)[-1]
    return {
        "kind": "video",
        "id": ident,
        "title": f"Тестовое видео {ident}",
        "count": 1,
        "thumbnail": None,
        "duration": 120,
        "uploader": "Канал",
        "upload_date": "20240101",
        "view_count": 42,
        "formats": [
            {"format_id": "137", "height": 1080, "ext": "mp4", "vcodec": "vp9", "acodec": "none",
             "filesize": 50_000_000},
            {"format_id": "140", "height": None, "ext": "m4a", "vcodec": "none", "acodec": "mp4a",
             "filesize": 3_000_000},
            {"format_id": "18", "height": 360, "ext": "mp4", "vcodec": "vp9", "acodec": "mp4a",
             "filesize": 8_000_000},
        ],
    }


class StubDownloader:
    """Заменитель Downloader: считает байты, делает паузу и пишет файл с меткой качества."""

    def __init__(self, out_dir, fmt, audio_only, container, playlist, source, cookie_file,
                 log, progress, ready, merge, total_items=1, expected_bytes=0, ratelimit_kb=0,
                 quality_tag="", video_id=""):
        self.out_dir, self.quality_tag, self.video_id = out_dir, quality_tag, video_id
        self.expected = expected_bytes
        self.done = 0
        self.total = expected_bytes or 10_000_000
        self.percent = 0.0
        self.ready = ready
        self.pause = threading.Event()
        self.cancel = threading.Event()

    def snapshot(self):
        return self.percent, self.done, self.total

    def run(self, url):
        ORDER.append(self.video_id)
        for step in range(1, 31):          # ~1.5 секунды на ссылку — паузу видно
            if self.cancel.is_set():
                return None
            while self.pause.is_set():
                if self.cancel.is_set():
                    return None
                PAUSE_SEEN["count"] += 1
                time.sleep(0.05)
            self.done = self.total * step // 30
            self.percent = self.done / self.total * 100
            self.ready(self.percent, f"Готово {self.done} из {self.total}")
            time.sleep(0.05)
        path = Path(self.out_dir) / f"stub_{self.video_id} {self.quality_tag}.mp4"
        path.write_bytes(b"x" * 1024)
        return str(path)


queue_view.probe = fake_probe
queue_view.Downloader = StubDownloader

app.out_var.set(str(OUT))
app.add_links(["https://vk.com/video-1_1", "https://youtu.be/abc123", "https://rutube.ru/video/def/"])

for _ in range(60):
    app.root.update()
    time.sleep(0.1)
    if app.queue_running:
        break

if not app.queue_running:
    fail.append("очередь не начала качаться автоматически")

for _ in range(60):
    app.root.update()
    time.sleep(0.1)
    if all(entry["status"] != "проверяю" for entry in app.queue):
        break

if len(app.queue) != 3:
    fail.append(f"в очереди должно быть 3 ссылки, стало {len(app.queue)}")
for entry in app.queue:
    if entry["status"] == "проверяю":
        fail.append(f"ссылка не проверилась: {entry['url']}")
    if "1080p" not in entry["label"]:
        fail.append(f"не выбрано лучшее качество: {entry['label']}")
print("качество в очереди:", [entry["label"] for entry in app.queue])

# пауза посреди очереди
for _ in range(80):
    app.root.update()
    time.sleep(0.05)
    if any(entry["status"] == "качается" for entry in app.queue):
        break
app.toggle_pause()
app.root.update()
if app.pause_btn.cget("text") != "Возобновить":
    fail.append("пауза в очереди не переключила кнопку")

active = next((entry for entry in app.queue if entry["status"] == "качается"), None)
bytes_before = active["done"] if active else 0
time.sleep(1.2)
app.root.update()
bytes_after = active["done"] if active else 0
print(f"пауза: байт до {bytes_before}, после {bytes_after} (качание должно стоять)")
if bytes_after > bytes_before:
    fail.append("пауза не остановила качание")
if sum(1 for entry in app.queue if entry["status"] == "готово") > 1:
    fail.append("во время паузы очередь ушла дальше")

app.toggle_pause()
app.root.update()
if app.pause_btn.cget("text") != "Пауза":
    fail.append("возобновление не верну кнопку «Пауза»")

for _ in range(120):
    app.root.update()
    time.sleep(0.05)
    if not app.queue_running:
        break
for _ in range(20):          # даём очереди событий обработаться до конца
    app.root.update()
    time.sleep(0.05)

print("порядок качания:", ORDER)
if ORDER != ["video-1_1", "abc123", "def"]:
    fail.append(f"очередь качала не в порядке добавления: {ORDER}")
ready = [entry for entry in app.queue if entry["status"] == "готово"]
if len(ready) != 3:
    fail.append(f"не все ссылки завершились: {[e['status'] for e in app.queue]}")
files = sorted(p.name for p in OUT.glob("stub_*"))
print("файлы из очереди:", files)
if not all("max" in name or "1080p" in name for name in files):
    fail.append(f"в имени файла нет метки качества: {files}")

tracker = app.ready_label.cget("text")
print("общий трекер:", tracker)
if "3 из 3" not in tracker:
    fail.append(f"общий трекер не показывает итог: {tracker}")

render_window(app.root.winfo_id(), app.root.winfo_width(), app.root.winfo_height(),
              str(SHOT / "queue_2.1.png"))

# --- 5. «Проверить» возвращает обычную форму
app.url_var.set("https://vk.com/video-1_1")
app_module.probe = fake_probe
app.check()
for _ in range(60):
    app.root.update()
    time.sleep(0.1)
    if app.preview is not None:
        break
if app.queue_active:
    fail.append("после «Проверить» осталась форма очереди")
if not app.preview_view.winfo_ismapped():
    fail.append("обычная форма превью не вернулась")
print("вернулись к обычной форме:", app.meta_title.cget("text"))
render_window(app.root.winfo_id(), app.root.winfo_width(), app.root.winfo_height(),
              str(SHOT / "main_2.1_normal.png"))

# --- 6. Включить показ логов через настройки
app.open_settings()
app.root.update()
time.sleep(0.4)
app.root.update()
app.logs_check.select()
app.set_logs_mode(True)
app.root.update()
if app.log_box is None:
    fail.append("после включения галочки лог-панель не появилась")
else:
    print("лог-панель включена")
render_window(app.settings_window.winfo_id(), app.settings_window.winfo_width(),
              app.settings_window.winfo_height(), str(SHOT / "settings_2.1.png"))
app.logs_check.deselect()
app.set_logs_mode(False)
app.root.update()
if app.log_box is not None:
    fail.append("после снятия галочки лог-панель осталась")

app.root.destroy()
for path in OUT.glob("stub_*"):
    path.unlink()

cfg = load_config()
cfg["queue_enabled"] = False
cfg["show_logs"] = False
cfg["out_dir"] = str(ROOT / "Скачанное")
save_config(cfg)

if fail:
    print("ПРОБЛЕМЫ:", fail)
    raise SystemExit(1)
print("ТЕСТ 2.1 ПРОЙДЕН")
