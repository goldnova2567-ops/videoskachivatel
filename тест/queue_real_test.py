"""Реальная проверка очереди: две ссылки качаются одна за другой, имена с меткой качества."""
import sys
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import App, DATA_DIR
from core.config import load_config, save_config

OUT = ROOT / "тест" / "out_real_queue"
OUT.mkdir(exist_ok=True)
for old in OUT.iterdir():
    if old.is_file():
        old.unlink()

cfg = load_config()
cfg["queue_enabled"] = True
cfg["show_logs"] = True
cfg["out_dir"] = str(OUT)
save_config(cfg)

app = App()
app.root.update()
app.out_var.set(str(OUT))

links = [
    "https://vk.com/video-114734479_456244958",   # трейлер, 1080p ~50 МБ
    "https://www.youtube.com/watch?v=jNQXAC9IVRw",  # короткое, маленькое
]
app.add_links(links)

deadline = time.time() + 240
while time.time() < deadline:
    app.root.update()
    time.sleep(0.2)
    if not app.queue_running and all(entry["status"] in ("готово", "ошибка") for entry in app.queue):
        break

print("состояние очереди:")
for entry in app.queue:
    print("  ", entry["status"], "|", entry["label"], "|", entry["path"])
print("общий трекер:", app.ready_label.cget("text"))

files = sorted(p for p in OUT.iterdir() if p.suffix.lower() in (".mp4", ".mkv", ".webm"))
for f in files:
    print("файл:", f.name, f.stat().st_size)

app.root.destroy()

ok = len(files) == 2 and all(entry["status"] == "готово" for entry in app.queue)
print("ИТОГ:", "ОЧЕРЕДЬ РАБОТАЕТ" if ok else "ОЧЕРЕДЬ НЕ ЗАВЕРШИЛА ВСЕ ССЫЛКИ")

cfg = load_config()
cfg["queue_enabled"] = False
cfg["show_logs"] = False
cfg["out_dir"] = str(ROOT / "Скачанное")
save_config(cfg)
if not ok:
    raise SystemExit(1)
