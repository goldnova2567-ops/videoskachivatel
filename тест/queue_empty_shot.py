"""Снимок главного окна с включённой очередью (пустая очередь)."""
import sys
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import customtkinter as ctk
from core.config import load_config, save_config
from app import App
from window_shot import render_window

SHOT = Path(r"F:\AI\12-Приложения\Видеоскачиватель\тест\shots")

cfg = load_config()
cfg["queue_enabled"] = True
cfg["show_logs"] = False
save_config(cfg)

app = App()
for _ in range(30):
    app.root.update()
    time.sleep(0.05)

print("queue_active:", app.queue_active)
render_window(app.root.winfo_id(), app.root.winfo_width(), app.root.winfo_height(),
              str(SHOT / "queue_empty_2.1.png"))

cfg = load_config()
cfg["queue_enabled"] = False
save_config(cfg)
app.root.destroy()
print("снимок сохранён, очередь снова выключена")
